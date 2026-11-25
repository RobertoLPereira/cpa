// ==========================================================================
// RETAGUARDA/SANEAMENTO-FISCAL.JS - Auditoria e Normalização em Lote (LC 214)
// ==========================================================================
import { carregarBaseFiscalJson } from "./ncm-setores.js";

const API_SANEAMENTO = "http://localhost:8000/api/v1/caixa/retaguarda/saneamento";
const API_FISCAL_NCM = "http://localhost:8000/api/v1/retaguarda/fiscal";
let auditoriaAtual = null;

export function abrirSaneamentoFiscal(acaoInicial = null) {
  let modal = document.getElementById("modal-ret-saneamento");
  if (!modal) {
    injetarModalSaneamento();
    modal = document.getElementById("modal-ret-saneamento");
  }
  modal.style.display = "flex";

  if (!auditoriaAtual) {
    document.getElementById("san-cards").innerHTML = `
      <div style="background:#1e293b;padding:10px;border-radius:6px;border-left:3px solid #38bdf8;"><div style="font-size:10px;color:#94a3b8;">TOTAL DE PRODUTOS</div><div style="font-size:16px;font-weight:bold;">—</div></div>
      <div style="background:#1e293b;padding:10px;border-radius:6px;border-left:3px solid #fbbf24;"><div style="font-size:10px;color:#94a3b8;">COM PENDÊNCIAS FISCAIS</div><div style="font-size:16px;font-weight:bold;color:#fbbf24;">—</div></div>
      <div style="background:#1e293b;padding:10px;border-radius:6px;border-left:3px solid #4ade80;"><div style="font-size:10px;color:#94a3b8;">CORRIGÍVEIS AUTOMATICAMENTE</div><div style="font-size:16px;font-weight:bold;color:#4ade80;">—</div></div>
      <div style="background:#1e293b;padding:10px;border-radius:6px;border-left:3px solid #f87171;"><div style="font-size:10px;color:#94a3b8;">NCM INVÁLIDO / GENÉRICO</div><div style="font-size:16px;font-weight:bold;color:#f87171;">—</div></div>
    `;
    document.getElementById("san-tbody").innerHTML = `<tr><td colspan="8" style="padding:24px;text-align:center;color:#94a3b8;">Clique em <b>🔄 Reauditar</b> para analisar o cadastro ou execute uma das importações acima.</td></tr>`;
  }

  if (acaoInicial === "importar_tipi") {
    importarECompilarBaseJson();
  } else if (acaoInicial === "importar_svrs") {
    document.getElementById("san-input-csv-svrs")?.click();
  }
}


export function fecharSaneamentoFiscal() {
  const modal = document.getElementById("modal-ret-saneamento");
  if (modal) modal.style.display = "none";
}
function setProcessandoSaneamento(ocupado, textoBotao = "") {
  const modal = document.getElementById("modal-ret-saneamento");
  if (!modal) return;

  // Bloqueia ou libera todos os botões e checkboxes dentro do modal (exceto Fechar se desejar)
  modal.querySelectorAll("button, input[type='checkbox']").forEach((el) => {
    if (el.getAttribute("onclick")?.includes("fechar()")) return;
    el.disabled = ocupado;
    el.style.opacity = ocupado ? "0.55" : "1";
    el.style.cursor = ocupado ? "not-allowed" : "pointer";
  });

  const btnReauditar = modal.querySelector("button[onclick*='auditar()']");
  if (btnReauditar) {
    btnReauditar.innerText = ocupado ? (textoBotao || "⏳ Auditando...") : "🔄 Reauditar";
  }
}

