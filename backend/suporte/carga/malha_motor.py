from datetime import datetime, timezone, timedelta

NS = {'nfe': "http://" + "www.portalfiscal.inf.br" + "/nfe"}

CFG_PRECIFICACAO = {
    "simples_hibrido": False,     # False = DAS Único | True = Regime Regular IBS/CBS
    "aliq_das": 0.085,            # 8.5% alíquota efetiva cheia no DAS
    "perc_icms_no_das": 0.335,    # ~33.5% da guia DAS corresponde ao ICMS (Anexo I)
    "perc_piscof_no_das": 0.155,  # ~15.5% da guia DAS corresponde a PIS + COFINS
    "desp_variaveis": 0.05,       # 5.0% (taxa cartão, comissões, etc.)
    "margem_alvo": 0.28,          # 28.0% de margem líquida desejada
    "margem_minima": 0.20,        # 20.0% (abaixo disso dispara BLOQUEADO_MARGEM)
    "aliq_ibs_saida": 0.001,      # 0.1% (ano-teste 2026)
    "aliq_cbs_saida": 0.009,      # 0.9% (ano-teste 2026)
    "tolerancia_custo_perc": 3.0  # Alerta se custo subir mais que 3% vs última compra
}


def get_text(element, path, default=None):
    if element is None:
        return default
    found = element.find(path, NS)
    return found.text.strip() if found is not None and found.text else default


def agora_iso():
    fuso_br = timezone(timedelta(hours=-3))
    return datetime.now(fuso_br).strftime('%Y-%m-%dT%H:%M:%S%z')[:-2] + ':00'


def definir_cfop_venda(cfop_compra, icms_cst):
    if cfop_compra in ('5401', '5403', '5405', '6401', '6403') or icms_cst in ('60', '500'):
        return '5405'
    return '5102'


def executar_sql(cursor, is_mysql, query_sqlite, params=()):
    query = query_sqlite.replace("?", "%s") if is_mysql else query_sqlite
    cursor.execute(query, params)


def garantir_tabela_malha(cursor, is_mysql):
    sql = """
    CREATE TABLE IF NOT EXISTS historico_compra_malha (
        id VARCHAR(36) PRIMARY KEY,
        produto_id VARCHAR(36) NOT NULL,
        cnpj_fornecedor VARCHAR(14) NOT NULL,
        nome_fornecedor VARCHAR(120),
        crt_fornecedor VARCHAR(2),
        chnfe VARCHAR(44) NOT NULL,
        nnf INTEGER NOT NULL,
        data_emissao VARCHAR(30) NOT NULL,
        qtd_compra REAL,
        fator_conversao REAL,
        custo_bruto_unit REAL,
        frete_despesas_unit REAL,
        v_ibs_unit REAL,
        v_cbs_unit REAL,
        custo_liquido_unit REAL,
        preco_venda_anterior REAL,
        preco_venda_sugerido REAL,
        margem_atual_perc REAL,
        status_malha VARCHAR(20),
        motivo_malha TEXT,
        criado_em VARCHAR(30)
    )
    """
    executar_sql(cursor, is_mysql, sql)


def _calcular_das_efetivo_item(cursor, is_mysql, prod_id, cfg):
    """Segrega ICMS-ST e PIS/COFINS Monofásico da alíquota do DAS para não inflar preço."""
    executar_sql(
        cursor, is_mysql,
        "SELECT icms_cst, cfop_padrao, ind_monofasico, pis_cst FROM produto WHERE id = ?",
        (prod_id,)
    )
    row = cursor.fetchone()
    das_base = cfg["aliq_das"]

    if not row:
        return das_base

    icms_cst, cfop_padrao, ind_mono, pis_cst = row
    fator_reducao = 0.0

    # Desconta parcela de ICMS do DAS se for Substituição Tributária
    if str(icms_cst) in ('60', '500') or str(cfop_padrao) == '5405':
        fator_reducao += cfg["perc_icms_no_das"]

    # Desconta parcela de PIS/COFINS do DAS se for Monofásico
    if int(ind_mono or 0) == 1 or str(pis_cst) in ('04', '05', '06'):
        fator_reducao += cfg["perc_piscof_no_das"]

    return round(das_base * (1.0 - fator_reducao), 6)


