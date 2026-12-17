import uuid
from datetime import datetime
from decimal import Decimal, InvalidOperation
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import text
from sqlmodel import Session, select

from backend.apis.caixa_service import classificar_ncm_lc214
from backend.apis.mysql.orm.database_unificado import get_session
from backend.models.model_unificado import Produto, agora_iso

produtos_router = APIRouter(prefix="/api/v1/retaguarda/produtos", tags=["Retaguarda"])

CAMPOS_DECIMAIS = (
    "vuncom", "vuntrib", "fator_conversao", "estoque_atual",
    "icms_picms", "pis_ppis", "cofins_pcofins",
    "ibpt_fed", "ibpt_est", "ibscbs_pred", "ibs_pibsuf", "cbs_pcbs",
    "ibs_psn", "cbs_psn",
)

def _to_decimal(valor, padrao: str = "0.00") -> Decimal:
    if valor is None or str(valor).strip() == "":
        return Decimal(padrao)
    try:
        return Decimal(str(valor).strip().replace(",", "."))
    except (InvalidOperation, ValueError):
        return Decimal(padrao)

def _normalizar_campos_produto(prod: Produto):
    prod.cprod = (prod.cprod or "").strip()
    prod.xprod = (prod.xprod or "").strip().upper()
    prod.cean = (prod.cean or "").strip() or "SEM GTIN"
    prod.ceantrib = (prod.ceantrib or "").strip() or prod.cean
    prod.utrib = (prod.utrib or "").strip() or (prod.ucom or "UN")
    prod.cest = (prod.cest or "").strip() or None
    prod.cbenef = (prod.cbenef or "").strip() or None
    prod.cativsn = (getattr(prod, "cativsn", None) or "").strip() or None
    prod.ind_monofasico = int(prod.ind_monofasico or 0)

    for campo in CAMPOS_DECIMAIS:
        padrao = "1.0000" if campo == "fator_conversao" else "0.00"
        setattr(prod, campo, _to_decimal(getattr(prod, campo, None), padrao))

    if prod.vuntrib <= Decimal("0"):
        prod.vuntrib = prod.vuncom

class RegraNcmInput(BaseModel):
    ncm_prefixo: str
    anexo_lc214: str
    descricao_regra: str
    ibscbs_cst: str
    cclasstrib: str
    perc_reducao: Decimal

@produtos_router.get("/regras-ncm")
def listar_regras_ncm(session: Session = Depends(get_session)):
    rows = session.exec(
        text("SELECT id, ncm_prefixo, anexo_lc214, descricao_regra, ibscbs_cst, cclasstrib, perc_reducao FROM regras_ibscbs_ncm ORDER BY anexo_lc214, ncm_prefixo")
    ).all()
    return {
        "regras": [
            {
                "id": r.id,
                "ncm_prefixo": r.ncm_prefixo,
                "anexo_lc214": r.anexo_lc214,
                "descricao_regra": r.descricao_regra,
                "ibscbs_cst": r.ibscbs_cst,
                "cclasstrib": r.cclasstrib,
                "perc_reducao": float(r.perc_reducao),
            }
            for r in rows
        ]
    }

@produtos_router.post("/regras-ncm")
def salvar_regra_ncm(dados: RegraNcmInput, session: Session = Depends(get_session)):
    ncm_p = "".join(filter(str.isdigit, dados.ncm_prefixo))
    if len(ncm_p) < 4:
        raise HTTPException(status_code=400, detail="Informe ao menos 4 dígitos para o prefixo NCM.")

    session.exec(
        text("""
            INSERT INTO regras_ibscbs_ncm (ncm_prefixo, anexo_lc214, descricao_regra, ibscbs_cst, cclasstrib, perc_reducao)
            VALUES (:ncm, :anexo, :desc, :cst, :cclass, :pred)
        """),
        params={
            "ncm": ncm_p,
            "anexo": dados.anexo_lc214.strip().upper(),
            "desc": dados.descricao_regra.strip(),
            "cst": dados.ibscbs_cst.strip().zfill(3),
            "cclass": dados.cclasstrib.strip().zfill(6),
            "pred": float(dados.perc_reducao),
        },
    )
    session.commit()
    return {"mensagem": f"Regra NCM {ncm_p} ({dados.anexo_lc214}) salva com sucesso!"}

@produtos_router.post("/regras-ncm/reprocessar-produtos")
def reprocessar_produtos_existentes(session: Session = Depends(get_session)):
    produtos = session.exec(select(Produto)).all()
    atualizados = 0
    for p in produtos:
        enq = classificar_ncm_lc214(session, p.ncm)
        p.ibscbs_cst = enq["cst"]
        p.ibscbs_cclasstrib = enq["cclasstrib"]
        p.ibscbs_pred = Decimal(str(enq["pred"]))
        session.add(p)
        atualizados += 1
    session.commit()
    return {"mensagem": f"{atualizados} produtos reclassificados conforme os Anexos da LC 214/2025."}

@produtos_router.get("")
def listar_produtos(
    q: str = "",
    filtro: str = "TODOS",
    session: Session = Depends(get_session),
):
    try:
        stmt = select(Produto)

        if q.strip():
            termo = f"%{q.strip()}%"
            stmt = stmt.where(
                (Produto.xprod.ilike(termo))
                | (Produto.cprod.ilike(termo))
                | (Produto.cean.ilike(termo))
                | (Produto.ncm.ilike(termo))
            )

        if filtro == "SEM_PRECO":
            stmt = stmt.where(Produto.vuncom <= Decimal("0.00"))
        elif filtro == "SEM_IBSCBS":
            stmt = stmt.where((Produto.ibscbs_cst == None) | (Produto.ibscbs_cst == ""))

        produtos = session.exec(stmt.order_by(Produto.xprod).limit(100)).all()
        return {"produtos": produtos}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@produtos_router.get("/{produto_id}")
