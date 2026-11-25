from typing import Optional

from sqlalchemy import UniqueConstraint
from sqlmodel import Field, SQLModel


class RegimeTributario(SQLModel, table=True):
    __tablename__ = "regime_tributario"
    
    id: Optional[int] = Field(default=None, primary_key=True)        
    denominacao: str = Field(max_length=50)
