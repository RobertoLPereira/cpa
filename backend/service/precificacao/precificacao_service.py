from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from typing import Dict
from pydantic import BaseModel
from sqlmodel import Session, select

from backend.models.precificacao_rt_models import RegraCreditoRegime, VigenciaTributariaRT

Q2 = Decimal("0.01")


def _r2(val: Decimal) -> Decimal:
    return val.quantize(Q2, rounding=ROUND_HALF_UP)


class EntradaCompraInput(BaseModel):
    valor_produto: Decimal
    frete: Decimal = Decimal("0.00")
    outras_despesas: Decimal = Decimal("0.00")
    desconto: Decimal = Decimal("0.00")
    valor_ipi: Decimal = Decimal("0.00")
    valor_icms_st: Decimal = Decimal("0.00")
    valor_is: Decimal = Decimal("0.00")
    valor_icms: Decimal = Decimal("0.00")
    valor_pis: Decimal = Decimal("0.00")
    valor_cofins: Decimal = Decimal("0.00")
    valor_ibs: Decimal = Decimal("0.00")
    valor_cbs: Decimal = Decimal("0.00")
    icms_st_retido_ou_substituido: bool = False


class ParametrosSaidaInput(BaseModel):
    modelo_df: str = "65"
    regime_tributario_id: int
    data_simulacao: date
    despesas_operacionais_pct: Decimal = Decimal("15.00")
    margem_lucro_pct: Decimal = Decimal("20.00")
    aliq_icms_saida_pct: Decimal = Decimal("18.00")
    aliq_pis_saida_pct: Decimal = Decimal("1.65")
    aliq_cofins_saida_pct: Decimal = Decimal("7.60")
    aliq_simples_rbsn_pct: Decimal = Decimal("0.00")
    aliq_is_produto_pct: Decimal = Decimal("0.00")
    pred_aliq_ibscbs_pct: Decimal = Decimal("0.00")
    ind_monofasico: bool = False


def obter_vigencia_data(session: Session, data_ref: date) -> Dict[str, VigenciaTributariaRT]:
    stmt = select(VigenciaTributariaRT).where(
        VigenciaTributariaRT.data_inicio <= data_ref,
        VigenciaTributariaRT.data_fim >= data_ref,
    )
    return {row.tributo: row for row in session.exec(stmt).all()}


def obter_regras_regime(session: Session, regime_id: int) -> Dict[str, RegraCreditoRegime]:
    stmt = select(RegraCreditoRegime).where(RegraCreditoRegime.regime_tributario_id == regime_id)
    return {row.tributo: row for row in session.exec(stmt).all()}

def auditar_nota_fornecedor(
    entrada: EntradaCompraInput,
    vigencia: Dict[str, VigenciaTributariaRT],
) -> dict:
    """
    Audita a base de cálculo (vBC) do IBS/CBS destacada pelo fornecedor na NF-e
    (expurgando ICMS próprio, PIS e COFINS embutidos no valor do produto).
    """
    base_limpa_esperada = _r2(
        max(
            Decimal("0.00"),
            entrada.valor_produto
            + entrada.frete
            + entrada.outras_despesas
            - entrada.desconto
            - entrada.valor_icms
            - entrada.valor_pis
            - entrada.valor_cofins,
        )
    )

    aliq_ibs_uf = vigencia["IBS_ESTADUAL"].aliquota_base if "IBS_ESTADUAL" in vigencia else Decimal("0.0")
    aliq_ibs_mun = vigencia["IBS_MUNICIPAL"].aliquota_base if "IBS_MUNICIPAL" in vigencia else Decimal("0.0")
    aliq_ibs_pleno = vigencia["IBS_PLENO"].aliquota_base if "IBS_PLENO" in vigencia else Decimal("0.0")
    aliq_cbs = vigencia["CBS"].aliquota_base if "CBS" in vigencia else Decimal("0.0")

    aliq_total_ref = aliq_ibs_pleno + aliq_cbs if aliq_ibs_pleno > 0 else (aliq_ibs_uf + aliq_ibs_mun + aliq_cbs)
    ibscbs_esperado = _r2(base_limpa_esperada * aliq_total_ref)
    ibscbs_cobrado = _r2(entrada.valor_ibs + entrada.valor_cbs)
    diferenca = _r2(ibscbs_cobrado - ibscbs_esperado)

    # Tolerância de R$ 0,05 para arredondamentos por item
    if ibscbs_cobrado == Decimal("0.00") and ibscbs_esperado > Decimal("0.00"):
        status = "NAO_DESTACADO"
        mensagem = f"Fornecedor não destacou IBS/CBS (esperado {ibscbs_esperado} sobre base limpa de {base_limpa_esperada})."
    elif diferenca > Decimal("0.05"):
        status = "SOBREPRECO_DETECTADO"
        mensagem = f"ALERTA: Fornecedor cobrou R$ {diferenca} a mais de IBS/CBS (possível cálculo 'por dentro' sem expurgar ICMS/PIS/COFINS)."
    elif diferenca < Decimal("-0.05"):
        status = "A_MENOR_OU_BENEFICIO"
        mensagem = f"IBS/CBS na nota está R$ {abs(diferenca)} abaixo da alíquota cheia (verifique se o item possui redução LC 214)."
    else:
        status = "CONFORME"
        mensagem = "Destaque de IBS/CBS do fornecedor está exato sobre a base limpa."

    return {
        "base_limpa_esperada": base_limpa_esperada,
        "aliquota_referencia_pct": _r2(aliq_total_ref * Decimal("100")),
        "ibscbs_esperado": ibscbs_esperado,
        "ibscbs_cobrado_nota": ibscbs_cobrado,
        "diferenca": diferenca,
        "status": status,
        "mensagem": mensagem,
    }
