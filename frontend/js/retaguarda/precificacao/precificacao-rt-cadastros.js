// ==========================================================================
// RETAGUARDA/PRECIFICACAO-RT-CADASTROS.JS - CRUDs Vigências, Créditos e NCM
// ==========================================================================
import { getApiPrecificacao } from "./precificacao-rt.js";

let vigEditId = null;
let ncmEditId = null;

export function renderAbaVigencias(container) {
  const inp = `width:100%;padding:6px;background:#1e293b;border:1px solid #475569;border-radius:5px;color:#fff;box-sizing:border-box;font-size:12px;`;
  container.innerHTML = `
    <div style="display:grid;grid-template-columns:125px 125px 140px 95px 95px 165px 115px 1fr;gap:6px;background:#090d16;padding:10px;border-radius:6px;margin-bottom:10px;align-items:center;">
      <input id="vg-ini" type="date" style="${inp}">
      <input id="vg-fim" type="date" style="${inp}">
      <input id="vg-trib" placeholder="Tributo (CBS/IS)" style="${inp}text-transform:uppercase;">
      <input id="vg-aliq" type="number" step="0.01" placeholder="Alíq %" style="${inp}">
      <input id="vg-red" type="number" step="0.01" placeholder="Red %" style="${inp}">
      <select id="vg-tipo" style="${inp}">
        <option value="POR_FORA_FINAL">POR_FORA_FINAL</option>
        <option value="POR_FORA_BASE_IBSCBS">POR_FORA_BASE_IBSCBS</option>
        <option value="POR_DENTRO">POR_DENTRO</option>
        <option value="CUSTO_ENTRADA">CUSTO_ENTRADA</option>
      </select>
      <label style="font-size:11px;color:#cbd5e1;"><input id="vg-comp" type="checkbox"> Comp. 2026</label>
      <button onclick="window.retPrecificacaoRT.salvarVigencia()" style="padding:6px 10px;background:#16a34a;color:#fff;border:none;border-radius:5px;font-weight:bold;cursor:pointer;">+ Salvar</button>
    </div>
    <div style="border:2px inset #808080;max-height:calc(100vh - 240px);overflow-y:auto;background:#0f172a;color:#f8fafc;">
      <table style="width:100%;border-collapse:collapse;font-size:12px;">
        <thead style="background:#1e293b;color:#94a3b8;position:sticky;top:0;">
          <tr><th style="padding:6px;">Início</th><th style="padding:6px;">Fim</th><th style="padding:6px;">Tributo</th><th style="padding:6px;text-align:right;">Alíq %</th><th style="padding:6px;text-align:right;">Red %</th><th style="padding:6px;">Incidência</th><th style="padding:6px;">Ações</th></tr>
        </thead>
        <tbody id="tbody-vigencias"></tbody>
      </table>
    </div>`;
  carregarVigencias();
}

async function carregarVigencias() {
  const resp = await fetch(`${getApiPrecificacao()}/vigencias`);
  const data = await resp.json();
  window._cacheVigencias = Array.isArray(data) ? data : (data.vigencias || []);
  const tbody = document.getElementById("tbody-vigencias");
  if (!tbody) return;
  tbody.innerHTML = window._cacheVigencias.map(v => `
    <tr style="border-bottom:1px solid #1e293b;">
      <td style="padding:6px;text-align:center;">${v.data_inicio}</td>
      <td style="padding:6px;text-align:center;">${v.data_fim}</td>
      <td style="padding:6px;text-align:center;font-weight:bold;color:#38bdf8;">${v.tributo}</td>
      <td style="padding:6px;text-align:right;">${Number(v.aliquota_base).toFixed(2)}%</td>
      <td style="padding:6px;text-align:right;">${Number(v.fator_reducao).toFixed(2)}%</td>
      <td style="padding:6px;text-align:center;">${v.tipo_incidencia}</td>
      <td style="padding:6px;text-align:center;">
        <button onclick="window.retPrecificacaoRT.editarVigencia(${v.id})" style="background:#0284c7;border:none;color:#fff;padding:3px 7px;border-radius:4px;cursor:pointer;font-size:11px;">Editar</button>
        <button onclick="window.retPrecificacaoRT.excluirVigencia(${v.id})" style="background:#dc2626;border:none;color:#fff;padding:3px 7px;border-radius:4px;cursor:pointer;font-size:11px;">Excluir</button>
      </td>
    </tr>`).join("");
}

