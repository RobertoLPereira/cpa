import os
import pymysql
from fastapi import APIRouter
from backend.suporte.carga.malha_motor import executar_sql

router = APIRouter(prefix="/radar", tags=["Radar de Reposição & Scorecard"])

MYSQL_CFG = {
    "host": os.getenv("MYSQL_HOST", "localhost"),
    "user": os.getenv("MYSQL_USER", "Roberto"),
    "password": os.getenv("MYSQL_PASSWORD", "rlp562@"),
    "database": os.getenv("MYSQL_DATABASE", "pdv_cpa"),
    "port": int(os.getenv("MYSQL_PORT", 3306)),
    "charset": "utf8mb4"
}


def _detectar_giro_vendas(cur):
    """Tenta consultar vendas dos últimos 30 dias nas tabelas padrão de PDV."""
    candidatas = [
        ("venda_item", "produto_id", "quantidade"),
        ("cupom_item", "produto_id", "quantidade"),
        ("nfe_item", "produto_id", "qcom")
    ]
    for tabela, col_prod, col_qtd in candidatas:
        try:
            cur.execute(f"SELECT {col_prod}, SUM({col_qtd}) FROM {tabela} GROUP BY {col_prod}")
            return {row[0]: float(row[1] or 0) for row in cur.fetchall()}
        except Exception:
            continue
    return {}


@router.get("/scorecard-fornecedores")
def scorecard_fornecedores():
    """Avalia a confiabilidade tributária e logística de cada fornecedor."""
    conn = pymysql.connect(**MYSQL_CFG)
    cur = conn.cursor()
    try:
        executar_sql(cur, True, """
            SELECT 
                cnpj_fornecedor,
                MAX(nome_fornecedor) AS nome_fornecedor,
                MAX(crt_fornecedor) AS crt_fornecedor,
                COUNT(DISTINCT chnfe) AS total_notas,
                COUNT(id) AS total_itens_comprados,
                SUM(CASE WHEN status_malha <> 'OK' THEN 1 ELSE 0 END) AS itens_com_alerta,
                AVG(CASE WHEN custo_bruto_unit > 0 
                    THEN (frete_despesas_unit / custo_bruto_unit) * 100 
                    ELSE 0 END) AS peso_medio_frete_perc,
                AVG(CASE WHEN custo_bruto_unit > 0 
                    THEN ((v_ibs_unit + v_cbs_unit) / custo_bruto_unit) * 100 
                    ELSE 0 END) AS repasse_medio_iva_perc,
                MAX(data_emissao) AS ultima_compra
            FROM historico_compra_malha
            GROUP BY cnpj_fornecedor
            ORDER BY total_notas DESC, itens_com_alerta ASC
        """)
        cols = [d[0] for d in cur.description]
        lista = []
        for row in cur.fetchall():
            item = dict(zip(cols, row))
            tot = int(item["total_itens_comprados"] or 1)
            alertas = int(item["itens_com_alerta"] or 0)
            taxa_ok = round(((tot - alertas) / tot) * 100, 1)

            if taxa_ok >= 90 and float(item["peso_medio_frete_perc"] or 0) <= 3.0:
                nota_saude = "A (Excelente)"
            elif taxa_ok >= 70:
                nota_saude = "B (Atenção)"
            else:
                nota_saude = "C (Crítico / Renegociar)"

            item["indice_estabilidade_perc"] = taxa_ok
            item["classificacao"] = nota_saude
            item["peso_medio_frete_perc"] = round(float(item["peso_medio_frete_perc"] or 0), 2)
            item["repasse_medio_iva_perc"] = round(float(item["repasse_medio_iva_perc"] or 0), 2)
            lista.append(item)
        return lista
    finally:
        cur.close()
        conn.close()


@router.get("/reposicao")
def radar_reposicao_inteligente():
    """Cruza estoque atual, giro de vendas e margem da malha para orientar compras."""
    conn = pymysql.connect(**MYSQL_CFG)
    cur = conn.cursor()
    try:
        giro_vendas = _detectar_giro_vendas(cur)

        executar_sql(cur, True, """
            SELECT 
                p.id, p.cprod, p.cean, p.xprod, p.estoque_atual, p.vuncom,
                h.nome_fornecedor, h.custo_liquido_unit, h.margem_atual_perc,
                h.status_malha, h.data_emissao,
                (SELECT COUNT(*) FROM historico_compra_malha h2 WHERE h2.produto_id = p.id) AS freq_compras
            FROM produto p
            INNER JOIN historico_compra_malha h ON h.id = (
                SELECT h3.id FROM historico_compra_malha h3
                WHERE h3.produto_id = p.id
                ORDER BY h3.data_emissao DESC LIMIT 1
            )
            ORDER BY p.estoque_atual ASC
            LIMIT 150
        """)
        cols = [d[0] for d in cur.description]
        resultado = []
        for row in cur.fetchall():
            item = dict(zip(cols, row))
            prod_id = item["id"]
            estoque = float(item["estoque_atual"] or 0)
            margem = float(item["margem_atual_perc"] or 0)
            vendas_30d = giro_vendas.get(prod_id, 0.0)
            cobertura_dias = round((estoque / (vendas_30d / 30.0)), 1) if vendas_30d > 0 else None

            if item["status_malha"] == "BLOQUEADO_MARGEM" or margem < 20.0:
                recomendacao = "RENEGOCIAR_MARGEM"
            elif (cobertura_dias is not None and cobertura_dias <= 10) or estoque <= 5:
                recomendacao = "COMPRAR_URGENTE"
            elif (cobertura_dias is not None and cobertura_dias > 45) or (vendas_30d == 0 and estoque > 20):
                recomendacao = "EXCESSO_ESTOQUE"
            else:
                recomendacao = "NORMAL"

            item["vendas_30d"] = round(vendas_30d, 2)
            item["cobertura_dias"] = cobertura_dias
            item["recomendacao"] = recomendacao
            resultado.append(item)

        return resultado
    finally:
        cur.close()
        conn.close()
