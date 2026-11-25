// ==========================================================================
// RETAGUARDA/CRUD-CAIXA.JS - Manutenção Administrativa da Tabela Caixa
// ==========================================================================
const API_CRUD_CAIXA = "http://localhost:8000/api/v1/caixa/crud";

function fmtBRL(v) {
  if (v === null || v === undefined || v === "") return "-";
  return Number(v).toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

function toInputDateTime(isoStr) {
  if (!isoStr) return "";
  return String(isoStr).replace(" ", "T").substring(0, 16);
}

export function abrirCrudCaixa() {
  let modal = document.getElementById("modal-crud-caixa");
  if (!modal) {
    injetarModalCrudCaixa();
    modal = document.getElementById("modal-crud-caixa");
  }
  modal.style.display = "flex";
  listarRegistrosCaixa();
}

export function fecharCrudCaixa() {
  const modal = document.getElementById("modal-crud-caixa");
  if (modal) modal.style.display = "none";
}

function injetarModalCrudCaixa() {
  const html = `
  <div id="modal-crud-caixa" style="display:none;position:fixed;inset:0;background:rgba(2,6,23,0.88);z-index:9650;align-items:center;justify-content:center;font-family:sans-serif;">
    <div style="background:#0f172a;border:1px solid #334155;border-radius:10px;width:95%;max-width:1200px;max-height:90vh;display:flex;flex-direction:column;color:#f8fafc;box-shadow:0 20px 50px rgba(0,0,0,0.7);">
      
      <div style="display:flex;justify-content:space-between;align-items:center;padding:15px 22px;border-bottom:1px solid #1e293b;">
        <strong style="color:#38bdf8;font-size:16px;">MANUTENÇÃO DE TURNOS / CAIXAS (CRUD)</strong>
        <div style="display:flex;gap:10px;">
          <button onclick="window.crudCaixa.novo()" style="padding:7px 14px;background:#16a34a;color:#fff;border:none;border-radius:6px;font-weight:bold;font-size:12px;cursor:pointer;">+ Novo Registro</button>
          <button onclick="window.crudCaixa.fechar()" style="background:#1e293b;border:1px solid #475569;color:#f8fafc;padding:6px 12px;border-radius:6px;cursor:pointer;font-weight:bold;">✕ Fechar</button>
        </div>
      </div>

      <!-- Filtros -->
      <div style="display:flex;gap:10px;padding:12px 22px;background:#090d16;border-bottom:1px solid #1e293b;align-items:flex-end;flex-wrap:wrap;">
        <div>
          <label style="display:block;font-size:11px;color:#94a3b8;margin-bottom:3px;">Nº Caixa</label>
          <input id="cc-filtro-num" type="number" min="1" placeholder="Todos" style="width:90px;padding:6px 8px;background:#1e293b;border:1px solid #475569;border-radius:5px;color:#fff;font-size:12px;">
        </div>
        <div>
          <label style="display:block;font-size:11px;color:#94a3b8;margin-bottom:3px;">Status</label>
          <select id="cc-filtro-status" style="padding:6px 8px;background:#1e293b;border:1px solid #475569;border-radius:5px;color:#fff;font-size:12px;">
            <option value="TODOS">Todos</option>
            <option value="ABERTO">ABERTO</option>
            <option value="FECHADO">FECHADO</option>
          </select>
        </div>
        <div>
          <label style="display:block;font-size:11px;color:#94a3b8;margin-bottom:3px;">Data Início</label>
          <input id="cc-filtro-ini" type="date" style="padding:6px 8px;background:#1e293b;border:1px solid #475569;border-radius:5px;color:#fff;font-size:12px;">
        </div>
        <div>
          <label style="display:block;font-size:11px;color:#94a3b8;margin-bottom:3px;">Data Fim</label>
          <input id="cc-filtro-fim" type="date" style="padding:6px 8px;background:#1e293b;border:1px solid #475569;border-radius:5px;color:#fff;font-size:12px;">
        </div>
        <button onclick="window.crudCaixa.listar()" style="padding:7px 14px;background:#0284c7;color:#fff;border:none;border-radius:5px;font-weight:bold;font-size:12px;cursor:pointer;">🔍 Filtrar</button>
      </div>

      <!-- Formulário de Edição / Criação -->
      <div id="cc-form-box" style="display:none;padding:16px 22px;background:#1e293b;border-bottom:1px solid #334155;">
        <div style="display:flex;justify-content:space-between;margin-bottom:10px;">
          <strong id="cc-form-titulo" style="color:#fbbf24;font-size:13px;">Novo Registro de Caixa</strong>
          <button onclick="window.crudCaixa.cancelarForm()" style="background:none;border:none;color:#cbd5e1;cursor:pointer;">✕ Cancelar</button>
        </div>
        <input id="cc-id" type="hidden">
        <div style="display:grid;grid-template-columns:repeat(6,1fr);gap:10px;font-size:11px;">
          <div>
            <label>PDV ID</label>
            <input id="cc-pdv-id" type="number" value="1" style="width:100%;padding:6px;background:#0f172a;border:1px solid #475569;border-radius:4px;color:#fff;box-sizing:border-box;">
          </div>
          <div>
            <label>Nº Caixa *</label>
            <input id="cc-num-caixa" type="number" value="1" required style="width:100%;padding:6px;background:#0f172a;border:1px solid #475569;border-radius:4px;color:#fff;box-sizing:border-box;">
          </div>
          <div>
            <label>Usuário ID</label>
            <input id="cc-usuario-id" type="number" style="width:100%;padding:6px;background:#0f172a;border:1px solid #475569;border-radius:4px;color:#fff;box-sizing:border-box;">
          </div>
          <div>
            <label>Status</label>
            <select id="cc-status" style="width:100%;padding:6px;background:#0f172a;border:1px solid #475569;border-radius:4px;color:#fff;box-sizing:border-box;">
              <option value="ABERTO">ABERTO</option>
              <option value="FECHADO">FECHADO</option>
            </select>
          </div>
          <div>
            <label>Data Abertura</label>
            <input id="cc-dt-ab" type="datetime-local" style="width:100%;padding:6px;background:#0f172a;border:1px solid #475569;border-radius:4px;color:#fff;box-sizing:border-box;">
          </div>
          <div>
            <label>Data Fechamento</label>
            <input id="cc-dt-fech" type="datetime-local" style="width:100%;padding:6px;background:#0f172a;border:1px solid #475569;border-radius:4px;color:#fff;box-sizing:border-box;">
          </div>
          <div>
            <label>Vlr. Abertura</label>
            <input id="cc-v-ab" type="number" step="0.01" value="0.00" style="width:100%;padding:6px;background:#0f172a;border:1px solid #475569;border-radius:4px;color:#fff;box-sizing:border-box;">
          </div>
          <div>
            <label>Vlr. Suprimento</label>
            <input id="cc-v-sup" type="number" step="0.01" value="0.00" style="width:100%;padding:6px;background:#0f172a;border:1px solid #475569;border-radius:4px;color:#fff;box-sizing:border-box;">
          </div>
          <div>
            <label>Vlr. Sangria</label>
            <input id="cc-v-san" type="number" step="0.01" value="0.00" style="width:100%;padding:6px;background:#0f172a;border:1px solid #475569;border-radius:4px;color:#fff;box-sizing:border-box;">
          </div>
          <div>
            <label>Vlr. Fechamento</label>
            <input id="cc-v-fech" type="number" step="0.01" placeholder="Opcional" style="width:100%;padding:6px;background:#0f172a;border:1px solid #475569;border-radius:4px;color:#fff;box-sizing:border-box;">
          </div>
          <div>
            <label>Diferença</label>
            <input id="cc-diferenca" type="number" step="0.01" placeholder="Opcional" style="width:100%;padding:6px;background:#0f172a;border:1px solid #475569;border-radius:4px;color:#fff;box-sizing:border-box;">
          </div>
          <div>
            <label>Observação</label>
            <input id="cc-obs" type="text" maxlength="255" style="width:100%;padding:6px;background:#0f172a;border:1px solid #475569;border-radius:4px;color:#fff;box-sizing:border-box;">
          </div>
        </div>
        <div style="margin-top:12px;text-align:right;">
          <button onclick="window.crudCaixa.salvar()" style="padding:7px 18px;background:#0284c7;color:#fff;border:none;border-radius:5px;font-weight:bold;font-size:12px;cursor:pointer;">💾 Salvar Registro</button>
        </div>
      </div>

      <!-- Grade -->
      <div style="padding:14px 22px;overflow-y:auto;flex:1;">
        <table style="width:100%;border-collapse:collapse;font-size:12px;">
          <thead>
            <tr style="background:#1e293b;color:#38bdf8;text-align:left;">
              <th style="padding:8px;">ID</th>
              <th style="padding:8px;">Caixa</th>
              <th style="padding:8px;">Abertura</th>
              <th style="padding:8px;">Fechamento</th>
              <th style="padding:8px;text-align:right;">Abertura</th>
              <th style="padding:8px;text-align:right;">Suprim.</th>
              <th style="padding:8px;text-align:right;">Sangria</th>
              <th style="padding:8px;text-align:right;">Fecham.</th>
              <th style="padding:8px;text-align:right;">Diferença</th>
              <th style="padding:8px;text-align:center;">Status</th>
              <th style="padding:8px;text-align:center;">Ações</th>
            </tr>
          </thead>
          <tbody id="cc-tbody"></tbody>
        </table>
      </div>
    </div>
  </div>`;
  document.body.insertAdjacentHTML("beforeend", html);
}
export async function listarRegistrosCaixa() {
  const num = document.getElementById("cc-filtro-num")?.value || "";
  const st = document.getElementById("cc-filtro-status")?.value || "TODOS";
  const ini = document.getElementById("cc-filtro-ini")?.value || "";
  const fim = document.getElementById("cc-filtro-fim")?.value || "";

  const params = new URLSearchParams();
  if (num) params.append("numero_caixa", num);
  if (st) params.append("status", st);
  if (ini) params.append("data_inicio", ini);
  if (fim) params.append("data_fim", fim);

  const tbody = document.getElementById("cc-tbody");
  tbody.innerHTML = `<tr><td colspan="11" style="padding:16px;text-align:center;color:#94a3b8;">Carregando registros...</td></tr>`;

  try {
    const resp = await fetch(`${API_CRUD_CAIXA}?${params.toString()}`);
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.detail || "Erro ao listar.");

    if (!data.registros || data.registros.length === 0) {
      tbody.innerHTML = `<tr><td colspan="11" style="padding:18px;text-align:center;color:#94a3b8;">Nenhum registro encontrado.</td></tr>`;
      return;
    }

    tbody.innerHTML = data.registros.map(r => `
      <tr style="border-bottom:1px solid #1e293b;" title="${r.observacao || ""}">
        <td style="padding:7px;">#${r.id}</td>
        <td style="padding:7px;font-weight:bold;color:#38bdf8;">Caixa ${String(r.numero_caixa).padStart(2, "0")}</td>
        <td style="padding:7px;font-size:11px;">${(r.data_abertura || "").replace("T", " ").substring(0, 16)}</td>
        <td style="padding:7px;font-size:11px;">${r.data_fechamento ? String(r.data_fechamento).replace("T", " ").substring(0, 16) : "-"}</td>
        <td style="padding:7px;text-align:right;">${fmtBRL(r.valor_abertura)}</td>
        <td style="padding:7px;text-align:right;color:#4ade80;">${fmtBRL(r.valor_suprimento)}</td>
        <td style="padding:7px;text-align:right;color:#fbbf24;">${fmtBRL(r.valor_sangria)}</td>
        <td style="padding:7px;text-align:right;">${fmtBRL(r.valor_fechamento)}</td>
        <td style="padding:7px;text-align:right;">${fmtBRL(r.diferenca)}</td>
        <td style="padding:7px;text-align:center;">
          <span style="padding:2px 7px;border-radius:4px;font-size:10px;font-weight:bold;background:${r.status === "ABERTO" ? "#065f46" : "#334155"};color:${r.status === "ABERTO" ? "#6ee7b7" : "#cbd5e1"};">${r.status}</span>
        </td>
        <td style="padding:7px;text-align:center;">
          <button onclick="window.crudCaixa.editar(${r.id})" style="padding:4px 8px;background:#0284c7;color:#fff;border:none;border-radius:4px;cursor:pointer;font-size:11px;">Editar</button>
          <button onclick="window.crudCaixa.excluir(${r.id})" style="padding:4px 8px;background:#dc2626;color:#fff;border:none;border-radius:4px;cursor:pointer;font-size:11px;margin-left:4px;">Excluir</button>
        </td>
      </tr>
    `).join("");
  } catch (e) {
    tbody.innerHTML = `<tr><td colspan="11" style="padding:16px;text-align:center;color:#f87171;">${e.message}</td></tr>`;
  }
}

