// ==========================================================================
// RETAGUARDA/CADERNETA-CONTADOR.JS - Fechamento Mensal Caderneta -> Contador
// ==========================================================================
const API_CADERNETA = `${window.API_URL || `${window.location.origin}/api/v1`}/caixa/retaguarda/caderneta-contador`;

let ultimoRelatorioCaderneta = null;

function fmtBRL(v) {
  return Number(v || 0).toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

export function abrirCadernetaContador() {
  let modal = document.getElementById("modal-caderneta-contador");
  if (!modal) {
    injetarModalCadernetaContador();
    modal = document.getElementById("modal-caderneta-contador");
  }
  modal.style.display = "flex";
  consultarCadernetaContador();
}

export function fecharCadernetaContador() {
  const modal = document.getElementById("modal-caderneta-contador");
  if (modal) modal.style.display = "none";
}

function injetarModalCadernetaContador() {
  const hoje = new Date();
  const primeiroDia = new Date(hoje.getFullYear(), hoje.getMonth(), 1).toISOString().split("T")[0];
  const ultimoDia = new Date(hoje.getFullYear(), hoje.getMonth() + 1, 0).toISOString().split("T")[0];

  const html = `
  <div id="modal-caderneta-contador" style="display:none;position:fixed;inset:0;background:rgba(2,6,23,0.88);z-index:9660;align-items:center;justify-content:center;font-family:sans-serif;">
    <div style="background:#0f172a;border:1px solid #334155;border-radius:10px;width:95%;max-width:1200px;max-height:90vh;display:flex;flex-direction:column;color:#f8fafc;box-shadow:0 20px 50px rgba(0,0,0,0.7);">
      
      <div style="display:flex;justify-content:space-between;align-items:center;padding:15px 22px;border-bottom:1px solid #1e293b;">
        <div>
          <strong style="color:#38bdf8;font-size:16px;">FECHAMENTO CADERNETA (FIADO) — EXPORTAÇÃO CONTADOR</strong>
          <div style="font-size:11px;color:#94a3b8;">Consolidação mensal de itens e tributos (ICMS / PIS / COFINS / IBS / CBS) por cliente</div>
        </div>
        <button onclick="window.retCaderneta.fechar()" style="background:#1e293b;border:1px solid #475569;color:#f8fafc;padding:6px 12px;border-radius:6px;cursor:pointer;font-weight:bold;">✕ Fechar</button>
      </div>

      <!-- Filtros e Exportação -->
      <div style="display:flex;gap:12px;padding:12px 22px;background:#090d16;border-bottom:1px solid #1e293b;align-items:flex-end;flex-wrap:wrap;">
        <div>
          <label style="display:block;font-size:11px;color:#94a3b8;margin-bottom:3px;">Data Início</label>
          <input id="cad-dt-ini" type="date" value="${primeiroDia}" style="padding:6px 8px;background:#1e293b;border:1px solid #475569;border-radius:5px;color:#fff;font-size:12px;">
        </div>
        <div>
          <label style="display:block;font-size:11px;color:#94a3b8;margin-bottom:3px;">Data Fim</label>
          <input id="cad-dt-fim" type="date" value="${ultimoDia}" style="padding:6px 8px;background:#1e293b;border:1px solid #475569;border-radius:5px;color:#fff;font-size:12px;">
        </div>
        <div>
          <label style="display:block;font-size:11px;color:#94a3b8;margin-bottom:3px;">CPF/CNPJ Cliente (Opcional)</label>
          <input id="cad-filtro-doc" type="text" placeholder="Somente números" style="width:150px;padding:6px 8px;background:#1e293b;border:1px solid #475569;border-radius:5px;color:#fff;font-size:12px;">
        </div>
        <button onclick="window.retCaderneta.consultar()" style="padding:7px 14px;background:#0284c7;color:#fff;border:none;border-radius:5px;font-weight:bold;font-size:12px;cursor:pointer;">🔍 Consolidar Período</button>
        <button onclick="window.retCaderneta.exportarCSV()" style="padding:7px 16px;background:#16a34a;color:#fff;border:none;border-radius:5px;font-weight:bold;font-size:12px;cursor:pointer;">📥 Exportar Planilha Contador (CSV)</button>
        <button onclick="window.retCaderneta.marcarFaturado()" style="padding:7px 16px;background:#7c3aed;color:#fff;border:none;border-radius:5px;font-weight:bold;font-size:12px;cursor:pointer;">
        ✔ Marcar como Faturado (Contador)
        </button>

      </div>

      <!-- Resumo Geral -->
      <div id="cad-resumo-bar" style="padding:10px 22px;background:#1e293b;display:flex;gap:24px;font-size:12px;border-bottom:1px solid #334155;"></div>

      <!-- Lista Agrupada por Cliente -->
      <div id="cad-conteudo" style="padding:16px 22px;overflow-y:auto;flex:1;"></div>
    </div>
  </div>`;
  document.body.insertAdjacentHTML("beforeend", html);
}
export async function consultarCadernetaContador() {
  const ini = document.getElementById("cad-dt-ini")?.value || "";
  const fim = document.getElementById("cad-dt-fim")?.value || "";
  const doc = (document.getElementById("cad-filtro-doc")?.value || "").replace(/\D/g, "");

  const cont = document.getElementById("cad-conteudo");
  const bar = document.getElementById("cad-resumo-bar");
  cont.innerHTML = `<div style="text-align:center;padding:24px;color:#94a3b8;">Consolidando vendas da caderneta...</div>`;

  try {
    const params = new URLSearchParams({ data_inicio: ini, data_fim: fim });
    if (doc) params.append("cliente_doc", doc);

    const resp = await fetch(`${API_CADERNETA}?${params.toString()}`);
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.detail || "Erro ao consultar caderneta.");

    ultimoRelatorioCaderneta = data;

    bar.innerHTML = `
      <div>Clientes no Período: <strong style="color:#38bdf8;">${data.total_clientes}</strong></div>
      <div>Valor Total a Faturar: <strong style="color:#4ade80;">R$ ${fmtBRL(data.total_geral)}</strong></div>
    `;

    if (!data.clientes || data.clientes.length === 0) {
      cont.innerHTML = `<div style="text-align:center;padding:24px;color:#94a3b8;">Nenhuma venda na caderneta encontrada para este período.</div>`;
      return;
    }

    cont.innerHTML = data.clientes.map(cli => `
      <div style="border:1px solid #334155;border-radius:8px;margin-bottom:16px;overflow:hidden;background:#090d16;">
        <div style="background:#1e293b;padding:10px 14px;display:flex;justify-content:space-between;align-items:center;">
          <div>
            <strong style="color:#38bdf8;font-size:13px;">${cli.cliente_nome}</strong>
            <span style="color:#94a3b8;font-size:11px;margin-left:8px;">CPF/CNPJ: ${cli.cliente_doc}</span>
          </div>
          <div style="font-size:12px;">
            <span style="color:#94a3b8;margin-right:12px;">IBS: R$ ${fmtBRL(cli.total_ibs)} | CBS: R$ ${fmtBRL(cli.total_cbs)}</span>
            <strong style="color:#4ade80;font-size:14px;">Total: R$ ${fmtBRL(cli.total_cliente)}</strong>
          </div>
        </div>
        <table style="width:100%;border-collapse:collapse;font-size:11px;">
          <thead>
            <tr style="background:#0f172a;color:#94a3b8;text-align:left;border-bottom:1px solid #1e293b;">
              <th style="padding:7px;">Cód.</th>
              <th style="padding:7px;">Produto</th>
              <th style="padding:7px;">NCM</th>
              <th style="padding:7px;">CFOP</th>
              <th style="padding:7px;">CST IBS/CBS</th>
              <th style="padding:7px;text-align:right;">Qtde</th>
              <th style="padding:7px;text-align:right;">Unit. Médio</th>
              <th style="padding:7px;text-align:right;">Total Item</th>
            </tr>
          </thead>
          <tbody>
            ${cli.itens.map(it => `
              <tr style="border-bottom:1px solid #1e293b;">
                <td style="padding:6px 7px;">${it.cprod}</td>
                <td style="padding:6px 7px;">${it.xprod}</td>
                <td style="padding:6px 7px;">${it.ncm}</td>
                <td style="padding:6px 7px;">${it.cfop}</td>
                <td style="padding:6px 7px;">${it.ibscbs_cst} / ${it.ibscbs_cclasstrib}</td>
                <td style="padding:6px 7px;text-align:right;">${Number(it.qtd_total).toFixed(3)} ${it.ucom}</td>
                <td style="padding:6px 7px;text-align:right;">${fmtBRL(it.valor_unit_medio)}</td>
                <td style="padding:6px 7px;text-align:right;font-weight:bold;">${fmtBRL(it.valor_total)}</td>
              </tr>
            `).join("")}
          </tbody>
        </table>
      </div>
    `).join("");
  } catch (err) {
    cont.innerHTML = `<div style="text-align:center;padding:24px;color:#f87171;">Erro: ${err.message}</div>`;
  }
}