def apurar_custo_liquido_entrada(
    entrada: EntradaCompraInput,
    regras_regime: Dict[str, RegraCreditoRegime],
    vigencia: Dict[str, VigenciaTributariaRT],
    ind_monofasico: bool = False,
) -> dict:
    desembolso_bruto = (
        entrada.valor_produto
        + entrada.frete
        + entrada.outras_despesas
        - entrada.desconto
        + entrada.valor_ipi
        + entrada.valor_icms_st
        + entrada.valor_is
    )

    fator_icms = vigencia["ICMS_REDUZIDO"].fator_reducao if "ICMS_REDUZIDO" in vigencia else Decimal("1.0")
    fator_pc = vigencia["PIS_COFINS"].fator_reducao if "PIS_COFINS" in vigencia else Decimal("1.0")
    possui_st = entrada.icms_st_retido_ou_substituido or (entrada.valor_icms_st > Decimal("0.00"))

    cred_icms = Decimal("0.00")
    if not possui_st and regras_regime.get("ICMS") and regras_regime["ICMS"].gera_credito_entrada:
        cred_icms = _r2(entrada.valor_icms * fator_icms)

    cred_pc = Decimal("0.00")
    if not ind_monofasico and regras_regime.get("PIS_COFINS") and regras_regime["PIS_COFINS"].gera_credito_entrada:
        cred_pc = _r2((entrada.valor_pis + entrada.valor_cofins) * fator_pc)

    ibs_teste_2026 = bool(vigencia.get("IBS_ESTADUAL") and vigencia["IBS_ESTADUAL"].compensavel_legado)
    cbs_teste_2026 = bool(vigencia.get("CBS") and vigencia["CBS"].compensavel_legado)

    cred_ibs = _r2(entrada.valor_ibs) if (not ibs_teste_2026 and regras_regime.get("IBS") and regras_regime["IBS"].gera_credito_entrada) else Decimal("0.00")
    cred_cbs = _r2(entrada.valor_cbs) if (not cbs_teste_2026 and regras_regime.get("CBS") and regras_regime["CBS"].gera_credito_entrada) else Decimal("0.00")

    total_creditos = _r2(cred_icms + cred_pc + cred_ibs + cred_cbs)
    custo_liquido = _r2(max(Decimal("0.00"), desembolso_bruto - total_creditos))

    return {
        "desembolso_bruto": _r2(desembolso_bruto),
        "possui_icms_st": possui_st,
        "creditos_abatidos": {
            "icms": cred_icms,
            "pis_cofins": cred_pc,
            "ibs": cred_ibs,
            "cbs": cred_cbs,
            "total": total_creditos,
        },
        "custo_liquido_real": custo_liquido,
    }

