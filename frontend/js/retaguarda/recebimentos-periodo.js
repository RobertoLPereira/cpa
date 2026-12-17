// ==========================================================================
// RETAGUARDA/RECEBIMENTOS-PERIODO.JS - Contas a Receber Caderneta & Histórico
// ==========================================================================
const API_CAIXA =  `${window.API_URL || `${window.location.origin}/api/v1`}`;

let saldosClientes = [];
let ultimosRecebimentos = [];

function fmtBRL(v) {
  return Number(v || 0).toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

export function abrirRecebimentosPeriodo() {
  let modal = document.getElementById("modal-ret-recebimentos");
  if (!modal) {
    injetarModalRecebimentos();
    modal = document.getElementById("modal-ret-recebimentos");
  }
  modal.style.display = "flex";
  alternarAbaRecebimentos("saldos");
}

export function fecharRecebimentosPeriodo() {
  const modal = document.getElementById("modal-ret-recebimentos");
  if (modal) modal.style.display = "none";
}

function injetarModalRecebimentos() {
  const hoje = new Date().toISOString().split("T")[0];
  const html = `
  <div id="modal-ret-recebimentos" style="display:none;position:fixed;inset:0;background:rgba(2,6,23,0.9);z-index:9699;align-items:center;justify-content:center;font-family:sans-serif;">
    <div style="background:#0f172a;border:1px solid #38bdf8;border-radius:10px;width:95%;max-width:1180px;max-height:90vh;display:flex;flex-direction:column;color:#f8fafc;box-shadow:0 20px 50px rgba(0,0,0,0.75);">
      
      <div style="display:flex;justify-content:space-between;align-items:center;padding:15px 22px;border-bottom:1px solid #1e293b;">
        <div>
          <strong style="color:#38bdf8;font-size:16px;">💵 RECEBIMENTOS DE CADERNETA & CONTAS A RECEBER</strong>
          <div style="font-size:11px;color:#94a3b8;">Controle de saldo devedor por cliente, baixa parcial/total com recibo 80mm e histórico por período</div>
        </div>
        <button onclick="window.retRecebimentos.fechar()" style="background:#1e293b;border:1px solid #475569;color:#f8fafc;padding:6px 12px;border-radius:6px;cursor:pointer;font-weight:bold;">✕ Fechar</button>
      </div>

      <!-- Abas -->
      <div style="display:flex;gap:10px;padding:10px 22px;background:#090d16;border-bottom:1px solid #1e293b;">
        <button id="rec-tab-saldos" onclick="window.retRecebimentos.aba('saldos')" style="padding:7px 14px;background:#0284c7;color:#fff;border:none;border-radius:5px;font-weight:bold;font-size:12px;cursor:pointer;">
          📋 Saldos em Aberto (Baixar Pagamento)
        </button>
        <button id="rec-tab-historico" onclick="window.retRecebimentos.aba('historico')" style="padding:7px 14px;background:#1e293b;color:#cbd5e1;border:1px solid #334155;border-radius:5px;font-weight:bold;font-size:12px;cursor:pointer;">
          📊 Relatório de Recebimentos no Período
        </button>
      </div>

      <!-- Painel 1: Saldos em Aberto -->
      <div id="rec-painel-saldos" style="padding:14px 22px;overflow-y:auto;flex:1;">
        <div style="margin-bottom:10px;display:flex;justify-content:space-between;align-items:center;">
          <span id="rec-resumo-devedor" style="font-size:13px;color:#fbbf24;font-weight:bold;"></span>
          <button onclick="window.retRecebimentos.carregarSaldos()" style="padding:6px 12px;background:#1e293b;border:1px solid #475569;color:#fff;border-radius:5px;cursor:pointer;font-size:12px;">🔄 Atualizar Saldos</button>
        </div>
        <table style="width:100%;border-collapse:collapse;font-size:12px;">
          <thead>
            <tr style="background:#1e293b;color:#38bdf8;text-align:left;">
              <th style="padding:8px;">Cliente</th>
              <th style="padding:8px;">CPF/CNPJ</th>
              <th style="padding:8px;">Última Compra</th>
              <th style="padding:8px;text-align:right;">Total Comprado</th>
              <th style="padding:8px;text-align:right;">Total Pago</th>
              <th style="padding:8px;text-align:right;">Saldo Devedor</th>
              <th style="padding:8px;text-align:center;">Ação</th>
            </tr>
          </thead>
          <tbody id="rec-tbody-saldos"></tbody>
        </table>
      </div>

      <!-- Painel 2: Histórico por Período -->
      <div id="rec-painel-historico" style="display:none;padding:14px 22px;overflow-y:auto;flex:1;">
        <div style="display:flex;gap:12px;margin-bottom:12px;align-items:flex-end;flex-wrap:wrap;">
          <div>
            <label style="display:block;font-size:11px;color:#94a3b8;margin-bottom:3px;">Data Início</label>
            <input id="rec-dt-ini" type="date" value="${hoje}" style="padding:6px 8px;background:#1e293b;border:1px solid #475569;border-radius:5px;color:#fff;font-size:12px;">
          </div>
          <div>
            <label style="display:block;font-size:11px;color:#94a3b8;margin-bottom:3px;">Data Fim</label>
            <input id="rec-dt-fim" type="date" value="${hoje}" style="padding:6px 8px;background:#1e293b;border:1px solid #475569;border-radius:5px;color:#fff;font-size:12px;">
          </div>
          <div>
            <label style="display:block;font-size:11px;color:#94a3b8;margin-bottom:3px;">Forma Pagamento</label>
            <select id="rec-forma" style="padding:6px 8px;background:#1e293b;border:1px solid #475569;border-radius:5px;color:#fff;font-size:12px;">
              <option value="TODAS">Todas as Formas</option>
              <option value="01">01 - Dinheiro</option>
              <option value="17">17 - PIX</option>
              <option value="03">03 - Cartão Crédito</option>
              <option value="04">04 - Cartão Débito</option>
            </select>
          </div>
          <button onclick="window.retRecebimentos.consultarHistorico()" style="padding:7px 14px;background:#0284c7;color:#fff;border:none;border-radius:5px;font-weight:bold;font-size:12px;cursor:pointer;">🔍 Consultar</button>
          <span id="rec-total-periodo" style="margin-left:auto;font-size:14px;font-weight:bold;color:#4ade80;"></span>
        </div>
        <table style="width:100%;border-collapse:collapse;font-size:12px;">
          <thead>
            <tr style="background:#1e293b;color:#38bdf8;text-align:left;">
              <th style="padding:8px;">Recibo #</th>
              <th style="padding:8px;">Data/Hora</th>
              <th style="padding:8px;">Cliente</th>
              <th style="padding:8px;">CPF/CNPJ</th>
              <th style="padding:8px;">Forma Pgto</th>
              <th style="padding:8px;text-align:right;">Valor Recebido</th>
              <th style="padding:8px;">Operador</th>
              <th style="padding:8px;text-align:center;">Comprovante</th>
            </tr>
          </thead>
          <tbody id="rec-tbody-historico"></tbody>
        </table>
      </div>
    </div>
  </div>`;
  document.body.insertAdjacentHTML("beforeend", html);
}
export function alternarAbaRecebimentos(aba) {
  const pSaldos = document.getElementById("rec-painel-saldos");
  const pHist = document.getElementById("rec-painel-historico");
  const bSaldos = document.getElementById("rec-tab-saldos");
  const bHist = document.getElementById("rec-tab-historico");

  if (aba === "saldos") {
    pSaldos.style.display = "block";
    pHist.style.display = "none";
    bSaldos.style.background = "#0284c7";
    bHist.style.background = "#1e293b";
    carregarSaldosCaderneta();
  } else {
    pSaldos.style.display = "none";
    pHist.style.display = "block";
    bHist.style.background = "#0284c7";
    bSaldos.style.background = "#1e293b";
    consultarRecebimentosPeriodo();
  }
}

export async function carregarSaldosCaderneta() {
  const tbody = document.getElementById("rec-tbody-saldos");
  tbody.innerHTML = `<tr><td colspan="7" style="padding:18px;text-align:center;color:#94a3b8;">Calculando saldos da caderneta...</td></tr>`;

  try {
    const resp = await fetch(`${API_CAIXA}/caixa/retaguarda/caderneta/caderneta-saldos`);
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.detail || "Erro ao consultar saldos.");

    saldosClientes = data.clientes || [];
    const totalAberto = saldosClientes.reduce((acc, c) => acc + Number(c.saldo_devedor || 0), 0);
    document.getElementById("rec-resumo-devedor").innerText = `Total Geral em Aberto na Caderneta: R$ ${fmtBRL(totalAberto)}`;

    if (saldosClientes.length === 0) {
      tbody.innerHTML = `<tr><td colspan="7" style="padding:20px;text-align:center;color:#94a3b8;">Nenhuma venda na caderneta registrada.</td></tr>`;
      return;
    }

    tbody.innerHTML = saldosClientes.map((c, idx) => `
      <tr style="border-bottom:1px solid #1e293b;">
        <td style="padding:8px;font-weight:bold;">${c.cliente_nome}</td>
        <td style="padding:8px;">${c.cliente_doc}</td>
        <td style="padding:8px;font-size:11px;">${String(c.ultima_compra || "").replace("T", " ").substring(0, 16)}</td>
        <td style="padding:8px;text-align:right;">${fmtBRL(c.total_comprado)}</td>
        <td style="padding:8px;text-align:right;color:#4ade80;">${fmtBRL(c.total_pago)}</td>
        <td style="padding:8px;text-align:right;font-weight:bold;color:${c.saldo_devedor > 0 ? "#fbbf24" : "#94a3b8"};">R$ ${fmtBRL(c.saldo_devedor)}</td>
        <td style="padding:8px;text-align:center;">
          ${c.saldo_devedor > 0
            ? `<button onclick="window.retRecebimentos.baixar(${idx})" style="padding:5px 10px;background:#16a34a;color:#fff;border:none;border-radius:4px;cursor:pointer;font-weight:bold;font-size:11px;">💰 Receber / Baixar</button>`
            : `<span style="color:#4ade80;font-size:11px;font-weight:bold;">✔ Quitado</span>`}
        </td>
      </tr>
    `).join("");
  } catch (e) {
    tbody.innerHTML = `<tr><td colspan="7" style="padding:18px;text-align:center;color:#f87171;">${e.message}</td></tr>`;
  }
}

