// ==========================================================================
// RETAGUARDA/PACOTE-CONTADOR.JS - Fechamento Mensal & Exportação ZIP/PDF
// ==========================================================================
const API_PACOTE_CONT = "http://localhost:8000/api/v1/pacote-contador";
let cachePacoteContador = null;

function fmtBRL(val) {
  return Number(val || 0).toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

export function abrirPacoteContador() {
  let modal = document.getElementById("modal-ret-pacote-contador");
  if (!modal) {
    injetarModalPacoteContador();
    modal = document.getElementById("modal-ret-pacote-contador");
  }
  modal.style.display = "flex";
  carregarResumoContador();
}

export function fecharPacoteContador() {
  const modal = document.getElementById("modal-ret-pacote-contador");
  if (modal) modal.style.display = "none";
}

function injetarModalPacoteContador() {
  const mesAtual = new Date().toISOString().substring(0, 7);
  const html = `
  <div id="modal-ret-pacote-contador" style="display:none;position:fixed;inset:0;background:rgba(2,6,23,0.88);z-index:9820;align-items:center;justify-content:center;font-family:sans-serif;">
    <div style="background:#0f172a;border:1px solid #334155;border-radius:10px;width:96%;max-width:1300px;max-height:92vh;display:flex;flex-direction:column;color:#f8fafc;box-shadow:0 20px 50px rgba(0,0,0,0.7);">
      
      <!-- Cabeçalho -->
      <div style="display:flex;justify-content:space-between;align-items:center;padding:16px 22px;border-bottom:1px solid #1e293b;">
        <div>
          <strong style="color:#38bdf8;font-size:17px;">PACOTE FISCAL DO CONTADOR — FECHAMENTO MENSAL (LC 214/2025)</strong>
          <div style="font-size:11px;color:#94a3b8;">Segregação de Saídas por CST / cClassTrib / ST / Monofásico, Créditos IBS/CBS de Entrada e Exportação ZIP</div>
        </div>
        <button onclick="window.retPacoteContador.fechar()" style="background:#1e293b;border:1px solid #475569;color:#f8fafc;padding:6px 12px;border-radius:6px;cursor:pointer;font-weight:bold;">✕ Fechar</button>
      </div>

      <!-- Barra de Competência e Exportações -->
      <div style="display:flex;justify-content:space-between;align-items:flex-end;padding:12px 22px;background:#090d16;border-bottom:1px solid #1e293b;flex-wrap:wrap;gap:12px;">
        <div style="display:flex;gap:10px;align-items:flex-end;">
          <div>
            <label style="display:block;font-size:11px;color:#94a3b8;margin-bottom:4px;">Competência (Mês/Ano)</label>
            <input id="pc-ano-mes" type="month" value="${mesAtual}" onchange="window.retPacoteContador.carregar()" style="padding:6px 10px;background:#1e293b;border:1px solid #475569;border-radius:6px;color:#fff;font-size:12px;">
          </div>
          <button onclick="window.retPacoteContador.carregar()" style="padding:8px 14px;background:#0284c7;color:#fff;border:none;border-radius:6px;font-weight:bold;font-size:12px;cursor:pointer;">🔍 Gerar Prévia</button>
        </div>
        <div style="display:flex;gap:10px;flex-wrap:wrap;">
          <button onclick="window.retPacoteContador.imprimirPDF()" style="padding:8px 14px;background:#1e293b;color:#38bdf8;border:1px solid #0284c7;border-radius:6px;font-weight:bold;font-size:12px;cursor:pointer;">📄 Imprimir Relatório A4 (PDF)</button>
          <button onclick="window.retPacoteContador.baixarZip()" style="padding:8px 18px;background:#059669;color:#fff;border:none;border-radius:6px;font-weight:bold;font-size:12px;cursor:pointer;">📦 Baixar Pacote Contador (.ZIP)</button>
        </div>
      </div>

      <!-- Cards de Resumo -->
      <div id="pc-cards-resumo" style="display:grid;grid-template-columns:repeat(4,1fr);gap:10px;padding:12px 22px;"></div>

      <!-- Conteúdo com Scroll -->
      <div style="margin:0 22px 16px 22px;overflow-y:auto;flex:1;display:grid;gap:16px;">
        
        <!-- Tabela 1: Saídas por Enquadramento LC 214/2025 -->
        <div>
          <strong style="color:#38bdf8;font-size:12px;display:block;margin-bottom:6px;">1. RESUMO DE SAÍDAS AUTORIZADAS POR NATUREZA, CST, cClassTrib E SEGREGAÇÃO DAS</strong>
          <div style="overflow-x:auto;border:1px solid #1e293b;border-radius:6px;">
            <table style="width:100%;border-collapse:separate;border-spacing:0;font-size:11px;">
              <thead style="position:sticky;top:0;z-index:10;background:#1e293b;">
                <tr style="color:#38bdf8;text-align:left;">
                  <th style="padding:8px;background:#1e293b;">Mod</th>
                  <th style="padding:8px;background:#1e293b;">Natureza / CFOP</th>
                  <th style="padding:8px;background:#1e293b;text-align:center;">CST / cClassTrib</th>
                  <th style="padding:8px;background:#1e293b;text-align:center;">Segregação DAS</th>
                  <th style="padding:8px;background:#1e293b;text-align:right;">Bruto (vProd)</th>
                  <th style="padding:8px;background:#1e293b;text-align:right;">Desc./Bonif.</th>
                  <th style="padding:8px;background:#1e293b;text-align:right;">Líquido Cobrado</th>
                  <th style="padding:8px;background:#1e293b;text-align:right;">Base IBS/CBS</th>
                  <th style="padding:8px;background:#1e293b;text-align:right;">IBS + CBS</th>
                </tr>
              </thead>
              <tbody id="pc-tbody-saidas"></tbody>
            </table>
          </div>
        </div>

        <!-- Tabela 2: Entradas / Créditos IBS & CBS -->
        <div>
          <strong style="color:#4ade80;font-size:12px;display:block;margin-bottom:6px;">2. RESUMO DE ENTRADAS (COMPRAS) E CRÉDITOS RASTREADOS DE IBS / CBS</strong>
          <div style="overflow-x:auto;border:1px solid #1e293b;border-radius:6px;">
            <table style="width:100%;border-collapse:separate;border-spacing:0;font-size:11px;">
              <thead style="position:sticky;top:0;z-index:10;background:#1e293b;">
                <tr style="color:#4ade80;text-align:left;">
                  <th style="padding:8px;background:#1e293b;">Fornecedor / CNPJ</th>
                  <th style="padding:8px;background:#1e293b;text-align:center;">CRT</th>
                  <th style="padding:8px;background:#1e293b;text-align:center;">Qtd. NFs</th>
                  <th style="padding:8px;background:#1e293b;text-align:right;">Total Compras</th>
                  <th style="padding:8px;background:#1e293b;text-align:right;">Frete / Desp.</th>
                  <th style="padding:8px;background:#1e293b;text-align:right;">Crédito IBS</th>
                  <th style="padding:8px;background:#1e293b;text-align:right;">Crédito CBS</th>
                </tr>
              </thead>
              <tbody id="pc-tbody-entradas"></tbody>
            </table>
          </div>
        </div>

      </div>
    </div>
  </div>`;
  document.body.insertAdjacentHTML("beforeend", html);
}
export async function carregarResumoContador() {
  const anoMes = document.getElementById("pc-ano-mes")?.value;
  if (!anoMes) return;

  const tbSaidas = document.getElementById("pc-tbody-saidas");
  const tbEntradas = document.getElementById("pc-tbody-entradas");
  if (tbSaidas) tbSaidas.innerHTML = `<tr><td colspan="9" style="padding:14px;text-align:center;color:#94a3b8;">Consolidando movimentação fiscal do mês...</td></tr>`;

  try {
    const resp = await fetch(`${API_PACOTE_CONT}/resumo?ano_mes=${encodeURIComponent(anoMes)}`);
    const dados = await resp.json();
    if (!resp.ok) throw new Error(dados.detail || "Erro ao carregar fechamento.");

    cachePacoteContador = dados;
    renderizarPacoteContador(dados);
  } catch (err) {
    if (tbSaidas) tbSaidas.innerHTML = `<tr><td colspan="9" style="padding:14px;text-align:center;color:#f87171;">Erro: ${err.message}</td></tr>`;
    if (tbEntradas) tbEntradas.innerHTML = "";
  }
}

function renderizarPacoteContador(dados) {
  const saidas = dados.saidas || [];
  const entradas = dados.entradas || [];
  const pendencias = dados.pendencias || [];

  const totLiqSaidas = saidas.reduce((acc, s) => acc + Number(s.valor_liquido_cobrado || 0), 0);
  const totBonifDesc = saidas.reduce((acc, s) => acc + Number(s.vdesc_total || 0), 0);
  const totIvaSaida = saidas.reduce((acc, s) => acc + Number(s.total_ibs || 0) + Number(s.total_cbs || 0), 0);
  const totCredEntrada = entradas.reduce((acc, e) => acc + Number(e.credito_ibs_rastreado || 0) + Number(e.credito_cbs_rastreado || 0), 0);

  const cards = document.getElementById("pc-cards-resumo");
  if (cards) {
    cards.innerHTML = `
      <div style="background:#1e293b;padding:10px;border-radius:6px;border-left:3px solid #38bdf8;">
        <div style="font-size:10px;color:#94a3b8;">FATURAMENTO LÍQUIDO AUTORIZADO</div>
        <div style="font-size:15px;font-weight:bold;color:#38bdf8;">R$ ${fmtBRL(totLiqSaidas)}</div>
      </div>
      <div style="background:#1e293b;padding:10px;border-radius:6px;border-left:3px solid #c084fc;">
        <div style="font-size:10px;color:#94a3b8;">BONIFICAÇÕES / DESCONTOS (ART. 5º)</div>
        <div style="font-size:15px;font-weight:bold;color:#c084fc;">R$ ${fmtBRL(totBonifDesc)}</div>
      </div>
      <div style="background:#1e293b;padding:10px;border-radius:6px;border-left:3px solid #fbbf24;">
        <div style="font-size:10px;color:#94a3b8;">IBS + CBS DESTACADO NAS SAÍDAS</div>
        <div style="font-size:15px;font-weight:bold;color:#fbbf24;">R$ ${fmtBRL(totIvaSaida)}</div>
      </div>
      <div style="background:#1e293b;padding:10px;border-radius:6px;border-left:3px solid ${pendencias.length > 0 ? "#f87171" : "#4ade80"};">
        <div style="font-size:10px;color:#94a3b8;">CRÉDITO ENTRADA / PENDÊNCIAS</div>
        <div style="font-size:15px;font-weight:bold;color:${pendencias.length > 0 ? "#f87171" : "#4ade80"};">R$ ${fmtBRL(totCredEntrada)} (${pendencias.length} pend.)</div>
      </div>
    `;
  }

  const tbSaidas = document.getElementById("pc-tbody-saidas");
  if (tbSaidas) {
    tbSaidas.innerHTML = saidas.length === 0
      ? `<tr><td colspan="9" style="padding:12px;text-align:center;color:#94a3b8;">Nenhuma saída autorizada na competência selecionada.</td></tr>`
      : saidas.map(s => `
        <tr style="border-bottom:1px solid #1e293b;">
          <td style="padding:7px;">Mod ${s.modelo}</td>
          <td style="padding:7px;"><strong>${s.natop}</strong> <span style="color:#94a3b8;">(CFOP ${s.cfop})</span></td>
          <td style="padding:7px;text-align:center;color:#38bdf8;font-weight:bold;">${s.cst_ibscbs} / ${s.cclasstrib}</td>
          <td style="padding:7px;text-align:center;">${s.regime_icms} • ${s.regime_piscofins}</td>
          <td style="padding:7px;text-align:right;">R$ ${fmtBRL(s.vprod_bruto)}</td>
          <td style="padding:7px;text-align:right;color:#c084fc;">R$ ${fmtBRL(s.vdesc_total)}</td>
          <td style="padding:7px;text-align:right;font-weight:bold;">R$ ${fmtBRL(s.valor_liquido_cobrado)}</td>
          <td style="padding:7px;text-align:right;">R$ ${fmtBRL(s.base_calculo_ibscbs)}</td>
          <td style="padding:7px;text-align:right;color:#fbbf24;">R$ ${fmtBRL(Number(s.total_ibs) + Number(s.total_cbs))}</td>
        </tr>
      `).join("");
  }

  const tbEntradas = document.getElementById("pc-tbody-entradas");
  if (tbEntradas) {
    tbEntradas.innerHTML = entradas.length === 0
      ? `<tr><td colspan="7" style="padding:12px;text-align:center;color:#94a3b8;">Nenhuma nota de entrada registrada nesta competência.</td></tr>`
      : entradas.map(e => `
        <tr style="border-bottom:1px solid #1e293b;">
          <td style="padding:7px;"><strong>${e.fornecedor}</strong><br><span style="color:#94a3b8;">${e.cnpj_fornecedor}</span></td>
          <td style="padding:7px;text-align:center;">CRT ${e.crt}</td>
          <td style="padding:7px;text-align:center;">${e.qtd_notas}</td>
          <td style="padding:7px;text-align:right;font-weight:bold;">R$ ${fmtBRL(e.total_compras_bruto)}</td>
          <td style="padding:7px;text-align:right;color:#fbbf24;">R$ ${fmtBRL(e.total_frete_desp)}</td>
          <td style="padding:7px;text-align:right;color:#4ade80;">R$ ${fmtBRL(e.credito_ibs_rastreado)}</td>
          <td style="padding:7px;text-align:right;color:#4ade80;">R$ ${fmtBRL(e.credito_cbs_rastreado)}</td>
        </tr>
      `).join("");
  }
}

export function baixarPacoteZipContador() {
  const anoMes = document.getElementById("pc-ano-mes")?.value;
  if (!anoMes) return alert("Selecione a competência (Mês/Ano).");
  window.open(`${API_PACOTE_CONT}/exportar-zip?ano_mes=${encodeURIComponent(anoMes)}`, "_blank");
}

export function imprimirDemonstrativoContadorPDF() {
  if (!cachePacoteContador) return alert("Gere a prévia antes de imprimir.");
  const anoMes = document.getElementById("pc-ano-mes")?.value || "";
  const linhasSaida = (cachePacoteContador.saidas || []).map(s => `
    <tr>
      <td>Mod ${s.modelo}</td><td>${s.natop} (${s.cfop})</td><td>${s.cst_ibscbs} / ${s.cclasstrib}</td>
      <td>${s.regime_icms} / ${s.regime_piscofins}</td>
      <td style="text-align:right;">R$ ${fmtBRL(s.valor_liquido_cobrado)}</td>
      <td style="text-align:right;">R$ ${fmtBRL(s.base_calculo_ibscbs)}</td>
      <td style="text-align:right;">R$ ${fmtBRL(Number(s.total_ibs) + Number(s.total_cbs))}</td>
    </tr>
  `).join("");

  const win = window.open("", "_blank", "width=950,height=720");
  if (!win) return;
  win.document.write(`
    <html><head><title>Demonstrativo Contábil LC 214/2025 - ${anoMes}</title>
    <style>
      @page { size: A4 landscape; margin: 12mm; }
      body { font-family: Arial, sans-serif; font-size: 11px; color: #1e293b; }
      table { width: 100%; border-collapse: collapse; margin-top: 10px; }
      th { background: #0f172a; color: #fff; padding: 6px; text-align: left; }
      td { border-bottom: 1px solid #cbd5e1; padding: 6px; }
    </style></head>
    <body onload="window.print();">
      <h2>DEMONSTRATIVO DE APURAÇÃO FISCAL (LC 214/2025) — COMPETÊNCIA ${anoMes}</h2>
      <p>Empresa: OLDISI COMERCIO DE PRODUTOS ALIMENTICIOS LTDA | CNPJ: 03.540.677/0001-00</p>
      <table><thead><tr>
        <th>Mod</th><th>Natureza / CFOP</th><th>CST / cClassTrib</th><th>Segregação Simples</th>
        <th style="text-align:right;">Líquido Cobrado</th><th style="text-align:right;">Base IBS/CBS</th><th style="text-align:right;">IBS + CBS</th>
      </tr></thead><tbody>${linhasSaida}</tbody></table>
    </body></html>
  `);
  win.document.close();
}

window.retPacoteContador = {
  abrir: abrirPacoteContador,
  fechar: fecharPacoteContador,
  carregar: carregarResumoContador,
  baixarZip: baixarPacoteZipContador,
  imprimirPDF: imprimirDemonstrativoContadorPDF
};
