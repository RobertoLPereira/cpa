// ==========================================================================
// RETAGUARDA/MOVIMENTO-PERIODO.JS - Relatório Gerencial de Vendas no Período
// ==========================================================================
const API_MOVIMENTO = `${window.API_URL || `${window.location.origin}/api/v1`}/caixa/retaguarda/movimento-periodo`;

let ultimoMovimento = null;

function fmtBRL(v) {
  return Number(v || 0).toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

export function abrirMovimentoPeriodo() {
  let modal = document.getElementById("modal-ret-movimento");
  if (!modal) {
    injetarModalMovimento();
    modal = document.getElementById("modal-ret-movimento");
  }
  modal.style.display = "flex";
  consultarMovimentoPeriodo();
}

export function fecharMovimentoPeriodo() {
  const modal = document.getElementById("modal-ret-movimento");
  if (modal) modal.style.display = "none";
}

function injetarModalMovimento() {
  const hoje = new Date().toISOString().split("T")[0];
  const html = `
  <div id="modal-ret-movimento" style="display:none;position:fixed;inset:0;background:rgba(2,6,23,0.9);z-index:9698;align-items:center;justify-content:center;font-family:sans-serif;">
    <div style="background:#0f172a;border:1px solid #38bdf8;border-radius:10px;width:95%;max-width:1200px;max-height:90vh;display:flex;flex-direction:column;color:#f8fafc;box-shadow:0 20px 50px rgba(0,0,0,0.75);">
      
      <div style="display:flex;justify-content:space-between;align-items:center;padding:15px 22px;border-bottom:1px solid #1e293b;">
        <div>
          <strong style="color:#38bdf8;font-size:16px;">📊 RELATÓRIO DE MOVIMENTO NO PERÍODO</strong>
          <div style="font-size:11px;color:#94a3b8;">Faturamento consolidado, resumo por forma de pagamento, tributos IBS/CBS e exportação CSV</div>
        </div>
        <button onclick="window.retMovimento.fechar()" style="background:#1e293b;border:1px solid #475569;color:#f8fafc;padding:6px 12px;border-radius:6px;cursor:pointer;font-weight:bold;">✕ Fechar</button>
      </div>

      <!-- Filtros -->
      <div style="display:flex;gap:12px;padding:12px 22px;background:#090d16;border-bottom:1px solid #1e293b;align-items:flex-end;flex-wrap:wrap;">
        <div>
          <label style="display:block;font-size:11px;color:#94a3b8;margin-bottom:3px;">Data Início</label>
          <input id="mov-dt-ini" type="date" value="${hoje}" style="padding:6px 8px;background:#1e293b;border:1px solid #475569;border-radius:5px;color:#fff;font-size:12px;">
        </div>
        <div>
          <label style="display:block;font-size:11px;color:#94a3b8;margin-bottom:3px;">Data Fim</label>
          <input id="mov-dt-fim" type="date" value="${hoje}" style="padding:6px 8px;background:#1e293b;border:1px solid #475569;border-radius:5px;color:#fff;font-size:12px;">
        </div>
        <div>
          <label style="display:block;font-size:11px;color:#94a3b8;margin-bottom:3px;">Série (Opcional)</label>
          <input id="mov-serie" type="text" placeholder="Todas" style="width:85px;padding:6px 8px;background:#1e293b;border:1px solid #475569;border-radius:5px;color:#fff;font-size:12px;">
        </div>
        <div>
          <label style="display:block;font-size:11px;color:#94a3b8;margin-bottom:3px;">Situação</label>
          <select id="mov-status" style="padding:6px 8px;background:#1e293b;border:1px solid #475569;border-radius:5px;color:#fff;font-size:12px;">
            <option value="VALIDAS">Válidas (Autorizadas + Caderneta + Pendentes)</option>
            <option value="AUTORIZADAS">Somente Autorizadas SEFAZ</option>
            <option value="CANCELADAS">Somente Canceladas</option>
            <option value="TODAS">Todas (Incluindo Rejeitadas)</option>
          </select>
        </div>
        <button onclick="window.retMovimento.consultar()" style="padding:7px 14px;background:#0284c7;color:#fff;border:none;border-radius:5px;font-weight:bold;font-size:12px;cursor:pointer;">🔍 Gerar Relatório</button>
        <button onclick="window.retMovimento.exportarCSV()" style="padding:7px 14px;background:#16a34a;color:#fff;border:none;border-radius:5px;font-weight:bold;font-size:12px;cursor:pointer;">📥 Exportar CSV</button>
      </div>

      <!-- Cards de Resumo -->
      <div id="mov-cards" style="display:grid;grid-template-columns:repeat(5,1fr);gap:10px;padding:12px 22px;background:#0f172a;"></div>

      <!-- Resumo por Modalidade de Pagamento -->
      <div id="mov-pgtos-bar" style="padding:0 22px 10px 22px;display:flex;gap:10px;flex-wrap:wrap;font-size:11px;"></div>

      <!-- Grade Analítica -->
      <div style="padding:0 22px 18px 22px;overflow-y:auto;flex:1;">
        <table style="width:100%;border-collapse:collapse;font-size:12px;">
          <thead>
            <tr style="background:#1e293b;color:#38bdf8;text-align:left;">
              <th style="padding:8px;">Nº</th>
              <th style="padding:8px;">Série</th>
              <th style="padding:8px;">Mod.</th>
              <th style="padding:8px;">Data/Hora</th>
              <th style="padding:8px;">Cliente</th>
              <th style="padding:8px;text-align:right;">Produtos</th>
              <th style="padding:8px;text-align:right;">Desc.</th>
              <th style="padding:8px;text-align:right;">Total Nota</th>
              <th style="padding:8px;text-align:right;">IBS / CBS</th>
              <th style="padding:8px;text-align:center;">Status</th>
            </tr>
          </thead>
          <tbody id="mov-tbody"></tbody>
        </table>
      </div>
    </div>
  </div>`;
  document.body.insertAdjacentHTML("beforeend", html);
}
export async function consultarMovimentoPeriodo() {
  const ini = document.getElementById("mov-dt-ini")?.value || "";
  const fim = document.getElementById("mov-dt-fim")?.value || "";
  const serie = (document.getElementById("mov-serie")?.value || "").trim();
  const status = document.getElementById("mov-status")?.value || "VALIDAS";

  const tbody = document.getElementById("mov-tbody");
  const cards = document.getElementById("mov-cards");
  const pgtosBar = document.getElementById("mov-pgtos-bar");

  tbody.innerHTML = `<tr><td colspan="10" style="padding:18px;text-align:center;color:#94a3b8;">Processando movimento do período...</td></tr>`;

  try {
    const params = new URLSearchParams({ data_inicio: ini, data_fim: fim, status_filtro: status });
    if (serie) params.append("serie", serie);

    const resp = await fetch(`${API_MOVIMENTO}?${params.toString()}`);
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.detail || "Erro ao consultar movimento.");

    ultimoMovimento = data;
    const r = data.resumo;

    cards.innerHTML = `
      <div style="background:#1e293b;padding:10px;border-radius:6px;border-left:3px solid #94a3b8;">
        <div style="font-size:10px;color:#94a3b8;">DOCUMENTOS</div>
        <div style="font-size:15px;font-weight:bold;">${r.qtd_documentos}</div>
      </div>
      <div style="background:#1e293b;padding:10px;border-radius:6px;border-left:3px solid #38bdf8;">
        <div style="font-size:10px;color:#94a3b8;">TOTAL PRODUTOS</div>
        <div style="font-size:15px;font-weight:bold;color:#38bdf8;">R$ ${fmtBRL(r.total_bruto)}</div>
      </div>
      <div style="background:#1e293b;padding:10px;border-radius:6px;border-left:3px solid #fbbf24;">
        <div style="font-size:10px;color:#94a3b8;">DESCONTOS</div>
        <div style="font-size:15px;font-weight:bold;color:#fbbf24;">R$ ${fmtBRL(r.total_descontos)}</div>
      </div>
      <div style="background:#1e293b;padding:10px;border-radius:6px;border-left:3px solid #4ade80;">
        <div style="font-size:10px;color:#94a3b8;">FATURAMENTO LÍQUIDO</div>
        <div style="font-size:15px;font-weight:bold;color:#4ade80;">R$ ${fmtBRL(r.total_liquido)}</div>
      </div>
      <div style="background:#1e293b;padding:10px;border-radius:6px;border-left:3px solid #a78bfa;">
        <div style="font-size:10px;color:#94a3b8;">IBS + CBS (REFORMA)</div>
        <div style="font-size:14px;font-weight:bold;color:#c4b5fd;">R$ ${fmtBRL(r.total_ibs + r.total_cbs)}</div>
      </div>
    `;

    pgtosBar.innerHTML = (data.por_pagamento || []).map(p => `
      <div style="background:#1e293b;border:1px solid #334155;padding:5px 10px;border-radius:5px;">
        <span style="color:#94a3b8;">${p.descricao}:</span>
        <strong style="color:#38bdf8;">R$ ${fmtBRL(p.total)}</strong>
        <span style="color:#64748b;">(${p.qtd_docs})</span>
      </div>
    `).join("");

    if (!data.notas || data.notas.length === 0) {
      tbody.innerHTML = `<tr><td colspan="10" style="padding:20px;text-align:center;color:#94a3b8;">Nenhum documento encontrado no período selecionado.</td></tr>`;
      return;
    }

    tbody.innerHTML = data.notas.map(n => {
      const st = String(n.status_sefaz || "").toUpperCase();
      const corSt = st === "AUTORIZADA" ? "#4ade80" : (st === "CANCELADA" || st === "REJEITADA" ? "#f87171" : "#fbbf24");
      return `
        <tr style="border-bottom:1px solid #1e293b;">
          <td style="padding:7px;font-weight:bold;color:#38bdf8;">${String(n.nnf).padStart(6, "0")}</td>
          <td style="padding:7px;">${n.serie}</td>
          <td style="padding:7px;">${n.modelo}</td>
          <td style="padding:7px;font-size:11px;">${String(n.dhemi || "").replace("T", " ").substring(0, 16)}</td>
          <td style="padding:7px;">${n.cliente_nome}</td>
          <td style="padding:7px;text-align:right;">${fmtBRL(n.vprod)}</td>
          <td style="padding:7px;text-align:right;color:#fbbf24;">${fmtBRL(n.vdesc)}</td>
          <td style="padding:7px;text-align:right;font-weight:bold;">${fmtBRL(n.vnf)}</td>
          <td style="padding:7px;text-align:right;font-size:11px;color:#c4b5fd;">${fmtBRL(n.vibs + n.vcbs)}</td>
          <td style="padding:7px;text-align:center;font-weight:bold;font-size:10px;color:${corSt};">${st}</td>
        </tr>
      `;
    }).join("");
  } catch (err) {
    tbody.innerHTML = `<tr><td colspan="10" style="padding:18px;text-align:center;color:#f87171;">Erro: ${err.message}</td></tr>`;
  }
}