export async function baixarPagamentoCaderneta(idx) {
  const c = saldosClientes[idx];
  if (!c) return;

  const valStr = prompt(
    `RECEBIMENTO DE CADERNETA — ${c.cliente_nome}\n` +
    `Saldo Devedor Atual: R$ ${fmtBRL(c.saldo_devedor)}\n\n` +
    `Informe o valor pago pelo cliente (use ponto ou vírgula):`,
    fmtBRL(c.saldo_devedor)
  );
  if (valStr === null) return;

  const valor = parseFloat(valStr.replace(/\./g, "").replace(",", "."));
  if (isNaN(valor) || valor <= 0) return alert("Valor inválido!");

  const fp = prompt(
    `Forma de Pagamento:\n01 = Dinheiro\n17 = PIX\n03 = Cartão Crédito\n04 = Cartão Débito`,
    "01"
  );
  if (fp === null) return;

  const opNome = document.getElementById("hdr-operador")?.innerText || "RETAGUARDA";

  try {
    const resp = await fetch(`${API_CAIXA}/caixa/retaguarda/caderneta/caderneta-receber`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        cliente_doc: c.cliente_doc,
        cliente_nome: c.cliente_nome,
        destinatario_id: c.destinatario_id,
        forma_pagamento: fp.trim().padStart(2, "0"),
        valor_recebido: valor,
        operador: opNome,
        terminal_id: "RETAGUARDA"
      })
    });
    const res = await resp.json();
    if (!resp.ok) throw new Error(res.detail || "Erro ao registrar recebimento.");

    alert(res.mensagem);
    imprimirReciboCaderneta({
      id: res.recibo.id,
      cliente_nome: c.cliente_nome,
      cliente_doc: c.cliente_doc,
      data_recebimento: new Date().toLocaleString("pt-BR"),
      forma_descricao: fp.trim(),
      valor_recebido: valor,
      saldo_restante: Math.max(0, c.saldo_devedor - valor),
      operador: opNome
    });
    carregarSaldosCaderneta();
  } catch (e) {
    alert("Erro: " + e.message);
  }
}

