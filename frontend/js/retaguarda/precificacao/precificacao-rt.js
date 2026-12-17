// ==========================================================================
// RETAGUARDA/PRECIFICACAO-RT.JS - Simulador Comparativo & Abas RT
// ==========================================================================
import {
  renderAbaVigencias,
  renderAbaRegrasCredito,
  renderAbaRegrasNcm,
  cadastrosRtActions,
} from "./precificacao-rt-cadastros.js";

export function getApiPrecificacao() {
  return typeof API_URL !== "undefined"
    ? `${API_URL}/retaguarda/precificacao`
    : "http://localhost:8000/api/v1/retaguarda/precificacao";
}

function fmtBRL(v) {
  return Number(v || 0).toLocaleString("pt-BR", { style: "currency", currency: "BRL" });
}

export async function abrirPrecificacaoRT() {
  const container = document.getElementById("view-modulo-retaguarda");
  if (!container) return;

  container.innerHTML = `
    <div style="display:flex; justify-content:space-between; align-items:center; border-bottom:2px solid #cbd5e1; padding-bottom:8px; margin-bottom:10px;">
      <div>
        <h3 style="color:var(--cor-secundaria); font-size:18px; margin:0;">SIMULADOR DE PRECIFICAÇÃO &amp; REFORMA TRIBUTÁRIA</h3>
        <span style="font-size:11px; color:#475569;">Auditoria da Compra + Comparativo Metodologia Antiga vs. LC 214/2025 — Mod. 55 e 65</span>
      </div>
      <div style="display:flex; gap:6px; flex-wrap:wrap;">
        <button id="tab-btn-simulador" onclick="window.retPrecificacaoRT.mudarAba('simulador')" class="btn-pdv" style="height:34px; padding:0 12px; font-weight:bold; background:#dbeafe;">🧮 Simulador</button>
        <button id="tab-btn-vigencias" onclick="window.retPrecificacaoRT.mudarAba('vigencias')" class="btn-pdv" style="height:34px; padding:0 12px;">📅 Vigências (2026–2033+)</button>
        <button id="tab-btn-regras" onclick="window.retPrecificacaoRT.mudarAba('regras')" class="btn-pdv" style="height:34px; padding:0 12px;">⚖️ Créditos por Regime</button>
        <button id="tab-btn-ncm" onclick="window.retPrecificacaoRT.mudarAba('ncm')" class="btn-pdv" style="height:34px; padding:0 12px;">📦 Regras NCM (LC 214)</button>
      </div>
    </div>

    <div id="aba-rt-simulador"></div>
    <div id="aba-rt-vigencias" style="display:none;"></div>
    <div id="aba-rt-regras" style="display:none;"></div>
    <div id="aba-rt-ncm" style="display:none;"></div>
  `;

  await renderizarFormularioSimulador();
}

export function mudarAbaPrecificacao(aba) {
  ["simulador", "vigencias", "regras", "ncm"].forEach((nome) => {
    const div = document.getElementById(`aba-rt-${nome}`);
    const btn = document.getElementById(`tab-btn-${nome}`);
    if (div) div.style.display = nome === aba ? "block" : "none";
    if (btn) btn.style.background = nome === aba ? "#dbeafe" : "";
  });
  if (aba === "vigencias") renderAbaVigencias(document.getElementById("aba-rt-vigencias"));
  if (aba === "regras") renderAbaRegrasCredito(document.getElementById("aba-rt-regras"));
  if (aba === "ncm") renderAbaRegrasNcm(document.getElementById("aba-rt-ncm"));
}

function lerTagXml(el, tag) {
  if (!el) return "";
  const node = el.getElementsByTagNameNS("*", tag)[0] || el.getElementsByTagName(tag)[0];
  return node ? (node.textContent || "").trim() : "";
}