def obter_produto(produto_id: str, session: Session = Depends(get_session)):
    prod = session.get(Produto, produto_id)
    if not prod:
        raise HTTPException(status_code=404, detail="Produto não encontrado.")
    return prod

@produtos_router.post("")
def criar_produto(dados: Produto, session: Session = Depends(get_session)):
    try:
        existente = session.exec(select(Produto).where(Produto.cprod == dados.cprod.strip())).first()
        if existente:
            raise HTTPException(status_code=400, detail=f"Já existe um produto com o código '{dados.cprod}'.")

        dados.id = str(uuid.uuid4())
        _normalizar_campos_produto(dados)
        dados.atualizado_em = agora_iso()

        session.add(dados)
        session.commit()
        session.refresh(dados)
        return {"mensagem": "Produto cadastrado com sucesso!", "produto": dados}
    except HTTPException:
        raise
    except Exception as e:
        session.rollback()
        raise HTTPException(status_code=500, detail=str(e))

@produtos_router.put("/{produto_id}")
def atualizar_produto(produto_id: str, dados: Produto, session: Session = Depends(get_session)):
    prod = session.get(Produto, produto_id)
    if not prod:
        raise HTTPException(status_code=404, detail="Produto não encontrado.")

    try:
        campos = dados.model_dump(exclude={"id", "atualizado_em"})
        for chave, valor in campos.items():
            setattr(prod, chave, valor)

        _normalizar_campos_produto(prod)
        prod.atualizado_em = agora_iso()

        session.add(prod)
        session.commit()
        session.refresh(prod)
        return {"mensagem": "Produto atualizado com sucesso!", "produto": prod}
    except Exception as e:
        session.rollback()
        raise HTTPException(status_code=500, detail=str(e))

@produtos_router.delete("/{produto_id}")
def excluir_produto(produto_id: str, session: Session = Depends(get_session)):
    prod = session.get(Produto, produto_id)
    if not prod:
        raise HTTPException(status_code=404, detail="Produto não encontrado.")
    try:
        session.delete(prod)
        session.commit()
        return {"mensagem": "Produto excluído com sucesso!"}
    except Exception as e:
        session.rollback()
        raise HTTPException(status_code=500, detail=str(e))
    
class AplicarSnLoteInput(BaseModel):
    ano_vigencia: int = 2027
    cativsn_padrao: str = "1"
    aliq_ibs_sn_base: Decimal = Decimal("0.0500")   # Ex: Alíquota efetiva IBS no DAS (2027 = 0,05% ou faixa SN)
    aliq_cbs_sn_base: Decimal = Decimal("0.8800")   # Ex: Alíquota efetiva CBS no DAS (conforme anexo/faixa)
    sobrescrever_manuais: bool = False              # Se False, preserva produtos que já foram editados manualmente

@produtos_router.post("/regras-ncm/aplicar-sn-lote")
def aplicar_aliquotas_sn_em_lote(dados: AplicarSnLoteInput, session: Session = Depends(get_session)):
    """
    Aplica cativsn, ibs_psn e cbs_psn em todo o catálogo de produtos respeitando:
    - Cesta Básica (redução 100% -> alíquota 0%)
    - Reduções LC 214 (30% / 60% -> aplica fator redutor)
    - Monofásicos (alíquota 0%)
    - Imposto Seletivo / Regra Geral (alíquota cheia)
    """
    produtos = session.exec(select(Produto)).all()
    atualizados = 0

    for p in produtos:
        # Se não for para sobrescrever, pula produtos que já possuem alíquota SN configurada
        if not dados.sobrescrever_manuais and (
            Decimal(str(p.ibs_psn or "0")) > Decimal("0") or Decimal(str(p.cbs_psn or "0")) > Decimal("0")
        ):
            continue

        enq = classificar_ncm_lc214(session, p.ncm)
        p_red = Decimal(str(p.ibscbs_pred or enq["pred"] or "0"))
        cst_atual = str(p.ibscbs_cst or enq["cst"] or "000").zfill(3)

        p.cativsn = (p.cativsn or dados.cativsn_padrao or "1").strip()

        # 1. Monofásicos ou Imunidade/Isenção (CST 400/410) ou Cesta Básica 100% -> Zera SN
        if int(p.ind_monofasico or 0) == 1 or cst_atual in ("400", "410") or p_red >= Decimal("100"):
            p.ibs_psn = Decimal("0.0000")
            p.cbs_psn = Decimal("0.0000")
        else:
            # 2. Aplica fator de redução da LC 214 (0%, 30%, 60%) sobre a alíquota SN do ano
            fator = (Decimal("100.0000") - p_red) / Decimal("100.0000")
            p.ibs_psn = (dados.aliq_ibs_sn_base * fator).quantize(Decimal("0.0001"))
            p.cbs_psn = (dados.aliq_cbs_sn_base * fator).quantize(Decimal("0.0001"))

        p.atualizado_em = agora_iso()
        session.add(p)
        atualizados += 1

    session.commit()
    return {
        "mensagem": f"Parametrização SN ({dados.ano_vigencia}) aplicada em {atualizados} produto(s) conforme enquadramento LC 214!",
        "atualizados": atualizados,
    }
