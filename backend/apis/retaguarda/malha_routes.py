import os
import sqlite3
import pymysql
from typing import Optional
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from backend.config.config import settings
from backend.models.model_unificado import agora_iso
from backend.suporte.carga.malha_motor import executar_sql


router = APIRouter(prefix="/malha", tags=["Malha de Preços e Compras"])

MYSQL_CFG = {
    "host": os.getenv("MYSQL_HOST", "localhost"),
    "user": os.getenv("MYSQL_USER", "Roberto"),
    "password": os.getenv("MYSQL_PASSWORD", "rlp562@"),
    "database": os.getenv("MYSQL_DATABASE", "pdv_cpa"),
    "port": int(os.getenv("MYSQL_PORT", 3306)),
    "charset": "utf8mb4"
}

SQLITE_PATH = settings.sqlite_file_path


class AprovacaoMalhaPayload(BaseModel):
    manter_preco_atual: bool = False
    novo_preco_venda: Optional[float] = None


def _abrir_conexoes():
    """Abre conexões SQLite e MySQL no mesmo padrão dos scripts de carga."""
    conn_sqlite = sqlite3.connect(SQLITE_PATH)
    conn_mysql = pymysql.connect(**MYSQL_CFG)
    return conn_sqlite, conn_mysql


@router.get("/pendencias")
def listar_pendencias_malha():
    conn_mysql = pymysql.connect(**MYSQL_CFG)
    cur = conn_mysql.cursor()
    try:
        executar_sql(cur, True, """
            SELECT 
                h.id, h.produto_id, p.cprod, p.cean, p.xprod,
                h.nnf, h.data_emissao, h.nome_fornecedor,
                h.custo_bruto_unit, h.frete_despesas_unit,
                (h.v_ibs_unit + h.v_cbs_unit) AS credito_iva_unit,
                h.custo_liquido_unit, h.preco_venda_anterior,
                h.preco_venda_sugerido, h.margem_atual_perc,
                h.status_malha, h.motivo_malha
            FROM historico_compra_malha h
            JOIN produto p ON p.id = h.produto_id
            WHERE h.status_malha IN ('BLOQUEADO_MARGEM', 'ALERTA_CUSTO')
            ORDER BY h.data_emissao DESC
        """)
        colunas = [desc[0] for desc in cur.description]
        resultados = []
        for row in cur.fetchall():
            item = dict(zip(colunas, row))
            item["historico_id"] = item.pop("id")
            item["fornecedor"] = item.pop("nome_fornecedor")
            item["preco_venda_atual"] = item.pop("preco_venda_anterior")
            resultados.append(item)
        return resultados
    finally:
        cur.close()
        conn_mysql.close()


@router.post("/aprovar/{historico_id}")
def aprovar_item_malha(historico_id: str, payload: AprovacaoMalhaPayload):
    conn_sqlite, conn_mysql = _abrir_conexoes()
    agora = agora_iso()

    try:
        # 1. Busca os dados do registro no MySQL para obter chaves naturais (chnfe, cprod, cean)
        cur_my = conn_mysql.cursor()
        executar_sql(cur_my, True, """
            SELECT h.chnfe, h.preco_venda_sugerido, h.preco_venda_anterior, p.cprod, p.cean
            FROM historico_compra_malha h
            JOIN produto p ON p.id = h.produto_id
            WHERE h.id = ?
        """, (historico_id,))
        row = cur_my.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Registro de malha não encontrado.")

        chnfe, preco_sugerido, preco_anterior, cprod, cean = row

        if payload.manter_preco_atual:
            status_final = "LIBERADO_MARGEM_REDUZIDA"
            preco_final = float(preco_anterior)
            atualizar_preco = False
        else:
            status_final = "APROVADO_REAJUSTE"
            preco_final = float(payload.novo_preco_venda) if payload.novo_preco_venda is not None else float(preco_sugerido)
            atualizar_preco = True

        # 2. Aplica a atualização nos dois bancos (SQLite e MySQL)
        for nome_banco, conn, is_mysql in [("SQLite", conn_sqlite, False), ("MySQL", conn_mysql, True)]:
            cur = conn.cursor()
            executar_sql(
                cur, is_mysql,
                "SELECT id FROM produto WHERE cprod = ? OR (cean IS NOT NULL AND cean = ?)",
                (cprod, cean)
            )
            row_prod = cur.fetchone()
            if row_prod:
                prod_id_banco = row_prod[0]
                if atualizar_preco:
                    executar_sql(
                        cur, is_mysql,
                        "UPDATE produto SET vuncom = ?, vuntrib = ?, atualizado_em = ? WHERE id = ?",
                        (preco_final, preco_final, agora, prod_id_banco)
                    )
                executar_sql(
                    cur, is_mysql,
                    "UPDATE historico_compra_malha SET status_malha = ?, preco_venda_sugerido = ? WHERE chnfe = ? AND produto_id = ?",
                    (status_final, preco_final, chnfe, prod_id_banco)
                )
            conn.commit()

        return {
            "mensagem": "Item liberado e sincronizado no SQLite e MySQL.",
            "historico_id": historico_id,
            "preco_aplicado": preco_final,
            "status_malha": status_final
        }

    except HTTPException:
        raise
    except Exception as e:
        conn_sqlite.rollback()
        conn_mysql.rollback()
        raise HTTPException(status_code=500, detail=f"Erro ao sincronizar aprovação: {e}")
    finally:
        conn_sqlite.close()
        conn_mysql.close()


@router.get("/fornecedores/{produto_id}")
def ranking_fornecedores_produto(produto_id: str):
    conn_mysql = pymysql.connect(**MYSQL_CFG)
    cur = conn_mysql.cursor()
    try:
        executar_sql(cur, True, """
            SELECT 
                cnpj_fornecedor, nome_fornecedor, crt_fornecedor,
                nnf AS ultima_nfe, data_emissao AS data_ultima_compra,
                custo_bruto_unit, frete_despesas_unit,
                (v_ibs_unit + v_cbs_unit) AS credito_iva_unit,
                custo_liquido_unit, preco_venda_sugerido
            FROM historico_compra_malha
            WHERE produto_id = ?
            ORDER BY data_emissao DESC
        """, (produto_id,))
        colunas = [desc[0] for desc in cur.description]
        ultimas_por_forn = {}
        for row in cur.fetchall():
            item = dict(zip(colunas, row))
            if item["cnpj_fornecedor"] not in ultimas_por_forn:
                ultimas_por_forn[item["cnpj_fornecedor"]] = item

        return sorted(ultimas_por_forn.values(), key=lambda x: float(x["custo_liquido_unit"]))
    finally:
        cur.close()
        conn_mysql.close()