function importarXmlParaSimulador(evt) {
  const file = evt.target.files?.[0];
  if (!file) return;
  const reader = new FileReader();
  reader.onload = (e) => {
    const doc = new DOMParser().parseFromString(e.target.result, "text/xml");
    const dets = Array.from(doc.getElementsByTagNameNS("*", "det"));
    if (!dets.length) return alert("Nenhum item encontrado neste XML de NF-e.");

    const form = document.getElementById("form-simulador-rt");
    const dhEmi = lerTagXml(doc, "dhEmi");
    if (dhEmi && form && window.Validadores) {
      form.data_simulacao.value = window.Validadores.isoParaDataBr(dhEmi);
    }

    const selItem = document.getElementById("sel-item-xml-simulador");
    window._itensXmlSimulador = dets.map((det, idx) => {
      const prod = det.getElementsByTagNameNS("*", "prod")[0];
      const imp = det.getElementsByTagNameNS("*", "imposto")[0];
      return {
        idx,
        nome: `${lerTagXml(prod, "cProd")} - ${lerTagXml(prod, "xProd")}`,
        vProd: parseFloat(lerTagXml(prod, "vProd") || "0"),
        vFrete: parseFloat(lerTagXml(prod, "vFrete") || "0") + parseFloat(lerTagXml(prod, "vOutro") || "0"),
        vDesc: parseFloat(lerTagXml(prod, "vDesc") || "0"),
        vIPI: parseFloat(lerTagXml(imp, "vIPI") || "0"),
        vICMSST: parseFloat(lerTagXml(imp, "vICMSST") || "0"),
        vICMS: parseFloat(lerTagXml(imp, "vICMS") || "0"),
        vPIS: parseFloat(lerTagXml(imp, "vPIS") || "0"),
        vCOFINS: parseFloat(lerTagXml(imp, "vCOFINS") || "0"),
        vIBSCBS: parseFloat(lerTagXml(imp, "vIBS") || "0") + parseFloat(lerTagXml(imp, "vCBS") || "0"),
      };
    });

    selItem.innerHTML = window._itensXmlSimulador
      .map((it) => `<option value="${it.idx}">${it.nome} (${fmtBRL(it.vProd)})</option>`)
      .join("");
    selItem.style.display = "block";
    preencherCamposItemXml(0);
  };
  reader.readAsText(file);
}
function preencherCamposItemXml(idx) {
  const it = (window._itensXmlSimulador || [])[idx];
  const form = document.getElementById("form-simulador-rt");
  if (!it || !form) return;
  form.valor_produto.value = it.vProd.toFixed(2);
  form.frete.value = it.vFrete.toFixed(2);
  form.desconto.value = it.vDesc.toFixed(2);
  form.valor_ipi.value = it.vIPI.toFixed(2);
  form.valor_icms_st.value = it.vICMSST.toFixed(2);
  form.valor_icms.value = it.vICMS.toFixed(2);
  form.valor_pis.value = it.vPIS.toFixed(2);
  form.valor_cofins.value = it.vCOFINS.toFixed(2);
  form.valor_ibscbs_ent.value = it.vIBSCBS.toFixed(2);
}

async function aplicarParametrosEmitenteNoForm(form) {
  if (!form) return;
  try {
    const apiBase = typeof API_URL !== "undefined" ? API_URL : "http://localhost:8000/api/v1";
    const resp = await fetch(`${apiBase}/caixa/retaguarda/emitente`);
    if (!resp.ok) return;
    const { emitente: e } = await resp.json();
    if (!e) return;

    if (form.regime_tributario_id && e.crt) {
      form.regime_tributario_id.value = String(e.crt) === "1" ? "1" : "3";
    }
    if (form.despesas_operacionais_pct && e.despesas_operacionais_padrao_pct != null) {
      form.despesas_operacionais_pct.value = Number(e.despesas_operacionais_padrao_pct).toFixed(2);
    }
    if (form.margem_lucro_pct && e.margem_lucro_padrao_pct != null) {
      form.margem_lucro_pct.value = Number(e.margem_lucro_padrao_pct).toFixed(2);
    }
    if (form.data_simulacao) {
      form.data_simulacao.value = new Date().toLocaleDateString("pt-BR");
    }
  } catch (_) {}
}