def calcular_preco_metodologia_antiga(
    entrada: EntradaCompraInput,
    saida: ParametrosSaidaInput,
    regras_regime: Dict[str, RegraCreditoRegime],
) -> dict:
    desembolso_bruto = (
        entrada.valor_produto + entrada.frete + entrada.outras_despesas - entrada.desconto
        + entrada.valor_ipi + entrada.valor_icms_st
    )
    possui_st = entrada.icms_st_retido_ou_substituido or (entrada.valor_icms_st > Decimal("0.00"))

    cred_icms = entrada.valor_icms if (not possui_st and regras_regime.get("ICMS") and regras_regime["ICMS"].gera_credito_entrada) else Decimal("0.00")
    cred_pc = (entrada.valor_pis + entrada.valor_cofins) if (not saida.ind_monofasico and regras_regime.get("PIS_COFINS") and regras_regime["PIS_COFINS"].gera_credito_entrada) else Decimal("0.00")
    custo_liquido_antigo = _r2(desembolso_bruto - cred_icms - cred_pc)

    recolhe_regular = regras_regime.get("ICMS").recolhe_por_fora_saida if regras_regime.get("ICMS") else True
    if not recolhe_regular:
        taxa_tributos_dentro = saida.aliq_simples_rbsn_pct / Decimal("100")
    else:
        # Simetria ST: se houve ICMS-ST na compra, saída no varejo é substituída (ICMS saída = 0%)
        aliq_icms_ef = Decimal("0.00") if possui_st else saida.aliq_icms_saida_pct
        aliq_pc = Decimal("0.00") if saida.ind_monofasico else (saida.aliq_pis_saida_pct + saida.aliq_cofins_saida_pct)
        taxa_tributos_dentro = (aliq_icms_ef + aliq_pc) / Decimal("100")

    divisor = Decimal("1.0") - (taxa_tributos_dentro + (saida.despesas_operacionais_pct / Decimal("100")) + (saida.margem_lucro_pct / Decimal("100")))
    if divisor <= Decimal("0.05"):
        raise ValueError("Soma de impostos por dentro, despesas e margem excede 95% no cálculo antigo.")

    preco_venda = _r2(custo_liquido_antigo / divisor)
    valor_tributos = _r2(preco_venda * taxa_tributos_dentro)

    return {
        "custo_liquido": custo_liquido_antigo,
        "preco_base_operacao": preco_venda,
        "tributos_por_dentro": valor_tributos,
        "tributos_por_fora": Decimal("0.00"),
        "preco_final_nota": preco_venda,
        "lucro_liquido_estimado": _r2(preco_venda * (saida.margem_lucro_pct / Decimal("100"))),
        "carga_tributaria_efetiva_pct": _r2((valor_tributos / preco_venda * Decimal("100")) if preco_venda > 0 else Decimal("0")),
    }
