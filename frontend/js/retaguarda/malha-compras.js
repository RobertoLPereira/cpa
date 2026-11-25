// ==========================================================================
// RETAGUARDA/MALHA-COMPRAS.JS - Auditoria de Preços, Reforma Tributária e Compras
// ==========================================================================
const API_MALHA_BASE = "http://localhost:8000/malha";
let itensMalhaCache = [];
let itensMalhaFiltrados = [];

function fmtBRL(val) {
  if (val === null || val === undefined) return "-";
  return Number(val).toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

export function imprimirRelatorioMalha() {
  if (!itensMalhaFiltrados || itensMalhaFiltrados.length === 0) {
    alert("Nenhum item na lista atual para imprimir.");
    return;
  }

  const dataHoje = new Date().toLocaleString("pt-BR");
  let corpo =
    "================================================\n" +
    "   RELATORIO DE MALHA E REAJUSTE DE GONDOLA     \n" +
    "================================================\n" +
    `Emissao : ${dataHoje}\n` +
    `Itens   : ${itensMalhaFiltrados.length}\n` +
    "------------------------------------------------\n";

  itensMalhaFiltrados.forEach(i => {
    const inputEl = document.getElementById(`mc-preco-${i.historico_id}`);
    const precoFinal = inputEl ? Number(inputEl.value) : Number(i.preco_venda_sugerido);
    corpo +=
      `NF ${i.nnf} | ${i.xprod.substring(0, 34)}\n` +
      `EAN: ${i.cean || "-"} | Status: ${i.status_malha === "BLOQUEADO_MARGEM" ? "BLOQ" : "ALERTA"}\n` +
      `Custo Liq: R$ ${fmtBRL(i.custo_liquido_unit)} | Atual: R$ ${fmtBRL(i.preco_venda_atual)}\n` +
      `NOVO PRECO GONDOLA      : R$ ${fmtBRL(precoFinal)}\n` +
      "------------------------------------------------\n";
  });

  corpo +=
    "\nAss. Comprador/Gerente : _______________________\n" +
    "================================================\n";

  const win = window.open("", "_blank", "width=380,height=640");
  if (!win) return;
  win.document.write(`
    <html>
      <head>
        <title>Relatório Malha e Etiquetas</title>
        <style>
          @page { margin: 4mm; size: 80mm auto; }
          body { font-family: 'Courier New', monospace; font-size: 11px; margin: 0; color: #000; }
          pre { white-space: pre-wrap; margin: 0; line-height: 1.35; }
        </style>
      </head>
      <body onload="window.print(); setTimeout(() => window.close(), 400);">
        <pre>${corpo}</pre>
      </body>
    </html>
  `);
  win.document.close();
}

export function abrirMalhaCompras() {
  let modal = document.getElementById("modal-ret-malha-compras");
  if (!modal) {
    injetarModalMalhaCompras();
    modal = document.getElementById("modal-ret-malha-compras");
  }
  modal.style.display = "flex";
  carregarPendenciasMalha();
}

export function fecharMalhaCompras() {
  const modal = document.getElementById("modal-ret-malha-compras");
  if (modal) modal.style.display = "none";
}

function injetarModalMalhaCompras() {
  const html = `
  <div id="modal-ret-malha-compras" style="display:none;position:fixed;inset:0;background:rgba(2,6,23,0.88);z-index:9650;align-items:center;justify-content:center;font-family:sans-serif;">
    <div style="background:#0f172a;border:1px solid #334155;border-radius:10px;width:96%;max-width:1300px;max-height:92vh;display:flex;flex-direction:column;color:#f8fafc;box-shadow:0 20px 50px rgba(0,0,0,0.7);">
      
      <!-- Cabeçalho -->
      <div style="display:flex;justify-content:space-between;align-items:center;padding:16px 22px;border-bottom:1px solid #1e293b;">
        <div>
          <strong style="color:#38bdf8;font-size:17px;">MALHA DE ENTRADA — FORMAÇÃO DE PREÇO (REFORMA TRIBUTÁRIA) & COMPRAS</strong>
          <div style="font-size:11px;color:#94a3b8;">Edite o preço sugerido antes de aplicar, compare fornecedores ou imprima a lista de etiquetas (80mm)</div>
        </div>
        <button onclick="window.retMalhaCompras.fechar()" style="background:#1e293b;border:1px solid #475569;color:#f8fafc;padding:6px 12px;border-radius:6px;cursor:pointer;font-weight:bold;">✕ Fechar</button>
      </div>

      <!-- Barra de Filtros -->
      <div style="display:flex;gap:12px;align-items:flex-end;padding:12px 22px;background:#090d16;border-bottom:1px solid #1e293b;flex-wrap:wrap;">
        <div>
          <label style="display:block;font-size:11px;color:#94a3b8;margin-bottom:4px;">Status da Malha</label>
          <select id="mc-filtro-status" onchange="window.retMalhaCompras.filtrar()" style="padding:7px 10px;background:#1e293b;border:1px solid #475569;border-radius:6px;color:#fff;font-size:12px;">
            <option value="TODOS">Todos os Alertas e Bloqueios</option>
            <option value="BLOQUEADO_MARGEM">Somente Bloqueados (Margem Baixa)</option>
            <option value="ALERTA_CUSTO">Somente Alerta de Alta de Custo</option>
          </select>
        </div>
        <div style="flex:1;min-width:220px;">
          <label style="display:block;font-size:11px;color:#94a3b8;margin-bottom:4px;">Buscar Produto, EAN, Fornecedor ou NF</label>
          <input id="mc-filtro-busca" oninput="window.retMalhaCompras.filtrar()" type="text" placeholder="Digite para filtrar..." style="width:100%;padding:7px 10px;background:#1e293b;border:1px solid #475569;border-radius:6px;color:#fff;font-size:12px;">
        </div>
        <button onclick="window.retMalhaCompras.carregar()" style="padding:8px 14px;background:#0284c7;color:#fff;border:none;border-radius:6px;font-weight:bold;font-size:12px;cursor:pointer;">
          🔄 Atualizar Malha
        </button>
        <button onclick="window.retMalhaCompras.imprimir()" style="padding:8px 14px;background:#334155;border:1px solid #475569;color:#f8fafc;border-radius:6px;font-weight:bold;font-size:12px;cursor:pointer;">
          🖨️ Imprimir Etiquetas (80mm)
        </button>
      </div>

      <!-- Cards de Resumo do Impacto -->
      <div id="mc-cards-resumo" style="display:grid;grid-template-columns:repeat(4,1fr);gap:10px;padding:14px 22px;background:#0f172a;"></div>

            <!-- Tabela Principal -->
      <div style="margin:0 22px 16px 22px;overflow-y:auto;flex:1;border:1px solid #1e293b;border-radius:6px;">
        <table style="width:100%;border-collapse:separate;border-spacing:0;font-size:12px;overflow-x: auto;">
          <thead style="position:sticky;top:0;z-index:10;background:#1e293b;">
            <tr style="color:#38bdf8;text-align:left;">
              <th style="padding:10px 9px;background:#1e293b;border-bottom:1px solid #334155;">NF/Data</th>
              <th style="padding:10px 9px;background:#1e293b;border-bottom:1px solid #334155;">Produto / Fornecedor</th>
              <th style="padding:10px 9px;background:#1e293b;border-bottom:1px solid #334155;text-align:right;">Custo Bruto</th>
              <th style="padding:10px 9px;background:#1e293b;border-bottom:1px solid #334155;text-align:right;">Frete/Desp.</th>
              <th style="padding:10px 9px;background:#1e293b;border-bottom:1px solid #334155;text-align:right;">Créd. IBS/CBS</th>
              <th style="padding:10px 9px;background:#1e293b;border-bottom:1px solid #334155;text-align:right;">Custo Líq.</th>
              <th style="padding:10px 9px;background:#1e293b;border-bottom:1px solid #334155;text-align:right;">Gôndola Atual</th>
              <th style="padding:10px 9px;background:#1e293b;border-bottom:1px solid #334155;text-align:right;">Novo Preço (Editável)</th>
              <th style="padding:10px 9px;background:#1e293b;border-bottom:1px solid #334155;text-align:center;">Margem</th>
              <th style="padding:10px 9px;background:#1e293b;border-bottom:1px solid #334155;text-align:center;">Status</th>
              <th style="padding:10px 9px;background:#1e293b;border-bottom:1px solid #334155;text-align:center;">Decisão / Cotação</th>
            </tr>
          </thead>
          <tbody id="mc-tbody"></tbody>
        </table>
      </div>
      <!-- Painel Inferior: Comparativo Histórico de Fornecedores -->
      <div id="mc-painel-fornecedores" style="display:none;padding:14px 22px;background:#090d16;border-top:1px solid #334155;"></div>
    </div>
  </div>`;
  document.body.insertAdjacentHTML("beforeend", html);
}
export async function carregarPendenciasMalha() {
  const tbody = document.getElementById("mc-tbody");
  if (tbody) tbody.innerHTML = `<tr><td colspan="11" style="padding:18px;text-align:center;color:#94a3b8;">Analisando malha de preços e histórico de compras...</td></tr>`;

  try {
    const resp = await fetch(`${API_MALHA_BASE}/pendencias`);
    const dados = await resp.json();
    if (!resp.ok) throw new Error(dados.detail || "Erro ao carregar malha.");

    itensMalhaCache = dados || [];
    filtrarMalha();
  } catch (err) {
    if (tbody) tbody.innerHTML = `<tr><td colspan="11" style="padding:18px;text-align:center;color:#f87171;">Erro: ${err.message}</td></tr>`;
  }
}

export function filtrarMalha() {
  const statusFiltro = document.getElementById("mc-filtro-status")?.value || "TODOS";
  const termo = (document.getElementById("mc-filtro-busca")?.value || "").toLowerCase().trim();

  itensMalhaFiltrados = itensMalhaCache.filter(item => {
    const bateStatus = statusFiltro === "TODOS" || item.status_malha === statusFiltro;
    const texto = `${item.xprod} ${item.cprod} ${item.cean || ""} ${item.fornecedor} ${item.nnf}`.toLowerCase();
    return bateStatus && (!termo || texto.includes(termo));
  });

  atualizarCardsMalha(itensMalhaFiltrados);
  renderizarTabelaMalha(itensMalhaFiltrados);
}

function atualizarCardsMalha(lista) {
  const cards = document.getElementById("mc-cards-resumo");
  if (!cards) return;

  const bloqueados = lista.filter(i => i.status_malha === "BLOQUEADO_MARGEM").length;
  const alertas = lista.filter(i => i.status_malha === "ALERTA_CUSTO").length;
  const totalFrete = lista.reduce((acc, i) => acc + Number(i.frete_despesas_unit || 0), 0);
  const totalCredIva = lista.reduce((acc, i) => acc + Number(i.credito_iva_unit || 0), 0);

  cards.innerHTML = `
    <div style="background:#1e293b;padding:10px;border-radius:6px;border-left:3px solid #f87171;">
      <div style="font-size:10px;color:#94a3b8;">BLOQUEADOS (MARGEM BAIXA)</div>
      <div style="font-size:16px;font-weight:bold;color:#f87171;">${bloqueados} itens</div>
    </div>
    <div style="background:#1e293b;padding:10px;border-radius:6px;border-left:3px solid #fbbf24;">
      <div style="font-size:10px;color:#94a3b8;">ALERTAS DE ALTA DE CUSTO</div>
      <div style="font-size:16px;font-weight:bold;color:#fbbf24;">${alertas} itens</div>
    </div>
    <div style="background:#1e293b;padding:10px;border-radius:6px;border-left:3px solid #38bdf8;">
      <div style="font-size:10px;color:#94a3b8;">IMPACTO FRETE/DESP. (SOMA UNIT.)</div>
      <div style="font-size:16px;font-weight:bold;color:#38bdf8;">R$ ${fmtBRL(totalFrete)}</div>
    </div>
    <div style="background:#1e293b;padding:10px;border-radius:6px;border-left:3px solid #4ade80;">
      <div style="font-size:10px;color:#94a3b8;">CRÉDITO IBS/CBS RASTREADO (UNIT.)</div>
      <div style="font-size:16px;font-weight:bold;color:#4ade80;">R$ ${fmtBRL(totalCredIva)}</div>
    </div>
  `;
}

function renderizarTabelaMalha(lista) {
  const tbody = document.getElementById("mc-tbody");
  if (!tbody) return;

  if (lista.length === 0) {
    tbody.innerHTML = `<tr><td colspan="11" style="padding:20px;text-align:center;color:#94a3b8;">Nenhum item pendente na malha para os filtros selecionados.</td></tr>`;
    return;
  }

  tbody.innerHTML = lista.map(i => {
    const isBloq = i.status_malha === "BLOQUEADO_MARGEM";
    const badge = isBloq
      ? `<span style="background:#7f1d1d;color:#fca5a5;padding:3px 7px;border-radius:4px;font-weight:bold;font-size:10px;">BLOQUEADO</span>`
      : `<span style="background:#78350f;color:#fde68a;padding:3px 7px;border-radius:4px;font-weight:bold;font-size:10px;white-space:nowrap;display:inline-block;">ALERTA CUSTO</span>`;

    const dataCurta = (i.data_emissao || "").substring(0, 10);
    const valSugerido = Number(i.preco_venda_sugerido || 0).toFixed(2);

    return `
      <tr style="border-bottom:1px solid #1e293b;" title="${i.motivo_malha}">
        <td style="padding:8px;"><strong style="color:#38bdf8;">NF ${i.nnf}</strong><br><span style="font-size:10px;color:#94a3b8;">${dataCurta}</span></td>
        <td style="padding:8px;"><strong>${i.xprod}</strong><br><span style="font-size:10px;color:#94a3b8;">${i.fornecedor} | EAN: ${i.cean || "-"}</span></td>
        <td style="padding:8px;text-align:right;">${fmtBRL(i.custo_bruto_unit)}</td>
        <td style="padding:8px;text-align:right;color:#fbbf24;">${fmtBRL(i.frete_despesas_unit)}</td>
        <td style="padding:8px;text-align:right;color:#4ade80;">${fmtBRL(i.credito_iva_unit)}</td>
        <td style="padding:8px;text-align:right;font-weight:bold;">${fmtBRL(i.custo_liquido_unit)}</td>
        <td style="padding:8px;text-align:right;color:#94a3b8;">${fmtBRL(i.preco_venda_atual)}</td>
        <td style="padding:8px;text-align:right;">
          <input id="mc-preco-${i.historico_id}" type="number" step="0.01" value="${valSugerido}"
            style="width:82px;padding:4px 6px;background:#1e293b;border:1px solid #38bdf8;border-radius:4px;color:#38bdf8;font-weight:bold;text-align:right;font-size:12px;">
        </td>
        <td style="padding:8px;text-align:center;color:${isBloq ? "#f87171" : "#fbbf24"};font-weight:bold;">${Number(i.margem_atual_perc).toFixed(1)}%</td>
        <td style="padding:8px;text-align:center;">${badge}</td>
        <td style="padding:8px;text-align:center;white-space:nowrap;">
          <button onclick="window.retMalhaCompras.aprovar('${i.historico_id}', false)" title="Aplicar Preço Digitado no PDV" style="padding:4px 7px;background:#059669;color:#fff;border:none;border-radius:4px;cursor:pointer;font-size:11px;font-weight:bold;">✔ Reajustar</button>
          <button onclick="window.retMalhaCompras.aprovar('${i.historico_id}', true)" title="Manter Preço Atual" style="padding:4px 7px;background:#334155;color:#cbd5e1;border:none;border-radius:4px;cursor:pointer;font-size:11px;">Manter</button>
          <button onclick="window.retMalhaCompras.verFornecedores('${i.produto_id}', '${i.xprod.replace(/'/g, "")}')" title="Comparar Fornecedores" style="padding:4px 7px;background:#0284c7;color:#fff;border:none;border-radius:4px;cursor:pointer;font-size:11px;">📊 Cotação</button>
        </td>
      </tr>
    `;
  }).join("");
}

export async function aprovarItemMalha(historicoId, manterPrecoAtual) {
  let novoPreco = null;
  if (!manterPrecoAtual) {
    const inputEl = document.getElementById(`mc-preco-${historicoId}`);
    if (inputEl && inputEl.value) {
      novoPreco = parseFloat(inputEl.value);
      if (isNaN(novoPreco) || novoPreco <= 0) {
        alert("Informe um preço de venda válido maior que zero.");
        return;
      }
    }
  }

  try {
    const resp = await fetch(`${API_MALHA_BASE}/aprovar/${historicoId}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        manter_preco_atual: manterPrecoAtual,
        novo_preco_venda: novoPreco
      })
    });
    const dados = await resp.json();
    if (!resp.ok) throw new Error(dados.detail || "Erro ao liberar item.");
    carregarPendenciasMalha();
  } catch (err) {
    alert("Falha na operação: " + err.message);
  }
}

export async function verRankingFornecedores(produtoId, nomeProduto) {
  const painel = document.getElementById("mc-painel-fornecedores");
  if (!painel) return;
  painel.style.display = "block";
  painel.innerHTML = `<span style="color:#94a3b8;font-size:12px;">Buscando histórico de fornecedores para <strong>${nomeProduto}</strong>...</span>`;

  try {
    const resp = await fetch(`${API_MALHA_BASE}/fornecedores/${produtoId}`);
    const lista = await resp.json();
    if (!resp.ok) throw new Error(lista.detail || "Erro ao consultar fornecedores.");

    const linhas = lista.map((f, idx) => `
      <tr style="border-bottom:1px solid #1e293b;">
        <td style="padding:6px;font-weight:bold;color:${idx === 0 ? "#4ade80" : "#cbd5e1"};">${idx === 0 ? "🏆 Melhor Custo" : `#${idx + 1}`}</td>
        <td style="padding:6px;">${f.nome_fornecedor} <span style="color:#64748b;">(${f.cnpj_fornecedor})</span></td>
        <td style="padding:6px;">NF ${f.ultima_nfe} (${(f.data_ultima_compra || "").substring(0, 10)})</td>
        <td style="padding:6px;text-align:right;">R$ ${fmtBRL(f.custo_bruto_unit)}</td>
        <td style="padding:6px;text-align:right;color:#fbbf24;">R$ ${fmtBRL(f.frete_despesas_unit)}</td>
        <td style="padding:6px;text-align:right;color:#4ade80;">R$ ${fmtBRL(f.credito_iva_unit)}</td>
        <td style="padding:6px;text-align:right;font-weight:bold;color:#38bdf8;">R$ ${fmtBRL(f.custo_liquido_unit)}</td>
      </tr>
    `).join("");

    painel.innerHTML = `
      <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;">
        <strong style="color:#38bdf8;font-size:13px;">COMPARATIVO DE FORNECEDORES (ÚLTIMA COMPRA): ${nomeProduto}</strong>
        <button onclick="document.getElementById('mc-painel-fornecedores').style.display='none'" style="background:none;border:none;color:#94a3b8;cursor:pointer;font-size:12px;">✕ Fechar Cotação</button>
      </div>
      <table style="width:100%;border-collapse:collapse;font-size:11px;">
        <thead>
          <tr style="background:#1e293b;color:#94a3b8;text-align:left;">
            <th style="padding:6px;">Ranking</th>
            <th style="padding:6px;">Fornecedor</th>
            <th style="padding:6px;">Última NF</th>
            <th style="padding:6px;text-align:right;">Custo Bruto</th>
            <th style="padding:6px;text-align:right;">Frete/Desp.</th>
            <th style="padding:6px;text-align:right;">Créd. IBS/CBS</th>
            <th style="padding:6px;text-align:right;">Custo Líquido Real</th>
          </tr>
        </thead>
        <tbody>${linhas}</tbody>
      </table>
    `;
  } catch (err) {
    painel.innerHTML = `<span style="color:#f87171;font-size:12px;">Erro: ${err.message}</span>`;
  }
}

window.retMalhaCompras = {
abrir: abrirMalhaCompras,
fechar: fecharMalhaCompras,
carregar: carregarPendenciasMalha,
filtrar: filtrarMalha,
aprovar: aprovarItemMalha,
verFornecedores: verRankingFornecedores,
imprimir: imprimirRelatorioMalha
};