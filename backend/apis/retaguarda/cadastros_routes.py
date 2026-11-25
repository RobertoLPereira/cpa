from decimal import Decimal
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlmodel import Session, select

from backend.apis.caixa_service import obter_parametros_ano_reforma
from backend.apis.mysql.orm.database_unificado import get_session, mysql_online, engine_sqlite, engine_mysql
from backend.models.model_unificado import (
    CronogramaTransicaoIbsCbs, Emitente, NfeNumeracao, agora_iso
)

router = APIRouter()

class EmitenteUpdateInput(BaseModel):
    cnpj: str
    xnome: str
    xfant: Optional[str] = None
    ie: str
    #iest: Optional[str] = None
    im: Optional[str] = None
    cnae: Optional[str] = None
    crt: str = "1"
    xlgr: str
    nro: str
    xcpl: Optional[str] = None
    xbairro: str
    cmun: str
    xmun: str
    uf: str
    cep: str
    fone: Optional[str] = None
    csc_id: Optional[str] = None
    csc_token: Optional[str] = None

class NumeracaoNfePayload(BaseModel):
    terminal_id: str
    modelo: str
    serie: str
    ultimo_nnf: int
    tpamb: str = "2"

class CronogramaReformaUpdateInput(BaseModel):
    descricao_fase: str
    p_ibs_uf_ref: Decimal
    p_ibs_mun_ref: Decimal
    p_cbs_ref: Decimal
    perc_reducao_icms: Decimal
    extinguir_pis_cofins: int
    somar_ibscbs_vnf: int

# --------------------------------------------------------------------------
# 1. DADOS DO EMITENTE
# --------------------------------------------------------------------------
@router.get("/retaguarda/emitente")
def obter_dados_emitente(session: Session = Depends(get_session)):
    emit = session.exec(select(Emitente)).first()
    return {"emitente": emit}

@router.put("/retaguarda/emitente")
def salvar_dados_emitente(dados: EmitenteUpdateInput, session: Session = Depends(get_session)):
    cnpj_limpo = "".join(filter(str.isdigit, dados.cnpj))
    if len(cnpj_limpo) != 14:
        raise HTTPException(status_code=400, detail="CNPJ inválido! Deve conter 14 dígitos.")

    ie_raw = (dados.ie or "").strip().upper()
    ie_limpa = ("ISENTO" if ie_raw == "ISENTO" else "".join(filter(str.isdigit, ie_raw)))[:14]

    payload_bruto = dados.model_dump()
    payload_bruto["cnpj"] = cnpj_limpo
    payload_bruto["ie"] = ie_limpa
    payload_bruto["cep"] = "".join(filter(str.isdigit, dados.cep or ""))[:8]
    payload_bruto["uf"] = (dados.uf or "").strip().upper()[:2]
    payload_bruto["cmun"] = "".join(filter(str.isdigit, dados.cmun or ""))[:7]
    payload_bruto["crt"] = str(dados.crt or "3").strip()[:1]
    payload_bruto["fone"] = "".join(filter(str.isdigit, dados.fone or ""))[:14] or None
    payload_bruto["csc_id"] = "".join(filter(str.isdigit, dados.csc_id or ""))[:6] or None
    payload_bruto["csc_token"] = (dados.csc_token or "").strip()[:36] or None
    payload_bruto["atualizado_em"] = agora_iso()

    # Filtra apenas os campos que realmente existem na tabela Emitente (ignora im, cnae, xcpl)
    campos_validos = set(Emitente.model_fields.keys()) - {"id"}
    payload = {k: v for k, v in payload_bruto.items() if k in campos_validos}

    emit_ativo = session.exec(select(Emitente)).first()
    if not emit_ativo:
        emit_ativo = Emitente(**payload)
    else:
        for k, v in payload.items():
            setattr(emit_ativo, k, v)
    session.add(emit_ativo)
    session.commit()
    session.refresh(emit_ativo)

    for eng in (engine_sqlite, engine_mysql):
        try:
            if eng is engine_mysql and not mysql_online():
                continue
            with Session(eng) as s_sync:
                em = s_sync.exec(select(Emitente)).first()
                if not em:
                    s_sync.add(Emitente(id=emit_ativo.id, **payload))
                else:
                    for k, v in payload.items():
                        setattr(em, k, v)
                    s_sync.add(em)
                s_sync.commit()
        except Exception as e:
            print(f"[Sync Emitente] Aviso: {e}")

    return {"mensagem": "Dados do Emitente atualizados com sucesso!", "emitente": emit_ativo}