def calcular_preco_reforma_tributaria(
    custo_liquido_rt: Decimal,
    saida: ParametrosSaidaInput,
    regras_regime: Dict[str, RegraCreditoRegime],
    vigencia: Dict[str, VigenciaTributariaRT],
    possui_st: bool = False,
) -> dict:
    taxa_desp = saida.despesas_operacionais_pct / Decimal("100")
    taxa_margem = saida.margem_lucro_pct / Decimal("100")
    recolhe_por_fora = regras_regime.get("CBS").recolhe_por_fora_saida if regras_regime.get("CBS") else True

    fator_icms = vigencia["ICMS_REDUZIDO"].fator_reducao if "ICMS_REDUZIDO" in vigencia else Decimal("0.0")
    fator_pc = vigencia["PIS_COFINS"].fator_reducao if "PIS_COFINS" in vigencia else Decimal("0.0")

    if not recolhe_por_fora:
        taxa_icms_ef = taxa_pc_ef = Decimal("0.0")
        taxa_sn_ef = saida.aliq_simples_rbsn_pct / Decimal("100")
        taxa_total_dentro = taxa_sn_ef
    else:
        aliq_icms_base = Decimal("0.00") if possui_st else saida.aliq_icms_saida_pct
        taxa_icms_ef = (aliq_icms_base / Decimal("100")) * fator_icms
        aliq_pc_base = Decimal("0.0") if saida.ind_monofasico else (saida.aliq_pis_saida_pct + saida.aliq_cofins_saida_pct)
        taxa_pc_ef = (aliq_pc_base / Decimal("100")) * fator_pc
        taxa_sn_ef = Decimal("0.0")
        taxa_total_dentro = taxa_icms_ef + taxa_pc_ef

    divisor = Decimal("1.0") - (taxa_total_dentro + taxa_desp + taxa_margem)
    if divisor <= Decimal("0.05"):
        raise ValueError("Soma de impostos por dentro, despesas e margem excede 95% na Reforma Tributária.")

    preco_base = _r2(custo_liquido_rt / divisor)
    valor_tributos_dentro = _r2(preco_base * taxa_total_dentro)

    valor_is = Decimal("0.00")
    is_vigente = vigencia.get("IS")
    if recolhe_por_fora and is_vigente and is_vigente.fator_reducao > 0 and saida.aliq_is_produto_pct > 0:
        valor_is = _r2(preco_base * (saida.aliq_is_produto_pct / Decimal("100")) * is_vigente.fator_reducao)

    vbc_ibscbs = _r2(preco_base + valor_is)
    valor_ibs_uf = valor_ibs_mun = valor_cbs = Decimal("0.00")
    compensavel_2026 = False

    if recolhe_por_fora:
        fator_ben = max(Decimal("0.0"), (Decimal("100.0") - saida.pred_aliq_ibscbs_pct) / Decimal("100.0"))
        if "IBS_PLENO" in vigencia and vigencia["IBS_PLENO"].aliquota_base > 0:
            valor_ibs_uf = _r2(vbc_ibscbs * vigencia["IBS_PLENO"].aliquota_base * fator_ben)
        else:
            if "IBS_ESTADUAL" in vigencia:
                valor_ibs_uf = _r2(vbc_ibscbs * vigencia["IBS_ESTADUAL"].aliquota_base * fator_ben)
                compensavel_2026 = compensavel_2026 or vigencia["IBS_ESTADUAL"].compensavel_legado
            if "IBS_MUNICIPAL" in vigencia:
                valor_ibs_mun = _r2(vbc_ibscbs * vigencia["IBS_MUNICIPAL"].aliquota_base * fator_ben)
        if "CBS" in vigencia:
            valor_cbs = _r2(vbc_ibscbs * vigencia["CBS"].aliquota_base * fator_ben)
            compensavel_2026 = compensavel_2026 or vigencia["CBS"].compensavel_legado

    total_por_fora = _r2(valor_is + valor_ibs_uf + valor_ibs_mun + valor_cbs)
    preco_final_nota = preco_base if compensavel_2026 else _r2(preco_base + total_por_fora)
    carga_total = _r2(valor_tributos_dentro + total_por_fora)

    return {
        "modelo_documento": f"Modelo {saida.modelo_df} ({'NF-e' if saida.modelo_df == '55' else 'NFC-e'})",
        "data_referencia": saida.data_simulacao.isoformat(),
        "ano_teste_compensavel_2026": compensavel_2026,
        "custo_liquido": custo_liquido_rt,
        "preco_base_operacao": preco_base,
        "vbc_ibscbs": vbc_ibscbs,
        "tributos_por_dentro": valor_tributos_dentro,
        "tributos_por_fora": total_por_fora,
        "preco_final_nota": preco_final_nota,
        "lucro_liquido_estimado": _r2(preco_base * taxa_margem),
        "carga_tributaria_efetiva_pct": _r2((carga_total / preco_final_nota * Decimal("100")) if preco_final_nota > 0 else Decimal("0")),
    }

def simular_comparativo_precificacao(session: Session, entrada: EntradaCompraInput, saida: ParametrosSaidaInput) -> dict:
    vigencia = obter_vigencia_data(session, saida.data_simulacao)
    regras = obter_regras_regime(session, saida.regime_tributario_id)

    auditoria = auditar_nota_fornecedor(entrada, vigencia)
    apuracao_custo = apurar_custo_liquido_entrada(entrada, regras, vigencia, saida.ind_monofasico)
    cenario_antigo = calcular_preco_metodologia_antiga(entrada, saida, regras)
    cenario_novo = calcular_preco_reforma_tributaria(
        apuracao_custo["custo_liquido_real"], saida, regras, vigencia, apuracao_custo["possui_icms_st"]
    )

    dif_preco = _r2(cenario_novo["preco_final_nota"] - cenario_antigo["preco_final_nota"])
    dif_pct = _r2((dif_preco / cenario_antigo["preco_final_nota"] * Decimal("100")) if cenario_antigo["preco_final_nota"] > 0 else Decimal("0"))

    return {
        "auditoria_fornecedor": auditoria,
        "apuracao_custo_entrada": apuracao_custo,
        "metodologia_antiga": cenario_antigo,
        "metodologia_reforma": cenario_novo,
        "comparativo": {
            "diferenca_preco_final": dif_preco,
            "variacao_percentual": dif_pct,
            "impacto_resumo": (
                "Redução de preço ao consumidor" if dif_preco < 0
                else ("Aumento de preço ao consumidor" if dif_preco > 0 else "Preço neutro")
            ),
        },
    }
