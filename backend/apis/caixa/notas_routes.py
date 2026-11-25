import os
from decimal import Decimal
from typing import Optional
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import text
from sqlmodel import Session, select

from backend.apis.caixa.sync_service import sincronizar_contingencia_para_mysql
from backend.apis.mysql.orm.config import settings
from backend.apis.mysql.orm.database_unificado import get_session
from backend.models.model_unificado import Emitente, Nfe, NfeItem, Produto, agora_iso
from backend.suporte.transmissor_sefaz import cancelar_nota_sefaz, transmitir_nfe_sefaz

from backend.suporte.danfe_nfce_80mm import gerar_qrcode_base64_png

router = APIRouter()

CERTIFICADO_PFX = getattr(settings, "CERTIFICADO_PFX", None) or r"D:\cpa\backend\certificado.pfx"
CERTIFICADO_SENHA = getattr(settings, "CERTIFICADO_SENHA", None) or os.getenv("CERTIFICADO_SENHA", "SUA_SENHA")

class CancelarNotaInput(BaseModel):
    justificativa: str

@router.get("/notas-reimpressao")
def listar_notas_reimpressao(
    filtro: str = "TODAS",
    serie: Optional[str] = None,
    session: Session = Depends(get_session),
):
    sql = """
        SELECT
            n.id, n.nnf, n.serie, n.modelo, n.dhemi, n.vnf,
            n.status_sefaz, n.chnfe, n.nprot, n.cstat, n.xmotivo,
            COALESCE(d.xnome, 'CONSUMIDOR FINAL') AS cliente_nome,
            COALESCE(d.cnpj_cpf, '') AS cliente_doc
        FROM nfe n
        LEFT JOIN destinatario d ON d.id = n.destinatario_id
        WHERE (:serie IS NULL OR :serie = '' OR n.serie = :serie)
    """
    if filtro == "AUTORIZADAS":
        sql += " AND (UPPER(n.status_sefaz) = 'AUTORIZADA' OR n.cstat = '100')"
    elif filtro == "PENDENTES":
        sql += " AND (UPPER(n.status_sefaz) != 'AUTORIZADA' AND COALESCE(n.cstat, '') != '100')"

    sql += " ORDER BY n.dhemi DESC, n.nnf DESC LIMIT 100"
    rows = session.exec(text(sql), params={"serie": serie}).all()

    return {
        "notas": [
            {
                "id": r.id,
                "nnf": r.nnf,
                "serie": r.serie,
                "modelo": r.modelo,
                "dhemi": r.dhemi,
                "vnf": float(r.vnf or 0),
                "status_sefaz": r.status_sefaz,
                "chnfe": r.chnfe or "",
                "nprot": r.nprot or "",
                "cstat": r.cstat or "",
                "xmotivo": r.xmotivo or "",
                "cliente_nome": r.cliente_nome,
                "cliente_doc": r.cliente_doc,
            }
            for r in rows
        ]
    }

@router.get("/notas/{nfe_id}/detalhes-reimpressao")
def obter_detalhes_reimpressao(nfe_id: str, session: Session = Depends(get_session)):
    sql_nota = """
        SELECT n.*, COALESCE(d.xnome, 'CONSUMIDOR NÃO IDENTIFICADO') AS cliente_nome,
               COALESCE(d.cnpj_cpf, '') AS cliente_doc
        FROM nfe n
        LEFT JOIN destinatario d ON d.id = n.destinatario_id
        WHERE n.id = :nfe_id
    """
    nota = session.exec(text(sql_nota), params={"nfe_id": nfe_id}).first()
    if not nota:
        raise HTTPException(status_code=404, detail="Nota fiscal não encontrada.")

    itens = session.exec(
        text("SELECT nitem, cprod, cean, xprod, ucom, qcom, vuncom, vprod FROM nfe_item WHERE nfe_id = :nfe_id ORDER BY nitem"),
        params={"nfe_id": nfe_id},
    ).all()

    pgtos = session.exec(
        text("SELECT tpag, vpag, vtroco FROM nfe_pagamento WHERE nfe_id = :nfe_id"),
        params={"nfe_id": nfe_id},
    ).all()

    return {
        "nota": dict(nota._mapping),
        "itens": [dict(i._mapping) for i in itens],
        "pagamentos": [dict(p._mapping) for p in pgtos],
    }

