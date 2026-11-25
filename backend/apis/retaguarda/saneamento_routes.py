from decimal import Decimal
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlmodel import Session, select

from backend.apis.caixa_service import classificar_ncm_lc214, obter_parametros_ano_reforma
from backend.apis.mysql.orm.database_unificado import get_session, mysql_online, engine_sqlite, engine_mysql
from backend.models.model_unificado import Emitente, Produto, agora_iso
from backend.suporte.xml_itens import sanitizar_gtin

router = APIRouter()

NCMS_GENERICOS = {"00000000", "99999999", "11111111", "12345678"}

class NormalizarLoteInput(BaseModel):
    produto_ids: Optional[List[str]] = None  # None = aplica em todos os elegíveis
    corrigir_gtin: bool = True
    corrigir_icms_cfop: bool = True
    corrigir_ibscbs: bool = True

def _diagnosticar_produto(prod: Produto, crt_loja: str, session: Session) -> dict:
    problemas = []
    sugestoes = {}

    # 1. NCM
    ncm_digs = "".join(filter(str.isdigit, str(prod.ncm or "")))
    ncm_invalido = len(ncm_digs) != 8 or ncm_digs in NCMS_GENERICOS
    if ncm_invalido:
        problemas.append("NCM inválido ou genérico (exige revisão manual)")

    # 2. GTIN / cEAN
    cean_atual = str(prod.cean or "").strip()
    cean_sugerido = sanitizar_gtin(cean_atual)
    if cean_atual != cean_sugerido:
        problemas.append(f"cEAN inválido ('{cean_atual}' -> '{cean_sugerido}')")
        sugestoes["cean"] = cean_sugerido

    # 3. ICMS (CST/CSOSN) e CFOP conforme CRT do Emitente
    cst_atual = str(prod.icms_cst or "").strip()
    cfop_atual = str(prod.cfop_padrao or "").strip()

    if crt_loja == "1":
        if cst_atual in ("60", "500") or cfop_atual == "5405":
            cst_sug, cfop_sug = "500", "5405"
        else:
            cst_sug = cst_atual if cst_atual in ("102", "103", "300", "400") else "102"
            cfop_sug = "5102"
    else:
        if cst_atual in ("60", "500") or cfop_atual == "5405":
            cst_sug, cfop_sug = "60", "5405"
        else:
            cst_sug = cst_atual if cst_atual in ("00", "20", "40", "41") else "00"
            cfop_sug = "5102"

    if cst_atual != cst_sug:
        problemas.append(f"CST/CSOSN incompatível com CRT {crt_loja} ('{cst_atual}' -> '{cst_sug}')")
        sugestoes["icms_cst"] = cst_sug
    if cfop_atual != cfop_sug:
        problemas.append(f"CFOP padrão divergente ('{cfop_atual}' -> '{cfop_sug}')")
        sugestoes["cfop_padrao"] = cfop_sug

    # 4. Reforma Tributária 2026+ (LC 214/2025 - IBS/CBS)
    if not ncm_invalido:
        enq = classificar_ncm_lc214(session, ncm_digs)
        reg_ano = obter_parametros_ano_reforma(session)

        cst_ibs_sug = str(enq["cst"]).zfill(3)
        cclass_sug = str(enq["cclasstrib"]).zfill(6)
        pred_sug = Decimal(str(enq["pred"]))

        cst_ibs_atual = str(getattr(prod, "ibscbs_cst", "") or "").zfill(3) if getattr(prod, "ibscbs_cst", None) else ""
        cclass_atual = str(getattr(prod, "ibscbs_cclasstrib", "") or "").zfill(6) if getattr(prod, "ibscbs_cclasstrib", None) else ""

        if cst_ibs_atual != cst_ibs_sug or cclass_atual != cclass_sug:
            problemas.append(f"Enquadramento IBS/CBS desatualizado ({enq['anexo']} • CST {cst_ibs_sug} / {cclass_sug})")
            sugestoes["ibscbs_cst"] = cst_ibs_sug
            sugestoes["ibscbs_cclasstrib"] = cclass_sug
            sugestoes["ibscbs_pred"] = pred_sug
            sugestoes["ibs_pibsuf"] = reg_ano.p_ibs_uf_ref
            sugestoes["cbs_pcbs"] = reg_ano.p_cbs_ref

    return {
        "id": prod.id,
        "cprod": prod.cprod,
        "xprod": prod.xprod,
        "ncm": prod.ncm or "",
        "cean": cean_atual,
        "icms_cst": cst_atual,
        "cfop": cfop_atual,
        "ibscbs_cst": getattr(prod, "ibscbs_cst", None) or "-",
        "ibscbs_cclasstrib": getattr(prod, "ibscbs_cclasstrib", None) or "-",
        "ncm_bloqueante": ncm_invalido,
        "problemas": problemas,
        "sugestoes": sugestoes
    }

