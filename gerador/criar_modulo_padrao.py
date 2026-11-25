import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[1]

TEMPLATE_SERVICE = '''from typing import Any, Dict, List
from sqlmodel import Session
from backend.models.model_unificado import agora_iso

class {PascalName}Service:
    def __init__(self, session: Session, usuario: str = "RETAGUARDA"):
        self.session = session
        self.usuario = usuario

    def listar(self, limit: int = 100) -> List[Dict[str, Any]]:
        # TODO: Implementar consulta SQLModel respeitando limit
        return []

    def processar(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        # TODO: Implementar regra de negocio usando self.session.flush() / self.session.commit()
        return {{"status": "OK", "atualizado_em": agora_iso()}}
'''

TEMPLATE_ROUTER = '''from typing import Any, Dict
from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session

from backend.apis.mysql.orm.database_unificado import get_session
from backend.service.{snake}_service import {PascalName}Service

router = APIRouter(prefix="/retaguarda/{kebab}", tags=["Retaguarda - {PascalName}"])

@router.get("")
def listar_{snake}(limit: int = 100, session: Session = Depends(get_session)):
    service = {PascalName}Service(session=session)
    return service.listar(limit=limit)

@router.post("")
def criar_{snake}(payload: Dict[str, Any], session: Session = Depends(get_session)):
    try:
        service = {PascalName}Service(session=session)
        return service.processar(payload)
    except ValueError as e:
        session.rollback()
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        session.rollback()
        raise HTTPException(status_code=500, detail=str(e))
'''

TEMPLATE_JS = '''// ==========================================================================
// RETAGUARDA/{UPPER_SNAKE}/{UPPER_KEBAB}.JS - Modulo {PascalName}
// ==========================================================================
import {{ getOperador }} from "../../state.js";

function getApiUrl() {{
  const base = window.API_URL || "http://localhost:8000/api/v1";
  return `${{base}}/retaguarda/{kebab}`;
}}

export async function abrir{PascalName}() {{
  const container = document.getElementById("view-modulo-retaguarda");
  if (!container) return;

  container.innerHTML = `
    <div style="display:flex; justify-content:space-between; align-items:center; border-bottom:2px solid #cbd5e1; padding-bottom:10px; margin-bottom:12px;">
      <div>
        <h3 style="color:var(--cor-secundaria); font-size:18px; margin:0;">{TITLE_UPPER}</h3>
        <span style="font-size:11px; color:#475569;">Gerenciamento de {PascalName}</span>
      </div>
      <button onclick="window.ret{PascalName}.recarregar()" class="btn-pdv" style="padding:6px 14px; font-weight:bold;">🔄 Atualizar</button>
    </div>

    <div style="border:2px inset #808080; max-height:calc(100vh - 220px); overflow-y:auto; background:#fff;">
      <table class="tabela-produtos">
        <thead>
          <tr>
            <th>ID</th>
            <th>Descrição</th>
            <th style="width:120px; text-align:center;">Ações</th>
          </tr>
        </thead>
        <tbody id="tbody-{kebab}">
          <tr><td colspan="3" style="text-align:center; padding:20px;">Carregando registros...</td></tr>
        </tbody>
      </table>
    </div>
  `;

  await carregarLista{PascalName}();
}}

export async function carregarLista{PascalName}() {{
  const tbody = document.getElementById("tbody-{kebab}");
  if (!tbody) return;
  try {{
    const resp = await fetch(getApiUrl());
    const lista = await resp.json();
    if (!resp.ok) throw new Error(lista.detail || "Erro ao consultar.");

    if (!lista.length) {{
      tbody.innerHTML = `<tr><td colspan="3" style="text-align:center; padding:20px; color:#666;">Nenhum registro encontrado.</td></tr>`;
      return;
    }}
    tbody.innerHTML = lista.map((r) => `<tr><td>${{r.id || "-"}}</td><td>${{r.descricao || "-"}}</td><td></td></tr>`).join("");
  }} catch (e) {{
    tbody.innerHTML = `<tr><td colspan="3" style="text-align:center; padding:16px; color:#cc0000;">${{e.message}}</td></tr>`;
  }}
}}

window.ret{PascalName} = {{
  abrir: abrir{PascalName},
  recarregar: carregarLista{PascalName},
}};
'''

def gerar_modulo(nome_raw: str) -> None:
    snake = nome_raw.strip().lower().replace("-", "_")
    kebab = snake.replace("_", "-")
    pascal = "".join(p.capitalize() for p in snake.split("_"))

    ctx = {
        "snake": snake,
        "kebab": kebab,
        "PascalName": pascal,
        "UPPER_SNAKE": snake.upper(),
        "UPPER_KEBAB": kebab.upper(),
        "TITLE_UPPER": snake.replace("_", " ").upper(),
    }

    arquivos = [
        (BASE_DIR / f"backend/service/{snake}_service.py", TEMPLATE_SERVICE.format(**ctx)),
        (BASE_DIR / f"backend/apis/retaguarda/{snake}_router.py", TEMPLATE_ROUTER.format(**ctx)),
        (BASE_DIR / f"frontend/js/retaguarda/{snake}/{kebab}.js", TEMPLATE_JS.format(**ctx)),
    ]

    for caminho, conteudo in arquivos:
        if caminho.exists():
            print(f"[PULADO] Já existe: {caminho.relative_to(BASE_DIR)}")
            continue
        caminho.parent.mkdir(parents=True, exist_ok=True)
        caminho.write_text(conteudo, encoding="utf-8")
        print(f"[CRIADO] {caminho.relative_to(BASE_DIR)}")

    print("\n--- PLUGE NOS 3 PONTOS DE ENTRADA ---")
    print(f"1. backend/apis/main.py:\n   from backend.apis.retaguarda.{snake}_router import router as {snake}_router\n   app.include_router({snake}_router, prefix=\"/api/v1\")\n")
    print(f"2. frontend/js/main.js:\n   import \"./retaguarda/{snake}/{kebab}.js\";\n")
    print(f"3. frontend/menu-retaguarda.js (Menu):\n   {"label":\" • {pascal}\",acao: \"window.ret{pascal}.abrir()\",perfis:[\"SUPORTE\", \"CONTADOR\", \"FISCAL\"] },")
    print(f"3.1. frontend/auth_retaguarda.js :\n   <div onclick=\"window.ret{pascal}.abrir()\" style=\"cursor:pointer;text-decoration:underline;\">• {pascal}</div>")
    print(f"4. frontend/sw.js (Cache Offline PWA):\n   Adicione \"./js/retaguarda/{snake}/{kebab}.js\" na lista de assets do cache e incremente a versão do CACHE_NAME.")

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Uso: python gerador/criar_modulo_padrao.py <nome_do_modulo>")
        sys.exit(1)
    gerar_modulo(sys.argv[1])
