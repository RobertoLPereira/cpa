from decimal import Decimal
from sqlmodel import Session, select
from backend.apis.mysql.orm.database_unificado import engine_mysql, engine_sqlite, mysql_online
from backend.models.model_unificado import Produto, agora_iso

# Carga completa de produtos de teste para os Anexos I, VII, VIII e XV da LC 214/2025
PRODUTOS_TESTE_LC214 = [
    # --- ANEXO I: Cesta Básica Nacional de Alimentos (Redução 100% / Alíquota Zero) ---
    {
        "cprod": "ANX1-001",
        "cean": "7891000100101",
        "xprod": "ARROZ BRANCO TIPO 1 PACOTE 5KG",
        "ncm": "10063021",
        "ucom": "UN",
        "vuncom": Decimal("24.90"),
        "estoque_atual": Decimal("100.0000"),
        "ibscbs_cst": "200",
        "ibscbs_cclasstrib": "200001",
        "ibscbs_pred": Decimal("100.0000"),
    },
    {
        "cprod": "ANX1-002",
        "cean": "7891000100102",
        "xprod": "FEIJAO PRETO TIPO 1 PACOTE 1KG",
        "ncm": "07133319",
        "ucom": "UN",
        "vuncom": Decimal("8.50"),
        "estoque_atual": Decimal("150.0000"),
        "ibscbs_cst": "200",
        "ibscbs_cclasstrib": "200002",
        "ibscbs_pred": Decimal("100.0000"),
    },
    {
        "cprod": "ANX1-003",
        "cean": "7891000100103",
        "xprod": "LEITE UHT INTEGRAL CAIXA 1L",
        "ncm": "04012010",
        "ucom": "UN",
        "vuncom": Decimal("5.20"),
        "estoque_atual": Decimal("200.0000"),
        "ibscbs_cst": "200",
        "ibscbs_cclasstrib": "200004",
        "ibscbs_pred": Decimal("100.0000"),
    },
    {
        "cprod": "ANX1-004",
        "cean": "7891000100104",
        "xprod": "CAFE TORRADO E MOIDO TRADICIONAL 500G",
        "ncm": "09012100",
        "ucom": "UN",
        "vuncom": Decimal("18.90"),
        "estoque_atual": Decimal("80.0000"),
        "ibscbs_cst": "200",
        "ibscbs_cclasstrib": "200008",
        "ibscbs_pred": Decimal("100.0000"),
    },
    {
        "cprod": "ANX1-005",
        "cean": "7891000100105",
        "xprod": "ACUCAR CRISTAL PACOTE 2KG",
        "ncm": "17019900",
        "ucom": "UN",
        "vuncom": Decimal("9.40"),
        "estoque_atual": Decimal("120.0000"),
        "ibscbs_cst": "200",
        "ibscbs_cclasstrib": "200009",
        "ibscbs_pred": Decimal("100.0000"),
    },

    # --- ANEXO VII: Alimentos Destinados ao Consumo Humano (Redução 60%) ---
    {
        "cprod": "ANX7-001",
        "cean": "7897000700101",
        "xprod": "OLEO DE SOJA REFINADO PET 900ML",
        "ncm": "15079011",
        "ucom": "UN",
        "vuncom": Decimal("7.80"),
        "estoque_atual": Decimal("140.0000"),
        "ibscbs_cst": "200",
        "ibscbs_cclasstrib": "200034",
        "ibscbs_pred": Decimal("60.0000"),
    },
    {
        "cprod": "ANX7-002",
        "cean": "7897000700102",
        "xprod": "IOGURTE NATURAL INTEGRAL POTE 170G",
        "ncm": "04032000",
        "ucom": "UN",
        "vuncom": Decimal("4.50"),
        "estoque_atual": Decimal("90.0000"),
        "ibscbs_cst": "200",
        "ibscbs_cclasstrib": "200034",
        "ibscbs_pred": Decimal("60.0000"),
    },
    {
        "cprod": "ANX7-003",
        "cean": "7897000700103",
        "xprod": "SUCO DE LARANJA INTEGRAL GARRAFA 1L",
        "ncm": "20091200",
        "ucom": "UN",
        "vuncom": Decimal("11.90"),
        "estoque_atual": Decimal("60.0000"),
        "ibscbs_cst": "200",
        "ibscbs_cclasstrib": "200034",
        "ibscbs_pred": Decimal("60.0000"),
    },
    {
        "cprod": "ANX7-004",
        "cean": "7897000700104",
        "xprod": "MEL DE ABELHA PURO BISNAGA 250G",
        "ncm": "04090000",
        "ucom": "UN",
        "vuncom": Decimal("16.50"),
        "estoque_atual": Decimal("45.0000"),
        "ibscbs_cst": "200",
        "ibscbs_cclasstrib": "200034",
        "ibscbs_pred": Decimal("60.0000"),
    },

    # --- ANEXO VIII: Produtos de Higiene Pessoal e Limpeza (Redução 60%) ---
    {
        "cprod": "ANX8-001",
        "cean": "7898000800101",
        "xprod": "SABONETE EM BARRA SUAVE 90G",
        "ncm": "34011190",
        "ucom": "UN",
        "vuncom": Decimal("3.20"),
        "estoque_atual": Decimal("180.0000"),
        "ibscbs_cst": "200",
        "ibscbs_cclasstrib": "200035",
        "ibscbs_pred": Decimal("60.0000"),
    },
    {
        "cprod": "ANX8-002",
        "cean": "7898000800102",
        "xprod": "CREME DENTAL MENTA REFRESCANTE 90G",
        "ncm": "33061000",
        "ucom": "UN",
        "vuncom": Decimal("4.90"),
        "estoque_atual": Decimal("130.0000"),
        "ibscbs_cst": "200",
        "ibscbs_cclasstrib": "200035",
        "ibscbs_pred": Decimal("60.0000"),
    },
    {
        "cprod": "ANX8-003",
        "cean": "7898000800103",
        "xprod": "PAPEL HIGIENICO FOLHA DUPLA 12 ROLOS",
        "ncm": "48181000",
        "ucom": "UN",
        "vuncom": Decimal("19.90"),
        "estoque_atual": Decimal("75.0000"),
        "ibscbs_cst": "200",
        "ibscbs_cclasstrib": "200035",
        "ibscbs_pred": Decimal("60.0000"),
    },
    {
        "cprod": "ANX8-004",
        "cean": "7898000800104",
        "xprod": "AGUA SANITARIA TRADICIONAL FRASCO 2L",
        "ncm": "28289011",
        "ucom": "UN",
        "vuncom": Decimal("6.40"),
        "estoque_atual": Decimal("110.0000"),
        "ibscbs_cst": "200",
        "ibscbs_cclasstrib": "200035",
        "ibscbs_pred": Decimal("60.0000"),
    },

    # --- ANEXO XV: Produtos Hortícolas, Frutas e Ovos (Redução 100% / Alíquota Zero) ---
    {
        "cprod": "ANX15-001",
        "cean": "7891500150101",
        "xprod": "OVOS BRANCOS GRANDES CARTELA 12 UN",
        "ncm": "04072100",
        "ucom": "UN",
        "vuncom": Decimal("11.50"),
        "estoque_atual": Decimal("95.0000"),
        "ibscbs_cst": "200",
        "ibscbs_cclasstrib": "200003",
        "ibscbs_pred": Decimal("100.0000"),
    },
    {
        "cprod": "ANX15-002",
        "cean": "7891500150102",
        "xprod": "BANANA PRATA IN NATURA KG",
        "ncm": "08039000",
        "ucom": "KG",
        "vuncom": Decimal("6.90"),
        "estoque_atual": Decimal("85.0000"),
        "ibscbs_cst": "200",
        "ibscbs_cclasstrib": "200003",
        "ibscbs_pred": Decimal("100.0000"),
    },
    {
        "cprod": "ANX15-003",
        "cean": "7891500150103",
        "xprod": "TOMATE ITALIANO FRESCO KG",
        "ncm": "07020000",
        "ucom": "KG",
        "vuncom": Decimal("8.80"),
        "estoque_atual": Decimal("70.0000"),
        "ibscbs_cst": "200",
        "ibscbs_cclasstrib": "200003",
        "ibscbs_pred": Decimal("100.0000"),
    },
    {
        "cprod": "ANX15-004",
        "cean": "7891500150104",
        "xprod": "BATATA INGLESA LAVADA KG",
        "ncm": "07019000",
        "ucom": "KG",
        "vuncom": Decimal("5.90"),
        "estoque_atual": Decimal("120.0000"),
        "ibscbs_cst": "200",
        "ibscbs_cclasstrib": "200003",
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