function novoRegistroCaixa() {
  document.getElementById("cc-form-titulo").innerText = "Novo Registro de Caixa";
  document.getElementById("cc-id").value = "";
  document.getElementById("cc-pdv-id").value = "1";
  document.getElementById("cc-num-caixa").value = "1";
  document.getElementById("cc-usuario-id").value = "";
  document.getElementById("cc-status").value = "ABERTO";
  document.getElementById("cc-dt-ab").value = toInputDateTime(new Date().toISOString());
  document.getElementById("cc-dt-fech").value = "";
  document.getElementById("cc-v-ab").value = "0.00";
  document.getElementById("cc-v-sup").value = "0.00";
  document.getElementById("cc-v-san").value = "0.00";
  document.getElementById("cc-v-fech").value = "";
  document.getElementById("cc-diferenca").value = "";
  document.getElementById("cc-obs").value = "";
  document.getElementById("cc-form-box").style.display = "block";
}

async function editarRegistroCaixa(id) {
  try {
    const resp = await fetch(`${API_CRUD_CAIXA}/${id}`);
    const r = await resp.json();
    if (!resp.ok) throw new Error(r.detail || "Registro não encontrado.");

    document.getElementById("cc-form-titulo").innerText = `Editando Registro #${r.id}`;
    document.getElementById("cc-id").value = r.id;
    document.getElementById("cc-pdv-id").value = r.pdv_id ?? 1;
    document.getElementById("cc-num-caixa").value = r.numero_caixa;
    document.getElementById("cc-usuario-id").value = r.usuario_id ?? "";
    document.getElementById("cc-status").value = r.status;
    document.getElementById("cc-dt-ab").value = toInputDateTime(r.data_abertura);
    document.getElementById("cc-dt-fech").value = toInputDateTime(r.data_fechamento);
    document.getElementById("cc-v-ab").value = r.valor_abertura ?? 0;
    document.getElementById("cc-v-sup").value = r.valor_suprimento ?? 0;
    document.getElementById("cc-v-san").value = r.valor_sangria ?? 0;
    document.getElementById("cc-v-fech").value = r.valor_fechamento ?? "";
    document.getElementById("cc-diferenca").value = r.diferenca ?? "";
    document.getElementById("cc-obs").value = r.observacao ?? "";
    document.getElementById("cc-form-box").style.display = "block";
  } catch (e) {
    alert(e.message);
  }
}