def avaliar_preco_e_malha(
    cursor, is_mysql, prod_id, preco_atual, dados_forn,
    qtd_base, v_prod, v_frete, v_outro, v_ipi, v_st, v_desc, v_ibs, v_cbs,
    cfg=CFG_PRECIFICACAO
):
    qtd_efetiva = qtd_base if qtd_base > 0 else 1.0

    custo_total = v_prod + v_frete + v_outro + v_ipi + v_st - v_desc
    custo_bruto_unit = custo_total / qtd_efetiva
    frete_desp_unit = (v_frete + v_outro) / qtd_efetiva
    v_ibs_unit = v_ibs / qtd_efetiva
    v_cbs_unit = v_cbs / qtd_efetiva

    das_efetivo = _calcular_das_efetivo_item(cursor, is_mysql, prod_id, cfg)

    if cfg["simples_hibrido"]:
        custo_liquido_unit = custo_bruto_unit - (v_ibs_unit + v_cbs_unit)
        divisor = 1.0 - (cfg["desp_variaveis"] + cfg["margem_alvo"])
        preco_liq = custo_liquido_unit / divisor
        preco_sugerido = round(preco_liq * (1.0 + cfg["aliq_ibs_saida"] + cfg["aliq_cbs_saida"]), 2)
    else:
        custo_liquido_unit = custo_bruto_unit
        divisor = 1.0 - (das_efetivo + cfg["desp_variaveis"] + cfg["margem_alvo"])
        preco_sugerido = round(custo_liquido_unit / divisor, 2)

    if preco_atual > 0:
        if cfg["simples_hibrido"]:
            preco_sem_iva = preco_atual / (1.0 + cfg["aliq_ibs_saida"] + cfg["aliq_cbs_saida"])
            lucro_atual = preco_sem_iva * (1.0 - cfg["desp_variaveis"]) - custo_liquido_unit
            margem_atual_perc = round((lucro_atual / preco_sem_iva) * 100, 2)
        else:
            lucro_atual = preco_atual * (1.0 - das_efetivo - cfg["desp_variaveis"]) - custo_liquido_unit
            margem_atual_perc = round((lucro_atual / preco_atual) * 100, 2)
    else:
        margem_atual_perc = round(cfg["margem_alvo"] * 100, 2)

    executar_sql(cursor, is_mysql, """
        SELECT custo_liquido_unit, frete_despesas_unit, nnf
        FROM historico_compra_malha
        WHERE produto_id = ? AND cnpj_fornecedor = ?
        ORDER BY data_emissao DESC LIMIT 1
    """, (prod_id, dados_forn["cnpj"]))
    ultima_compra = cursor.fetchone()

    alertas = []
    status_malha = "OK"

    if preco_atual > 0 and margem_atual_perc < (cfg["margem_minima"] * 100):
        status_malha = "BLOQUEADO_MARGEM"
        alertas.append(
            f"Margem caiu p/ {margem_atual_perc:.1f}% (Mín: {cfg['margem_minima']*100:.0f}%). "
            f"Atual: R$ {preco_atual:.2f} -> Sugerido: R$ {preco_sugerido:.2f}"
        )

    if ultima_compra:
        custo_ant = float(ultima_compra[0] or 0)
        frete_ant = float(ultima_compra[1] or 0)
        nnf_ant = ultima_compra[2]

        if custo_ant > 0:
            var_custo = ((custo_liquido_unit - custo_ant) / custo_ant) * 100
            if var_custo > cfg["tolerancia_custo_perc"]:
                if status_malha == "OK":
                    status_malha = "ALERTA_CUSTO"
                alertas.append(
                    f"Custo +{var_custo:.1f}% vs NF {nnf_ant} (R$ {custo_ant:.2f} -> R$ {custo_liquido_unit:.2f})"
                )

        if frete_desp_unit > (frete_ant * 1.15) and frete_desp_unit > 0:
            alertas.append(f"Frete/Desp. subiu (R$ {frete_ant:.2f} -> R$ {frete_desp_unit:.2f}/un)")

    return {
        "custo_bruto_unit": round(custo_bruto_unit, 4),
        "frete_despesas_unit": round(frete_desp_unit, 4),
        "v_ibs_unit": round(v_ibs_unit, 4),
        "v_cbs_unit": round(v_cbs_unit, 4),
        "custo_liquido_unit": round(custo_liquido_unit, 4),
        "preco_atual": preco_atual,
        "preco_sugerido": preco_sugerido,
        "margem_atual_perc": margem_atual_perc,
        "status_malha": status_malha,
        "motivo_malha": " | ".join(alertas) if alertas else "OK"
    }