export async function consultarRecebimentosPeriodo() {
  const ini = document.getElementById("rec-dt-ini")?.value || "";
  const fim = document.getElementById("rec-dt-fim")?.value || "";
  const forma = document.getElementById("rec-forma")?.value || "TODAS";
  const tbody = document.getElementById("rec-tbody-historico");

  tbody.innerHTML = `<tr><td colspan="8" style="padding:18px;text-align:center;color:#94a3b8;">Consultando recebimentos...</td></tr>`;

  try {
    const params = new URLSearchParams({ data_inicio: ini, data_fim: fim, forma_pagamento: forma });
    const resp = await fetch(`${API_CAIXA}/caixa/retaguarda/caderneta/recebimentos-periodo?${params.toString()}`);
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.detail || "Erro na consulta.");

    ultimosRecebimentos = data.recebimentos || [];
    document.getElementById("rec-total-periodo").innerText = `Total Recebido no Período: R$ ${fmtBRL(data.total_recebido)}`;

    if (ultimosRecebimentos.length === 0) {
      tbody.innerHTML = `<tr><td colspan="8" style="padding:20px;text-align:center;color:#94a3b8;">Nenhum recebimento encontrado no período.</td></tr>`;
      return;
    }

    tbody.innerHTML = ultimosRecebimentos.map((r, idx) => `
      <tr style="border-bottom:1px solid #1e293b;">
        <td style="padding:8px;font-weight:bold;color:#38bdf8;">#${r.id}</td>
        <td style="padding:8px;font-size:11px;">${r.data_recebimento}</td>
        <td style="padding:8px;">${r.cliente_nome}</td>
        <td style="padding:8px;">${r.cliente_doc}</td>
        <td style="padding:8px;">${r.forma_descricao}</td>
        <td style="padding:8px;text-align:right;font-weight:bold;color:#4ade80;">R$ ${fmtBRL(r.valor_recebido)}</td>
        <td style="padding:8px;">${r.operador}</td>
        <td style="padding:8px;text-align:center;">
          <button onclick="window.retRecebimentos.reimprimir(${idx})" style="padding:4px 8px;background:#0284c7;color:#fff;border:none;border-radius:4px;cursor:pointer;font-size:11px;">🖨️ Recibo</button>
        </td>
      </tr>
    `).join("");
  } catch (e) {
    tbody.innerHTML = `<tr><td colspan="8" style="padding:18px;text-align:center;color:#f87171;">${e.message}</td></tr>`;
  }
}

