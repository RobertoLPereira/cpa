from datetime import date
from decimal import Decimal
from typing import Optional
from sqlmodel import Field, Session, SQLModel, select


class VigenciaTributariaRT(SQLModel, table=True):
    __tablename__ = "vigencia_tributaria_rt"

    id: Optional[int] = Field(default=None, primary_key=True)
    data_inicio: date = Field(index=True)
    data_fim: date = Field(index=True)
    tributo: str = Field(max_length=30, index=True)  # IBS_ESTADUAL, IBS_MUNICIPAL, CBS, ICMS_REDUZIDO, PIS_COFINS, IPI, IS
    aliquota_base: Decimal = Field(default=Decimal("0.0000"), max_digits=10, decimal_places=6)
    fator_reducao: Decimal = Field(default=Decimal("1.0000"), max_digits=10, decimal_places=6)
    tipo_incidencia: str = Field(max_length=30)  # POR_DENTRO | POR_FORA_BASE_IBSCBS | POR_FORA_FINAL | CUSTO_ENTRADA
    compensavel_legado: bool = Field(default=False)  # True em 2026 para IBS 0,1% e CBS 0,9%


class RegraCreditoRegime(SQLModel, table=True):
    __tablename__ = "regra_credito_regime"

    id: Optional[int] = Field(default=None, primary_key=True)
    regime_tributario_id: int = Field(foreign_key="regime_tributario.id", index=True)
    tributo: str = Field(max_length=30, index=True)  # ICMS, PIS_COFINS, IBS, CBS, IPI, IS
    gera_credito_entrada: bool = Field(default=False)
    recolhe_por_fora_saida: bool = Field(default=True)


