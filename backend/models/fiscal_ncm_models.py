from typing import Optional
from datetime import datetime, timezone
from sqlalchemy import Column, Text, UniqueConstraint
from sqlmodel import SQLModel, Field


def _agora_utc() -> datetime:
    return datetime.now(timezone.utc)


class NcmConhecimentoFiscal(SQLModel, table=True):
    """Base Mestra Unificada: TIPI 2026 + IBPT + NESH + Pareceres OMA + LC 214/2025."""
    __tablename__ = "ncm_conhecimento_fiscal"
    __table_args__ = (UniqueConstraint("ncm", "ex", name="uq_ncm_ex"),)

    id: Optional[int] = Field(default=None, primary_key=True)
    ncm: str = Field(index=True, max_length=8)
    ex: str = Field(default="", index=True, max_length=4)
    capitulo: str = Field(index=True, max_length=2)
    posicao: str = Field(index=True, max_length=4)
    subposicao: str = Field(index=True, max_length=6)

    # 1. Árvore Oficial TIPI 2026
    descricao_curta: str = Field(sa_column=Column(Text, nullable=False))
    descricao_reversa: str = Field(sa_column=Column(Text, nullable=False))
    aliq_ipi: float = Field(default=0.0)

    # 2. Inteligência Jurídica & Composição (NESH 7ª Ed. + Pareceres OMA)
    regras_nesh_posicao: str = Field(default="", sa_column=Column(Text))
    pareceres_oma: str = Field(default="", sa_column=Column(Text))

    # 3. Transparência Tributária (IBPT)
    ibpt_nac_fed: float = Field(default=0.0)
    ibpt_imp_fed: float = Field(default=0.0)
    ibpt_est: float = Field(default=0.0)
    ibpt_mun: float = Field(default=0.0)
    versao_ibpt: str = Field(default="26.2.C", max_length=20)

    # 4. Reforma Tributária (LC 214/2025 + NT 2025.002)
    setor_varejo: str = Field(default="Geral", max_length=100)
    lc214_anexo: str = Field(default="Tributação Integral", sa_column=Column(Text))
    lc214_tipo_regra: str = Field(default="INTEGRAL", max_length=25)  # INCONDICIONAL | CONDICIONAL_EX | INTEGRAL
    lc214_cst: str = Field(default="000", max_length=3)
    lc214_cclasstrib: str = Field(default="000001", max_length=10)
    lc214_pred: float = Field(default=0.0)
    ind_monofasico: int = Field(default=0)
    lc214_exigencia_legal: str = Field(default="", sa_column=Column(Text))
    atualizado_em: datetime = Field(default_factory=_agora_utc)
    palavras_chave_varejo: str = Field(default="", sa_column=Column(Text))