export function imprimirReciboCaderneta(r) {
  const texto =
    "================================================\n" +
    "         RECIBO DE PAGAMENTO - CADERNETA        \n" +
    "================================================\n" +
    `Recibo Nº   : ${String(r.id).padStart(6, "0")}\n` +
    `Data/Hora   : ${r.data_recebimento}\n` +
    `Cliente     : ${r.cliente_nome}\n` +
    `CPF/CNPJ    : ${r.cliente_doc}\n` +
    "------------------------------------------------\n" +
    `Modalidade  : ${r.forma_descricao}\n` +
    `VALOR PAGO  : R$ ${fmtBRL(r.valor_recebido)}\n` +
    (r.saldo_restante !== undefined ? `SALDO REST. : R$ ${fmtBRL(r.saldo_restante)}\n` : "") +
    "------------------------------------------------\n" +
    `Recebido por: ${r.operador}\n\n` +
    "Assinatura  : __________________________________\n" +
    "================================================\n";

  const win = window.open("", "_blank", "width=380,height=540");
  if (!win) return;
  win.document.write(`
    <html><head><title>Recibo #${r.id}</title>
    <style>@page{margin:4mm;size:80mm auto;}body{font-family:'Courier New',monospace;font-size:11px;margin:0;}pre{white-space:pre-wrap;}</style>
    </head><body onload="window.print();setTimeout(()=>window.close(),400);"><pre>${texto}</pre></body></html>
  `);
  win.document.close();
}

window.retRecebimentos = {
  abrir: abrirRecebimentosPeriodo,
  fechar: fecharRecebimentosPeriodo,
  aba: alternarAbaRecebimentos,
  carregarSaldos: carregarSaldosCaderneta,
  baixar: baixarPagamentoCaderneta,
  consultarHistorico: consultarRecebimentosPeriodo,
  reimprimir: (idx) => { if (ultimosRecebimentos[idx]) imprimirReciboCaderneta(ultimosRecebimentos[idx]); }
};
