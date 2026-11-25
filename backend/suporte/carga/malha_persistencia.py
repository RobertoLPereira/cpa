import uuid
from malha_motor import executar_sql, avaliar_preco_e_malha


def salvar_produto_com_malha(
    cursor, is_mysql, dados_prod, qtd_somar, dados_forn, dados_nota,
    valores_fiscais, agora, log_malha_lista
):
    """Salva/atualiza produto, executa a malha e grava histórico de compra."""
    executar_sql(
        cursor, is_mysql,
        "SELECT id, estoque_atual, vuncom FROM produto WHERE cprod = ? OR (cean IS NOT NULL AND cean = ?)",
        (dados_prod['cprod'], dados_prod['cean'])
    )
    row = cursor.fetchone()

    produto_existe = row is not None
    prod_id = row[0] if produto_existe else str(uuid.uuid4())
    estoque_atual = float(row[1] or 0) if produto_existe else 0.0
    preco_vigente = float(row[2] or 0) if produto_existe else 0.0

    # Executa motor de precificação e malha
    res_malha = avaliar_preco_e_malha(
        cursor, is_mysql, prod_id, preco_vigente, dados_forn,
        qtd_base=dados_prod['qtd_divisor_custo'],
        **valores_fiscais
    )

    if produto_existe:
        novo_estoque = estoque_atual + qtd_somar
        # Se caiu na malha (BLOQUEADO_MARGEM ou ALERTA_CUSTO), NÃO sobrescreve o preço atual
        if res_malha["status_malha"] != "OK":
            preco_gravar = preco_vigente
        else:
            preco_gravar = res_malha["preco_sugerido"]

        executar_sql(cursor, is_mysql, """
            UPDATE produto SET
                xprod = ?, ncm = ?, cest = ?, cfop_padrao = ?,
                ucom = ?, vuncom = ?, utrib = ?, vuntrib = ?,
                fator_conversao = ?, estoque_atual = ?, atualizado_em = ?
            WHERE id = ?
        """, (
            dados_prod['xprod'], dados_prod['ncm'], dados_prod['cest'], dados_prod['cfop_venda'],
            dados_prod['unidade'], preco_gravar, dados_prod['unidade'], preco_gravar,
            dados_prod['fator_conversao'], novo_estoque, agora, prod_id
        ))
    else:
        preco_gravar = res_malha["preco_sugerido"]
        executar_sql(cursor, is_mysql, """
            INSERT INTO produto (
                id, cprod, cean, xprod, ncm, cest, cbenef, cfop_padrao,
                ucom, vuncom, ceantrib, utrib, vuntrib,
                fator_conversao, estoque_atual,
                icms_orig, icms_cst, icms_picms,
                pis_cst, pis_ppis, cofins_cst, cofins_pcofins,
                ibscbs_cst, ibscbs_cclasstrib, ibs_pibsuf, cbs_pcbs,
                atualizado_em
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            prod_id, dados_prod['cprod'], dados_prod['cean'], dados_prod['xprod'],
            dados_prod['ncm'], dados_prod['cest'], dados_prod['cbenef'], dados_prod['cfop_venda'],
            dados_prod['unidade'], preco_gravar, dados_prod['cean'],
            dados_prod['unidade'], preco_gravar,
            dados_prod['fator_conversao'], qtd_somar,
            dados_prod['icms_orig'], dados_prod['icms_cst'], dados_prod['icms_picms'],
            dados_prod['pis_cst'], dados_prod['pis_ppis'],
            dados_prod['cofins_cst'], dados_prod['cofins_pcofins'],
            dados_prod['ibscbs_cst'], dados_prod['ibscbs_cclasstrib'],
            dados_prod['ibs_pibsuf'], dados_prod['cbs_pcbs'],
            agora
        ))

    # Grava registro na tabela historico_compra_malha
    executar_sql(cursor, is_mysql, """
        INSERT INTO historico_compra_malha (
            id, produto_id, cnpj_fornecedor, nome_fornecedor, crt_fornecedor,
            chnfe, nnf, data_emissao, qtd_compra, fator_conversao,
            custo_bruto_unit, frete_despesas_unit, v_ibs_unit, v_cbs_unit,
            custo_liquido_unit, preco_venda_anterior, preco_venda_sugerido,
            margem_atual_perc, status_malha, motivo_malha, criado_em
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        str(uuid.uuid4()), prod_id, dados_forn["cnpj"], dados_forn["nome"], dados_forn["crt"],
        dados_nota["chnfe"], dados_nota["nnf"], dados_nota["dhemi"],
        dados_prod['qtd_divisor_custo'], dados_prod['fator_conversao'],
        res_malha["custo_bruto_unit"], res_malha["frete_despesas_unit"],
        res_malha["v_ibs_unit"], res_malha["v_cbs_unit"],
        res_malha["custo_liquido_unit"], res_malha["preco_atual"],
        res_malha["preco_sugerido"], res_malha["margem_atual_perc"],
        res_malha["status_malha"], res_malha["motivo_malha"], agora
    ))

    # Registra no relatório em memória (apenas uma vez no MySQL para não duplicar no console)
    if is_mysql and res_malha["status_malha"] != "OK":
        log_malha_lista.append({
            "nnf": dados_nota["nnf"],
            "fornecedor": dados_forn["nome"][:25],
            "produto": dados_prod['xprod'][:35],
            "status": res_malha["status_malha"],
            "motivo": res_malha["motivo_malha"]
        })