export function exportarMovimentoCSV() {
  if (!ultimoMovimento || !ultimoMovimento.notas || ultimoMovimento.notas.length === 0) {
    return alert("Gere um relatório com registros antes de exportar.");
  }

  const numBR = (v) => Number(v || 0).toFixed(2).replace(".", ",");
  const cabecalho = ["NUMERO", "SERIE", "MODELO", "DATA_HORA", "CLIENTE", "CPF_CNPJ", "VLR_PRODUTOS", "DESCONTO", "TOTAL_NOTA", "VLR_IBS", "VLR_CBS", "STATUS", "PROTOCOLO"];
  const linhas = [cabecalho.join(";")];

  ultimoMovimento.notas.forEach(n => {
    linhas.push([
      n.nnf,
      `"${n.serie}"`,
      `"${n.modelo}"`,
      `"${n.dhemi}"`,
      `"${n.cliente_nome}"`,
      `"${n.cliente_doc}"`,
      numBR(n.vprod),
      numBR(n.vdesc),
      numBR(n.vnf),
      numBR(n.vibs),
      numBR(n.vcbs),
      `"${n.status_sefaz}"`,
      `"${n.nprot}"`
    ].join(";"));
  });

  const blob = new Blob(["\uFEFF" + linhas.join("\n")], { type: "text/csv;charset=utf-8;" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `movimento_periodo_${ultimoMovimento.periodo.inicio}_a_${ultimoMovimento.periodo.fim}.csv`;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
}

window.retMovimento = {
  abrir: abrirMovimentoPeriodo,
  fechar: fecharMovimentoPeriodo,
  consultar: consultarMovimentoPeriodo,
  exportarCSV: exportarMovimentoCSV
};
