from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlmodel import Session, select,and_, or_

from backend.apis.mysql.orm.database_unificado import get_session

from backend.suporte.compilador_fiscal_json import (
    compilar_base_fiscal_json,
    classificar_produto_inteligente,
    buscar_ncm_por_descricao,
)
from backend.suporte.extrator_conhecimento_fiscal import construir_base_mestra_unificada
from backend.models.fiscal_ncm_models import NcmConhecimentoFiscal, _agora_utc
import re
from backend.models.fiscal_ncm_models import NcmConhecimentoFiscal
class NcmConhecimentoUpdateIn(BaseModel):
    descricao_curta: str
    descricao_reversa: str
    regras_nesh_posicao: str = ""
    pareceres_oma: str = ""
    ibpt_nac_fed: float = 0.0
    ibpt_est: float = 0.0
    setor_varejo: str = "Geral"
    lc214_anexo: str = "Tributação Integral"
    lc214_tipo_regra: str = "INTEGRAL"  # INCONDICIONAL | CONDICIONAL_EX | INTEGRAL
    lc214_cst: str = "000"
    lc214_cclasstrib: str = "000001"
    lc214_pred: float = 0.0
    ind_monofasico: int = 0
    lc214_exigencia_legal: str = ""
    palavras_chave_varejo: str = ""

class NcmConhecimentoCreateIn(NcmConhecimentoUpdateIn):
    ncm: str
    ex: str

fiscal_ncm_route = APIRouter(prefix="/api/v1/retaguarda/fiscal", tags=["Motor Fiscal NCM/TIPI"])


class ExcecaoDescritivaIn(BaseModel):
    ncm: str
    condicao_nome: str
    ex_tipi_vinculado: str = ""
    gatilhos_positivos: str
    gatilhos_negativos: str = ""
    cst: str = "200"
    cclasstrib: str = "200001"
    pred_aliq: float = 100.0
    justificativa_legal: str
    prioridade: int = 10


