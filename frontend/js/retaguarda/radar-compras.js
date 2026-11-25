// ==========================================================================
// RETAGUARDA/RADAR-COMPRAS.JS - Radar de Reposição & Scorecard de Fornecedores
// ==========================================================================
const API_RADAR_BASE = "http://localhost:8000/radar";
let cacheReposicao = [];
let cacheScorecard = [];
let abaRadarAtual = "REPOSICAO";

function fmtBRL(val) {
  if (val === null || val === undefined || isNaN(val)) return "-";
  return Number(val).toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

export function abrirRadarCompras() {
  let modal = document.getElementById("modal-ret-radar-compras");
  if (!modal) {
    injetarModalRadar();
    modal = document.getElementById("modal-ret-radar-compras");
  }
  modal.style.display = "flex";
  carregarDadosRadar();
}

export function fecharRadarCompras() {
  const modal = document.getElementById("modal-ret-radar-compras");
  if (modal) modal.style.display = "none";
}

export function trocarAbaRadar(aba) {
  abaRadarAtual = aba;
  const btnRep = document.getElementById("rc-tab-rep");
  const btnSco = document.getElementById("rc-tab-sco");
  if (btnRep && btnSco) {
    btnRep.style.background = aba === "REPOSICAO" ? "#0284c7" : "#1e293b";
    btnSco.style.background = aba === "SCORECARD" ? "#0284c7" : "#1e293b";
  }
  document.getElementById("rc-sec-reposicao").style.display = aba === "REPOSICAO" ? "flex" : "none";
  document.getElementById("rc-sec-scorecard").style.display = aba === "SCORECARD" ? "flex" : "none";
}

function injetarModalRadar() {
  const html = `
  <div id="modal-ret-radar-compras" style="display:none;position:fixed;inset:0;background:rgba(2,6,23,0.88);z-index:9720;align-items:center;justify-content:center;font-family:sans-serif;">
    <div style="background:#0f172a;border:1px solid #334155;border-radius:10px;width:96%;max-width:1280px;max-height:92vh;display:flex;flex-direction:column;color:#f8fafc;box-shadow:0 20px 50px rgba(0,0,0,0.7);">
      
      <!-- Cabeçalho -->
      <div style="display:flex;justify-content:space-between;align-items:center;padding:16px 22px;border-bottom:1px solid #1e293b;">
        <div>
          <strong style="color:#38bdf8;font-size:17px;">INTELIGÊNCIA DE COMPRAS — RADAR DE REPOSIÇÃO & SCORECARD</strong>
          <div style="font-size:11px;color:#94a3b8;">Priorize pedidos por giro e margem líquida e avalie a confiabilidade logística/tributária dos fornecedores</div>
        </div>
        <button onclick="window.retRadarCompras.fechar()" style="background:#1e293b;border:1px solid #475569;color:#f8fafc;padding:6px 12px;border-radius:6px;cursor:pointer;font-weight:bold;">✕ Fechar</button>
      </div>

      <!-- Barra de Abas e Atualização -->
            <!-- Barra de Abas, Filtro de Fornecedor e Exportação -->
      <div style="display:flex;justify-content:space-between;align-items:center;padding:10px 22px;background:#090d16;border-bottom:1px solid #1e293b;flex-wrap:wrap;gap:10px;">
        <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap;">
          <button id="rc-tab-rep" onclick="window.retRadarCompras.aba('REPOSICAO')" style="padding:8px 14px;background:#0284c7;color:#fff;border:1px solid #334155;border-radius:6px;font-weight:bold;font-size:12px;cursor:pointer;">📦 Radar de Reposição</button>
          <button id="rc-tab-sco" onclick="window.retRadarCompras.aba('SCORECARD')" style="padding:8px 14px;background:#1e293b;color:#fff;border:1px solid #334155;border-radius:6px;font-weight:bold;font-size:12px;cursor:pointer;">🏆 Scorecard</button>
          <select id="rc-filtro-fornecedor" onchange="window.retRadarCompras.filtrarFornecedor()" style="padding:7px 10px;background:#1e293b;border:1px solid #475569;border-radius:6px;color:#fff;font-size:12px;max-width:260px;">
            <option value="TODOS">Todos os Fornecedores</option>
          </select>
        </div>
        <div style="display:flex;gap:8px;flex-wrap:wrap;">
          <button onclick="window.retRadarCompras.exportarCSV()" style="padding:7px 12px;background:#065f46;color:#6ee7b7;border:1px solid #059669;border-radius:6px;font-weight:bold;font-size:12px;cursor:pointer;">📥 Pedido CSV</button>
          <button onclick="window.retRadarCompras.exportarPDF()" style="padding:7px 12px;background:#1e293b;color:#38bdf8;border:1px solid #0284c7;border-radius:6px;font-weight:bold;font-size:12px;cursor:pointer;">📄 Pedido PDF</button>
          <button onclick="window.retRadarCompras.carregar()" style="padding:7px 14px;background:#334155;color:#fff;border:1px solid #475569;border-radius:6px;font-weight:bold;font-size:12px;cursor:pointer;">🔄 Recalcular</button>
        </div>
      </div>

      <!-- SEÇÃO 1: RADAR DE REPOSIÇÃO -->
      <div id="rc-sec-reposicao" style="display:flex;flex-direction:column;flex:1;overflow:hidden;">
        <div id="rc-cards-rep" style="display:grid;grid-template-columns:repeat(4,1fr);gap:10px;padding:12px 22px;"></div>
        <div style="margin:0 22px 16px 22px;overflow-y:auto;overflow-x:auto;flex:1;border:1px solid #1e293b;border-radius:6px;">
          <table style="width:100%;border-collapse:separate;border-spacing:0;font-size:12px;">
            <thead style="position:sticky;top:0;z-index:10;background:#1e293b;">
              <tr style="color:#38bdf8;text-align:left;">
                <th style="padding:9px;background:#1e293b;border-bottom:1px solid #334155;">Produto / EAN</th>
                <th style="padding:9px;background:#1e293b;border-bottom:1px solid #334155;">Último Fornecedor</th>
                <th style="padding:9px;background:#1e293b;border-bottom:1px solid #334155;text-align:right;">Estoque</th>
                <th style="padding:9px;background:#1e293b;border-bottom:1px solid #334155;text-align:right;">Vendas (30d)</th>
                <th style="padding:9px;background:#1e293b;border-bottom:1px solid #334155;text-align:center;">Cobertura</th>
                <th style="padding:9px;background:#1e293b;border-bottom:1px solid #334155;text-align:right;">Custo Líq.</th>
                <th style="padding:9px;background:#1e293b;border-bottom:1px solid #334155;text-align:center;">Margem</th>
                <th style="padding:9px;background:#1e293b;border-bottom:1px solid #334155;text-align:center;">Ação Sugerida</th>
              </tr>
            </thead>
            <tbody id="rc-tbody-rep"></tbody>
          </table>
        </div>
      </div>

      <!-- SEÇÃO 2: SCORECARD DE FORNECEDORES -->
      <div id="rc-sec-scorecard" style="display:none;flex-direction:column;flex:1;overflow:hidden;padding-top:12px;">
        <div style="margin:0 22px 16px 22px;overflow-y:auto;overflow-x:auto;flex:1;border:1px solid #1e293b;border-radius:6px;">
          <table style="width:100%;border-collapse:separate;border-spacing:0;font-size:12px;">
            <thead style="position:sticky;top:0;z-index:10;background:#1e293b;">
              <tr style="color:#38bdf8;text-align:left;">
                <th style="padding:9px;background:#1e293b;border-bottom:1px solid #334155;">Fornecedor / CNPJ</th>
                <th style="padding:9px;background:#1e293b;border-bottom:1px solid #334155;text-align:center;">Regime</th>
                <th style="padding:9px;background:#1e293b;border-bottom:1px solid #334155;text-align:center;">Notas / Itens</th>
                <th style="padding:9px;background:#1e293b;border-bottom:1px solid #334155;text-align:center;">Estabilidade Preço</th>
                <th style="padding:9px;background:#1e293b;border-bottom:1px solid #334155;text-align:right;">Frete Médio</th>
                <th style="padding:9px;background:#1e293b;border-bottom:1px solid #334155;text-align:right;">Repasse IBS/CBS</th>
                <th style="padding:9px;background:#1e293b;border-bottom:1px solid #334155;text-align:center;">Classificação</th>
              </tr>
            </thead>
            <tbody id="rc-tbody-sco"></tbody>
          </table>
        </div>
      </div>

    </div>
  </div>`;
  document.body.insertAdjacentHTML("beforeend", html);
}
export async function carregarDadosRadar() {
  const tbodyRep = document.getElementById("rc-tbody-rep");
  const tbodySco = document.getElementById("rc-tbody-sco");
  if (tbodyRep) tbodyRep.innerHTML = `<tr><td colspan="8" style="padding:18px;text-align:center;color:#94a3b8;">Cruzando estoque, giro e histórico de compras...</td></tr>`;

  try {
    const [respRep, respSco] = await Promise.all([
      fetch(`${API_RADAR_BASE}/reposicao`),
      fetch(`${API_RADAR_BASE}/scorecard-fornecedores`)
    ]);
    cacheReposicao = await respRep.json() || [];
    cacheScorecard = await respSco.json() || [];

    // Preenche o seletor de fornecedores dinamicamente
    const selForn = document.getElementById("rc-filtro-fornecedor");
    if (selForn) {
      const fornUnicos = [...new Set(cacheReposicao.map(i => i.nome_fornecedor).filter(Boolean))].sort();
      selForn.innerHTML = `<option value="TODOS">Todos os Fornecedores (${fornUnicos.length})</option>` +
        fornUnicos.map(f => `<option value="${f}">${f}</option>`).join("");
    }

    filtrarRadarPorFornecedor();
    renderizarScorecard(cacheScorecard);
  } catch (err) {
    if (tbodyRep) tbodyRep.innerHTML = `<tr><td colspan="8" style="padding:18px;text-align:center;color:#f87171;">Erro: ${err.message}</td></tr>`;
    if (tbodySco) tbodySco.innerHTML = `<tr><td colspan="7" style="padding:18px;text-align:center;color:#f87171;">Erro: ${err.message}</td></tr>`;
  }
}

export function filtrarRadarPorFornecedor() {
  const fornSel = document.getElementById("rc-filtro-fornecedor")?.value || "TODOS";
  const listaFiltrada = fornSel === "TODOS"
    ? cacheReposicao
    : cacheReposicao.filter(i => i.nome_fornecedor === fornSel);

  renderizarReposicao(listaFiltrada);
}

function renderizarReposicao(lista) {
  const cards = document.getElementById("rc-cards-rep");
  const tbody = document.getElementById("rc-tbody-rep");

  const urgentes = lista.filter(i => i.recomendacao === "COMPRAR_URGENTE").length;
  const renegociar = lista.filter(i => i.recomendacao === "RENEGOCIAR_MARGEM").length;
  const excesso = lista.filter(i => i.recomendacao === "EXCESSO_ESTOQUE").length;

  if (cards) {
    cards.innerHTML = `
      <div style="background:#1e293b;padding:10px;border-radius:6px;border-left:3px solid #38bdf8;">
        <div style="font-size:10px;color:#94a3b8;">COMPRAR URGENTE (BAIXO ESTOQUE)</div>
        <div style="font-size:16px;font-weight:bold;color:#38bdf8;">${urgentes} itens</div>
      </div>
      <div style="background:#1e293b;padding:10px;border-radius:6px;border-left:3px solid #f87171;">
        <div style="font-size:10px;color:#94a3b8;">RENEGOCIAR ANTES DE PEDIR</div>
        <div style="font-size:16px;font-weight:bold;color:#f87171;">${renegociar} itens</div>
      </div>
      <div style="background:#1e293b;padding:10px;border-radius:6px;border-left:3px solid #fbbf24;">
        <div style="font-size:10px;color:#94a3b8;">EXCESSO / ESTOQUE PARADO</div>
        <div style="font-size:16px;font-weight:bold;color:#fbbf24;">${excesso} itens</div>
      </div>
      <div style="background:#1e293b;padding:10px;border-radius:6px;border-left:3px solid #4ade80;">
        <div style="font-size:10px;color:#94a3b8;">ITENS MONITORADOS</div>
        <div style="font-size:16px;font-weight:bold;color:#4ade80;">${lista.length} itens</div>
      </div>
    `;
  }

  if (!tbody) return;
  tbody.innerHTML = lista.map(i => {
    const badges = {
      "COMPRAR_URGENTE": `<span style="background:#075985;color:#7dd3fc;padding:3px 7px;border-radius:4px;font-weight:bold;font-size:10px;white-space:nowrap;">COMPRAR AGORA</span>`,
      "RENEGOCIAR_MARGEM": `<span style="background:#7f1d1d;color:#fca5a5;padding:3px 7px;border-radius:4px;font-weight:bold;font-size:10px;white-space:nowrap;">RENEGOCIAR MARGEM</span>`,
      "EXCESSO_ESTOQUE": `<span style="background:#78350f;color:#fde68a;padding:3px 7px;border-radius:4px;font-weight:bold;font-size:10px;white-space:nowrap;">SEGURAR COMPRA</span>`,
      "NORMAL": `<span style="background:#1e293b;color:#94a3b8;padding:3px 7px;border-radius:4px;font-size:10px;white-space:nowrap;">ESTOQUE OK</span>`
    };
    const cobTexto = i.cobertura_dias !== null ? `${i.cobertura_dias} dias` : `${i.freq_compras}x comprado`;

    return `
      <tr style="border-bottom:1px solid #1e293b;">
        <td style="padding:8px;"><strong>${i.xprod}</strong><br><span style="font-size:10px;color:#94a3b8;">EAN: ${i.cean || "-"}</span></td>
        <td style="padding:8px;font-size:11px;">${i.nome_fornecedor || "-"}</td>
        <td style="padding:8px;text-align:right;font-weight:bold;">${Number(i.estoque_atual).toFixed(2)}</td>
        <td style="padding:8px;text-align:right;color:#38bdf8;">${Number(i.vendas_30d).toFixed(2)}</td>
        <td style="padding:8px;text-align:center;font-size:11px;">${cobTexto}</td>
        <td style="padding:8px;text-align:right;">R$ ${fmtBRL(i.custo_liquido_unit)}</td>
        <td style="padding:8px;text-align:center;font-weight:bold;color:${Number(i.margem_atual_perc) < 20 ? "#f87171" : "#4ade80"};">${Number(i.margem_atual_perc).toFixed(1)}%</td>
        <td style="padding:8px;text-align:center;">${badges[i.recomendacao] || i.recomendacao}</td>
      </tr>
    `;
  }).join("");
}

function renderizarScorecard(lista) {
  const tbody = document.getElementById("rc-tbody-sco");
  if (!tbody) return;

  tbody.innerHTML = lista.map(f => {
    const corNota = f.classificacao.startsWith("A") ? "#4ade80" : (f.classificacao.startsWith("B") ? "#fbbf24" : "#f87171");
    return `
      <tr style="border-bottom:1px solid #1e293b;">
        <td style="padding:8px;"><strong>${f.nome_fornecedor}</strong><br><span style="font-size:10px;color:#94a3b8;">CNPJ: ${f.cnpj_fornecedor}</span></td>
        <td style="padding:8px;text-align:center;">${String(f.crt_fornecedor) === "3" ? "Regime Normal" : "Simples Nac."}</td>
        <td style="padding:8px;text-align:center;">${f.total_notas} NFs / ${f.total_itens_comprados} itens</td>
        <td style="padding:8px;text-align:center;font-weight:bold;color:${corNota};">${f.indice_estabilidade_perc}% sem alerta</td>
        <td style="padding:8px;text-align:right;color:#fbbf24;">${f.peso_medio_frete_perc}%</td>
        <td style="padding:8px;text-align:right;color:#38bdf8;">${f.repasse_medio_iva_perc}%</td>
        <td style="padding:8px;text-align:center;font-weight:bold;color:${corNota};">${f.classificacao}</td>
      </tr>
    `;
  }).join("");
}

function _obterItensPedidoSugerido() {
  const fornSel = document.getElementById("rc-filtro-fornecedor")?.value || "TODOS";
  const base = fornSel === "TODOS"
    ? cacheReposicao
    : cacheReposicao.filter(i => i.nome_fornecedor === fornSel);

  let alvos = base.filter(i => i.recomendacao === "COMPRAR_URGENTE");
  if (alvos.length === 0) {
    alvos = base.filter(i => i.recomendacao !== "EXCESSO_ESTOQUE");
  }

  return alvos.map(i => {
    const estoque = Number(i.estoque_atual || 0);
    const vendas30d = Number(i.vendas_30d || 0);
    const qtdSugerida = vendas30d > estoque ? Math.ceil(vendas30d - estoque) : Math.max(5, Math.ceil(10 - estoque));
    const custoRef = Number(i.custo_liquido_unit || 0);
    return {
      fornecedor: i.nome_fornecedor || "FORNECEDOR NAO IDENTIFICADO",
      cprod: i.cprod || "-",
      cean: i.cean || "-",
      xprod: i.xprod || "",
      estoque_atual: estoque,
      qtd_sugerida: qtdSugerida,
      custo_unit: custoRef,
      total_estimado: qtdSugerida * custoRef,
      status: i.recomendacao
    };
  }).sort((a, b) => a.fornecedor.localeCompare(b.fornecedor));
}

export function exportarPedidoCSV() {
  const itens = _obterItensPedidoSugerido();
  if (itens.length === 0) {
    alert("Nenhum item elegível para gerar pedido de compra.");
    return;
  }

  const cabecalho = ["Fornecedor", "Codigo", "EAN", "Produto", "Estoque Atual", "Qtd Sugerida", "Custo Ref (R$)", "Total Estimado (R$)", "Prioridade"];
  const linhas = itens.map(i => [
    `"${i.fornecedor.replace(/"/g, '""')}"`,
    `"${i.cprod}"`,
    `"${i.cean}"`,
    `"${i.xprod.replace(/"/g, '""')}"`,
    i.estoque_atual.toFixed(2).replace(".", ","),
    i.qtd_sugerida,
    i.custo_unit.toFixed(2).replace(".", ","),
    i.total_estimado.toFixed(2).replace(".", ","),
    i.status
  ].join(";"));

  const csvConteudo = "\uFEFF" + [cabecalho.join(";"), ...linhas].join("\n");
  const blob = new Blob([csvConteudo], { type: "text/csv;charset=utf-8;" });
  const url = URL.createObjectURL(blob);

  const link = document.createElement("a");
  const dataStr = new Date().toISOString().split("T")[0];
  link.href = url;
  link.download = `pedido_compra_sugerido_${dataStr}.csv`;
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  URL.revokeObjectURL(url);
}

export function exportarPedidoPDF() {
  const itens = _obterItensPedidoSugerido();
  if (itens.length === 0) {
    alert("Nenhum item elegível para gerar pedido de compra.");
    return;
  }

  const dataEmissao = new Date().toLocaleString("pt-BR");
  let totalGeral = 0;

  const linhasHtml = itens.map(i => {
    totalGeral += i.total_estimado;
    return `
      <tr>
        <td>${i.fornecedor}</td>
        <td>${i.cprod}<br><small>${i.cean}</small></td>
        <td>${i.xprod}</td>
        <td style="text-align:right;">${i.estoque_atual.toFixed(2)}</td>
        <td style="text-align:right;font-weight:bold;">${i.qtd_sugerida}</td>
        <td style="text-align:right;">R$ ${fmtBRL(i.custo_unit)}</td>
        <td style="text-align:right;font-weight:bold;">R$ ${fmtBRL(i.total_estimado)}</td>
      </tr>
    `;
  }).join("");

  const win = window.open("", "_blank", "width=950,height=720");
  if (!win) return;
  win.document.write(`
    <html>
      <head>
        <title>Pedido de Compra Sugerido - OLDISI</title>
        <style>
          @page { size: A4 landscape; margin: 12mm; }
          body { font-family: Arial, sans-serif; font-size: 11px; color: #1e293b; }
          h2 { margin: 0 0 4px 0; color: #0f172a; }
          .meta { font-size: 11px; color: #475569; margin-bottom: 14px; }
          table { width: 100%; border-collapse: collapse; }
          th { background: #0f172a; color: #fff; padding: 7px; text-align: left; font-size: 11px; }
          td { border-bottom: 1px solid #cbd5e1; padding: 6px 7px; }
          .total { margin-top: 14px; text-align: right; font-size: 14px; font-weight: bold; }
        </style>
      </head>
      <body onload="window.print();">
        <h2>PEDIDO DE COMPRA SUGERIDO / COTAÇÃO DE REPOSIÇÃO</h2>
        <div class="meta">Empresa: OLDISI COMERCIO DE PRODUTOS ALIMENTICIOS LTDA (CNPJ: 03.540.677/0001-00) | Emissão: ${dataEmissao}</div>
        <table>
          <thead>
            <tr>
              <th>Fornecedor</th>
              <th>Cód / EAN</th>
              <th>Descrição do Produto</th>
              <th style="text-align:right;">Estoque</th>
              <th style="text-align:right;">Qtd. Pedida</th>
              <th style="text-align:right;">Últ. Custo Líq.</th>
              <th style="text-align:right;">Subtotal Est.</th>
            </tr>
          </thead>
          <tbody>${linhasHtml}</tbody>
        </table>
        <div class="total">Total Estimado do Pedido: R$ ${fmtBRL(totalGeral)}</div>
      </body>
    </html>
  `);
  win.document.close();
}

window.retRadarCompras = {
  abrir: abrirRadarCompras,
  fechar: fecharRadarCompras,
  aba: trocarAbaRadar,
  carregar: carregarDadosRadar,
  filtrarFornecedor: filtrarRadarPorFornecedor,
  exportarCSV: exportarPedidoCSV,
  exportarPDF: exportarPedidoPDF
};
