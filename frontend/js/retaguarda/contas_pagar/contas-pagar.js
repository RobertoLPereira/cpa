// ==========================================================================
// RETAGUARDA/CONTAS_PAGAR/CONTAS-PAGAR.JS - Gestão de Duplicatas de Compra
// ==========================================================================
import { formatarMoeda } from "../../state.js";

function getApiUrl() {
  const base = window.API_URL || "http://localhost:8000/api/v1";
  return `${base}/retaguarda/contas-pagar`;
}

export async function abrirContasPagar() {
  const container = document.getElementById("view-modulo-retaguarda");
  if (!container) return;

  container.innerHTML = `
    <div style="display:flex; justify-content:space-between; align-items:center; border-bottom:2px solid #cbd5e1; padding-bottom:10px; margin-bottom:12px;">
      <div>
        <h3 style="color:var(--cor-secundaria); font-size:18px; margin:0;">CONTAS A PAGAR (DUPLICATAS NF-e DE ENTRADA)</h3>
        <span style="font-size:11px; color:#475569;">Títulos importados automaticamente das notas fiscais de fornecedores</span>
      </div>
    </div>

    <div class="bevel-panel" style="padding:10px; margin-bottom:10px; background:#f8fafc; display:flex; gap:10px; align-items:flex-end; flex-wrap:wrap;">
      <div>
        <label style="display:block; font-size:11px; font-weight:bold;">Situação:</label>
        <select id="cp-filtro-status" onchange="window.retContasPagar.recarregar()" style="height:30px; border:1px inset #808080; background:#fff;">
          <option value="ABERTAS">Em Aberto</option>
          <option value="PAGAS">Pagas</option>
          <option value="TODOS">Todas</option>
        </select>
      </div>
      <div>
        <label style="display:block; font-size:11px; font-weight:bold;">Vencimento De:</label>
        <input id="cp-venc-ini" type="date" style="height:30px; border:1px inset #808080; padding:0 6px;" />
      </div>
      <div>
        <label style="display:block; font-size:11px; font-weight:bold;">Até:</label>
        <input id="cp-venc-fim" type="date" style="height:30px; border:1px inset #808080; padding:0 6px;" />
      </div>
      <button onclick="window.retContasPagar.recarregar()" class="btn-pdv" style="height:30px; padding:0 14px; font-weight:bold;">🔍 Filtrar</button>

      <div style="margin-left:auto; display:flex; gap:12px; font-size:12px;">
        <div class="bevel-panel" style="padding:5px 10px; background:#fef2f2; color:#991b1b;">Vencidas: <b id="cp-tot-vencidas">R$ 0,00</b></div>
        <div class="bevel-panel" style="padding:5px 10px; background:#fef9c3; color:#854d0e;">A Vencer: <b id="cp-tot-abertas">R$ 0,00</b></div>
        <div class="bevel-panel" style="padding:5px 10px; background:#dcfce7; color:#166534;">Pagas: <b id="cp-tot-pagas">R$ 0,00</b></div>
      </div>
    </div>

    <div style="border:2px inset #808080; max-height:calc(100vh - 260px); overflow-y:auto; background:#fff;">
      <table class="tabela-produtos">
        <thead>
          <tr>
            <th style="width:95px; text-align:center;">Vencimento</th>
            <th style="width:85px;">NF-e</th>
            <th style="width:75px; text-align:center;">Parcela</th>
            <th>Fornecedor</th>
            <th style="width:110px; text-align:right;">Valor (R$)</th>
            <th style="width:105px; text-align:center;">Status</th>
            <th style="width:120px; text-align:center;">Ação</th>
          </tr>
        </thead>
        <tbody id="tbody-contas-pagar"></tbody>
      </table>
    </div>
  `;

  await carregarListaContasPagar();
}