@fiscal_ncm_route.post("/importar-tipi-ibpt")
def rota_importar_tipi_ibpt(
    pasta_base: str = r"cpa\tipiIbpt",
    session: Session = Depends(get_session),
):
    """Lê PDF da TIPI e CSV do IBPT da pasta local, persiste no banco e compila o JSON."""
    try:
        res_carga = construir_base_mestra_unificada(session, pasta_base=pasta_base)
        res_json = compilar_base_fiscal_json(session)
        return {
            "status": "ok",
            "mensagem": "TIPI, IBPT e regras LC 214/2025 importados e JSON compilado com sucesso!",
            "carga": res_carga,
            "json": res_json,
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@fiscal_ncm_route.post("/compilar-json")
def rota_compilar_json(session: Session = Depends(get_session)):
    """Botão do Retaguarda: regenera frontend/data/base_fiscal_ncm.json após manutenção."""
    res = compilar_base_fiscal_json(session)
    return {
        "status": "ok",
        "mensagem": f"Base JSON compilada ({res['total_ncms']} NCMs) em {res['arquivo']}.",
        **res,
    }

@fiscal_ncm_route.get("/classificar")
def rota_classificar_ncm(
    ncm: str = Query(..., min_length=8, max_length=8),
    descricao: str = Query(default=""),
):
    """Classifica um NCM específico considerando a descrição do produto (ex: Pão Francês vs Pão de Queijo)."""
    res = classificar_produto_inteligente(ncm, descricao)
    if not res:
        raise HTTPException(status_code=404, detail=f"NCM {ncm} não encontrado na TIPI vigente.")
    return res


@fiscal_ncm_route.get("/buscar")
def rota_buscar_ncm(
    q: str = Query(..., min_length=2),
    limite: int = Query(default=12, ge=1, le=50),
):
    """Busca semântica reversa na TIPI + sinônimos MDS 966/NESH."""
    return {"resultados": buscar_ncm_por_descricao(q, limite=limite)}

@fiscal_ncm_route.get("/conhecimento")
def listar_ncm_conhecimento(
    q: str = Query(default=""),
    apenas_condicionais: bool = Query(default=False),
    limite: int = Query(default=60, ge=1, le=200),
    session: Session = Depends(get_session),
):
    stmt = select(NcmConhecimentoFiscal)
    if apenas_condicionais:
        stmt = stmt.where(NcmConhecimentoFiscal.lc214_tipo_regra == "CONDICIONAL_EX")
    if q.strip():
        termo = f"%{q.strip()}%"
        stmt = stmt.where(
            (NcmConhecimentoFiscal.ncm.ilike(termo))
            | (NcmConhecimentoFiscal.descricao_reversa.ilike(termo))
            | (NcmConhecimentoFiscal.palavras_chave_varejo.ilike(termo))
            | (NcmConhecimentoFiscal.lc214_anexo.ilike(termo))
        )
    itens = session.exec(stmt.order_by(NcmConhecimentoFiscal.ncm, NcmConhecimentoFiscal.ex).limit(limite)).all()
    return {"itens": itens}


@fiscal_ncm_route.put("/conhecimento/{registro_id}")
def atualizar_ncm_conhecimento(
    registro_id: int,
    payload: NcmConhecimentoUpdateIn,
    session: Session = Depends(get_session),
):
    reg = session.get(NcmConhecimentoFiscal, registro_id)
    if not reg:
        raise HTTPException(status_code=404, detail="Registro NCM não encontrado.")

    for k, v in payload.model_dump().items():
        setattr(reg, k, v)
    reg.atualizado_em = _agora_utc()

    session.add(reg)
    session.commit()
    session.refresh(reg)
    return {"status": "ok", "mensagem": f"NCM {reg.ncm} {reg.ex} atualizado no banco!", "item": reg}

@fiscal_ncm_route.post("/conhecimento")
def criar_ncm_ex_conhecimento(
    payload: NcmConhecimentoCreateIn,
    session: Session = Depends(get_session),
):
    ncm_limpo = "".join(c for c in payload.ncm if c.isdigit())
    ex_limpo = "".join(c for c in payload.ex if c.isdigit()).zfill(2)
    if len(ncm_limpo) != 8 or not ex_limpo.strip("0"):
        raise HTTPException(status_code=400, detail="Informe um NCM válido de 8 dígitos e um código Ex (ex: 01, 02).")

    existente = session.exec(
        select(NcmConhecimentoFiscal).where(
            NcmConhecimentoFiscal.ncm == ncm_limpo,
            NcmConhecimentoFiscal.ex == ex_limpo,
        )
    ).first()
    if existente:
        raise HTTPException(status_code=400, detail=f"O NCM {ncm_limpo} Ex {ex_limpo} já está cadastrado.")

    # Herda NESH, OMA e árvore base do NCM principal (ex="")
    pai = session.exec(
        select(NcmConhecimentoFiscal).where(
            NcmConhecimentoFiscal.ncm == ncm_limpo,
            NcmConhecimentoFiscal.ex == "",
        )
    ).first()

    novo = NcmConhecimentoFiscal(
        ncm=ncm_limpo,
        ex=ex_limpo,
        capitulo=ncm_limpo[:2],
        posicao=ncm_limpo[:4],
        subposicao=ncm_limpo[:6],
        descricao_curta=payload.descricao_curta.strip(),
        descricao_reversa=payload.descricao_reversa.strip() or (f"{payload.descricao_curta.strip()} — {pai.descricao_reversa}" if pai else payload.descricao_curta.strip()),
        regras_nesh_posicao=payload.regras_nesh_posicao or (pai.regras_nesh_posicao if pai else ""),
        pareceres_oma=payload.pareceres_oma or (pai.pareceres_oma if pai else ""),
        ibpt_nac_fed=payload.ibpt_nac_fed,
        ibpt_est=payload.ibpt_est,
        setor_varejo=payload.setor_varejo,
        lc214_anexo=payload.lc214_anexo,
        lc214_tipo_regra=payload.lc214_tipo_regra,
        lc214_cst=payload.lc214_cst.zfill(3),
        lc214_cclasstrib=payload.lc214_cclasstrib.zfill(6),
        lc214_pred=payload.lc214_pred,
        ind_monofasico=payload.ind_monofasico,
        lc214_exigencia_legal=payload.lc214_exigencia_legal,
    )
    session.add(novo)
    session.commit()
    session.refresh(novo)
    return {"status": "ok", "mensagem": f"Novo Ex {ex_limpo} cadastrado para o NCM {ncm_limpo}!", "item": novo}

STOPWORDS_DUVIDA = {
    "a", "o", "as", "os", "de", "da", "do", "das", "dos", "em", "no", "na", "nos", "nas",
    "por", "para", "com", "sem", "ou", "e", "que", "qual", "quais", "como", "entre", "sobre",
    "diferenca", "diferença", "produto", "produtos", "ncm", "tipo", "tipos", "um", "uma"
}


@fiscal_ncm_route.get("/consultar-duvida")
def consultar_duvida_fiscal(
    q: str = Query(default="", description="Dúvida fiscal, palavras-chave ou código NCM"),
    ncm: str = Query(default="", description="NCM específico selecionado no cadastro"),
    limite: int = Query(default=10, ge=1, le=30),
    session: Session = Depends(get_session),
):
    """Consulta Notas Explicativas (NESH), Pareceres OMA e regras LC 214/2025 sob demanda."""
    ncm_limpo = re.sub(r"\D", "", ncm or "")
    q_limpo = (q or "").strip()
    q_digitos = re.sub(r"\D", "", q_limpo)

    stmt = select(NcmConhecimentoFiscal).where(NcmConhecimentoFiscal.ex == "")

    # Caso 1: Consulta direta por NCM específico (ex: botão "Ler Regras deste NCM")
    if len(ncm_limpo) >= 4 and not q_limpo:
        stmt = stmt.where(NcmConhecimentoFiscal.ncm.startswith(ncm_limpo[:8])).limit(5)
        rows = session.exec(stmt).all()
        return {"resultados": [_serializar_duvida(r) for r in rows]}

    # Caso 2: Usuário digitou um código NCM ou Posição na caixa de dúvida (ex: "2009" ou "20091100")
    if len(q_digitos) >= 4 and len(q_digitos) == len(q_limpo.replace(".", "")):
        stmt = stmt.where(NcmConhecimentoFiscal.ncm.startswith(q_digitos[:8])).limit(limite)
        rows = session.exec(stmt).all()
        return {"resultados": [_serializar_duvida(r) for r in rows]}

    # Caso 3: Busca textual por palavras-chave na dúvida (ex: "suco nectar", "pao congelado")
    palavras = [
        p for p in re.findall(r"[a-zA-ZÀ-ÿ0-9]+", q_limpo.lower())
        if len(p) >= 3 and p not in STOPWORDS_DUVIDA
    ]

    if not palavras:
        return {"resultados": []}

    condicoes_palavras = []
    for p in palavras:
        padrao = f"%{p}%"
        condicoes_palavras.append(
            or_(
                NcmConhecimentoFiscal.descricao_reversa.ilike(padrao),
                NcmConhecimentoFiscal.palavras_chave_varejo.ilike(padrao),
                NcmConhecimentoFiscal.regras_nesh_posicao.ilike(padrao),
                NcmConhecimentoFiscal.pareceres_oma.ilike(padrao),
            )
        )

    # Prioriza registros que possuam notas explicativas NESH ou Pareceres OMA preenchidos
    stmt = (
        stmt.where(and_(*condicoes_palavras))
        .where(
            or_(
                NcmConhecimentoFiscal.regras_nesh_posicao != "",
                NcmConhecimentoFiscal.pareceres_oma != "",
            )
        )
        .limit(limite * 4)  # Busca margem para deduplicar por posição
    )

    rows = session.exec(stmt).all()

    # Evita repetir a mesma nota NESH de posição 15 vezes quando vários NCMs da mesma posição dão match
    resultados_unicos = []
    posicoes_vistas = set()
    for r in rows:
        chave_agrupamento = r.posicao if not ncm_limpo else r.ncm
        if chave_agrupamento in posicoes_vistas:
            continue
        posicoes_vistas.add(chave_agrupamento)
        resultados_unicos.append(_serializar_duvida(r))
        if len(resultados_unicos) >= limite:
            break

    return {"resultados": resultados_unicos}


def _serializar_duvida(r: NcmConhecimentoFiscal) -> dict:
    return {
        "ncm": r.ncm,
        "posicao": r.posicao,
        "subposicao": r.subposicao,
        "descricao_curta": r.descricao_curta,
        "descricao_reversa": r.descricao_reversa,
        "regras_nesh_posicao": r.regras_nesh_posicao or "",
        "pareceres_oma": r.pareceres_oma or "",
        "lc214_anexo": r.lc214_anexo or "",
        "lc214_cst": r.lc214_cst or "",
        "lc214_cclasstrib": r.lc214_cclasstrib or "",
        "lc214_exigencia_legal": r.lc214_exigencia_legal or "",
    }
