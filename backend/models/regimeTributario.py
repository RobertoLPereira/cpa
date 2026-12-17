from typing import Optional

from sqlalchemy import UniqueConstraint, select
from sqlmodel import Field, SQLModel, Session


class RegimeTributario(SQLModel, table=True):
    __tablename__ = "regime_tributario"
    
    id: Optional[int] = Field(default=None, primary_key=True)        
    denominacao: str = Field(max_length=50)

def seed_regime_tributario(session: Session) -> None:
    ja_existe_regime = session.exec(select(RegimeTributario)).first()
    if not ja_existe_regime:
        # 1 = Simples Nacional | 2 = Lucro Presumido | 3 = Lucro Real (ajuste os IDs conforme seu seed de RegimeTributario)
        regras = [
            # '1', 'Simples Nacional' '2', 'Simples Nacional (Excesso Sublimite)' '3', 'Regime Normal (Lucro Presumido / Real)'
            RegimeTributario(id=1, denominacao="Simples Nacional"),
            RegimeTributario(id=2, denominacao="Simples Nacional (Excesso Sublimite)"),
            RegimeTributario(id=3, denominacao="Regime Normal (Lucro Presumido / Real)"),
            ]
        session.add_all(regras)
        session.commit()
            