async function salvarRegistroCaixa() {
  const id = document.getElementById("cc-id").value;
  const vFechRaw = document.getElementById("cc-v-fech").value;
  const difRaw = document.getElementById("cc-diferenca").value;
  const usuaRaw = document.getElementById("cc-usuario-id").value;
  const dtFechRaw = document.getElementById("cc-dt-fech").value;

  const payload = {
    pdv_id: parseInt(document.getElementById("cc-pdv-id").value, 10) || 1,
    numero_caixa: parseInt(document.getElementById("cc-num-caixa").value, 10) || 1,
    usuario_id: usuaRaw ? parseInt(usuaRaw, 10) : null,
    status: document.getElementById("cc-status").value,
    data_abertura: document.getElementById("cc-dt-ab").value || null,
    data_fechamento: dtFechRaw || null,
    valor_abertura: parseFloat(document.getElementById("cc-v-ab").value) || 0,
    valor_suprimento: parseFloat(document.getElementById("cc-v-sup").value) || 0,
    valor_sangria: parseFloat(document.getElementById("cc-v-san").value) || 0,
    valor_fechamento: vFechRaw !== "" ? parseFloat(vFechRaw) : null,
    diferenca: difRaw !== "" ? parseFloat(difRaw) : null,
    observacao: document.getElementById("cc-obs").value.trim() || null
  };

  try {
    const url = id ? `${API_CRUD_CAIXA}/${id}` : API_CRUD_CAIXA;
    const method = id ? "PUT" : "POST";
    const resp = await fetch(url, {
      method,
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload)
    });
    const res = await resp.json();
    if (!resp.ok) throw new Error(res.detail || "Falha ao salvar.");

    document.getElementById("cc-form-box").style.display = "none";
    listarRegistrosCaixa();
  } catch (e) {
    alert("Erro: " + e.message);
  }
}

async function excluirRegistroCaixa(id) {
  if (!confirm(`Confirma a exclusão definitiva do registro de caixa #${id}?`)) return;
  try {
    const resp = await fetch(`${API_CRUD_CAIXA}/${id}`, { method: "DELETE" });
    const res = await resp.json();
    if (!resp.ok) throw new Error(res.detail || "Erro ao excluir.");
    listarRegistrosCaixa();
  } catch (e) {
    alert("Erro: " + e.message);
  }
}

window.crudCaixa = {
  abrir: abrirCrudCaixa,
  fechar: fecharCrudCaixa,
  listar: listarRegistrosCaixa,
  novo: novoRegistroCaixa,
  editar: editarRegistroCaixa,
  salvar: salvarRegistroCaixa,
  excluir: excluirRegistroCaixa,
  cancelarForm: () => { document.getElementById("cc-form-box").style.display = "none"; }
};
