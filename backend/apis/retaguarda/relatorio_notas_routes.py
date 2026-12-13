import os
import uuid
from typing import Optional
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlmodel import Session, select, text

from backend.apis.caixa.sync_service import sincronizar_contingencia_para_mysql
from backend.apis.mysql.orm.database_unificado import get_session
from backend.config.config import settings
from backend.models.model_unificado import Emitente
from backend.suporte.pdv_emissor import emitir_nota
from backend.suporte.transmissor_sefaz import transmitir_nfe_sefaz

router = APIRouter(prefix="/api/v1/relatorio-notas", tags=["Relatório e Reenvio NF-e/NFC-e"])

@router.get("")
def listar_notas_fiscais(
    status: Optional[str] = None,
    modelo: Optional[str] = None,
    data_ini: Optional[str] = None,
    data_fim: Optional[str] = None,
    session: Session = Depends(get_session),
):
    """Lista NFC-e (65) e NF-e (55) emitidas com status SEFAZ, protocolo e motivo de rejeição."""
    filtros = ["1=1"]
    params = {}

    if status and status != "TODOS":
        filtros.append("n.status_sefaz = :status")
        params["status"] = status.upper()
    if modelo and modelo != "TODOS":
        filtros.append("n.modelo = :modelo")
        params["modelo"] = modelo
    if data_ini:
        filtros.append("SUBSTR(n.dhemi, 1, 10) >= :data_ini")
        params["data_ini"] = data_ini
    if data_fim:
        filtros.append("SUBSTR(n.dhemi, 1, 10) <= :data_fim")
        params["data_fim"] = data_fim

    where_sql = " AND ".join(filtros)
    sql = text(f"""
        SELECT 
            n.id, n.modelo, n.serie, n.nnf, n.dhemi, n.natop,
            n.vnf, n.vibs, n.vcbs, n.status_sefaz, n.cstat,
            n.xmotivo, n.nprot, n.chnfe, n.tpemis,
            d.xnome AS destinatario_nome, d.cnpj_cpf AS destinatario_doc
        FROM nfe n
        LEFT JOIN destinatario d ON d.id = n.destinatario_id
        WHERE {where_sql}
        ORDER BY n.dhemi DESC, n.nnf DESC
        LIMIT 200
    """)
    rows = session.exec(sql, params=params).all()
    return [dict(r._mapping) for r in rows]

