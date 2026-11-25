import json
from pathlib import Path
from sqlmodel import Session
from backend.apis.mysql.orm.database_unificado import engine_sqlite
from backend.suporte.sincronizador_lc214 import sincronizar_e_carregar_regras_lc214

pasta_fontes = Path(r"D:\cpa\tipiIbpt")
with Session(engine_sqlite) as session:
    regras = sincronizar_e_carregar_regras_lc214(session, pasta_fontes)

destino = pasta_fontes / "regras_lc214.json"
with open(destino, "w", encoding="utf-8") as f:
    json.dump(regras, f, ensure_ascii=False, indent=2)

print(f"Exportadas {len(regras)} regras da LC 214/2025 para {destino}")