@router.post("/notas/{nfe_id}/transmitir")
def transmitir_nota_pendente(
    nfe_id: str,
    background_tasks: BackgroundTasks,
    session: Session = Depends(get_session),
):
    row = session.exec(
        text("SELECT id, nnf, serie, modelo, tpamb, status_sefaz, cstat, xml_completo FROM nfe WHERE id = :id"),
        params={"id": nfe_id},
    ).first()
    if not row:
        raise HTTPException(status_code=404, detail="Nota fiscal não encontrada.")
    if str(row.status_sefaz).upper() == "AUTORIZADA" or str(row.cstat) == "100":
        raise HTTPException(status_code=400, detail="Esta nota já está AUTORIZADA na SEFAZ.")
    if not row.xml_completo:
        raise HTTPException(status_code=400, detail="XML assinado não encontrado no banco para esta nota.")
    if not os.path.exists(CERTIFICADO_PFX):
        raise HTTPException(status_code=400, detail=f"Certificado digital A1 não encontrado em '{CERTIFICADO_PFX}'.")

    try:
        res_sefaz = transmitir_nfe_sefaz(
            xml_nfe_assinado=row.xml_completo,
            modelo=row.modelo,
            tpamb=row.tpamb,
            caminho_pfx=CERTIFICADO_PFX,
            senha_pfx=CERTIFICADO_SENHA,
        )
        if res_sefaz["sucesso"]:
            session.exec(
                text(
                    """
                    UPDATE nfe SET status_sefaz = 'AUTORIZADA', cstat = :cstat, xmotivo = :xmotivo,
                           nprot = :nprot, dhrecbto = :dhrecbto, sincronizado = 0
                    WHERE id = :id
                    """
                ),
                params={
                    "cstat": res_sefaz["cstat"],
                    "xmotivo": res_sefaz["xmotivo"],
                    "nprot": res_sefaz["nprot"],
                    "dhrecbto": res_sefaz["dhrecbto"],
                    "id": nfe_id,
                },
            )
            session.commit()
            background_tasks.add_task(sincronizar_contingencia_para_mysql)
            return {
                "status": "AUTORIZADA",
                "mensagem": f"Nota Nº {row.nnf} autorizada com sucesso!",
                "nprot": res_sefaz["nprot"],
            }
        else:
            session.exec(
                text("UPDATE nfe SET status_sefaz = 'REJEITADA', cstat = :cstat, xmotivo = :xmotivo, sincronizado = 0 WHERE id = :id"),
                params={"cstat": res_sefaz["cstat"], "xmotivo": res_sefaz["xmotivo"], "id": nfe_id},
            )
            session.commit()
            raise HTTPException(status_code=400, detail=f"Rejeição SEFAZ [{res_sefaz['cstat']}]: {res_sefaz['xmotivo']}")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erro na transmissão SEFAZ: {str(e)}")

@router.post("/notas/{nfe_id}/cancelar")
def cancelar_nota_fiscal(
    nfe_id: str,
    dados: CancelarNotaInput,
    background_tasks: BackgroundTasks,
    session: Session = Depends(get_session),
):
    just = (dados.justificativa or "").strip()
    if len(just) < 15:
        raise HTTPException(status_code=400, detail="A justificativa deve conter no mínimo 15 caracteres.")

    nota = session.get(Nfe, nfe_id)
    if not nota:
        raise HTTPException(status_code=404, detail="Nota fiscal não encontrada.")

    st_atual = str(nota.status_sefaz or "").upper()
    if st_atual == "CANCELADA":
        raise HTTPException(status_code=400, detail="Esta nota já está CANCELADA.")
    if st_atual != "AUTORIZADA" or not nota.chnfe or not nota.nprot:
        raise HTTPException(
            status_code=400,
            detail="Apenas notas AUTORIZADAS na SEFAZ (com chave e protocolo) podem ser canceladas.",
        )
    if not os.path.exists(CERTIFICADO_PFX):
        raise HTTPException(status_code=400, detail=f"Certificado digital A1 não encontrado em '{CERTIFICADO_PFX}'.")

    emit = session.get(Emitente, nota.emitente_id) or session.exec(select(Emitente)).first()
    if not emit:
        raise HTTPException(status_code=400, detail="Emitente não localizado no banco.")

    try:
        res = cancelar_nota_sefaz(
            chnfe=nota.chnfe,
            nprot=nota.nprot,
            justificativa=just,
            cnpj_emitente=emit.cnpj,
            modelo=nota.modelo,
            tpamb=nota.tpamb,
            caminho_pfx=CERTIFICADO_PFX,
            senha_pfx=CERTIFICADO_SENHA,
        )
        if not res["sucesso"]:
            raise HTTPException(status_code=400, detail=f"Rejeição SEFAZ [{res['cstat']}]: {res['xmotivo']}")

        nota.status_sefaz = "CANCELADA"
        nota.cstat = str(res["cstat"])
        nota.xmotivo = f"Cancelada: {just}"[:255]
        nota.sincronizado = 0
        session.add(nota)

        itens = session.exec(select(NfeItem).where(NfeItem.nfe_id == nota.id)).all()
        for it in itens:
            prod_db = session.get(Produto, it.produto_id)
            if prod_db:
                fator = Decimal(str(prod_db.fator_conversao or "1"))
                qtd_estornar = Decimal(str(it.qcom)) * fator
                cprod_base = prod_db.cprod.replace("-CX", "").replace("-CD", "")
                prod_est = session.exec(select(Produto).where(Produto.cprod == cprod_base)).first() or prod_db
                prod_est.estoque_atual = Decimal(str(prod_est.estoque_atual or "0")) + qtd_estornar
                prod_est.atualizado_em = agora_iso()
                session.add(prod_est)

        session.commit()
        background_tasks.add_task(sincronizar_contingencia_para_mysql)

        return {
            "mensagem": f"Nota Nº {nota.nnf} (Série {nota.serie}) CANCELADA na SEFAZ com sucesso! Estoque estornado.",
            "cstat": res["cstat"],
            "nprot_cancelamento": res["nprot_cancelamento"],
        }
    except HTTPException:
        raise
    except Exception as e:
        session.rollback()
        raise HTTPException(status_code=500, detail=f"Erro ao cancelar nota: {str(e)}")

#from backend.suporte.danfe_nfce_80mm import gerar_qrcode_base64_png

@router.get("/nfce/qrcode-base64")
def obter_qrcode_base64(url: str):
    return {"img": gerar_qrcode_base64_png(url)}