export function renderAbaRegrasCredito(container) {
  const inp = `padding:6px;background:#1e293b;border:1px solid #475569;border-radius:5px;color:#fff;font-size:12px;`;
  container.innerHTML = `
    <div style="display:grid;grid-template-columns:180px 160px 150px 160px 1fr;gap:8px;background:#090d16;padding:10px;border-radius:6px;margin-bottom:10px;align-items:center;">
      <select id="rc-regime" style="${inp}">
        <option value="1">1 - Simples Nacional</option>
        <option value="2">2 - Lucro Presumido</option>
        <option value="3">3 - Lucro Real</option>
      </select>
      <input id="rc-tributo" placeholder="Tributo (ex: IBS_PLENO)" style="${inp}text-transform:uppercase;">
      <label style="font-size:11px;color:#cbd5e1;"><input id="rc-cred" type="checkbox"> Gera Créd. Entrada</label>
      <label style="font-size:11px;color:#cbd5e1;"><input id="rc-fora" type="checkbox"> Recolhe Por Fora</label>
      <button onclick="window.retPrecificacaoRT.criarRegraCredito()" style="padding:6px 12px;background:#16a34a;color:#fff;border:none;border-radius:5px;font-weight:bold;cursor:pointer;justify-self:end;">+ Nova Regra</button>
    </div>
    <div style="border:2px inset #808080;max-height:calc(100vh - 240px);overflow-y:auto;background:#0f172a;color:#f8fafc;">
      <table style="width:100%;border-collapse:collapse;font-size:12px;">
        <thead style="background:#1e293b;color:#94a3b8;position:sticky;top:0;">
          <tr><th style="padding:6px;text-align:left;">Regime</th><th style="padding:6px;text-align:left;">Tributo</th><th style="padding:6px;">Crédito Entrada</th><th style="padding:6px;">Recolhe Por Fora</th><th style="padding:6px;">Ações</th></tr>
        </thead>
        <tbody id="tbody-regras-credito"></tbody>
      </table>
    </div>`;
  carregarRegrasCredito();
}
export function renderAbaRegrasNcm(container) {
  const inp = `width:100%;padding:6px;background:#1e293b;border:1px solid #475569;border-radius:5px;color:#fff;box-sizing:border-box;font-size:12px;`;
  container.innerHTML = `
    <div style="display:grid;grid-template-columns:110px 130px 1fr 85px 100px 95px 110px;gap:6px;background:#090d16;padding:10px;border-radius:6px;margin-bottom:10px;align-items:center;">
      <input id="rn-ncm" maxlength="8" placeholder="NCM Prefixo" style="${inp}">
      <input id="rn-anexo" placeholder="Anexo LC 214" style="${inp}">
      <input id="rn-desc" placeholder="Descrição da regra (ex: Cesta Básica Nacional)" style="${inp}">
      <input id="rn-cst" maxlength="3" value="200" placeholder="CST" style="${inp}">
      <input id="rn-cclass" maxlength="6" value="200003" placeholder="cClassTrib" style="${inp}">
      <input id="rn-red" type="number" step="0.01" value="100.00" placeholder="Red %" style="${inp}">
      <button onclick="window.retPrecificacaoRT.salvarRegraNcm()" style="padding:6px 10px;background:#16a34a;color:#fff;border:none;border-radius:5px;font-weight:bold;cursor:pointer;">💾 Salvar</button>
    </div>
    <div style="border:2px inset #808080;max-height:calc(100vh - 240px);overflow-y:auto;background:#0f172a;color:#f8fafc;">
      <table style="width:100%;border-collapse:collapse;font-size:12px;">
        <thead style="background:#1e293b;color:#94a3b8;position:sticky;top:0;">
          <tr><th style="padding:6px;">Prefixo NCM</th><th style="padding:6px;">Anexo</th><th style="padding:6px;text-align:left;">Descrição</th><th style="padding:6px;">CST / cClass</th><th style="padding:6px;text-align:right;">Redução %</th><th style="padding:6px;">Ações</th></tr>
        </thead>
        <tbody id="tbody-regras-ncm"></tbody>
      </table>
    </div>`;
  carregarRegrasNcm();
}

