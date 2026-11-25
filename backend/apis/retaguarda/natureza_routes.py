import os
import sqlite3
import pymysql
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from backend.config.config import settings
from backend.suporte.carga.malha_motor import executar_sql
#from malha_motor import executar_sql

router = APIRouter(prefix="/naturezas", tags=["Naturezas de Operação (LC 214/2025)"])

MYSQL_CFG = {
    "host": os.getenv("MYSQL_HOST", "localhost"),
    "user": os.getenv("MYSQL_USER", "Roberto"),
    "password": os.getenv("MYSQL_PASSWORD", "rlp562@"),
    "database": os.getenv("MYSQL_DATABASE", "pdv_cpa"),
    "port": int(os.getenv("MYSQL_PORT", 3306)),
    "charset": "utf8mb4"
}

SQLITE_PATH = settings.sqlite_file_path


class AtualizarNaturezaPayload(BaseModel):
    cfop_padrao: str
    ibscbs_cst: str
    ibscbs_cclasstrib: str
    tributar_ibscbs: int
    usar_valor_mercado_vbc: int


@router.get("")
def listar_naturezas_operacao():
    """Lista as naturezas de operação e traz a descrição oficial da tabela SVRS."""
    conn = pymysql.connect(**MYSQL_CFG)
    cur = conn.cursor()
    try:
        executar_sql(cur, True, """
            SELECT 
                n.id, n.codigo, n.descricao, n.cfop_padrao,
                n.ibscbs_cst, n.ibscbs_cclasstrib,
                n.tributar_ibscbs, n.usar_valor_mercado_vbc,
                s.descricao_oficial AS svrs_descricao,
                s.red_ibs, s.red_cbs, s.base_legal
            FROM natureza_operacao n
            LEFT JOIN classificacao_tributaria_svrs s 
                ON s.cclasstrib = n.ibscbs_cclasstrib
            ORDER BY n.codigo ASC
        """)
        cols = [d[0] for d in cur.description]
        return [dict(zip(cols, row)) for row in cur.fetchall()]
    finally:
        cur.close()
        conn.close()


@router.get("/svrs-busca")
def buscar_classificacao_svrs(termo: str = ""):
    """Pesquisa códigos oficiais CST e cClassTrib na tabela SVRS."""
    conn = pymysql.connect(**MYSQL_CFG)
    cur = conn.cursor()
    try:
        t = f"%{termo.strip()}%"
        executar_sql(cur, True, """
            SELECT cclasstrib, cst, descricao_cst, descricao_oficial, red_ibs, red_cbs, base_legal
            FROM classificacao_tributaria_svrs
            WHERE cclasstrib LIKE ? OR cst LIKE ? OR descricao_oficial LIKE ? OR descricao_cst LIKE ?
            ORDER BY cst ASC, cclasstrib ASC
            LIMIT 60
        """, (t, t, t, t))
        cols = [d[0] for d in cur.description]
        return [dict(zip(cols, row)) for row in cur.fetchall()]
    finally:
        cur.close()
        conn.close()


@router.put("/{codigo}")
def atualizar_natureza_operacao(codigo: str, payload: AtualizarNaturezaPayload):
    """Atualiza a regra fiscal da natureza de operação no SQLite e no MySQL."""
    conn_sqlite = sqlite3.connect(SQLITE_PATH)
    conn_mysql = pymysql.connect(**MYSQL_CFG)
    atualizados = 0

    try:
        for _, conn, is_mysql in [("SQLite", conn_sqlite, False), ("MySQL", conn_mysql, True)]:
            cur = conn.cursor()
            executar_sql(cur, is_mysql, """
                UPDATE natureza_operacao SET
                    cfop_padrao = ?,
                    ibscbs_cst = ?,
                    ibscbs_cclasstrib = ?,
                    tributar_ibscbs = ?,
                    usar_valor_mercado_vbc = ?
                WHERE codigo = ?
            """, (
                payload.cfop_padrao.strip(),
                payload.ibscbs_cst.strip(),
                payload.ibscbs_cclasstrib.strip(),
                int(payload.tributar_ibscbs),
                int(payload.usar_valor_mercado_vbc),
                codigo.strip()
            ))
            if is_mysql:
                atualizados = cur.rowcount
            conn.commit()

        if atualizados == 0:
            raise HTTPException(status_code=404, detail=f"Natureza '{codigo}' não encontrada.")

        return {"mensagem": f"Natureza '{codigo}' atualizada e sincronizada no SQLite e MySQL."}
    except HTTPException:
        raise
    except Exception as e:
        conn_sqlite.rollback()
        conn_mysql.rollback()
        raise HTTPException(status_code=500, detail=f"Erro ao salvar natureza: {e}")
    finally:
        conn_sqlite.close()
        conn_mysql.close()
