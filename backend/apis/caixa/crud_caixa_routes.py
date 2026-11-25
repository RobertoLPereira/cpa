import uuid
from datetime import datetime, date
from decimal import Decimal
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import SQLModel, Field, Session, select

from backend.apis.mysql.orm.database_unificado import get_session


class Caixa(SQLModel, table=True):
    __tablename__ = "caixa"
    __table_args__ = {"extend_existing": True}

    id: Optional[int] = Field(default=None, primary_key=True)
    pdv_id: Optional[int] = Field(default=None)
    numero_caixa: int = Field(index=True)
    usuario_id: Optional[int] = Field(default=None, index=True)
    data_abertura: datetime = Field(default_factory=datetime.now)
    data_fechamento: Optional[datetime] = Field(default_factory=datetime.now)
    valor_abertura: Optional[Decimal] = Field(default=Decimal("0.00"), max_digits=10, decimal_places=2)
    valor_fechamento: Optional[Decimal] = Field(default=Decimal("0.00"), max_digits=10, decimal_places=2)
    valor_sangria: Optional[Decimal] = Field(default=Decimal("0.00"), max_digits=10, decimal_places=2)
    valor_suprimento: Optional[Decimal] = Field(default=Decimal("0.00"), max_digits=10, decimal_places=2)
    diferenca: Optional[Decimal] = Field(default=Decimal("0.00"), max_digits=10, decimal_places=2)
    status: str
    observacao: Optional[str] = Field(default=None)
    sincronizado: int = Field(index=True)


caixa_router = APIRouter(prefix="/api/v1/retaguarda/caixa", tags=["Retaguarda - Caixa"])


@caixa_router.get("")
def listar_caixa(q: str = "", session: Session = Depends(get_session)):
    try:
        stmt = select(Caixa)
        if q.strip():
            termo = f"%{q.strip()}%"
            stmt = stmt.where(
                (Caixa.status.ilike(termo)) |
                (Caixa.observacao.ilike(termo))
            )
        registros = session.exec(stmt.order_by(Caixa.status).limit(100)).all()
        return {"registros": registros}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@caixa_router.get("/{item_id}")
def obter_caixa(item_id: int, session: Session = Depends(get_session)):
    reg = session.get(Caixa, item_id)
    if not reg:
        raise HTTPException(status_code=404, detail="Registro não encontrado.")
    return reg


@caixa_router.post("")
def criar_caixa(dados: Caixa, session: Session = Depends(get_session)):
    try:
        dados.id = None
        session.add(dados)
        session.commit()
        session.refresh(dados)
        return {"mensagem": "Registro cadastrado com sucesso!", "registro": dados}
    except Exception as e:
        session.rollback()
        raise HTTPException(status_code=500, detail=str(e))


@caixa_router.put("/{item_id}")
def atualizar_caixa(item_id: int, dados: Caixa, session: Session = Depends(get_session)):
    reg = session.get(Caixa, item_id)
    if not reg:
        raise HTTPException(status_code=404, detail="Registro não encontrado.")
    try:
        for chave, valor in dados.model_dump(exclude={"id"}).items():
            setattr(reg, chave, valor)
        session.add(reg)
        session.commit()
        session.refresh(reg)
        return {"mensagem": "Registro atualizado com sucesso!", "registro": reg}
    except Exception as e:
        session.rollback()
        raise HTTPException(status_code=500, detail=str(e))


@caixa_router.delete("/{item_id}")
def excluir_caixa(item_id: int, session: Session = Depends(get_session)):
    reg = session.get(Caixa, item_id)
    if not reg:
        raise HTTPException(status_code=404, detail="Registro não encontrado.")
    try:
        session.delete(reg)
        session.commit()
        return {"mensagem": "Registro excluído com sucesso!"}
    except Exception as e:
        session.rollback()
        raise HTTPException(status_code=500, detail=str(e))