async function carregarRegrasCredito() {
  const nomes = { 1: "1 - Simples Nacional", 2: "2 - Lucro Presumido", 3: "3 - Lucro Real" };
  const resp = await fetch(`${getApiPrecificacao()}/regras-credito`);
  const data = await resp.json();
  const lista = Array.isArray(data) ? data : (data.regras || []);
  const tbody = document.getElementById("tbody-regras-credito");
  if (!tbody) return;
  tbody.innerHTML = lista.map(r => `
    <tr style="border-bottom:1px solid #1e293b;">
      <td style="padding:6px;">${nomes[r.regime_tributario_id] || r.regime_tributario_id}</td>
      <td style="padding:6px;font-weight:bold;color:#38bdf8;">${r.tributo}</td>
      <td style="padding:6px;text-align:center;"><input type="checkbox" ${r.gera_credito_entrada ? "checked" : ""} onchange="window.retPrecificacaoRT.toggleRegraCredito(${r.id}, ${r.regime_tributario_id}, '${r.tributo}', this.checked, ${Boolean(r.recolhe_por_fora_saida)})"></td>
      <td style="padding:6px;text-align:center;"><input type="checkbox" ${r.recolhe_por_fora_saida ? "checked" : ""} onchange="window.retPrecificacaoRT.toggleRegraCredito(${r.id}, ${r.regime_tributario_id}, '${r.tributo}', ${Boolean(r.gera_credito_entrada)}, this.checked)"></td>
      <td style="padding:6px;text-align:center;"><button onclick="window.retPrecificacaoRT.excluirRegraCredito(${r.id})" style="background:#dc2626;border:none;color:#fff;padding:3px 8px;border-radius:4px;cursor:pointer;font-size:11px;">Excluir</button></td>
    </tr>`).join("");
}

async function carregarRegrasNcm() {
  const resp = await fetch(`${getApiPrecificacao()}/regras-ncm`);
  const data = await resp.json();
  window._cacheRegrasNcm = Array.isArray(data) ? data : (data.regras_ncm || []);
  const tbody = document.getElementById("tbody-regras-ncm");
  if (!tbody) return;
  tbody.innerHTML = window._cacheRegrasNcm.map(r => `
    <tr style="border-bottom:1px solid #1e293b;">
      <td style="padding:6px;text-align:center;color:#38bdf8;font-weight:bold;">${r.ncm_prefixo}</td>
      <td style="padding:6px;text-align:center;">${r.anexo_lc214}</td>
      <td style="padding:6px;">${r.descricao_regra}</td>
      <td style="padding:6px;text-align:center;">${r.ibscbs_cst} / ${r.cclasstrib}</td>
      <td style="padding:6px;text-align:right;color:#34d399;font-weight:bold;">${Number(r.perc_reducao).toFixed(2)}%</td>
      <td style="padding:6px;text-align:center;">
        <button onclick="window.retPrecificacaoRT.editarRegraNcm(${r.id})" style="background:#0284c7;border:none;color:#fff;padding:3px 7px;border-radius:4px;cursor:pointer;font-size:11px;">Editar</button>
        <button onclick="window.retPrecificacaoRT.excluirRegraNcm(${r.id})" style="background:#dc2626;border:none;color:#fff;padding:3px 7px;border-radius:4px;cursor:pointer;font-size:11px;">Excluir</button>
      </td>
    </tr>`).join("");
}

