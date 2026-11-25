// ==========================================================================
// RETAGUARDA/POSICAO-CAIXA.JS - Monitoramento de Abertura, Vendas e Quebra
// ==========================================================================
const API_POSICAO = "http://localhost:8000/api/v1/caixa/retaguarda/posicao-caixas";
let ultimosCaixasPosicao = [];

function fmtBRL(val) {
  if (val === null || val === undefined) return "-";
  return Number(val).toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

export function imprimirCupomPosicao(idx) {
  const c = ultimosCaixasPosicao[idx];
  if (!c) return;
  const texto =
    "================================================\n" +
    "       COMPROVANTE DE FECHAMENTO DE CAIXA       \n" +
    "================================================\n" +
    `Caixa      : ${String(c.numero_caixa).padStart(2, "0")}\n` +
    `Operador   : ${c.operador}\n` +
    `Abertura   : ${c.data_abertura}\n` +
    `Fechamento : ${c.data_fechamento}\n` +
    "------------------------------------------------\n" +
    `Fundo Abertura      : R$ ${fmtBRL(c.valor_abertura).padStart(18, " ")}\n` +
    `(+) Suprimentos     : R$ ${fmtBRL(c.valor_suprimento).padStart(18, " ")}\n` +
    `(-) Sangrias        : R$ ${fmtBRL(c.valor_sangria).padStart(18, " ")}\n` +
    `(+) Vendas Liquidas : R$ ${fmtBRL(c.valor_vendas).padStart(18, " ")}\n` +
    "------------------------------------------------\n" +
    `TOTAL ESPERADO      : R$ ${fmtBRL(c.valor_esperado).padStart(18, " ")}\n` +
    `TOTAL INFORMADO     : R$ ${fmtBRL(c.valor_fechamento).padStart(18, " ")}\n` +
    `DIFERENCA APURADA   : R$ ${fmtBRL(c.diferenca).padStart(18, " ")}\n` +
    "------------------------------------------------\n" +
    `Detalhe: ${c.observacao || "-"}\n` +
    "================================================\n\n" +
    "Ass. Operador : ________________________________\n\n" +
    "Ass. Gerente  : ________________________________\n" +
    "================================================\n";

  const win = window.open("", "_blank", "width=380,height=620");
  if (!win) return;
  win.document.write(`
    <html>
      <head>
        <title>Cupom Fechamento Caixa ${String(c.numero_caixa).padStart(2, "0")}</title>
        <style>
          @page { margin: 4mm; size: 80mm auto; }
          body { font-family: 'Courier New', monospace; font-size: 11px; margin: 0; color: #000; }
          pre { white-space: pre-wrap; margin: 0; line-height: 1.35; }
        </style>
      </head>
      <body onload="window.print(); setTimeout(() => window.close(), 400);">
        <pre>${texto}</pre>
      </body>
    </html>
  `);
  win.document.close();
}

export function abrirPosicaoCaixa() {
  let modal = document.getElementById("modal-ret-posicao-caixa");
  if (!modal) {
    injetarModalPosicaoCaixa();
    modal = document.getElementById("modal-ret-posicao-caixa");
  }
  modal.style.display = "flex";
  carregarPosicaoCaixa();
}

export function fecharPosicaoCaixa() {
  const modal = document.getElementById("modal-ret-posicao-caixa");
  if (modal) modal.style.display = "none";
}

function injetarModalPosicaoCaixa() {
  const hoje = new Date().toISOString().split("T")[0];
  const html = `
  <div id="modal-ret-posicao-caixa" style="display:none;position:fixed;inset:0;background:rgba(2,6,23,0.88);z-index:9600;align-items:center;justify-content:center;font-family:sans-serif;">
    <div style="background:#0f172a;border:1px solid #334155;border-radius:10px;width:94%;max-width:1180px;max-height:90vh;display:flex;flex-direction:column;color:#f8fafc;box-shadow:0 20px 50px rgba(0,0,0,0.7);">
      
      <!-- Cabeçalho -->
      <div style="display:flex;justify-content:space-between;align-items:center;padding:16px 22px;border-bottom:1px solid #1e293b;">
        <div>
          <strong style="color:#38bdf8;font-size:17px;">POSIÇÃO DE CAIXA — ACOMPANHAMENTO DE TURNOS</strong>
          <div style="font-size:11px;color:#94a3b8;">Conferência de abertura, suprimentos, sangrias e fechamento às cegas</div>
        </div>
        <button onclick="window.retPosicaoCaixa.fechar()" style="background:#1e293b;border:1px solid #475569;color:#f8fafc;padding:6px 12px;border-radius:6px;cursor:pointer;font-weight:bold;">✕ Fechar</button>
      </div>

      <!-- Barra de Filtros -->
      <div style="display:flex;gap:12px;align-items:flex-end;padding:14px 22px;background:#090d16;border-bottom:1px solid #1e293b;flex-wrap:wrap;">
        <div>
          <label style="display:block;font-size:11px;color:#94a3b8;margin-bottom:4px;">Data do Movimento</label>
          <input id="pc-filtro-data" type="date" value="${hoje}" style="padding:7px 10px;background:#1e293b;border:1px solid #475569;border-radius:6px;color:#fff;font-size:12px;">
        </div>
        <div>
          <label style="display:block;font-size:11px;color:#94a3b8;margin-bottom:4px;">Status do Turno</label>
          <select id="pc-filtro-status" style="padding:7px 10px;background:#1e293b;border:1px solid #475569;border-radius:6px;color:#fff;font-size:12px;">
            <option value="TODOS">Todos os Caixas</option>
            <option value="ABERTO">Somente Abertos</option>
            <option value="FECHADO">Somente Fechados</option>
          </select>
        </div>
        <button onclick="window.retPosicaoCaixa.carregar()" style="padding:8px 16px;background:#0284c7;color:#fff;border:none;border-radius:6px;font-weight:bold;font-size:12px;cursor:pointer;">
          🔄 Atualizar Posição
        </button>
      </div>

      <!-- Cards de Resumo -->
      <div id="pc-cards-resumo" style="display:grid;grid-template-columns:repeat(5,1fr);gap:10px;padding:14px 22px;background:#0f172a;"></div>

      <!-- Tabela de Caixas -->
      <div style="padding:0 22px 20px 22px;overflow-y:auto;flex:1;">
        <table style="width:100%;border-collapse:collapse;font-size:12px;">
          <thead>
            <tr style="background:#1e293b;color:#38bdf8;text-align:left;">
              <th style="padding:9px;">Caixa</th>
              <th style="padding:9px;">Operador</th>
              <th style="padding:9px;">Abertura</th>
              <th style="padding:9px;">Fechamento</th>
              <th style="padding:9px;text-align:right;">Fundo Troco</th>
              <th style="padding:9px;text-align:right;">Vendas</th>
              <th style="padding:9px;text-align:right;">Suprim.</th>
              <th style="padding:9px;text-align:right;">Sangria</th>
              <th style="padding:9px;text-align:right;">Esperado</th>
              <th style="padding:9px;text-align:right;">Informado</th>
              <th style="padding:9px;text-align:right;">Diferença</th>
              <th style="padding:9px;text-align:center;">Status</th>
              <th style="padding:9px;text-align:center;">Cupom</th>
            </tr>
          </thead>
          <tbody id="pc-tbody"></tbody>
        </table>
      </div>
    </div>
  </div>`;
  document.body.insertAdjacentHTML("beforeend", html);
}

export async function carregarPosicaoCaixa() {
  const dataVal = document.getElementById("pc-filtro-data")?.value || "";
  const statusVal = document.getElementById("pc-filtro-status")?.value || "TODOS";
  const tbody = document.getElementById("pc-tbody");
  const cards = document.getElementById("pc-cards-resumo");

  if (tbody) tbody.innerHTML = `<tr><td colspan="13" style="padding:18px;text-align:center;color:#94a3b8;">Consultando turnos de caixa...</td></tr>`;

  try {
    const url = `${API_POSICAO}?data_filtro=${encodeURIComponent(dataVal)}&status_filtro=${encodeURIComponent(statusVal)}`;
    const resp = await fetch(url);
    const dados = await resp.json();
    if (!resp.ok) throw new Error(dados.detail || "Erro ao carregar posição.");

    ultimosCaixasPosicao = dados.caixas || [];
    const r = dados.resumo;
    const corDifGeral = r.total_diferenca < 0 ? "#f87171" : (r.total_diferenca > 0 ? "#4ade80" : "#38bdf8");

    cards.innerHTML = `
      <div style="background:#1e293b;padding:10px;border-radius:6px;border-left:3px solid #94a3b8;">
        <div style="font-size:10px;color:#94a3b8;">FUNDO DE ABERTURA</div>
        <div style="font-size:15px;font-weight:bold;">R$ ${fmtBRL(r.total_abertura)}</div>
      </div>
      <div style="background:#1e293b;padding:10px;border-radius:6px;border-left:3px solid #38bdf8;">
        <div style="font-size:10px;color:#94a3b8;">VENDAS LÍQUIDAS</div>
        <div style="font-size:15px;font-weight:bold;color:#38bdf8;">R$ ${fmtBRL(r.total_vendas)}</div>
      </div>
      <div style="background:#1e293b;padding:10px;border-radius:6px;border-left:3px solid #4ade80;">
        <div style="font-size:10px;color:#94a3b8;">(+) SUPRIMENTOS</div>
        <div style="font-size:15px;font-weight:bold;color:#4ade80;">R$ ${fmtBRL(r.total_suprimentos)}</div>
      </div>
      <div style="background:#1e293b;padding:10px;border-radius:6px;border-left:3px solid #fbbf24;">
        <div style="font-size:10px;color:#94a3b8;">(-) SANGRIAS</div>
        <div style="font-size:15px;font-weight:bold;color:#fbbf24;">R$ ${fmtBRL(r.total_sangrias)}</div>
      </div>
      <div style="background:#1e293b;padding:10px;border-radius:6px;border-left:3px solid ${corDifGeral};">
        <div style="font-size:10px;color:#94a3b8;">QUEBRA / DIFERENÇA</div>
        <div style="font-size:15px;font-weight:bold;color:${corDifGeral};">R$ ${fmtBRL(r.total_diferenca)}</div>
      </div>
    `;

    if (ultimosCaixasPosicao.length === 0) {
      tbody.innerHTML = `<tr><td colspan="13" style="padding:20px;text-align:center;color:#94a3b8;">Nenhum movimento de caixa encontrado para os filtros selecionados.</td></tr>`;
      return;
    }

    tbody.innerHTML = ultimosCaixasPosicao.map((c, idx) => {
      const badgeStatus = c.status === "ABERTO"
        ? `<span style="background:#065f46;color:#6ee7b7;padding:3px 8px;border-radius:4px;font-weight:bold;font-size:10px;">ABERTO</span>`
        : `<span style="background:#334155;color:#cbd5e1;padding:3px 8px;border-radius:4px;font-weight:bold;font-size:10px;">FECHADO</span>`;

      let difHtml = "-";
      if (c.diferenca !== null) {
        const cor = c.diferenca < 0 ? "#f87171" : (c.diferenca > 0 ? "#4ade80" : "#94a3b8");
        const sinal = c.diferenca > 0 ? "+" : "";
        difHtml = `<strong style="color:${cor};">${sinal}${fmtBRL(c.diferenca)}</strong>`;
      }

      return `
        <tr style="border-bottom:1px solid #1e293b;" title="${c.observacao}">
          <td style="padding:8px;font-weight:bold;color:#38bdf8;">Caixa ${String(c.numero_caixa).padStart(2, "0")}</td>
          <td style="padding:8px;">${c.operador}</td>
          <td style="padding:8px;font-size:11px;">${c.data_abertura}</td>
          <td style="padding:8px;font-size:11px;">${c.data_fechamento}</td>
          <td style="padding:8px;text-align:right;">${fmtBRL(c.valor_abertura)}</td>
          <td style="padding:8px;text-align:right;font-weight:bold;">${fmtBRL(c.valor_vendas)}</td>
          <td style="padding:8px;text-align:right;color:#4ade80;">${fmtBRL(c.valor_suprimento)}</td>
          <td style="padding:8px;text-align:right;color:#fbbf24;">${fmtBRL(c.valor_sangria)}</td>
          <td style="padding:8px;text-align:right;color:#94a3b8;">${fmtBRL(c.valor_esperado)}</td>
          <td style="padding:8px;text-align:right;font-weight:bold;">${fmtBRL(c.valor_fechamento)}</td>
          <td style="padding:8px;text-align:right;">${difHtml}</td>
          <td style="padding:8px;text-align:center;">${badgeStatus}</td>
          <td style="padding:8px;text-align:center;">
            ${c.status === "FECHADO"
              ? `<button onclick="window.retPosicaoCaixa.imprimir(${idx})" style="padding:4px 8px;background:#0284c7;color:#fff;border:none;border-radius:4px;cursor:pointer;font-size:11px;">🖨️ Cupom</button>`
              : `-`}
          </td>
        </tr>
      `;
    }).join("");
  } catch (err) {
    tbody.innerHTML = `<tr><td colspan="13" style="padding:18px;text-align:center;color:#f87171;">Erro: ${err.message}</td></tr>`;
  }
}

window.retPosicaoCaixa = {
  abrir: abrirPosicaoCaixa,
  fechar: fecharPosicaoCaixa,
  carregar: carregarPosicaoCaixa,
  imprimir: imprimirCupomPosicao
};
