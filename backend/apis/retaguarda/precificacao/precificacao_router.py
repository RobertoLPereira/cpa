from datetime import date
from decimal import Decimal
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlmodel import Session, select

from backend.apis.mysql.orm.database_unificado import get_session
from backend.models.model_unificado import Produto, RegraIbscbsNcm
from backend.models.precificacao_rt_models import RegraCreditoRegime, VigenciaTributariaRT
from backend.service.precificacao.precificacao_service import (
    EntradaCompraInput,
    ParametrosSaidaInput,
    simular_comparativo_precificacao,
)

precificacao_router = APIRouter(prefix="/api/v1/retaguarda/precificacao", tags=["2. Gerencial & Suprimentos"])


class SimulacaoRequest(BaseModel):
    produto_id: Optional[str] = None
    entrada: EntradaCompraInput
    saida: ParametrosSaidaInput


class VigenciaInput(BaseModel):
    data_inicio: date
    data_fim: date
    tributo: str
    aliquota_base: Decimal = Decimal("0.0000")
    fator_reducao: Decimal = Decimal("0.0000")
    tipo_incidencia: str = "POR_FORA_FINAL"
    compensavel_legado: bool = False


class RegraCreditoInput(BaseModel):
    regime_tributario_id: int
    tributo: str
    gera_credito_entrada: bool = False
    recolhe_por_fora_saida: bool = False


class RegraNcmInput(BaseModel):
    ncm_prefixo: str
    anexo_lc214: str
    descricao_regra: str
    ibscbs_cst: str = "000"
    cclasstrib: str = "000001"
    perc_reducao: Decimal = Decimal("0.0000")


@precificacao_router.post("/simular")
def executar_simulacao_preco(payload: SimulacaoRequest, session: Session = Depends(get_session)):
    try:
        saida = payload.saida
        if payload.produto_id:
            prod = session.exec(select(Produto).where(Produto.id == payload.produto_id)).first()
            if prod:
                saida.aliq_icms_saida_pct = Decimal(str(prod.icms_picms or saida.aliq_icms_saida_pct))
                saida.aliq_pis_saida_pct = Decimal(str(prod.pis_ppis or saida.aliq_pis_saida_pct))
                saida.aliq_cofins_saida_pct = Decimal(str(prod.cofins_pcofins or saida.aliq_cofins_saida_pct))
                saida.pred_aliq_ibscbs_pct = Decimal(str(prod.ibscbs_pred or saida.pred_aliq_ibscbs_pct))
                saida.ind_monofasico = bool(getattr(prod, "ind_monofasico", 0))

        return simular_comparativo_precificacao(session, payload.entrada, saida)
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erro ao simular precificação: {e}")


# --- CRUD VIGÊNCIAS TRIBUTÁRIAS (2026–2033+) ---

@precificacao_router.get("/vigencias")
def listar_vigencias(session: Session = Depends(get_session)):
    lista = session.exec(
        select(VigenciaTributariaRT).order_by(VigenciaTributariaRT.data_inicio, VigenciaTributariaRT.tributo)
    ).all()
    return {"vigencias": lista}


@precificacao_router.post("/vigencias")
def criar_vigencia(payload: VigenciaInput, session: Session = Depends(get_session)):
    obj = VigenciaTributariaRT(**payload.model_dump())
    obj.tributo = obj.tributo.strip().upper()
    session.add(obj)
    session.commit()
    session.refresh(obj)
    return {"mensagem": "Vigência criada com sucesso!", "vigencia": obj}


@precificacao_router.put("/vigencias/{vigencia_id}")
def atualizar_vigencia(vigencia_id: int, payload: VigenciaInput, session: Session = Depends(get_session)):
    obj = session.get(VigenciaTributariaRT, vigencia_id)
    if not obj:
        raise HTTPException(status_code=404, detail="Vigência não encontrada.")
    for k, v in payload.model_dump().items():
        setattr(obj, k, v.strip().upper() if k == "tributo" else v)
    session.add(obj)
    session.commit()
    session.refresh(obj)
    return {"mensagem": "Vigência atualizada!", "vigencia": obj}


@precificacao_router.delete("/vigencias/{vigencia_id}")
def excluir_vigencia(vigencia_id: int, session: Session = Depends(get_session)):
    obj = session.get(VigenciaTributariaRT, vigencia_id)
    if not obj:
        raise HTTPException(status_code=404, detail="Vigência não encontrada.")
    session.delete(obj)
    session.commit()
    return {"mensagem": "Vigência removida!"}

# --- CRUD REGRAS DE CRÉDITO POR REGIME TRIBUTÁRIO ---