def seed_precificacao_rt(session: Session) -> None:
    """Popula as regras iniciais de transição (2026-2033+) e matriz de créditos se estiverem vazias."""
    ja_existe = session.exec(select(VigenciaTributariaRT)).first()
    if not ja_existe:
        vigencias = [
            # --- 2026: Ano Teste (CBS 0,9% + IBS 0,1% compensáveis com PIS/COFINS; Legados 100%) ---
            VigenciaTributariaRT(data_inicio=date(2026, 1, 1), data_fim=date(2026, 12, 31), tributo="IBS_ESTADUAL", aliquota_base=Decimal("0.0010"), fator_reducao=Decimal("1.0"), tipo_incidencia="POR_FORA_FINAL", compensavel_legado=True),
            VigenciaTributariaRT(data_inicio=date(2026, 1, 1), data_fim=date(2026, 12, 31), tributo="IBS_MUNICIPAL", aliquota_base=Decimal("0.0000"), fator_reducao=Decimal("1.0"), tipo_incidencia="POR_FORA_FINAL", compensavel_legado=True),
            VigenciaTributariaRT(data_inicio=date(2026, 1, 1), data_fim=date(2026, 12, 31), tributo="CBS", aliquota_base=Decimal("0.0090"), fator_reducao=Decimal("1.0"), tipo_incidencia="POR_FORA_FINAL", compensavel_legado=True),
            VigenciaTributariaRT(data_inicio=date(2026, 1, 1), data_fim=date(2026, 12, 31), tributo="PIS_COFINS", aliquota_base=Decimal("1.0000"), fator_reducao=Decimal("1.0"), tipo_incidencia="POR_DENTRO"),
            VigenciaTributariaRT(data_inicio=date(2026, 1, 1), data_fim=date(2026, 12, 31), tributo="ICMS_REDUZIDO", aliquota_base=Decimal("1.0000"), fator_reducao=Decimal("1.0"), tipo_incidencia="POR_DENTRO"),
            VigenciaTributariaRT(data_inicio=date(2026, 1, 1), data_fim=date(2026, 12, 31), tributo="IPI", aliquota_base=Decimal("1.0000"), fator_reducao=Decimal("1.0"), tipo_incidencia="CUSTO_ENTRADA"),
            VigenciaTributariaRT(data_inicio=date(2026, 1, 1), data_fim=date(2026, 12, 31), tributo="IS", aliquota_base=Decimal("0.0000"), fator_reducao=Decimal("0.0"), tipo_incidencia="POR_FORA_BASE_IBSCBS"),

            # --- 2027-2028: Extinção PIS/COFINS e IPI; Entrada CBS cheia + IS; IBS Teste 0,1% ---
            VigenciaTributariaRT(data_inicio=date(2027, 1, 1), data_fim=date(2028, 12, 31), tributo="IBS_ESTADUAL", aliquota_base=Decimal("0.0005"), fator_reducao=Decimal("1.0"), tipo_incidencia="POR_FORA_FINAL"),
            VigenciaTributariaRT(data_inicio=date(2027, 1, 1), data_fim=date(2028, 12, 31), tributo="IBS_MUNICIPAL", aliquota_base=Decimal("0.0005"), fator_reducao=Decimal("1.0"), tipo_incidencia="POR_FORA_FINAL"),
            VigenciaTributariaRT(data_inicio=date(2027, 1, 1), data_fim=date(2028, 12, 31), tributo="CBS", aliquota_base=Decimal("0.0880"), fator_reducao=Decimal("1.0"), tipo_incidencia="POR_FORA_FINAL"),
            VigenciaTributariaRT(data_inicio=date(2027, 1, 1), data_fim=date(3099, 12, 31), tributo="PIS_COFINS", aliquota_base=Decimal("0.0000"), fator_reducao=Decimal("0.0"), tipo_incidencia="POR_DENTRO"),
            VigenciaTributariaRT(data_inicio=date(2027, 1, 1), data_fim=date(3099, 12, 31), tributo="IPI", aliquota_base=Decimal("0.0000"), fator_reducao=Decimal("0.0"), tipo_incidencia="CUSTO_ENTRADA"),
            VigenciaTributariaRT(data_inicio=date(2027, 1, 1), data_fim=date(3099, 12, 31), tributo="IS", aliquota_base=Decimal("1.0000"), fator_reducao=Decimal("1.0"), tipo_incidencia="POR_FORA_BASE_IBSCBS"),
            VigenciaTributariaRT(data_inicio=date(2027, 1, 1), data_fim=date(2028, 12, 31), tributo="ICMS_REDUZIDO", aliquota_base=Decimal("1.0000"), fator_reducao=Decimal("1.0"), tipo_incidencia="POR_DENTRO"),

            # --- 2029 a 2032: Redução gradual do ICMS (10% ao ano) e subida gradual do IBS ---
            VigenciaTributariaRT(data_inicio=date(2029, 1, 1), data_fim=date(2029, 12, 31), tributo="ICMS_REDUZIDO", aliquota_base=Decimal("1.0000"), fator_reducao=Decimal("0.9"), tipo_incidencia="POR_DENTRO"),
            VigenciaTributariaRT(data_inicio=date(2029, 1, 1), data_fim=date(2029, 12, 31), tributo="IBS_ESTADUAL", aliquota_base=Decimal("0.0150"), fator_reducao=Decimal("1.0"), tipo_incidencia="POR_FORA_FINAL"),
            VigenciaTributariaRT(data_inicio=date(2029, 1, 1), data_fim=date(2029, 12, 31), tributo="IBS_MUNICIPAL", aliquota_base=Decimal("0.0030"), fator_reducao=Decimal("1.0"), tipo_incidencia="POR_FORA_FINAL"),
            VigenciaTributariaRT(data_inicio=date(2029, 1, 1), data_fim=date(3099, 12, 31), tributo="CBS", aliquota_base=Decimal("0.0880"), fator_reducao=Decimal("1.0"), tipo_incidencia="POR_FORA_FINAL"),

            VigenciaTributariaRT(data_inicio=date(2030, 1, 1), data_fim=date(2030, 12, 31), tributo="ICMS_REDUZIDO", aliquota_base=Decimal("1.0000"), fator_reducao=Decimal("0.8"), tipo_incidencia="POR_DENTRO"),
            VigenciaTributariaRT(data_inicio=date(2030, 1, 1), data_fim=date(2030, 12, 31), tributo="IBS_ESTADUAL", aliquota_base=Decimal("0.0300"), fator_reducao=Decimal("1.0"), tipo_incidencia="POR_FORA_FINAL"),
            VigenciaTributariaRT(data_inicio=date(2030, 1, 1), data_fim=date(2030, 12, 31), tributo="IBS_MUNICIPAL", aliquota_base=Decimal("0.0060"), fator_reducao=Decimal("1.0"), tipo_incidencia="POR_FORA_FINAL"),

            VigenciaTributariaRT(data_inicio=date(2031, 1, 1), data_fim=date(2031, 12, 31), tributo="ICMS_REDUZIDO", aliquota_base=Decimal("1.0000"), fator_reducao=Decimal("0.7"), tipo_incidencia="POR_DENTRO"),
            VigenciaTributariaRT(data_inicio=date(2031, 1, 1), data_fim=date(2031, 12, 31), tributo="IBS_ESTADUAL", aliquota_base=Decimal("0.0450"), fator_reducao=Decimal("1.0"), tipo_incidencia="POR_FORA_FINAL"),
            VigenciaTributariaRT(data_inicio=date(2031, 1, 1), data_fim=date(2031, 12, 31), tributo="IBS_MUNICIPAL", aliquota_base=Decimal("0.0090"), fator_reducao=Decimal("1.0"), tipo_incidencia="POR_FORA_FINAL"),

            VigenciaTributariaRT(data_inicio=date(2032, 1, 1), data_fim=date(2032, 12, 31), tributo="ICMS_REDUZIDO", aliquota_base=Decimal("1.0000"), fator_reducao=Decimal("0.6"), tipo_incidencia="POR_DENTRO"),
            VigenciaTributariaRT(data_inicio=date(2032, 1, 1), data_fim=date(2032, 12, 31), tributo="IBS_ESTADUAL", aliquota_base=Decimal("0.0600"), fator_reducao=Decimal("1.0"), tipo_incidencia="POR_FORA_FINAL"),
            VigenciaTributariaRT(data_inicio=date(2032, 1, 1), data_fim=date(2032, 12, 31), tributo="IBS_MUNICIPAL", aliquota_base=Decimal("0.0120"), fator_reducao=Decimal("1.0"), tipo_incidencia="POR_FORA_FINAL"),

            # --- 2033+: Extinção total do ICMS; IBS Pleno ---
            VigenciaTributariaRT(data_inicio=date(2033, 1, 1), data_fim=date(3099, 12, 31), tributo="ICMS_REDUZIDO", aliquota_base=Decimal("0.0000"), fator_reducao=Decimal("0.0"), tipo_incidencia="POR_DENTRO"),
            VigenciaTributariaRT(data_inicio=date(2033, 1, 1), data_fim=date(3099, 12, 31), tributo="IBS_PLENO", aliquota_base=Decimal("0.1770"), fator_reducao=Decimal("1.0"), tipo_incidencia="POR_FORA_FINAL"),
        ]
        session.add_all(vigencias)

    ja_existe_regra = session.exec(select(RegraCreditoRegime)).first()
    if not ja_existe_regra:
        # 1 = Simples Nacional | 2 = Lucro Presumido | 3 = Lucro Real (ajuste os IDs conforme seu seed de RegimeTributario)
        regras = [
            # Simples Nacional (Recolhimento unificado RBSN; não gera crédito nem destaca por fora no regime SN padrão)
            RegraCreditoRegime(regime_tributario_id=1, tributo="ICMS", gera_credito_entrada=False, recolhe_por_fora_saida=False),
            RegraCreditoRegime(regime_tributario_id=1, tributo="PIS_COFINS", gera_credito_entrada=False, recolhe_por_fora_saida=False),
            RegraCreditoRegime(regime_tributario_id=1, tributo="IBS", gera_credito_entrada=False, recolhe_por_fora_saida=False),
            RegraCreditoRegime(regime_tributario_id=1, tributo="CBS", gera_credito_entrada=False, recolhe_por_fora_saida=False),

            # Lucro Presumido (Credita ICMS, IBS e CBS; PIS/COFINS cumulativo não gera crédito na entrada)
            RegraCreditoRegime(regime_tributario_id=2, tributo="ICMS", gera_credito_entrada=True, recolhe_por_fora_saida=True),
            RegraCreditoRegime(regime_tributario_id=2, tributo="PIS_COFINS", gera_credito_entrada=False, recolhe_por_fora_saida=True),
            RegraCreditoRegime(regime_tributario_id=2, tributo="IBS", gera_credito_entrada=True, recolhe_por_fora_saida=True),
            RegraCreditoRegime(regime_tributario_id=2, tributo="CBS", gera_credito_entrada=True, recolhe_por_fora_saida=True),

            # Lucro Real (Credita ICMS, PIS/COFINS não-cumulativo, IBS e CBS)
            RegraCreditoRegime(regime_tributario_id=3, tributo="ICMS", gera_credito_entrada=True, recolhe_por_fora_saida=True),
            RegraCreditoRegime(regime_tributario_id=3, tributo="PIS_COFINS", gera_credito_entrada=True, recolhe_por_fora_saida=True),
            RegraCreditoRegime(regime_tributario_id=3, tributo="IBS", gera_credito_entrada=True, recolhe_por_fora_saida=True),
            RegraCreditoRegime(regime_tributario_id=3, tributo="CBS", gera_credito_entrada=True, recolhe_por_fora_saida=True),
            ]
        session.add_all(regras)
    session.commit()