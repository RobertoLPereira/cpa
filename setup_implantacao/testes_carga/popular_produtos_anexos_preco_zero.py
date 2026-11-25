from decimal import Decimal
from sqlmodel import Session, select
from backend.apis.mysql.orm.database_unificado import engine_mysql, engine_sqlite, mysql_online
from backend.models.model_unificado import Produto, agora_iso

# Carga completa de produtos de teste para os Anexos I, VII, VIII e XV da LC 214/2025
PRODUTOS_TESTE_LC214 = [
    # --- ANEXO I: Cesta Básica Nacional de Alimentos (Redução 100% / Alíquota Zero) ---    
    {
        "cprod": "ANX1-007",
        "cean": "7898234850576",
        "xprod": "FARINHA DE TRIGO NITA PACOTE 1 KG",
        "ncm": "11010010",
        "ucom": "UN",
        "vuncom": Decimal("0.00"),
        "estoque_atual": Decimal("100.00"),
        "ibscbs_cst": "200",
        "ibscbs_cclasstrib": "200009",
        "ibscbs_pred": Decimal("100.0000"),
    },
]


def gravar_em_banco(engine, nome_banco: str):
    inseridos = 0
    atualizados = 0
    with Session(engine) as session:
        for item in PRODUTOS_TESTE_LC214:
            existente = session.exec(select(Produto).where(Produto.cprod == item["cprod"])).first()
            if existente:
                existente.xprod = item["xprod"]
                existente.ncm = item["ncm"]
                existente.ucom = item["ucom"]
                existente.utrib = item["ucom"]
                existente.vuncom = item["vuncom"]
                existente.vuntrib = item["vuncom"]
                existente.ibscbs_cst = item["ibscbs_cst"]
                existente.ibscbs_cclasstrib = item["ibscbs_cclasstrib"]
                existente.ibscbs_pred = item["ibscbs_pred"]
                existente.atualizado_em = agora_iso()
                session.add(existente)
                atualizados += 1
            else:
                novo = Produto(
                    cprod=item["cprod"],
                    cean=item["cean"],
                    xprod=item["xprod"],
                    ncm=item["ncm"],
                    cfop_padrao="5102",
                    ucom=item["ucom"],
                    vuncom=item["vuncom"],
                    ceantrib=item["cean"],
                    utrib=item["ucom"],
                    vuntrib=item["vuncom"],
                    estoque_atual=item["estoque_atual"],
                    icms_orig="0",
                    icms_cst="102",
                    pis_cst="07",
                    cofins_cst="07",
                    ibscbs_cst=item["ibscbs_cst"],
                    ibscbs_cclasstrib=item["ibscbs_cclasstrib"],
                    ibscbs_pred=item["ibscbs_pred"],
                    ibs_pibsuf=Decimal("0.1000"),
                    cbs_pcbs=Decimal("0.9000"),
                    ind_monofasico=0,
                )
                session.add(novo)
                inseridos += 1
        session.commit()
    print(f"[{nome_banco}] Concluído: {inseridos} inserido(s), {atualizados} atualizado(s).")

from sqlalchemy import text

def garantir_colunas_schema(engine, is_sqlite: bool):
    colunas_necessarias = {
        "produto": [
            ("ibscbs_pred", "DECIMAL(7, 4) NOT NULL DEFAULT 0.0000"),
            ("ind_monofasico", "INT NOT NULL DEFAULT 0"),
            ("ibpt_fed", "DECIMAL(7, 4) NOT NULL DEFAULT 0.0000"),
            ("ibpt_est", "DECIMAL(7, 4) NOT NULL DEFAULT 0.0000"),
        ],
        "nfe_item_imposto": [
            ("ibscbs_pred", "DECIMAL(7, 4) NOT NULL DEFAULT 0.0000"),
        ],
    }

    with engine.begin() as conn:
        for tabela, cols in colunas_necessarias.items():
            if is_sqlite:
                existentes = {row[1] for row in conn.execute(text(f"PRAGMA table_info({tabela})")).fetchall()}
            else:
                existentes = {
                    row[0] for row in conn.execute(
                        text("SELECT COLUMN_NAME FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = :t"),
                        {"t": tabela}
                    ).fetchall()
                }
            for col_nome, col_def in cols:
                if col_nome not in existentes:
                    conn.execute(text(f"ALTER TABLE {tabela} ADD COLUMN {col_nome} {col_def}"))
                    print(f"[Schema] Coluna '{tabela}.{col_nome}' criada.")


if __name__ == "__main__":
    garantir_colunas_schema(engine_sqlite, is_sqlite=True)
    gravar_em_banco(engine_sqlite, "SQLite Local")
    if mysql_online():
        gravar_em_banco(engine_mysql, "MySQL Central")
    else:
        print("[MySQL Central] Offline no momento — gravado apenas no SQLite.")