@router.get("/retaguarda/saneamento/auditar")
def auditar_cadastro_produtos(session: Session = Depends(get_session)):
    emit = session.exec(select(Emitente)).first()
    crt_loja = str(emit.crt) if emit else "1"

    produtos = session.exec(select(Produto).order_by(Produto.xprod.asc())).all()
    pendencias = []
    qtd_ncm_invalido = 0
    qtd_corrigiveis_auto = 0

    for p in produtos:
        diag = _diagnosticar_produto(p, crt_loja, session)
        if diag["problemas"]:
            pendencias.append(diag)
            if diag["ncm_bloqueante"]:
                qtd_ncm_invalido += 1
            if diag["sugestoes"]:
                qtd_corrigiveis_auto += 1

    return {
        "crt_loja": crt_loja,
        "total_produtos": len(produtos),
        "total_com_pendencias": len(pendencias),
        "qtd_ncm_invalido": qtd_ncm_invalido,
        "qtd_corrigiveis_auto": qtd_corrigiveis_auto,
        "itens": pendencias
    }

@router.post("/retaguarda/saneamento/normalizar-lote")
def normalizar_produtos_em_lote(dados: NormalizarLoteInput, session: Session = Depends(get_session)):
    emit = session.exec(select(Emitente)).first()
    crt_loja = str(emit.crt) if emit else "1"

    stmt = select(Produto)
    if dados.produto_ids:
        stmt = stmt.where(Produto.id.in_(dados.produto_ids))
    produtos = session.exec(stmt).all()

    atualizados = []
    for p in produtos:
        diag = _diagnosticar_produto(p, crt_loja, session)
        sug = diag["sugestoes"]
        if not sug:
            continue

        alterou = False
        if dados.corrigir_gtin and "cean" in sug:
            p.cean = sug["cean"]
            alterou = True
        if dados.corrigir_icms_cfop:
            if "icms_cst" in sug:
                p.icms_cst = sug["icms_cst"]
                alterou = True
            if "cfop_padrao" in sug:
                p.cfop_padrao = sug["cfop_padrao"]
                alterou = True
        if dados.corrigir_ibscbs and "ibscbs_cst" in sug:
            if hasattr(p, "ibscbs_cst"):
                p.ibscbs_cst = sug["ibscbs_cst"]
            if hasattr(p, "ibscbs_cclasstrib"):
                p.ibscbs_cclasstrib = sug["ibscbs_cclasstrib"]
            if hasattr(p, "ibscbs_pred"):
                p.ibscbs_pred = sug["ibscbs_pred"]
            p.ibs_pibsuf = sug["ibs_pibsuf"]
            p.cbs_pcbs = sug["cbs_pcbs"]
            alterou = True

        if alterou:
            p.atualizado_em = agora_iso()
            session.add(p)
            atualizados.append(p.id)

    session.commit()

    # Replica alterações para o outro banco se online
    if atualizados:
        for eng in (engine_sqlite, engine_mysql):
            try:
                if eng is engine_mysql and not mysql_online():
                    continue
                with Session(eng) as s_sync:
                    for pid in atualizados:
                        p_orig = session.get(Produto, pid)
                        p_dest = s_sync.get(Produto, pid)
                        if p_orig and p_dest:
                            for campo in ("cean", "icms_cst", "cfop_padrao", "ibs_pibsuf", "cbs_pcbs", "atualizado_em"):
                                setattr(p_dest, campo, getattr(p_orig, campo))
                            for opt_campo in ("ibscbs_cst", "ibscbs_cclasstrib", "ibscbs_pred"):
                                if hasattr(p_orig, opt_campo) and hasattr(p_dest, opt_campo):
                                    setattr(p_dest, opt_campo, getattr(p_orig, opt_campo))
                            s_sync.add(p_dest)
                    s_sync.commit()
            except Exception as e:
                print(f"[Sync Saneamento] Aviso: {e}")

    return {
        "mensagem": f"Saneamento concluído! {len(atualizados)} produto(s) normalizado(s) automaticamente.",
        "total_atualizado": len(atualizados)
    }