function injetarModalSaneamento() {
  const html = `
  <div id="modal-ret-saneamento" style="display:none;position:fixed;inset:0;background:rgba(2,6,23,0.9);z-index:9710;align-items:center;justify-content:center;font-family:sans-serif;">
    <div style="background:#0f172a;border:1px solid #38bdf8;border-radius:10px;width:95%;max-width:1240px;max-height:90vh;display:flex;flex-direction:column;color:#f8fafc;box-shadow:0 20px 50px rgba(0,0,0,0.75);">
      
      <div style="display:flex;justify-content:space-between;align-items:center;padding:15px 22px;border-bottom:1px solid #1e293b;gap:10px;flex-wrap:wrap;">
        <div>
          <strong style="color:#38bdf8;font-size:16px;">🧹 SANEAMENTO &amp; NORMALIZAÇÃO FISCAL (IMPLANTAÇÃO LC 214/2025)</strong>
          <div style="font-size:11px;color:#94a3b8;">Auditoria automática de NCM, GTIN/cEAN, CST/CSOSN, CFOP e enquadramento IBS/CBS antes de operar o PDV</div>
        </div>
        <div style="display:flex;gap:8px;align-items:center;">
          <button id="btn-san-importar-json" onclick="window.retSaneamento.importarECompilarJson()" style="padding:7px 14px;background:#0284c7;border:none;color:#fff;border-radius:6px;cursor:pointer;font-weight:bold;font-size:12px;">⚡ Importar TIPI/IBPT &amp; Gerar JSON</button>
          <button onclick="window.retSaneamento.fechar()" style="background:#1e293b;border:1px solid #475569;color:#f8fafc;padding:6px 12px;border-radius:6px;cursor:pointer;font-weight:bold;">✕ Fechar</button>
        </div>
      </div>

      <!-- Cards de Diagnóstico -->
      <div id="san-cards" style="display:grid;grid-template-columns:repeat(4,1fr);gap:10px;padding:12px 22px;background:#090d16;border-bottom:1px solid #1e293b;"></div>

      <!-- Barra de Ações em Lote -->
      <div style="display:flex;gap:14px;padding:12px 22px;background:#0f172a;border-bottom:1px solid #1e293b;align-items:center;flex-wrap:wrap;font-size:12px;">
        <label style="display:flex;align-items:center;gap:5px;cursor:pointer;">
          <input id="san-chk-gtin" type="checkbox" checked> Corrigir cEAN/GTIN inválido → <b>SEM GTIN</b>
        </label>
        <label style="display:flex;align-items:center;gap:5px;cursor:pointer;">
          <input id="san-chk-icms" type="checkbox" checked> Alinhar CST/CSOSN e CFOP ao CRT da loja
        </label>
        <label style="display:flex;align-items:center;gap:5px;cursor:pointer;">
          <input id="san-chk-ibscbs" type="checkbox" checked> Enquadrar IBS/CBS (LC 214/2025) por NCM
        </label>
        <label style="display:flex;align-items:center;gap:5px;cursor:pointer;">
          <input id="san-chk-ncm-desc" type="checkbox" checked> Inferir NCM pela descrição (TIPI/MDS 966)
        </label>
        <div style="margin-left:auto;display:flex;gap:8px;">
          <input id="san-input-csv-svrs" type="file" accept=".csv" style="display:none;" />
          <button type="button" onclick="document.getElementById('san-input-csv-svrs').click()"
            style="padding:7px 12px;background:#0284c7;border:none;color:#fff;border-radius:5px;cursor:pointer;font-weight:bold;">
            📥 Importar CSV SVRS
          </button>
          <button onclick="window.retSaneamento.auditar()" style="padding:7px 14px;background:#1e293b;border:1px solid #475569;color:#fff;border-radius:5px;cursor:pointer;font-weight:bold;">🔄 Reauditar</button>
          <button onclick="window.retSaneamento.normalizarTodos()" style="padding:7px 16px;background:#16a34a;border:none;color:#fff;border-radius:5px;cursor:pointer;font-weight:bold;">⚡ Normalizar Todos Elegíveis</button>
        </div>
      </div>

      <!-- Grade de Pendências -->
      <div style="padding:12px 22px 18px 22px;overflow-y:auto;flex:1;">
        <table style="width:100%;border-collapse:collapse;font-size:12px;">
          <thead>
            <tr style="background:#1e293b;color:#38bdf8;text-align:left;">
              <th style="padding:8px;">Código</th>
              <th style="padding:8px;">Descrição do Produto</th>
              <th style="padding:8px;">NCM</th>
              <th style="padding:8px;">cEAN</th>
              <th style="padding:8px;">CST/CFOP</th>
              <th style="padding:8px;">IBS/CBS</th>
              <th style="padding:8px;">Diagnóstico &amp; Correção Sugerida</th>
              <th style="padding:8px;text-align:center;">Ação</th>
            </tr>
          </thead>
          <tbody id="san-tbody"></tbody>
        </table>
      </div>
    </div>
  </div>`;
  document.body.insertAdjacentHTML("beforeend", html);
  document.getElementById("san-input-csv-svrs").addEventListener("change", async (e) => {
      const file = e.target.files?.[0];
      if (!file) return;

      const formData = new FormData();
      formData.append("arquivo", file);

      try {
        const resp = await fetch(`${API_SANEAMENTO}/importar-csv-svrs`, {
          method: "POST",
          body: formData,
        });
        const res = await resp.json();
        if (!resp.ok) throw new Error(res.detail || "Falha ao importar CSV SVRS.");

        alert(res.mensagem);
        executarAuditoriaFiscal();
      } catch (err) {
        alert("Erro na importação SVRS: " + err.message);
      } finally {
        e.target.value = "";
      }
    });

}
export async function executarAuditoriaFiscal() {
  const tbody = document.getElementById("san-tbody");
  const cards = document.getElementById("san-cards");
  setProcessandoSaneamento(true, "⏳ Auditando...");
  tbody.innerHTML = `<tr><td colspan="8" style="padding:20px;text-align:center;color:#94a3b8;">Auditando cadastro de produtos contra regras fiscais e LC 214/2025...</td></tr>`;

  try {
    const resp = await fetch(`${API_SANEAMENTO}/auditar`);
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.detail || "Erro na auditoria.");

    auditoriaAtual = data;
    const regimeTxt = data.crt_loja === "1" ? "CRT 1 (Simples Nacional)" : `CRT ${data.crt_loja} (Regime Normal)`;

    cards.innerHTML = `
      <div style="background:#1e293b;padding:10px;border-radius:6px;border-left:3px solid #38bdf8;">
        <div style="font-size:10px;color:#94a3b8;">TOTAL DE PRODUTOS (${regimeTxt})</div>
        <div style="font-size:16px;font-weight:bold;">${data.total_produtos}</div>
      </div>
      <div style="background:#1e293b;padding:10px;border-radius:6px;border-left:3px solid #fbbf24;">
        <div style="font-size:10px;color:#94a3b8;">COM PENDÊNCIAS FISCAIS</div>
        <div style="font-size:16px;font-weight:bold;color:#fbbf24;">${data.total_com_pendencias}</div>
      </div>
      <div style="background:#1e293b;padding:10px;border-radius:6px;border-left:3px solid #4ade80;">
        <div style="font-size:10px;color:#94a3b8;">CORRIGÍVEIS AUTOMATICAMENTE</div>
        <div style="font-size:16px;font-weight:bold;color:#4ade80;">${data.qtd_corrigiveis_auto}</div>
      </div>
      <div style="background:#1e293b;padding:10px;border-radius:6px;border-left:3px solid #f87171;">
        <div style="font-size:10px;color:#94a3b8;">NCM INVÁLIDO / GENÉRICO (MANUAL)</div>
        <div style="font-size:16px;font-weight:bold;color:#f87171;">${data.qtd_ncm_invalido}</div>
      </div>
    `;

    if (!data.itens || data.itens.length === 0) {
      tbody.innerHTML = `<tr><td colspan="8" style="padding:24px;text-align:center;color:#4ade80;font-weight:bold;">✅ Parabéns! Nenhum produto com inconsistência fiscal encontrado. Cadastro pronto para o PDV!</td></tr>`;
      return;
    }

    tbody.innerHTML = data.itens.map((it) => {
      const temSugestao = Object.keys(it.sugestoes || {}).length > 0;
      const listaProbs = it.problemas.map((p) => `• ${p}`).join("<br>");

      let btnAcao = "";
      if (temSugestao) {
        btnAcao += `<button onclick="window.retSaneamento.normalizarUm('${it.id}')" style="padding:4px 9px;background:#16a34a;color:#fff;border:none;border-radius:4px;cursor:pointer;font-size:11px;font-weight:bold;">⚡ Corrigir</button>`;
      }
      if (it.ncm_bloqueante) {
        btnAcao += ` <button onclick="window.retSaneamento.editarNcm('${it.id}')" style="padding:4px 8px;background:#0284c7;color:#fff;border:none;border-radius:4px;cursor:pointer;font-size:11px;font-weight:bold;">Editar NCM</button>`;
      }

      return `
        <tr style="border-bottom:1px solid #1e293b;">
          <td style="padding:7px;font-weight:bold;color:#38bdf8;">${it.cprod}</td>
          <td style="padding:7px;">${it.xprod}</td>
          <td style="padding:7px;font-weight:bold;color:${it.ncm_bloqueante ? "#f87171" : "#e2e8f0"};">${it.ncm || "VAZIO"}</td>
          <td style="padding:7px;font-size:11px;">${it.cean || "-"}</td>
          <td style="padding:7px;font-size:11px;">${it.icms_cst || "-"} / ${it.cfop || "-"}</td>
          <td style="padding:7px;font-size:11px;">${it.ibscbs_cst} • ${it.ibscbs_cclasstrib}</td>
          <td style="padding:7px;font-size:11px;color:#fde68a;line-height:1.45;">${listaProbs}</td>
          <td style="padding:7px;text-align:center;white-space:nowrap;">${btnAcao || "-"}</td>
        </tr>
      `;
    }).join("");
  } catch (e) {
    tbody.innerHTML = `<tr><td colspan="8" style="padding:18px;text-align:center;color:#f87171;">Erro: ${e.message}</td></tr>`;
  } finally {
    setProcessandoSaneamento(false);
  }
}