@router.post("/reenviar/{nfe_id}")
def reenviar_nota_sefaz(
    nfe_id: str,
    background_tasks: BackgroundTasks,
    session: Session = Depends(get_session),
):
    """Retransmite notas com status CONTINGENCIA, REJEITADA ou PENDENTE."""
    row = session.exec(text("SELECT * FROM nfe WHERE id = :id"), params={"id": nfe_id}).first()
    if not row:
        raise HTTPException(status_code=404, detail="Nota fiscal não encontrada.")

    nfe = dict(row._mapping)
    status_atual = str(nfe.get("status_sefaz") or "").upper()

    if status_atual == "AUTORIZADA":
        raise HTTPException(status_code=400, detail="Esta nota já está AUTORIZADA na SEFAZ.")

    emitente = session.exec(select(Emitente)).first()

    pfx_path = str(settings.certificado_path)
    pfx_senha = (settings.CERTIFICADO_SENHA or getattr(emitente, "certificado_senha", "") or "").strip()

    if not pfx_senha:
        row_par = session.exec(text("SELECT senha_keystore FROM pardigital LIMIT 1")).first()
        if row_par and getattr(row_par, "senha_keystore", None):
            pfx_senha = str(row_par.senha_keystore).strip()

    if not pfx_path or not os.path.exists(pfx_path):
        raise HTTPException(status_code=400, detail=f"Certificado digital (.pfx) não encontrado em '{pfx_path}'.")
    if not pfx_senha:
        raise HTTPException(status_code=400, detail="Senha do certificado digital (.pfx) não configurada.")

    # Caso 1: Nota originalmente emitida em Contingência Offline (tpEmis = 9) — mesmo se marcada como REJEITADA
    if str(nfe.get("tpemis")) == "9":
        from backend.suporte.assinador_sefaz import assinar_xml_nfe, gerar_qrcode_nfce
        from backend.suporte.gerador_xml import gerar_xml_nfe
        from backend.suporte.pdv_emissor import _buscar_credenciais_pardigital, anexar_qrcode_no_xml

        xml_novo = gerar_xml_nfe(nfe_id, session=session, salvar_arquivo=False)
        nfe_atual = dict(session.exec(text("SELECT * FROM nfe WHERE id = :id"), params={"id": nfe_id}).first()._mapping)
        emit_row = session.exec(text("SELECT * FROM emitente WHERE id = :id"), params={"id": nfe_atual["emitente_id"]}).first()
        emit_dict = dict(emit_row._mapping) if emit_row else {"id": nfe_atual["emitente_id"]}

        pardigital = _buscar_credenciais_pardigital(session, emit_dict, str(nfe_atual["tpamb"]), str(nfe_atual["modelo"]))
        xml_ass = assinar_xml_nfe(xml_novo, pfx_path, pfx_senha)
        url_qr, url_chave = gerar_qrcode_nfce(nfe_atual, emit_dict, xml_ass, pardigital=pardigital)

        xml_final = anexar_qrcode_no_xml(xml_ass, url_qr, url_chave)

        res = transmitir_nfe_sefaz(
            xml_final, nfe_atual["cuf"], nfe_atual["modelo"], nfe_atual["tpamb"], pfx_path, pfx_senha
        )
        if res["sucesso"] or str(res.get("cstat")) in ("100", "150"):
            session.exec(
                text("""
                    UPDATE nfe SET
                        status_sefaz = 'AUTORIZADA',
                        cstat = :cstat, xmotivo = :xmotivo, nprot = :nprot, dhrecbto = :dhrecbto,
                        qrcode = :qr, urlchave = :url, xml_completo = :xml, sincronizado = 0
                    WHERE id = :id
                """),
                params={
                    "cstat": res["cstat"],
                    "xmotivo": res["xmotivo"],
                    "nprot": res["nprot"],
                    "dhrecbto": res["dhrecbto"],
                    "qr": url_qr,
                    "url": url_chave,
                    "xml": res["xml_autorizado"],
                    "id": nfe_id,
                },
            )
            session.commit()
            background_tasks.add_task(sincronizar_contingencia_para_mysql)
            return {"status": "AUTORIZADA", "nprot": res["nprot"], "motivo": res["xmotivo"]}

        return {"status": "CONTINGENCIA", "cstat": res.get("cstat"), "motivo": res.get("xmotivo")}

    # Caso 2: Nota Online (tpEmis = 1) Rejeitada ou Pendente -> Garante <detPag> tPag=90 se não houver pagamento
    pag_existe = session.exec(
        text("SELECT id FROM nfe_pagamento WHERE nfe_id = :id LIMIT 1"),
        params={"id": nfe_id},
    ).first()
    if not pag_existe:
        session.exec(
            text("""
                INSERT INTO nfe_pagamento (id, nfe_id, indpag, tpag, vpag, vtroco)
                VALUES (:id, :nfe_id, '0', '90', 0.00, 0.00)
            """),
            params={"id": str(uuid.uuid4()), "nfe_id": nfe_id},
        )
        session.commit()

    # Caso 3: Nota Online Rejeitada ou Pendente -> Regera XML com regras atualizadas, assina e transmite
    resultado = emitir_nota(nfe_id, pfx_path, pfx_senha, session)
    if resultado.get("status") == "AUTORIZADA":
        background_tasks.add_task(sincronizar_contingencia_para_mysql)
    return resultado