export function exportarCadernetaCSV() {
  if (!ultimoRelatorioCaderneta || !ultimoRelatorioCaderneta.clientes || ultimoRelatorioCaderneta.clientes.length === 0) {
    return alert("Consulte um período com vendas na caderneta antes de exportar.");
  }

  const cabecalho = [
    "CPF_CNPJ_CLIENTE", "NOME_CLIENTE", "ENDERECO",
    "COD_PRODUTO", "EAN", "DESCRICAO_PRODUTO", "NCM", "CEST", "CFOP", "UNIDADE",
    "QUANTIDADE_TOTAL", "VALOR_UNIT_MEDIO", "VALOR_TOTAL_ITEM",
    "ICMS_CST", "ICMS_VALOR", "PIS_VALOR", "COFINS_VALOR",
    "IBSCBS_CST", "IBSCBS_CCLASSTRIB", "BASE_IBSCBS", "VALOR_IBS", "VALOR_CBS"
  ];

  const linhas = [cabecalho.join(";")];
  const numBR = (v) => Number(v || 0).toFixed(2).replace(".", ",");

  ultimoRelatorioCaderneta.clientes.forEach(cli => {
    cli.itens.forEach(it => {
      linhas.push([
        `"${cli.cliente_doc}"`,
        `"${cli.cliente_nome}"`,
        `"${cli.endereco}"`,
        `"${it.cprod}"`,
        `"${it.cean}"`,
        `"${it.xprod}"`,
        `"${it.ncm}"`,
        `"${it.cest}"`,
        `"${it.cfop}"`,
        `"${it.ucom}"`,
        Number(it.qtd_total || 0).toFixed(3).replace(".", ","),
        Number(it.valor_unit_medio || 0).toFixed(4).replace(".", ","),
        numBR(it.valor_total),
        `"${it.icms_cst}"`,
        numBR(it.icms_valor),
        numBR(it.pis_valor),
        numBR(it.cofins_valor),
        `"${it.ibscbs_cst}"`,
        `"${it.ibscbs_cclasstrib}"`,
        numBR(it.ibscbs_vbc),
        numBR(it.vibs),
        numBR(it.vcbs)
      ].join(";"));
    });
  });

  // BOM UTF-8 (\uFEFF) garante acentuação perfeita ao abrir direto no Excel
  const blob = new Blob(["\uFEFF" + linhas.join("\n")], { type: "text/csv;charset=utf-8;" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `caderneta_contador_${ultimoRelatorioCaderneta.periodo.inicio}_a_${ultimoRelatorioCaderneta.periodo.fim}.csv`;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
}
export async function marcarCadernetaComoFaturada() {
  if (!ultimoRelatorioCaderneta || !ultimoRelatorioCaderneta.clientes || ultimoRelatorioCaderneta.clientes.length === 0) {
    return alert("Consulte um período com vendas pendentes na caderneta antes de baixar.");
  }

  const ini = ultimoRelatorioCaderneta.periodo.inicio;
  const fim = ultimoRelatorioCaderneta.periodo.fim;
  const doc = (document.getElementById("cad-filtro-doc")?.value || "").replace(/\D/g, "");

  const numNfe = prompt(
    `Confirma que o contador já emitiu a NF-e consolidada para o período ${ini} a ${fim}?\n\n` +
    `(Opcional) Informe o número da NF-e emitida pelo contador para registro:`
  );
  if (numNfe === null) return;

  try {
    const resp = await fetch(`${API_CADERNETA}/baixar`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        data_inicio: ini,
        data_fim: fim,
        cliente_doc: doc || null,
        numero_nfe_contador: numNfe.trim() || null
      })
    });
    const res = await resp.json();
    if (!resp.ok) throw new Error(res.detail || "Falha ao baixar caderneta.");

    alert(res.mensagem);
    consultarCadernetaContador();
  } catch (err) {
    alert("Erro: " + err.message);
  }
}
window.retCaderneta = {
  abrir: abrirCadernetaContador,
  fechar: fecharCadernetaContador,
  consultar: consultarCadernetaContador,
  exportarCSV: exportarCadernetaCSV,
  marcarFaturado: marcarCadernetaComoFaturada
};