async function enviarNormalizacao(produtoIds = null) {
  const payload = {
    produto_ids: produtoIds,
    corrigir_ncm_descricao: document.getElementById("san-chk-ncm-desc")?.checked ?? true,
    corrigir_gtin: document.getElementById("san-chk-gtin")?.checked ?? true,
    corrigir_icms_cfop: document.getElementById("san-chk-icms")?.checked ?? true,
    corrigir_ibscbs: document.getElementById("san-chk-ibscbs")?.checked ?? true,
  };

  try {
    const resp = await fetch(`${API_SANEAMENTO}/normalizar-lote`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const res = await resp.json();
    if (!resp.ok) throw new Error(res.detail || "Falha na normalização.");

    alert(res.mensagem);
    executarAuditoriaFiscal();
  } catch (e) {
    alert("Erro: " + e.message);
    setProcessandoSaneamento(false);
  }
}

export function normalizarTodosElegiveis() {
  if (!auditoriaAtual || auditoriaAtual.qtd_corrigiveis_auto === 0) {
    return alert("Não há itens elegíveis para correção automática.");
  }
  if (!confirm(`Confirma a normalização fiscal automática de ${auditoriaAtual.qtd_corrigiveis_auto} produto(s) conforme as regras da SEFAZ e LC 214/2025?`)) {
    return;
  }
  enviarNormalizacao(null);
}

export function normalizarProdutoIndividual(id) {
  enviarNormalizacao([id]);
}

export async function editarProdutoNcm(produtoId) {
  fecharSaneamentoFiscal();
  if (window.retProdutos && typeof window.retProdutos.abrirFormulario === "function") {
    await window.retProdutos.abrirFormulario(produtoId);
    if (typeof window.retProdutos.trocarAba === "function") {
      window.retProdutos.trocarAba(2); // Abre direto na Aba 2 (Fiscal / NCM)
    }
  } else {
    alert("Módulo de Cadastro de Produtos não carregado.");
  }
}

export async function importarECompilarBaseJson() {
  const btn = document.getElementById("btn-san-importar-json");
  if (btn) {
    btn.disabled = true;
    btn.innerText = "⏳ Importando TIPI/IBPT e compilando JSON...";
  }
  try {
    const resp = await fetch(`${API_FISCAL_NCM}/importar-tipi-ibpt`, { method: "POST" });
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.detail || "Erro ao importar TIPI/IBPT.");

    await carregarBaseFiscalJson(true);
    alert(`${data.mensagem}\n• NCMs compilados: ${data.json?.total_ncms || 0}`);
    await executarAuditoriaFiscal();
  } catch (e) {
    alert("Falha na importação/compilação: " + e.message);
  } finally {
    if (btn) {
      btn.disabled = false;
      btn.innerText = "⚡ Importar TIPI/IBPT & Gerar JSON";
    }
  }
}

window.retSaneamento = {
  abrir: abrirSaneamentoFiscal,
  fechar: fecharSaneamentoFiscal,
  auditar: executarAuditoriaFiscal,
  normalizarTodos: normalizarTodosElegiveis,
  normalizarUm: normalizarProdutoIndividual,
  editarNcm: editarProdutoNcm,
  importarECompilarJson: importarECompilarBaseJson,
};
