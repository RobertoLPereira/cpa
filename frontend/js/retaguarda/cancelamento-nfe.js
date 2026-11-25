// ==========================================================================
// RETAGUARDA/CANCELAMENTO-NFE.JS - Cancelamento de NF-e/NFC-e (Evento 110111)
// ==========================================================================
const API_CAIXA = "http://localhost:8000/api/v1/caixa";
let notasAutorizadas = [];

function fmtBRL(v) {
  return Number(v || 0).toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

export function abrirCancelamentoNfe() {
  let modal = document.getElementById("modal-ret-cancelamento");
  if (!modal) {
    injetarModalCancelamento();
    modal = document.getElementById("modal-ret-cancelamento");
  }
  modal.style.display = "flex";
  carregarNotasParaCancelar();
}

export function fecharCancelamentoNfe() {
  const modal = document.getElementById("modal-ret-cancelamento");
  if (modal) modal.style.display = "none";
}

function injetarModalCancelamento() {
  const html = `
  <div id="modal-ret-cancelamento" style="display:none;position:fixed;inset:0;background:rgba(2,6,23,0.9);z-index:9680;align-items:center;justify-content:center;font-family:sans-serif;">
    <div style="background:#0f172a;border:1px solid #ef4444;border-radius:10px;width:94%;max-width:1120px;max-height:88vh;display:flex;flex-direction:column;color:#f8fafc;box-shadow:0 20px 50px rgba(0,0,0,0.75);">
      
      <div style="display:flex;justify-content:space-between;align-items:center;padding:15px 22px;border-bottom:1px solid #1e293b;">
        <div>
          <strong style="color:#f87171;font-size:16px;">🚫 CANCELAMENTO DE NF-e / NFC-e (EVENTO 110111 SEFAZ)</strong>
          <div style="font-size:11px;color:#94a3b8;">Selecione uma nota AUTORIZADA dentro do prazo legal (NFC-e: 30 min • NF-e: 24h) e informe a justificativa</div>
        </div>
        <button onclick="window.retCancelamento.fechar()" style="background:#1e293b;border:1px solid #475569;color:#f8fafc;padding:6px 12px;border-radius:6px;cursor:pointer;font-weight:bold;">✕ Fechar</button>
      </div>

      <!-- Filtro -->
      <div style="display:flex;gap:12px;padding:12px 22px;background:#090d16;border-bottom:1px solid #1e293b;align-items:flex-end;">
        <div>
          <label style="display:block;font-size:11px;color:#94a3b8;margin-bottom:3px;">Série (Opcional)</label>
          <input id="canc-filtro-serie" type="text" placeholder="Todas" style="width:100px;padding:6px 8px;background:#1e293b;border:1px solid #475569;border-radius:5px;color:#fff;font-size:12px;">
        </div>
        <button onclick="window.retCancelamento.listar()" style="padding:7px 15px;background:#0284c7;color:#fff;border:none;border-radius:5px;font-weight:bold;font-size:12px;cursor:pointer;">
          🔄 Atualizar Notas Autorizadas
        </button>
      </div>

      <!-- Tabela -->
      <div style="padding:14px 22px;overflow-y:auto;flex:1;">
        <table style="width:100%;border-collapse:collapse;font-size:12px;">
          <thead>
            <tr style="background:#1e293b;color:#38bdf8;text-align:left;">
              <th style="padding:8px;">Nº Nota</th>
              <th style="padding:8px;">Série</th>
              <th style="padding:8px;">Mod.</th>
              <th style="padding:8px;">Data/Hora</th>
              <th style="padding:8px;">Cliente</th>
              <th style="padding:8px;">Protocolo</th>
              <th style="padding:8px;text-align:right;">Valor</th>
              <th style="padding:8px;text-align:center;">Ação</th>
            </tr>
          </thead>
          <tbody id="canc-tbody"></tbody>
        </table>
      </div>
    </div>
  </div>`;
  document.body.insertAdjacentHTML("beforeend", html);
}

export async function carregarNotasParaCancelar() {
  const serie = (document.getElementById("canc-filtro-serie")?.value || "").trim();
  const tbody = document.getElementById("canc-tbody");
  tbody.innerHTML = `<tr><td colspan="8" style="padding:18px;text-align:center;color:#94a3b8;">Buscando notas autorizadas...</td></tr>`;

  try {
    const url = `${API_CAIXA}/notas-reimpressao?filtro=AUTORIZADAS${serie ? `&serie=${encodeURIComponent(serie)}` : ""}`;
    const resp = await fetch(url);
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.detail || "Erro ao buscar notas.");

    notasAutorizadas = data.notas || [];
    if (notasAutorizadas.length === 0) {
      tbody.innerHTML = `<tr><td colspan="8" style="padding:20px;text-align:center;color:#94a3b8;">Nenhuma nota AUTORIZADA encontrada.</td></tr>`;
      return;
    }

    tbody.innerHTML = notasAutorizadas.map((n, idx) => `
      <tr style="border-bottom:1px solid #1e293b;">
        <td style="padding:8px;font-weight:bold;color:#38bdf8;">${String(n.nnf).padStart(6, "0")}</td>
        <td style="padding:8px;">${n.serie}</td>
        <td style="padding:8px;">${n.modelo}</td>
        <td style="padding:8px;font-size:11px;">${String(n.dhemi || "").replace("T", " ").substring(0, 19)}</td>
        <td style="padding:8px;">${n.cliente_nome}</td>
        <td style="padding:8px;font-size:11px;color:#94a3b8;">${n.nprot || "-"}</td>
        <td style="padding:8px;text-align:right;font-weight:bold;">R$ ${fmtBRL(n.vnf)}</td>
        <td style="padding:8px;text-align:center;">
          <button onclick="window.retCancelamento.cancelar(${idx})" style="padding:5px 10px;background:#dc2626;color:#fff;border:none;border-radius:4px;cursor:pointer;font-weight:bold;font-size:11px;">
            🚫 Cancelar na SEFAZ
          </button>
        </td>
      </tr>
    `).join("");
  } catch (e) {
    tbody.innerHTML = `<tr><td colspan="8" style="padding:18px;text-align:center;color:#f87171;">${e.message}</td></tr>`;
  }
}

