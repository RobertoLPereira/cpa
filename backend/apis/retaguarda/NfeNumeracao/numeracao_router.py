from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlmodel import Session, select

from backend.apis.mysql.orm.database_unificado import engine_sqlite, get_session, mysql_online
from backend.models.model_unificado import Emitente, NfeNumeracao, agora_iso

router = APIRouter(prefix="/api/v1/retaguarda/nfe/numeracao", tags=["Retaguarda - Numeração NF-e/NFC-e"])

class NumeracaoInput(BaseModel):
    terminal_id: str
    modelo: str
    serie: str
    ultimo_nnf: int = 0
    tpamb: str = "2"
    em_contingencia: int = 0
    dh_inicio_contingencia: Optional[str] = None
    justificativa_contingencia: Optional[str] = None

def _obter_emitente_id(session: Session) -> str:
    emit = session.exec(select(Emitente)).first()
    if not emit:
        raise HTTPException(
            status_code=400,
            detail="Emitente não cadastrado. Importe uma NF-e de compra ou cadastre os dados da loja primeiro.",
        )
    return emit.id

@router.get("")
def listar_numeracoes(session: Session = Depends(get_session)):
    emitente_id = _obter_emitente_id(session)
    rows = session.exec(
        select(NfeNumeracao)
        .where(NfeNumeracao.emitente_id == emitente_id)
        .order_by(NfeNumeracao.terminal_id, NfeNumeracao.modelo, NfeNumeracao.serie)
    ).all()
    return [{**r.model_dump(), "proxima_nota": (r.ultimo_nnf or 0) + 1} for r in rows]

@router.post("")
def salvar_numeracao(payload: NumeracaoInput, session: Session = Depends(get_session)):
    emitente_id = _obter_emitente_id(session)
    serie_limpa = str(int(payload.serie)) if payload.serie.strip().isdigit() else payload.serie.strip()
    terminal_limpo = payload.terminal_id.strip().upper()
    em_cont = 1 if payload.em_contingencia == 1 else 0
    dh_cont = (payload.dh_inicio_contingencia or agora_iso()) if em_cont == 1 else None
    just_cont = payload.justificativa_contingencia.strip() if (em_cont == 1 and payload.justificativa_contingencia) else None

    if em_cont == 1 and (not just_cont or len(just_cont) < 15):
        raise HTTPException(status_code=400, detail="Justificativa de contingência deve ter no mínimo 15 caracteres.")

    existente = session.exec(
        select(NfeNumeracao).where(
            NfeNumeracao.emitente_id == emitente_id,
            NfeNumeracao.modelo == payload.modelo,
            NfeNumeracao.serie == serie_limpa,
            NfeNumeracao.tpamb == payload.tpamb,
        )
    ).first()

    if existente:
        existente.terminal_id = terminal_limpo
        existente.ultimo_nnf = payload.ultimo_nnf
        existente.em_contingencia = em_cont
        existente.dh_inicio_contingencia = dh_cont
        existente.justificativa_contingencia = just_cont
        existente.atualizado_em = agora_iso()
        reg = existente
    else:
        reg = NfeNumeracao(
            emitente_id=emitente_id,
            terminal_id=terminal_limpo,
            modelo=payload.modelo,
            serie=serie_limpa,
            tpamb=payload.tpamb,
            ultimo_nnf=payload.ultimo_nnf,
            em_contingencia=em_cont,
            dh_inicio_contingencia=dh_cont,
            justificativa_contingencia=just_cont,
            atualizado_em=agora_iso(),
        )
        session.add(reg)

    session.commit()
    session.refresh(reg)

    if mysql_online():
        emit_central = session.get(Emitente, emitente_id)
        with Session(engine_sqlite) as s_local:
            # 1. Garante que o Emitente exista no SQLite com o mesmo ID ou busca pelo CNPJ
            local_emit = s_local.get(Emitente, emitente_id) or (
                s_local.exec(select(Emitente).where(Emitente.cnpj == emit_central.cnpj)).first()
                if emit_central else None
            )
            if not local_emit and emit_central:
                local_emit = Emitente(**emit_central.model_dump())
                s_local.add(local_emit)
                s_local.flush()

            emit_id_local = local_emit.id if local_emit else emitente_id

            # 2. Grava ou atualiza a numeração vinculada ao emitente local
            local_reg = s_local.get(NfeNumeracao, reg.id) or s_local.exec(
                select(NfeNumeracao).where(
                    NfeNumeracao.emitente_id == emit_id_local,
                    NfeNumeracao.modelo == reg.modelo,
                    NfeNumeracao.serie == reg.serie,
                    NfeNumeracao.tpamb == reg.tpamb,
                )
            ).first()

            dados = reg.model_dump(exclude={"id", "emitente_id"})
            if local_reg:
                for k, v in dados.items():
                    setattr(local_reg, k, v)
            else:
                s_local.add(NfeNumeracao(id=reg.id, emitente_id=emit_id_local, **dados))
            s_local.commit()

    return {"mensagem": "Sequência fiscal salva com sucesso!", "registro": reg}

@router.delete("/{item_id}")
def excluir_numeracao(item_id: str, session: Session = Depends(get_session)):
    reg = session.get(NfeNumeracao, item_id)
    if not reg:
        raise HTTPException(status_code=404, detail="Série não encontrada.")
    session.delete(reg)
    session.commit()

    if mysql_online():
        with Session(engine_sqlite) as s_local:
            local_reg = s_local.get(NfeNumeracao, item_id)
            if local_reg:
                s_local.delete(local_reg)
                s_local.commit()

    return {"mensagem": "Série excluída com sucesso."}