# --------------------------------------------------------------------------
# 2. NUMERAÇÃO NF-e / NFC-e & AMBIENTE SEFAZ
# --------------------------------------------------------------------------
def _sincronizar_numeracao_ambos_bancos(reg: NfeNumeracao):
    for eng in (engine_sqlite, engine_mysql):
        try:
            if eng is engine_mysql and not mysql_online():
                continue
            with Session(eng) as s_sync:
                alvo = s_sync.exec(
                    select(NfeNumeracao).where(
                        NfeNumeracao.terminal_id == reg.terminal_id,
                        NfeNumeracao.modelo == reg.modelo,
                        NfeNumeracao.serie == reg.serie
                    )
                ).first()
                if not alvo:
                    s_sync.add(NfeNumeracao(
                        terminal_id=reg.terminal_id,
                        modelo=reg.modelo,
                        serie=reg.serie,
                        ultimo_nnf=reg.ultimo_nnf,
                        tpamb=reg.tpamb
                    ))
                else:
                    alvo.ultimo_nnf = reg.ultimo_nnf
                    alvo.tpamb = reg.tpamb
                    s_sync.add(alvo)
                s_sync.commit()
        except Exception as e:
            print(f"[Sync Numeracao] Aviso: {e}")

@router.get("/retaguarda/numeracao")
def listar_numeracao_nfe(session: Session = Depends(get_session)):
    rows = session.exec(
        select(NfeNumeracao).order_by(NfeNumeracao.terminal_id.asc(), NfeNumeracao.modelo.asc(), NfeNumeracao.serie.asc())
    ).all()
    return {"numeracoes": rows}

@router.post("/retaguarda/numeracao", status_code=201)
def criar_numeracao_nfe(dados: NumeracaoNfePayload, session: Session = Depends(get_session)):
    term = dados.terminal_id.strip().upper()
    mod = str(dados.modelo).strip()
    ser = str(int(dados.serie))

    existe = session.exec(
        select(NfeNumeracao).where(
            NfeNumeracao.terminal_id == term,
            NfeNumeracao.modelo == mod,
            NfeNumeracao.serie == ser
        )
    ).first()
    if existe:
        raise HTTPException(status_code=400, detail=f"Já existe controle para {term} • Modelo {mod} • Série {ser}.")

    novo = NfeNumeracao(
        terminal_id=term,
        modelo=mod,
        serie=ser,
        ultimo_nnf=max(0, int(dados.ultimo_nnf)),
        tpamb="1" if str(dados.tpamb) == "1" else "2"
    )
    session.add(novo)
    session.commit()
    session.refresh(novo)

    _sincronizar_numeracao_ambos_bancos(novo)
    return {"mensagem": "Sequência de numeração criada com sucesso!", "registro": novo}

@router.put("/retaguarda/numeracao/{num_id}")
def atualizar_numeracao_nfe(num_id: int, dados: NumeracaoNfePayload, session: Session = Depends(get_session)):
    reg = session.get(NfeNumeracao, num_id)
    if not reg:
        raise HTTPException(status_code=404, detail="Controle de numeração não encontrado.")

    reg.terminal_id = dados.terminal_id.strip().upper()
    reg.modelo = str(dados.modelo).strip()
    reg.serie = str(int(dados.serie))
    reg.ultimo_nnf = max(0, int(dados.ultimo_nnf))
    reg.tpamb = "1" if str(dados.tpamb) == "1" else "2"

    session.add(reg)
    session.commit()
    session.refresh(reg)

    _sincronizar_numeracao_ambos_bancos(reg)
    return {"mensagem": "Numeração e ambiente atualizados com sucesso!", "registro": reg}

# --------------------------------------------------------------------------
# 3. CRONOGRAMA REFORMA TRIBUTÁRIA (2026–2033)
# --------------------------------------------------------------------------
@router.get("/retaguarda/cronograma-reforma")
def listar_cronograma_reforma(session: Session = Depends(get_session)):
    obter_parametros_ano_reforma(session)
    anos = session.exec(select(CronogramaTransicaoIbsCbs).order_by(CronogramaTransicaoIbsCbs.ano.asc())).all()
    return {"anos": anos}

@router.put("/retaguarda/cronograma-reforma/{ano}")
def atualizar_cronograma_reforma(
    ano: int,
    dados: CronogramaReformaUpdateInput,
    session: Session = Depends(get_session)
):
    reg = session.get(CronogramaTransicaoIbsCbs, ano)
    if not reg:
        raise HTTPException(status_code=404, detail=f"Ano {ano} não encontrado no cronograma.")

    reg.descricao_fase = dados.descricao_fase[:100]
    reg.p_ibs_uf_ref = dados.p_ibs_uf_ref
    reg.p_ibs_mun_ref = dados.p_ibs_mun_ref
    reg.p_cbs_ref = dados.p_cbs_ref
    reg.perc_reducao_icms = dados.perc_reducao_icms
    reg.extinguir_pis_cofins = 1 if int(dados.extinguir_pis_cofins) == 1 else 0
    reg.somar_ibscbs_vnf = 1 if int(dados.somar_ibscbs_vnf) == 1 else 0

    session.add(reg)
    session.commit()
    session.refresh(reg)
    return {"mensagem": f"Parâmetros do ano {ano} atualizados com sucesso!", "registro": reg}
