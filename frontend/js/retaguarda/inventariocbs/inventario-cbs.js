// ==========================================================================
// RETAGUARDA/INVENTARIO_CBS/INVENTARIO-CBS.JS - Inventário Abertura CBS 2027
// ==========================================================================
import { formatarMoeda, getOperador } from "../../state.js";
import { abrirDetalheInventarioCbs, baixarCsvInventarioCbs, excluirPreviaInventarioCbs, fecharInventarioDefinitivo } from "./inventario-cbs-detalhe.js";

export function getApiInventarioCbs() {
  const base = window.API_URL || "http://localhost:8000/api/v1";
  return `${base}/retaguarda/inventario-cbs`;
}

export async function abrirInventarioCbs() {
  const container = document.getElementById("view-modulo-retaguarda");
  if (!container) return;

  container.innerHTML = `
    <div style="border-bottom:2px solid #cbd5e1; padding-bottom:10px; margin-bottom:12px;">
      <h3 style="color:var(--cor-secundaria); font-size:18px; margin:0;">INVENTÁRIO DE ESTOQUE & CRÉDITO PRESUMIDO CBS (LC 214/2025)</h3>
      <span style="font-size:11px; color:#475569;">Apuração do estoque de abertura (31/12/2026), memória de cálculo 5 anos (Decreto 13.194/2026) e Registro F150</span>
    </div>

    <div class="bevel-panel" style="padding:12px; margin-bottom:12px; background:#f8fafc;">
      <div style="display:grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap:10px; align-items:end;">
        <div>
          <label style="display:block; font-size:11px; font-weight:bold;">Data de Corte (Única):</label>
          <input id="inv-data" type="date" value="2026-12-31" style="width:100%; height:30px; padding:0 6px; border:1px inset #808080;" />
        </div>
        <div>
          <label style="display:block; font-size:11px; font-weight:bold;">Hipótese Legal (Art. 605):</label>
          <select id="inv-hipotese" style="width:100%; height:30px; border:1px inset #808080; background:#fff;">
            <option value="1">I - Regime Cumulativo (Lucro Presumido)</option>
            <option value="2">II - Monofásicos/ST Lista Fechada (Lucro Real)</option>
            <option value="3">III - Regime Misto (Vedação Parcial)</option>
          </select>
        </div>
        <div>
          <label style="display:block; font-size:11px; font-weight:bold;">Descrição do Inventário:</label>
          <input id="inv-desc" type="text" value="Inventário Estoque Abertura CBS 31/12/2026" style="width:100%; height:30px; padding:0 6px; border:1px inset #808080;" />
        </div>
        <div>
          <button onclick="window.retInventarioCbs.gerar()" class="btn-pdv" style="width:100%; height:32px; color:#006600; font-weight:bold;">
            📋 GERAR PRÉVIA DO INVENTÁRIO
          </button>
        </div>
      </div>
    </div>

    <div style="border:2px inset #808080; max-height:calc(100vh - 280px); overflow-y:auto; background:#fff;">
      <table class="tabela-produtos">
        <thead>
          <tr>
            <th style="width:95px; text-align:center;">Data Corte</th>
            <th>Descrição</th>
            <th style="width:115px; text-align:right;">Estoque Total</th>
            <th style="width:115px; text-align:right;">Base Elegível</th>
            <th style="width:115px; text-align:right;">Crédito CBS</th>
            <th style="width:110px; text-align:right;">Parcela (1/12)</th>
            <th style="width:110px; text-align:center;">Status</th>
            <th style="width:205px; text-align:center;">Ações</th>
          </tr>
        </thead>
        <tbody id="tbody-inventario-cbs"></tbody>
      </table>
    </div>
    <div id="modal-inventario-cbs-container"></div>
  `;

  await carregarListaInventarioCbs();
}