export const cadastrosRtActions = {
  async criarRegraCredito() {
    const payload = {
      regime_tributario_id: parseInt(document.getElementById("rc-regime").value, 10),
      tributo: document.getElementById("rc-tributo").value.trim().toUpperCase(),
      gera_credito_entrada: document.getElementById("rc-cred").checked,
      recolhe_por_fora_saida: document.getElementById("rc-fora").checked,
    };
    if (!payload.tributo) return alert("Informe o tributo.");
    const resp = await fetch(`${getApiPrecificacao()}/regras-credito`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) });
    if (!resp.ok) return alert((await resp.json()).detail || "Erro ao criar regra.");
    document.getElementById("rc-tributo").value = "";
    carregarRegrasCredito();
  },
  async toggleRegraCredito(id, regimeId, tributo, geraCred, recolheFora) {
    await fetch(`${getApiPrecificacao()}/regras-credito/${id}`, { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ regime_tributario_id: regimeId, tributo, gera_credito_entrada: geraCred, recolhe_por_fora_saida: recolheFora }) });
  },
  async excluirRegraCredito(id) {
    if (!confirm("Excluir esta regra?")) return;
    await fetch(`${getApiPrecificacao()}/regras-credito/${id}`, { method: "DELETE" });
    carregarRegrasCredito();
  },
  editarVigencia(id) {
    const v = (window._cacheVigencias || []).find(x => x.id === id);
    if (!v) return;
    vigEditId = v.id;
    document.getElementById("vg-ini").value = v.data_inicio;
    document.getElementById("vg-fim").value = v.data_fim;
    document.getElementById("vg-trib").value = v.tributo;
    document.getElementById("vg-aliq").value = v.aliquota_base;
    document.getElementById("vg-red").value = v.fator_reducao;
    document.getElementById("vg-tipo").value = v.tipo_incidencia;
    document.getElementById("vg-comp").checked = Boolean(v.compensavel_legado);
  },
  async salvarVigencia() {
    const payload = { data_inicio: document.getElementById("vg-ini").value, data_fim: document.getElementById("vg-fim").value, tributo: document.getElementById("vg-trib").value.trim().toUpperCase(), aliquota_base: parseFloat(document.getElementById("vg-aliq").value || "0"), fator_reducao: parseFloat(document.getElementById("vg-red").value || "0"), tipo_incidencia: document.getElementById("vg-tipo").value, compensavel_legado: document.getElementById("vg-comp").checked };
    if (!payload.data_inicio || !payload.data_fim || !payload.tributo) return alert("Preencha datas e tributo.");
    const url = vigEditId ? `${getApiPrecificacao()}/vigencias/${vigEditId}` : `${getApiPrecificacao()}/vigencias`;
    const resp = await fetch(url, { method: vigEditId ? "PUT" : "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) });
    if (!resp.ok) return alert((await resp.json()).detail || "Erro ao salvar vigência.");
    vigEditId = null;
    carregarVigencias();
  },
  async excluirVigencia(id) {
    if (!confirm("Remover esta vigência?")) return;
    await fetch(`${getApiPrecificacao()}/vigencias/${id}`, { method: "DELETE" });
    carregarVigencias();
  },
  editarRegraNcm(id) {
    const r = (window._cacheRegrasNcm || []).find(x => x.id === id);
    if (!r) return;
    ncmEditId = r.id;
    document.getElementById("rn-ncm").value = r.ncm_prefixo;
    document.getElementById("rn-anexo").value = r.anexo_lc214;
    document.getElementById("rn-desc").value = r.descricao_regra;
    document.getElementById("rn-cst").value = r.ibscbs_cst;
    document.getElementById("rn-cclass").value = r.cclasstrib;
    document.getElementById("rn-red").value = r.perc_reducao;
  },
  async salvarRegraNcm() {
    const payload = { ncm_prefixo: document.getElementById("rn-ncm").value.trim(), anexo_lc214: document.getElementById("rn-anexo").value.trim(), descricao_regra: document.getElementById("rn-desc").value.trim(), ibscbs_cst: document.getElementById("rn-cst").value.trim(), cclasstrib: document.getElementById("rn-cclass").value.trim(), perc_reducao: parseFloat(document.getElementById("rn-red").value || "0") };
    if (!payload.ncm_prefixo || !payload.descricao_regra) return alert("Informe NCM e descrição.");
    const url = ncmEditId ? `${getApiPrecificacao()}/regras-ncm/${ncmEditId}` : `${getApiPrecificacao()}/regras-ncm`;
    const resp = await fetch(url, { method: ncmEditId ? "PUT" : "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) });
    if (!resp.ok) return alert((await resp.json()).detail || "Erro ao salvar regra NCM.");
    ncmEditId = null;
    carregarRegrasNcm();
  },
  async excluirRegraNcm(id) {
    if (!confirm("Remover regra NCM?")) return;
    await fetch(`${getApiPrecificacao()}/regras-ncm/${id}`, { method: "DELETE" });
    carregarRegrasNcm();
  },
};