async function renderizarFormularioSimulador() {
  const host = document.getElementById("aba-rt-simulador");
  const inp = "width:100%; height:28px; padding:0 6px; border:1px inset #808080; font-weight:bold;";
  const lbl = "display:block; font-size:11px; font-weight:bold; color:var(--cor-primaria); margin-bottom:2px;";

  host.innerHTML = `
    <div style="display:grid; grid-template-columns:1.1fr 1fr; gap:12px;">
      <form id="form-simulador-rt" class="bevel-panel" style="padding:12px;">
        <div style="display:flex; justify-content:space-between; align-items:center; background:#1e293b; color:#38bdf8; padding:5px 8px; font-size:12px; font-weight:bold; margin-bottom:8px;">
          <span>1. DADOS DA COMPRA (NOTA DO FORNECEDOR)</span>
          <label class="btn-pdv" style="padding:2px 8px; font-size:11px; color:#0f172a; cursor:pointer; background:#e2e8f0;">
            📂 Carregar XML NF-e <input type="file" accept=".xml" onchange="window.retPrecificacaoRT.importarXml(event)" style="display:none;" />
          </label>
        </div>
        <select id="sel-item-xml-simulador" onchange="window.retPrecificacaoRT.selecionarItemXml(this.value)" style="display:none; width:100%; height:28px; margin-bottom:8px; background:#fef9c3; font-weight:bold;"></select>

        <div style="display:grid; grid-template-columns:repeat(3, 1fr); gap:8px; margin-bottom:10px;">
          <div><label style="${lbl}">Valor Produto (R$)*</label><input type="number" step="0.01" name="valor_produto" value="1000.00" required style="${inp} background:#ffff99;" /></div>
          <div><label style="${lbl}">Frete + Desp. (R$)</label><input type="number" step="0.01" name="frete" value="0.00" style="${inp}" /></div>
          <div><label style="${lbl}">Desconto (R$)</label><input type="number" step="0.01" name="desconto" value="0.00" style="${inp}" /></div>
          <div><label style="${lbl}">IPI Compra (R$)</label><input type="number" step="0.01" name="valor_ipi" value="100.00" style="${inp}" /></div>
          <div><label style="${lbl}">ICMS-ST Compra (R$)</label><input type="number" step="0.01" name="valor_icms_st" value="117.00" style="${inp}" /></div>
          <div><label style="${lbl}">ICMS Próprio (R$)</label><input type="number" step="0.01" name="valor_icms" value="180.00" style="${inp}" /></div>
          <div><label style="${lbl}">PIS Entrada (R$)</label><input type="number" step="0.01" name="valor_pis" value="16.50" style="${inp}" /></div>
          <div><label style="${lbl}">COFINS Entrada (R$)</label><input type="number" step="0.01" name="valor_cofins" value="76.00" style="${inp}" /></div>
          <div><label style="${lbl}">IBS + CBS Entrada (R$)</label><input type="number" step="0.01" name="valor_ibscbs_ent" value="7.28" style="${inp}" /></div>
        </div>

        <div style="background:#1e293b; color:#38bdf8; padding:5px 8px; font-size:12px; font-weight:bold; margin-bottom:8px;">2. PARÂMETROS DE VENDA DO VAREJISTA</div>
        <div style="display:grid; grid-template-columns:repeat(3, 1fr); gap:8px;">
          <div>
            <label style="${lbl}">Regime Emitente*</label>
            <select name="regime_tributario_id" style="${inp} background:#ffff99;">
              <option value="3" selected>3 - Lucro Real</option>
              <option value="2">2 - Lucro Presumido</option>
              <option value="1">1 - Simples Nacional</option>
            </select>
          </div>
          <div>
            <label style="${lbl}">Modelo Documento*</label>
            <select name="modelo_df" style="${inp} background:#ffff99;">
              <option value="65" selected>Mod. 65 (NFC-e Varejo)</option>
              <option value="55">Mod. 55 (NF-e Saída)</option>
            </select>
          </div>
          <div>
            <label style="${lbl}">Data Simulação*</label>
            <input type="text" name="data_simulacao" value="15/12/2026" onblur="window.Validadores && window.Validadores.validarData(this)" style="${inp} background:#dcfce7;" />
          </div>
          <div><label style="${lbl}">Desp. Operac. (%)</label><input type="number" step="0.01" name="despesas_operacionais_pct" value="15.00" style="${inp}" /></div>
          <div><label style="${lbl}">Margem Lucro (%)</label><input type="number" step="0.01" name="margem_lucro_pct" value="20.00" style="${inp}" /></div>
          <div><label style="${lbl}">ICMS Saída (%)</label><input type="number" step="0.01" name="aliq_icms_saida_pct" value="18.00" style="${inp}" /></div>
          <div><label style="${lbl}">PIS + COFINS Saída (%)</label><input type="number" step="0.01" name="aliq_pc_saida_pct" value="9.25" style="${inp}" /></div>
          <div><label style="${lbl}">Redução LC 214 (%)</label><input type="number" step="0.01" name="pred_aliq_ibscbs_pct" value="0.00" style="${inp}" /></div>
          <div><label style="${lbl}">Imposto Seletivo (%)</label><input type="number" step="0.01" name="aliq_is_produto_pct" value="0.00" style="${inp}" /></div>
        </div>

        <div style="margin-top:12px; display:flex; justify-content:space-between; align-items:center;">
          <label style="font-size:11px; font-weight:bold;"><input type="checkbox" name="ind_monofasico" /> Produto Monofásico (PIS/COFINS)</label>
          <button type="submit" class="btn-pdv" style="height:36px; padding:0 18px; color:#006600; font-size:13px;">⚡ AUDITAR &amp; CALCULAR</button>
        </div>
      </form>

      <div id="painel-resultado-simulador" class="bevel-panel" style="padding:12px; background:#f8fafc;">
        <div style="text-align:center; padding:60px 20px; color:#64748b;">
          Carregue o XML da nota do fornecedor ou informe os valores para auditar a base de cálculo de entrada e conferir o preço de venda sugerido.
        </div>
      </div>
    </div>
  `;

  const form = document.getElementById("form-simulador-rt");
  form.addEventListener("submit", executarSimulacaoRT);
  await aplicarParametrosEmitenteNoForm(form);
}
async function executarSimulacaoRT(e) {
  e.preventDefault();
  const fd = new FormData(e.target);
  const dataIso = window.Validadores ? window.Validadores.dataBrParaIso(fd.get("data_simulacao")) : "2026-12-15";
  const pcSaida = parseFloat(fd.get("aliq_pc_saida_pct") || "0");
  const ibsCbsEnt = parseFloat(fd.get("valor_ibscbs_ent") || "0");

  const payload = {
    entrada: {
      valor_produto: parseFloat(fd.get("valor_produto") || "0"),
      frete: parseFloat(fd.get("frete") || "0"),
      desconto: parseFloat(fd.get("desconto") || "0"),
      valor_ipi: parseFloat(fd.get("valor_ipi") || "0"),
      valor_icms_st: parseFloat(fd.get("valor_icms_st") || "0"),
      valor_icms: parseFloat(fd.get("valor_icms") || "0"),
      valor_pis: parseFloat(fd.get("valor_pis") || "0"),
      valor_cofins: parseFloat(fd.get("valor_cofins") || "0"),
      valor_ibs: +(ibsCbsEnt * 0.1).toFixed(2),
      valor_cbs: +(ibsCbsEnt * 0.9).toFixed(2),
    },
    saida: {
      modelo_df: fd.get("modelo_df"),
      regime_tributario_id: parseInt(fd.get("regime_tributario_id"), 10),
      data_simulacao: dataIso,
      despesas_operacionais_pct: parseFloat(fd.get("despesas_operacionais_pct") || "0"),
      margem_lucro_pct: parseFloat(fd.get("margem_lucro_pct") || "0"),
      aliq_icms_saida_pct: parseFloat(fd.get("aliq_icms_saida_pct") || "0"),
      aliq_pis_saida_pct: +(pcSaida * 0.178378).toFixed(4),
      aliq_cofins_saida_pct: +(pcSaida * 0.821622).toFixed(4),
      pred_aliq_ibscbs_pct: parseFloat(fd.get("pred_aliq_ibscbs_pct") || "0"),
      aliq_is_produto_pct: parseFloat(fd.get("aliq_is_produto_pct") || "0"),
      ind_monofasico: fd.get("ind_monofasico") === "on",
    },
  };

  try {
    const resp = await fetch(`${getApiPrecificacao()}/simular`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const res = await resp.json();
    if (!resp.ok) throw new Error(res.detail || "Falha ao calcular.");

    const aud = res.auditoria_fornecedor;
    const ap = res.apuracao_custo_entrada;
    const ant = res.metodologia_antiga;
    const nov = res.metodologia_reforma;
    const cmp = res.comparativo;
    const corDif = cmp.diferenca_preco_final <= 0 ? "#15803d" : "#b91c1c";
    const corAud = aud.status === "SOBREPRECO_DETECTADO" ? "#fef2f2" : (aud.status === "CONFORME" ? "#f0fdf4" : "#fffbeb");
    const bordaAud = aud.status === "SOBREPRECO_DETECTADO" ? "#dc2626" : (aud.status === "CONFORME" ? "#16a34a" : "#d97706");

    document.getElementById("painel-resultado-simulador").innerHTML = `
      <div style="background:${corAud}; border-left:4px solid ${bordaAud}; padding:8px 10px; margin-bottom:8px; font-size:11px; color:#1e293b;">
        <strong>🔍 AUDITORIA DA NOTA DO FORNECEDOR:</strong><br/>
        Base Limpa Esperada (vBC): <b>${fmtBRL(aud.base_limpa_esperada)}</b> |
        IBS/CBS Esperado (${aud.aliquota_referencia_pct}%): <b>${fmtBRL(aud.ibscbs_esperado)}</b> |
        Cobrado na Nota: <b>${fmtBRL(aud.ibscbs_cobrado_nota)}</b><br/>
        <span style="font-weight:bold; color:${bordaAud};">${aud.mensagem}</span>
      </div>

      <div style="background:#0f172a; color:#f8fafc; padding:8px 10px; border-radius:4px; margin-bottom:8px; font-size:11px;">
        <strong>APURAÇÃO DO CUSTO LÍQUIDO DO VAREJISTA:</strong>
        ${ap.possui_icms_st ? '<span style="background:#f59e0b; color:#000; padding:1px 5px; border-radius:3px; font-weight:bold; margin-left:4px;">COM ICMS-ST (Sem crédito/débito ICMS)</span>' : ''}<br/>
        Desembolso: <b>${fmtBRL(ap.desembolso_bruto)}</b> |
        Créditos Aproveitados: <b style="color:#4ade80;">-${fmtBRL(ap.creditos_abatidos.total)}</b> |
        Custo Líquido Real: <b style="color:#38bdf8; font-size:13px;">${fmtBRL(ap.custo_liquido_real)}</b>
      </div>

      <table class="tabela-produtos" style="width:100%; background:#fff; margin-bottom:8px;">
        <thead>
          <tr>
            <th>Indicador de Precificação</th>
            <th style="text-align:right;">Metodologia Antiga</th>
            <th style="text-align:right; background:#dbeafe;">Reforma (${nov.data_referencia})</th>
          </tr>
        </thead>
        <tbody>
          <tr><td>Custo Líquido Base</td><td style="text-align:right;">${fmtBRL(ant.custo_liquido)}</td><td style="text-align:right; font-weight:bold;">${fmtBRL(nov.custo_liquido)}</td></tr>
          <tr><td>Preço Base (vBC Operação)</td><td style="text-align:right;">${fmtBRL(ant.preco_base_operacao)}</td><td style="text-align:right;">${fmtBRL(nov.preco_base_operacao)}</td></tr>
          <tr><td>Tributos Por Dentro</td><td style="text-align:right;">${fmtBRL(ant.tributos_por_dentro)}</td><td style="text-align:right;">${fmtBRL(nov.tributos_por_dentro)}</td></tr>
          <tr><td>Tributos Por Fora (IS/IBS/CBS)</td><td style="text-align:right;">R$ 0,00</td><td style="text-align:right; color:#1d4ed8; font-weight:bold;">${fmtBRL(nov.tributos_por_fora)}</td></tr>
          <tr><td>Lucro Líquido Estimado</td><td style="text-align:right;">${fmtBRL(ant.lucro_liquido_estimado)}</td><td style="text-align:right;">${fmtBRL(nov.lucro_liquido_estimado)}</td></tr>
          <tr style="background:#f1f5f9; font-size:13px;">
            <td><b>PREÇO FINAL NA NOTA (${nov.modelo_documento})</b></td>
            <td style="text-align:right;"><b>${fmtBRL(ant.preco_final_nota)}</b></td>
            <td style="text-align:right; color:#0f172a;"><b>${fmtBRL(nov.preco_final_nota)}</b></td>
          </tr>
        </tbody>
      </table>

      <div style="padding:6px; border:1px solid ${corDif}; background:#fff; text-align:center; font-weight:bold; font-size:12px; color:${corDif};">
        ${cmp.impacto_resumo}: ${fmtBRL(cmp.diferenca_preco_final)} (${cmp.variacao_percentual}%)
      </div>
      ${window._callbackAplicarPrecoProduto ? `
        <button type="button" onclick="window._callbackAplicarPrecoProduto(${nov.preco_final_nota})"
          class="btn-pdv" style="width:100%; height:36px; margin-top:8px; background:#16a34a; color:#fff; font-size:13px;">
          ✅ Aplicar Preço Sugerido (${fmtBRL(nov.preco_final_nota)}) no Produto
        </button>
      ` : ""}
    `;
  } catch (err) {
    alert("Erro na simulação: " + err.message);
  }
}

export async function abrirModalSimuladorProduto(prod = {}, onAplicarPreco = null) {
  let modal = document.getElementById("modal-simulador-rt-overlay");
  if (!modal) {
    modal = document.createElement("div");
    modal.id = "modal-simulador-rt-overlay";
    modal.style.cssText = "position:fixed;inset:0;background:rgba(15,23,42,0.78);z-index:9999;display:flex;align-items:center;justify-content:center;padding:16px;";
    document.body.appendChild(modal);
  }

  modal.innerHTML = `
    <div style="background:#e2e8f0;border:2px solid #475569;width:96%;max-width:1180px;max-height:92vh;overflow-y:auto;padding:12px;border-radius:4px;">
      <div style="display:flex;justify-content:space-between;align-items:center;border-bottom:2px solid #94a3b8;padding-bottom:6px;margin-bottom:10px;">
        <strong style="color:#0f172a;font-size:14px;">🧮 SIMULAÇÃO RÁPIDA RT — ${prod.xprod || "PRODUTO EM EDIÇÃO"}</strong>
        <button type="button" onclick="window._callbackAplicarPrecoProduto=null;document.getElementById('modal-simulador-rt-overlay').remove()" class="btn-pdv" style="padding:2px 10px;color:#cc0000;">✕ Fechar</button>
      </div>
      <div id="aba-rt-simulador"></div>
    </div>
  `;

  window._callbackAplicarPrecoProduto = onAplicarPreco;
  await renderizarFormularioSimulador();

  const form = document.getElementById("form-simulador-rt");
  if (form) {
    if (prod.vuncom) form.valor_produto.value = Number(prod.vuncom).toFixed(2);
    if (prod.icms_picms != null) form.aliq_icms_saida_pct.value = Number(prod.icms_picms).toFixed(2);
    if (prod.pis_ppis != null || prod.cofins_pcofins != null) {
      form.aliq_pc_saida_pct.value = (Number(prod.pis_ppis || 0) + Number(prod.cofins_pcofins || 0)).toFixed(2);
    }
    if (prod.ibscbs_pred != null) form.pred_aliq_ibscbs_pct.value = Number(prod.ibscbs_pred).toFixed(2);
    if (form.ind_monofasico) form.ind_monofasico.checked = Number(prod.ind_monofasico || 0) === 1;
  }
}

window.retPrecificacaoRT = {
  abrir: abrirPrecificacaoRT,
  mudarAba: mudarAbaPrecificacao,
  importarXml: importarXmlParaSimulador,
  selecionarItemXml: preencherCamposItemXml,
  abrirModalProduto: abrirModalSimuladorProduto,
  ...cadastrosRtActions,
};