export async function carregarListaContasPagar() {
  const tbody = document.getElementById("tbody-contas-pagar");
  if (!tbody) return;

  const status = document.getElementById("cp-filtro-status")?.value || "ABERTAS";
  const ini = document.getElementById("cp-venc-ini")?.value || "";
  const fim = document.getElementById("cp-venc-fim")?.value || "";

  const params = new URLSearchParams({ status });
  if (ini) params.append("venc_inicio", ini);
  if (fim) params.append("venc_fim", fim);

  try {
    const resp = await fetch(`${getApiUrl()}?${params.toString()}`);
    const lista = await resp.json();
    if (!resp.ok) throw new Error(lista.detail || "Erro ao consultar títulos.");

    let totVenc = 0, totAber = 0, totPag = 0;
    lista.forEach((t) => {
      if (t.pago === 1) totPag += t.vdup;
      else if (t.vencida) totVenc += t.vdup;
      else totAber += t.vdup;
    });

    document.getElementById("cp-tot-vencidas").innerText = `R$ ${formatarMoeda(totVenc)}`;
    document.getElementById("cp-tot-abertas").innerText = `R$ ${formatarMoeda(totAber)}`;
    document.getElementById("cp-tot-pagas").innerText = `R$ ${formatarMoeda(totPag)}`;

    if (!lista.length) {
      tbody.innerHTML = `<tr><td colspan="7" style="text-align:center; padding:20px; color:#666;">Nenhuma duplicata encontrada para o filtro selecionado.</td></tr>`;
      return;
    }

    tbody.innerHTML = lista.map((t) => {
      const dtBr = t.dvenc ? t.dvenc.split("-").reverse().join("/") : "-";
      const badge = t.pago === 1
        ? `<span style="color:#16a34a; font-weight:bold;">✔ PAGA</span>`
        : t.vencida
        ? `<span style="background:#fee2e2; color:#991b1b; padding:2px 6px; border-radius:3px; font-weight:bold;">VENCIDA</span>`
        : `<span style="color:#d97706; font-weight:bold;">EM ABERTO</span>`;

      const btnAcao = t.pago === 1
        ? `<button onclick="window.retContasPagar.baixar('${t.id}', false)" class="btn-pdv" style="padding:2px 8px; color:#cc0000;">Estornar</button>`
        : `<button onclick="window.retContasPagar.baixar('${t.id}', true)" class="btn-pdv" style="padding:2px 8px; color:#006600; font-weight:bold;">Baixar</button>`;

      return `
        <tr style="${t.pago === 1 ? "opacity:0.7; background:#f8fafc;" : t.vencida ? "background:#fef2f2;" : ""}">
          <td style="text-align:center; font-weight:bold;">${dtBr}</td>
          <td>${t.nnf} / ${t.serie}</td>
          <td style="text-align:center;">${t.ndup}</td>
          <td>${t.fornecedor_nome}</td>
          <td style="text-align:right; font-weight:bold; color:#000080;">${formatarMoeda(t.vdup)}</td>
          <td style="text-align:center;">${badge}</td>
          <td style="text-align:center;">${btnAcao}</td>
        </tr>
      `;
    }).join("");
  } catch (e) {
    tbody.innerHTML = `<tr><td colspan="7" style="text-align:center; padding:16px; color:#cc0000;">${e.message}</td></tr>`;
  }
}

export async function baixarTituloContasPagar(dupId, pagar) {
  const msg = pagar ? "Confirmar o PAGAMENTO desta parcela?" : "Estornar o pagamento e voltar esta parcela para EM ABERTO?";
  if (!confirm(msg)) return;
  try {
    const resp = await fetch(`${getApiUrl()}/${dupId}/baixar?pagar=${pagar}`, { method: "POST" });
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.detail || "Falha ao atualizar parcela.");
    await carregarListaContasPagar();
  } catch (e) {
    alert("Erro: " + e.message);
  }
}

window.retContasPagar = {
  abrir: abrirContasPagar,
  recarregar: carregarListaContasPagar,
  baixar: baixarTituloContasPagar,
};