export async function carregarListaInventarioCbs() {
  const tbody = document.getElementById("tbody-inventario-cbs");
  if (!tbody) return;
  try {
    const resp = await fetch(getApiInventarioCbs());
    const lista = await resp.json();
    if (!resp.ok) throw new Error(lista.detail || "Erro ao listar inventários.");

    if (!lista.length) {
      tbody.innerHTML = `<tr><td colspan="8" style="text-align:center; padding:20px; color:#666;">Nenhum inventário gerado ainda.</td></tr>`;
      return;
    }

    tbody.innerHTML = lista.map((r) => {
      const dtBr = r.data_inventario ? r.data_inventario.split("-").reverse().join("/") : "-";
      const fechado = r.status === "FECHADO_DEFINITIVO";
      const badge = fechado
        ? `<span style="background:#dcfce7; color:#166534; padding:2px 6px; border-radius:3px; font-weight:bold;">CONGELADO</span>`
        : `<span style="background:#fef9c3; color:#854d0e; padding:2px 6px; border-radius:3px; font-weight:bold;">EM CONTAGEM</span>`;

      const btnFechar = fechado
        ? ""
        : `<button onclick="window.retInventarioCbs.fechar('${r.id}')" class="btn-pdv" style="padding:2px 6px; color:#006600; font-weight:bold;">Fechar</button>`;      
      const btnExcluir = fechado
        ? ""
        : `<button onclick="window.retInventarioCbs.excluir('${r.id}')" class="btn-pdv" style="padding:2px 6px; color:#cc0000;">Excluir</button>`;
      return `
        <tr>
          <td style="text-align:center;"><b>${dtBr}</b></td>
          <td>${r.descricao}</td>
          <td style="text-align:right;">${formatarMoeda(r.valor_estoque_total)}</td>
          <td style="text-align:right;">${formatarMoeda(r.valor_base_elegivel)}</td>
          <td style="text-align:right; color:#000080; font-weight:bold;">${formatarMoeda(r.valor_credito_cbs)}</td>
          <td style="text-align:right; color:#16a34a; font-weight:bold;">${formatarMoeda(r.parcela_mensal_12x)}</td>
          <td style="text-align:center;">${badge}</td>
          <td style="text-align:center; white-space:nowrap;">
            <button onclick="window.retInventarioCbs.detalhar('${r.id}')" class="btn-pdv" style="padding:2px 6px;">Itens</button>
            <button onclick="window.retInventarioCbs.baixarCsv('${r.id}')" class="btn-pdv" style="padding:2px 6px; color:#0284c7;">CSV 5 Anos</button>
            ${btnFechar}${btnExcluir}
          </td>
        </tr>
      `;
    }).join("");
  } catch (e) {
    tbody.innerHTML = `<tr><td colspan="8" style="text-align:center; padding:16px; color:#cc0000;">${e.message}</td></tr>`;
  }
}

export async function gerarPreviaInventarioCbs() {
  const payload = {
    data_inventario: document.getElementById("inv-data").value || "2026-12-31",
    hipotese_legal: document.getElementById("inv-hipotese").value || "1",
    descricao: document.getElementById("inv-desc").value.trim() || "Inventário Estoque Abertura CBS",
    responsavel_contagem: getOperador()?.nome || "RETAGUARDA",
  };
  try {
    const resp = await fetch(getApiInventarioCbs(), {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.detail || "Erro ao gerar inventário.");
    alert(data.mensagem);
    await carregarListaInventarioCbs();
  } catch (e) {
    alert("Falha: " + e.message);
  }
}

window.retInventarioCbs = {
  abrir: abrirInventarioCbs,
  gerar: gerarPreviaInventarioCbs,
  recarregar: carregarListaInventarioCbs,
  detalhar: abrirDetalheInventarioCbs,
  baixarCsv: baixarCsvInventarioCbs,
  fechar: fecharInventarioDefinitivo,
  excluir: excluirPreviaInventarioCbs,
};
