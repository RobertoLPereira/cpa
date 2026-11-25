// ==========================================================================
// RETAGUARDA/SIMULADOR-COTACAO.JS - Comparativo de Compras (Reforma Tributária)
// ==========================================================================
const API_COTACAO = "http://localhost:8000/cotacao";

function fmtBRL(val) {
  if (val === null || val === undefined || isNaN(val)) return "-";
  return Number(val).toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

export function abrirSimuladorCotacao() {
  let modal = document.getElementById("modal-ret-simulador-cotacao");
  if (!modal) {
    injetarModalSimulador();
    modal = document.getElementById("modal-ret-simulador-cotacao");
  }
  modal.style.display = "flex";
}

export function fecharSimuladorCotacao() {
  const modal = document.getElementById("modal-ret-simulador-cotacao");
  if (modal) modal.style.display = "none";
}

function injetarModalSimulador() {
  const html = `
  <div id="modal-ret-simulador-cotacao" style="display:none;position:fixed;inset:0;background:rgba(2,6,23,0.88);z-index:9700;align-items:center;justify-content:center;font-family:sans-serif;">
    <div style="background:#0f172a;border:1px solid #334155;border-radius:10px;width:95%;max-width:1080px;max-height:92vh;display:flex;flex-direction:column;color:#f8fafc;box-shadow:0 20px 50px rgba(0,0,0,0.7);">
      
      <!-- Cabeçalho -->
      <div style="display:flex;justify-content:space-between;align-items:center;padding:16px 22px;border-bottom:1px solid #1e293b;">
        <div>
          <strong style="color:#38bdf8;font-size:17px;">SIMULADOR DE COTAÇÃO — REFORMA TRIBUTÁRIA & PONTO DE EQUILÍBRIO</strong>
          <div style="font-size:11px;color:#94a3b8;">Compare fornecedores (Regime Normal vs. Simples Nacional) e descubra o desconto mínimo para empatar o custo líquido</div>
        </div>
        <button onclick="window.retSimuladorCotacao.fechar()" style="background:#1e293b;border:1px solid #475569;color:#f8fafc;padding:6px 12px;border-radius:6px;cursor:pointer;font-weight:bold;">✕ Fechar</button>
      </div>

      <!-- Barra de Busca de Âncora e Parâmetros da Loja -->
      <div style="display:flex;gap:12px;align-items:flex-end;padding:12px 22px;background:#090d16;border-bottom:1px solid #1e293b;flex-wrap:wrap;">
        <div style="flex:1;min-width:220px;">
          <label style="display:block;font-size:11px;color:#94a3b8;margin-bottom:4px;">Carregar Última Compra do Produto (Nome, Código ou EAN)</label>
          <div style="display:flex;gap:6px;">
            <input id="sc-busca-prod" type="text" placeholder="Ex: COPO 200ML ou 17898904..." style="flex:1;padding:7px 10px;background:#1e293b;border:1px solid #475569;border-radius:6px;color:#fff;font-size:12px;">
            <button onclick="window.retSimuladorCotacao.buscarBase()" style="padding:7px 12px;background:#334155;border:1px solid #475569;color:#fff;border-radius:6px;cursor:pointer;font-size:12px;font-weight:bold;">🔍 Buscar</button>
          </div>
        </div>
        <div>
          <label style="display:block;font-size:11px;color:#94a3b8;margin-bottom:4px;">Regime da Nossa Loja</label>
          <select id="sc-regime-loja" style="padding:7px 10px;background:#1e293b;border:1px solid #475569;border-radius:6px;color:#fff;font-size:12px;">
            <option value="false">Simples Padrão (DAS Único)</option>
            <option value="true">Simples Híbrido (Com Crédito IBS/CBS)</option>
          </select>
        </div>
        <div>
          <label style="display:block;font-size:11px;color:#94a3b8;margin-bottom:4px;">Cenário Tributário</label>
          <select id="sc-cenario-iva" style="padding:7px 10px;background:#1e293b;border:1px solid #475569;border-radius:6px;color:#fff;font-size:12px;">
            <option value="false">Ano-Teste 2026 (IBS/CBS 1,0%)</option>
            <option value="true">IVA Pleno Pós-Transição (26,5%)</option>
          </select>
        </div>
      </div>

      <!-- Área Principal com Scroll -->
      <div style="padding:16px 22px;overflow-y:auto;flex:1;">
        <div id="sc-info-produto" style="display:none;margin-bottom:12px;padding:8px 12px;background:#1e293b;border-left:3px solid #38bdf8;border-radius:4px;font-size:12px;"></div>

        <!-- Grid Comparativo Proposta A vs Proposta B -->
        <div style="display:grid;grid-template-columns:1fr 1fr;gap:16px;">
          <!-- Fornecedor A -->
          <div style="background:#1e293b;padding:14px;border-radius:8px;border:1px solid #334155;">
            <strong style="color:#38bdf8;font-size:13px;display:block;margin-bottom:10px;">PROPOSTA A (Fornecedor Atual / Referência)</strong>
            <div style="display:grid;gap:8px;font-size:12px;">
              <input id="sc-a-nome" type="text" placeholder="Nome do Fornecedor A" value="Fornecedor Atual" style="padding:7px;background:#0f172a;border:1px solid #475569;border-radius:5px;color:#fff;">
              <select id="sc-a-crt" style="padding:7px;background:#0f172a;border:1px solid #475569;border-radius:5px;color:#fff;">
                <option value="3">Regime Normal (CRT 3 - Crédito Integral)</option>
                <option value="1">Simples Nacional (CRT 1 - Crédito Reduzido)</option>
              </select>
              <div style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:8px;">
                <div><label style="font-size:10px;color:#94a3b8;">Preço Unit. (R$)</label><input id="sc-a-preco" type="number" step="0.01" value="100.00" style="width:100%;padding:6px;background:#0f172a;border:1px solid #475569;border-radius:5px;color:#fff;"></div>
                <div><label style="font-size:10px;color:#94a3b8;">Frete Unit. (R$)</label><input id="sc-a-frete" type="number" step="0.01" value="0.00" style="width:100%;padding:6px;background:#0f172a;border:1px solid #475569;border-radius:5px;color:#fff;"></div>
                <div><label style="font-size:10px;color:#94a3b8;">IPI / ST (R$)</label><input id="sc-a-imposto" type="number" step="0.01" value="0.00" style="width:100%;padding:6px;background:#0f172a;border:1px solid #475569;border-radius:5px;color:#fff;"></div>
              </div>
            </div>
          </div>

          <!-- Fornecedor B -->
          <div style="background:#1e293b;padding:14px;border-radius:8px;border:1px solid #334155;">
            <strong style="color:#4ade80;font-size:13px;display:block;margin-bottom:10px;">PROPOSTA B (Nova Cotação / Concorrente)</strong>
            <div style="display:grid;gap:8px;font-size:12px;">
              <input id="sc-b-nome" type="text" placeholder="Nome do Fornecedor B" value="Fornecedor Concorrente" style="padding:7px;background:#0f172a;border:1px solid #475569;border-radius:5px;color:#fff;">
              <select id="sc-b-crt" style="padding:7px;background:#0f172a;border:1px solid #475569;border-radius:5px;color:#fff;">
                <option value="1">Simples Nacional (CRT 1 - Crédito Reduzido)</option>
                <option value="3">Regime Normal (CRT 3 - Crédito Integral)</option>
              </select>
              <div style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:8px;">
                <div><label style="font-size:10px;color:#94a3b8;">Preço Unit. (R$)</label><input id="sc-b-preco" type="number" step="0.01" value="94.00" style="width:100%;padding:6px;background:#0f172a;border:1px solid #475569;border-radius:5px;color:#fff;"></div>
                <div><label style="font-size:10px;color:#94a3b8;">Frete Unit. (R$)</label><input id="sc-b-frete" type="number" step="0.01" value="0.00" style="width:100%;padding:6px;background:#0f172a;border:1px solid #475569;border-radius:5px;color:#fff;"></div>
                <div><label style="font-size:10px;color:#94a3b8;">IPI / ST (R$)</label><input id="sc-b-imposto" type="number" step="0.01" value="0.00" style="width:100%;padding:6px;background:#0f172a;border:1px solid #475569;border-radius:5px;color:#fff;"></div>
              </div>
            </div>
          </div>
        </div>

        <div style="margin-top:14px;text-align:right;">
          <button onclick="window.retSimuladorCotacao.simular()" style="padding:10px 22px;background:#059669;color:#fff;border:none;border-radius:6px;font-weight:bold;font-size:13px;cursor:pointer;">
            ⚖️ Calcular Melhor Compra & Ponto de Equilíbrio
          </button>
        </div>

        <!-- Resultado da Simulação -->
        <div id="sc-resultado-box" style="display:none;margin-top:16px;"></div>
      </div>
    </div>
  </div>`;
  document.body.insertAdjacentHTML("beforeend", html);
}
export async function buscarProdutoBaseCotacao() {
  const termo = document.getElementById("sc-busca-prod")?.value || "";
  const infoBox = document.getElementById("sc-info-produto");
  if (!termo.trim()) return;

  try {
    const resp = await fetch(`${API_COTACAO}/historico-base/${encodeURIComponent(termo)}`);
    const dados = await resp.json();
    if (!resp.ok) throw new Error(dados.detail || "Produto não encontrado.");

    if (infoBox) {
      infoBox.style.display = "block";
      infoBox.innerHTML = `<strong>Produto Selecionado:</strong> ${dados.xprod} (EAN: ${dados.cean || "-"}) | <strong>Preço Atual PDV:</strong> R$ ${fmtBRL(dados.vuncom)}`;
    }

    // Pré-preenche Proposta A com a última compra registrada na malha
    if (dados.nome_fornecedor) {
      document.getElementById("sc-a-nome").value = `${dados.nome_fornecedor} (Última NF ${dados.nnf})`;
      document.getElementById("sc-a-crt").value = String(dados.crt_fornecedor || "3");
      const custoBase = Number(dados.custo_bruto_unit || 0) - Number(dados.frete_despesas_unit || 0);
      document.getElementById("sc-a-preco").value = custoBase > 0 ? custoBase.toFixed(2) : Number(dados.custo_bruto_unit || 0).toFixed(2);
      document.getElementById("sc-a-frete").value = Number(dados.frete_despesas_unit || 0).toFixed(2);
    }
  } catch (err) {
    alert(err.message);
  }
}

export async function executarSimulacaoCotacao() {
  const box = document.getElementById("sc-resultado-box");
  if (!box) return;

  const payload = {
    loja_regime_hibrido: document.getElementById("sc-regime-loja").value === "true",
    aliq_iva_pleno_simular: document.getElementById("sc-cenario-iva").value === "true",
    fornecedor_a: {
      nome: document.getElementById("sc-a-nome").value || "Fornecedor A",
      crt: parseInt(document.getElementById("sc-a-crt").value, 10),
      preco_unitario_bruto: parseFloat(document.getElementById("sc-a-preco").value || "0"),
      frete_unitario: parseFloat(document.getElementById("sc-a-frete").value || "0"),
      ipi_st_unitario: parseFloat(document.getElementById("sc-a-imposto").value || "0")
    },
    fornecedor_b: {
      nome: document.getElementById("sc-b-nome").value || "Fornecedor B",
      crt: parseInt(document.getElementById("sc-b-crt").value, 10),
      preco_unitario_bruto: parseFloat(document.getElementById("sc-b-preco").value || "0"),
      frete_unitario: parseFloat(document.getElementById("sc-b-frete").value || "0"),
      ipi_st_unitario: parseFloat(document.getElementById("sc-b-imposto").value || "0")
    }
  };

  try {
    const resp = await fetch(`${API_COTACAO}/simular`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload)
    });
    const res = await resp.json();
    if (!resp.ok) throw new Error(res.detail || "Erro ao simular cotação.");

    const a = res.fornecedor_a;
    const b = res.fornecedor_b;
    const venceA = res.vencedor_nome === a.nome;

    box.style.display = "block";
    box.innerHTML = `
      <div style="padding:12px 16px;background:#064e3b;border:1px solid #10b981;border-radius:8px;margin-bottom:12px;">
        <div style="font-size:11px;color:#6ee7b7;font-weight:bold;">VEREDITO PARA NEGOCIAÇÃO (${res.cenario_tributario} • ${res.regime_loja})</div>
        <div style="font-size:15px;font-weight:bold;color:#fff;margin-top:4px;">🏆 Melhor Opção: ${res.vencedor_nome} (Economia real de R$ ${fmtBRL(res.economia_real_unit)} / un)</div>
        <div style="font-size:12px;color:#d1fae5;margin-top:4px;">💡 ${res.veredito_negociacao}</div>
      </div>

      <table style="width:100%;border-collapse:collapse;font-size:12px;background:#1e293b;border-radius:6px;overflow:hidden;">
        <thead>
          <tr style="background:#090d16;color:#38bdf8;text-align:left;">
            <th style="padding:8px;">Indicador</th>
            <th style="padding:8px;text-align:right;">${a.nome} ${venceA ? "🏆" : ""}</th>
            <th style="padding:8px;text-align:right;">${b.nome} ${!venceA ? "🏆" : ""}</th>
          </tr>
        </thead>
        <tbody>
          <tr style="border-bottom:1px solid #334155;"><td style="padding:8px;">Regime Tributário</td><td style="padding:8px;text-align:right;">${a.crt}</td><td style="padding:8px;text-align:right;">${b.crt}</td></tr>
          <tr style="border-bottom:1px solid #334155;"><td style="padding:8px;">Custo Bruto Total (c/ Frete e IPI)</td><td style="padding:8px;text-align:right;">R$ ${fmtBRL(a.custo_bruto_total)}</td><td style="padding:8px;text-align:right;">R$ ${fmtBRL(b.custo_bruto_total)}</td></tr>
          <tr style="border-bottom:1px solid #334155;"><td style="padding:8px;color:#4ade80;">(-) Crédito IBS/CBS Aproveitado</td><td style="padding:8px;text-align:right;color:#4ade80;">R$ ${fmtBRL(a.credito_aproveitado_loja)}</td><td style="padding:8px;text-align:right;color:#4ade80;">R$ ${fmtBRL(b.credito_aproveitado_loja)}</td></tr>
          <tr style="border-bottom:1px solid #334155;font-weight:bold;"><td style="padding:8px;">(=) Custo Líquido Real</td><td style="padding:8px;text-align:right;color:#38bdf8;">R$ ${fmtBRL(a.custo_liquido_real)}</td><td style="padding:8px;text-align:right;color:#38bdf8;">R$ ${fmtBRL(b.custo_liquido_real)}</td></tr>
          <tr><td style="padding:8px;">Preço Sugerido na Gôndola</td><td style="padding:8px;text-align:right;">R$ ${fmtBRL(a.preco_sugerido_gondola)}</td><td style="padding:8px;text-align:right;">R$ ${fmtBRL(b.preco_sugerido_gondola)}</td></tr>
        </tbody>
      </table>
    `;
  } catch (err) {
    alert("Erro na simulação: " + err.message);
  }
}

window.retSimuladorCotacao = {
  abrir: abrirSimuladorCotacao,
  fechar: fecharSimuladorCotacao,
  buscarBase: buscarProdutoBaseCotacao,
  simular: executarSimulacaoCotacao
};
