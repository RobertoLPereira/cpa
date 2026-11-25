import os
import pymysql
from typing import Optional
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from backend.suporte.carga.malha_motor import executar_sql, CFG_PRECIFICACAO

router = APIRouter(prefix="/cotacao", tags=["Simulador de Cotação Reforma Tributária"])

MYSQL_CFG = {
    "host": os.getenv("MYSQL_HOST", "localhost"),
    "user": os.getenv("MYSQL_USER", "Roberto"),
    "password": os.getenv("MYSQL_PASSWORD", "rlp562@"),
    "database": os.getenv("MYSQL_DATABASE", "pdv_cpa"),
    "port": int(os.getenv("MYSQL_PORT", 3306)),
    "charset": "utf8mb4"
}


class PropostaFornecedor(BaseModel):
    nome: str
    crt: int  # 1 = Simples Nacional | 3 = Regime Normal
    preco_unitario_bruto: float
    frete_unitario: float = 0.0
    ipi_st_unitario: float = 0.0
    aliq_ibs_cbs_credito: float = 0.01  # Padrão 1% (2026) ou 26.5% (simulação plena)


class SimulacaoCotacaoPayload(BaseModel):
    produto_id: Optional[str] = None
    loja_regime_hibrido: bool = False  # False = DAS Único | True = Toma crédito IBS/CBS
    aliq_iva_pleno_simular: bool = False  # True = Simula cenário pós-transição (26.5%)
    fornecedor_a: PropostaFornecedor
    fornecedor_b: PropostaFornecedor


def _avaliar_proposta(prop: PropostaFornecedor, loja_hibrida: bool, aliq_iva_ref: float, cfg=CFG_PRECIFICACAO):
    custo_bruto_total = prop.preco_unitario_bruto + prop.frete_unitario + prop.ipi_st_unitario

    # Regra Reforma Tributária:
    # Fornecedor CRT 3 repassa crédito integral de IBS/CBS sobre o valor do produto.
    # Fornecedor CRT 1 (Simples Padrão) repassa crédito reduzido (~20% da alíquota padrão no DAS).
    if prop.crt == 3:
        credito_iva = prop.preco_unitario_bruto * aliq_iva_ref
    else:
        credito_iva = prop.preco_unitario_bruto * (aliq_iva_ref * 0.20)

    # Se a loja compradora estiver no Simples Híbrido (ou Lucro Real), abate o crédito do custo
    credito_aproveitado = credito_iva if loja_hibrida else 0.0
    custo_liquido_real = custo_bruto_total - credito_aproveitado

    if loja_hibrida:
        divisor = 1.0 - (cfg["desp_variaveis"] + cfg["margem_alvo"])
        preco_liq = custo_liquido_real / divisor
        preco_gondola = preco_liq * (1.0 + aliq_iva_ref)
    else:
        divisor = 1.0 - (cfg["aliq_das"] + cfg["desp_variaveis"] + cfg["margem_alvo"])
        preco_gondola = custo_liquido_real / divisor

    return {
        "nome": prop.nome,
        "crt": "Regime Normal (CRT 3)" if prop.crt == 3 else "Simples Nacional (CRT 1)",
        "custo_bruto_total": round(custo_bruto_total, 2),
        "credito_iva_gerado": round(credito_iva, 2),
        "credito_aproveitado_loja": round(credito_aproveitado, 2),
        "custo_liquido_real": round(custo_liquido_real, 2),
        "preco_sugerido_gondola": round(preco_gondola, 2)
    }


@router.get("/historico-base/{termo}")
def buscar_produto_para_cotar(termo: str):
    """Busca produto e sua última compra registrada na malha para pré-preencher o simulador."""
    conn = pymysql.connect(**MYSQL_CFG)
    cur = conn.cursor()
    try:
        like_term = f"%{termo.strip()}%"
        executar_sql(cur, True, """
            SELECT p.id, p.cprod, p.cean, p.xprod, p.vuncom,
                   h.nome_fornecedor, h.crt_fornecedor, h.custo_bruto_unit,
                   h.frete_despesas_unit, h.custo_liquido_unit, h.nnf
            FROM produto p
            LEFT JOIN historico_compra_malha h ON h.produto_id = p.id
            WHERE p.xprod LIKE ? OR p.cean = ? OR p.cprod = ?
            ORDER BY h.data_emissao DESC
            LIMIT 1
        """, (like_term, termo.strip(), termo.strip()))
        row = cur.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Produto não encontrado.")

        cols = [d[0] for d in cur.description]
        return dict(zip(cols, row))
    finally:
        cur.close()
        conn.close()


@router.post("/simular")
def simular_comparativo_cotacao(payload: SimulacaoCotacaoPayload):
    aliq_iva = 0.265 if payload.aliq_iva_pleno_simular else (
        CFG_PRECIFICACAO["aliq_ibs_saida"] + CFG_PRECIFICACAO["aliq_cbs_saida"]
    )

    res_a = _avaliar_proposta(payload.fornecedor_a, payload.loja_regime_hibrido, aliq_iva)
    res_b = _avaliar_proposta(payload.fornecedor_b, payload.loja_regime_hibrido, aliq_iva)

    vencedor = res_a if res_a["custo_liquido_real"] <= res_b["custo_liquido_real"] else res_b
    perdedor = res_b if vencedor == res_a else res_a

    diferenca_unit = round(perdedor["custo_liquido_real"] - vencedor["custo_liquido_real"], 2)
    desconto_equilibrio_perc = (
        round((diferenca_unit / perdedor["custo_bruto_total"]) * 100, 2)
        if perdedor["custo_bruto_total"] > 0 else 0.0
    )

    return {
        "cenario_tributario": "IVA Pleno (26,5%)" if payload.aliq_iva_pleno_simular else "Transição 2026 (1,0%)",
        "regime_loja": "Simples Híbrido (Com Crédito IBS/CBS)" if payload.loja_regime_hibrido else "Simples Padrão (DAS Único)",
        "fornecedor_a": res_a,
        "fornecedor_b": res_b,
        "vencedor_nome": vencedor["nome"],
        "economia_real_unit": diferenca_unit,
        "veredito_negociacao": (
            f"Para empatar com {vencedor['nome']}, {perdedor['nome']} precisa conceder "
            f"no mínimo {desconto_equilibrio_perc:.2f}% de desconto (R$ {diferenca_unit:.2f}/un)."
            if diferenca_unit > 0 else "As duas propostas têm exatamente o mesmo custo líquido."
        )
    }
