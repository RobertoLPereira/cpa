from typing import Optional
from decimal import Decimal
from datetime import datetime
from sqlmodel import SQLModel, Field


class HistoricoCompraMalha(SQLModel, table=True):
    __tablename__ = "historico_compra_malha"
    __table_args__ = {"extend_existing": True}

    id: Optional[str] = Field(default=None, primary_key=True)
    produto_id: str = Field(index=True)
    cnpj_fornecedor: str = Field(index=True)
    nome_fornecedor: Optional[str] = Field(default=None)
    crt_fornecedor: Optional[str] = Field(default=None)
    chnfe: str = Field(index=True)
    nnf: int = Field(index=True)
    data_emissao: str = Field(index=True)

    qtd_compra: Decimal = Field(default=Decimal("0.0000"), max_digits=15, decimal_places=4)
    fator_conversao: Decimal = Field(default=Decimal("1.0000"), max_digits=15, decimal_places=4)

    custo_bruto_unit: Decimal = Field(default=Decimal("0.0000"), max_digits=15, decimal_places=4)
    frete_despesas_unit: Decimal = Field(default=Decimal("0.0000"), max_digits=15, decimal_places=4)
    v_ibs_unit: Decimal = Field(default=Decimal("0.0000"), max_digits=15, decimal_places=4)
    v_cbs_unit: Decimal = Field(default=Decimal("0.0000"), max_digits=15, decimal_places=4)
    custo_liquido_unit: Decimal = Field(default=Decimal("0.0000"), max_digits=15, decimal_places=4)

    preco_venda_anterior: Decimal = Field(default=Decimal("0.00"), max_digits=15, decimal_places=2)
    preco_venda_sugerido: Decimal = Field(default=Decimal("0.00"), max_digits=15, decimal_places=2)
    margem_atual_perc: Decimal = Field(default=Decimal("0.00"), max_digits=7, decimal_places=2)

    status_malha: str = Field(default="OK", index=True)
    motivo_malha: Optional[str] = Field(default=None)
    criado_em: str = Field(default_factory=lambda: datetime.now().isoformat(), index=True)