export async function executarCancelamentoNota(idx) {
  const n = notasAutorizadas[idx];
  if (!n) return;

  const just = prompt(
    `CANCELAMENTO DE ${n.modelo === "65" ? "NFC-e" : "NF-e"} Nº ${n.nnf} (Série ${n.serie})\n` +
    `Valor: R$ ${fmtBRL(n.vnf)}\n\n` +
    `Informe o motivo do cancelamento (mínimo 15 caracteres):`,
    "Erro de digitacao nos itens da venda ao consumidor"
  );
  if (just === null) return;

  if (just.trim().length < 15) {
    return alert("A justificativa precisa ter pelo menos 15 caracteres.");
  }

  if (!confirm(`Confirma o envio do Evento de Cancelamento (110111) da Nota Nº ${n.nnf} para a SEFAZ?`)) return;

  try {
    const resp = await fetch(`${API_CAIXA}/notas/${n.id}/cancelar`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ justificativa: just.trim() })
    });
    const res = await resp.json();
    if (!resp.ok) throw new Error(res.detail || "Falha ao cancelar nota.");

    alert(`${res.mensagem}\nProtocolo Cancelamento: ${res.nprot_cancelamento || "-"}`);
    carregarNotasParaCancelar();
  } catch (e) {
    alert("Erro no Cancelamento: " + e.message);
  }
}

window.retCancelamento = {
  abrir: abrirCancelamentoNfe,
  fechar: fecharCancelamentoNfe,
  listar: carregarNotasParaCancelar,
  cancelar: executarCancelamentoNota
};