@precificacao_router.get("/regras-credito")
def listar_regras_credito(regime_id: Optional[int] = None, session: Session = Depends(get_session)):
    stmt = select(RegraCreditoRegime)
    if regime_id:
        stmt = stmt.where(RegraCreditoRegime.regime_tributario_id == regime_id)
    regras = session.exec(stmt.order_by(RegraCreditoRegime.regime_tributario_id, RegraCreditoRegime.tributo)).all()
    return {"regras": regras}


@precificacao_router.post("/regras-credito")
def criar_regra_credito(payload: RegraCreditoInput, session: Session = Depends(get_session)):
    trib = payload.tributo.strip().upper()
    dup = session.exec(
        select(RegraCreditoRegime).where(
            RegraCreditoRegime.regime_tributario_id == payload.regime_tributario_id,
            RegraCreditoRegime.tributo == trib,
        )
    ).first()
    if dup:
        raise HTTPException(status_code=400, detail="Já existe regra para este Regime e Tributo.")
    obj = RegraCreditoRegime(
        regime_tributario_id=payload.regime_tributario_id,
        tributo=trib,
        gera_credito_entrada=payload.gera_credito_entrada,
        recolhe_por_fora_saida=payload.recolhe_por_fora_saida,
    )
    session.add(obj)
    session.commit()
    session.refresh(obj)
    return {"mensagem": "Regra de crédito criada!", "regra": obj}


@precificacao_router.put("/regras-credito/{regra_id}")
def atualizar_regra_credito(regra_id: int, payload: RegraCreditoInput, session: Session = Depends(get_session)):
    obj = session.get(RegraCreditoRegime, regra_id)
    if not obj:
        raise HTTPException(status_code=404, detail="Regra não encontrada.")
    obj.regime_tributario_id = payload.regime_tributario_id
    obj.tributo = payload.tributo.strip().upper()
    obj.gera_credito_entrada = payload.gera_credito_entrada
    obj.recolhe_por_fora_saida = payload.recolhe_por_fora_saida
    session.add(obj)
    session.commit()
    session.refresh(obj)
    return {"mensagem": "Regra atualizada!", "regra": obj}


@precificacao_router.delete("/regras-credito/{regra_id}")
def excluir_regra_credito(regra_id: int, session: Session = Depends(get_session)):
    obj = session.get(RegraCreditoRegime, regra_id)
    if not obj:
        raise HTTPException(status_code=404, detail="Regra não encontrada.")
    session.delete(obj)
    session.commit()
    return {"mensagem": "Regra excluída!"}


# --- CRUD REGRAS POR NCM / ANEXO LC 214/2025 ---

@precificacao_router.get("/regras-ncm")
def listar_regras_ncm(q: Optional[str] = None, session: Session = Depends(get_session)):
    stmt = select(RegraIbscbsNcm)
    if q and q.strip():
        termo = f"%{q.strip()}%"
        stmt = stmt.where(
            (RegraIbscbsNcm.ncm_prefixo.like(termo)) | (RegraIbscbsNcm.descricao_regra.like(termo))
        )
    return {"regras_ncm": session.exec(stmt.order_by(RegraIbscbsNcm.ncm_prefixo)).all()}


@precificacao_router.post("/regras-ncm")
def criar_regra_ncm(payload: RegraNcmInput, session: Session = Depends(get_session)):
    obj = RegraIbscbsNcm(**payload.model_dump())
    obj.ncm_prefixo = obj.ncm_prefixo.strip()
    session.add(obj)
    session.commit()
    session.refresh(obj)
    return {"mensagem": "Regra NCM LC 214/2025 salva!", "regra_ncm": obj}


@precificacao_router.put("/regras-ncm/{regra_id}")
def atualizar_regra_ncm(regra_id: int, payload: RegraNcmInput, session: Session = Depends(get_session)):
    obj = session.get(RegraIbscbsNcm, regra_id)
    if not obj:
        raise HTTPException(status_code=404, detail="Regra NCM não encontrada.")
    for k, v in payload.model_dump().items():
        setattr(obj, k, v.strip() if isinstance(v, str) else v)
    session.add(obj)
    session.commit()
    session.refresh(obj)
    return {"mensagem": "Regra NCM atualizada!", "regra_ncm": obj}

@precificacao_router.delete("/regras-ncm/{regra_id}")
def excluir_regra_ncm(regra_id: int, session: Session = Depends(get_session)):
    obj = session.get(RegraIbscbsNcm, regra_id)
    if not obj:
        raise HTTPException(status_code=404, detail="Regra NCM não encontrada.")
    session.delete(obj)
    session.commit()
    return {"mensagem": "Regra NCM excluída!"}
