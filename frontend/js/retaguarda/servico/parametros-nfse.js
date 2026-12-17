// ==========================================================================
// RETAGUARDA/SERVICO/PARAMETROS-NFSE.JS - Configuração Municipal NFS-e
// ==========================================================================
//Frontend: Modal CRUD retaguarda/servico/parametros-nfse.js (Parte 1: HTML)
const getApiParamNfse = () => `${window.API_URL || `${window.location.origin}/api/v1`}/retaguarda/os/parametros-nfse`;

let stateParamNfse = { lista: [], editandoId: null };

export async function abrirParametrosNfse() {
  let modal = document.getElementById("modal-param-nfse");
  if (!modal) {
    const inp = `width:100%;padding:6px;background:#1e293b;border:1px solid #475569;border-radius:5px;color:#fff;box-sizing:border-box;min-width:0;font-size:12px;`;
    const lbl = `display:block;font-size:10px;color:#94a3b8;margin-bottom:2px;`;
    const html = `
    <div id="modal-param-nfse" style="display:none;position:fixed;inset:0;background:rgba(2,6,23,0.92);z-index:9760;align-items:center;justify-content:center;font-family:sans-serif;">
      <div style="background:#0f172a;border:1px solid #38bdf8;border-radius:10px;width:95%;max-width:1100px;max-height:90vh;display:flex;flex-direction:column;color:#f8fafc;">
        <div style="display:flex;justify-content:space-between;align-items:center;padding:12px 18px;border-bottom:1px solid #1e293b;">
          <strong style="color:#38bdf8;font-size:15px;">🏛️ PARÂMETROS NFS-e POR MUNICÍPIO (PROVEDOR, RPS & RETENÇÕES)</strong>
          <button onclick="document.getElementById('modal-param-nfse').style.display='none'" style="background:#334155;border:none;color:#fff;padding:5px 12px;border-radius:5px;cursor:pointer;">✕ Fechar</button>
        </div>

        <div style="padding:14px 18px;border-bottom:1px solid #1e293b;background:#090d16;">
          <div style="display:grid;grid-template-columns:110px 1fr 65px 150px 1fr 1fr;gap:8px;margin-bottom:8px;">
            <div><label style="${lbl}">Cód. IBGE *</label><input id="pn-cmun" maxlength="7" placeholder="4205407" style="${inp}"></div>
            <div><label style="${lbl}">Município *</label><input id="pn-mun" placeholder="Nome do Município" style="${inp}"></div>
            <div><label style="${lbl}">UF *</label><input id="pn-uf" maxlength="2" style="${inp}text-transform:uppercase;"></div>
            <div><label style="${lbl}">Provedor NFS-e</label>
              <select id="pn-prov" style="${inp}">
                <option value="NACIONAL">Padrão Nacional (ADN)</option>
                <option value="ABRASF">ABRASF 2.04</option>
                <option value="IPM">IPM Sistemas</option>
                <option value="BETHA">Betha Sistemas</option>
              </select>
            </div>
            <div><label style="${lbl}">URL Webservice Homologação</label><input id="pn-url-hom" style="${inp}"></div>
            <div><label style="${lbl}">URL Webservice Produção</label><input id="pn-url-prod" style="${inp}"></div>
          </div>
          <div style="display:grid;grid-template-columns:100px 110px 115px 115px 115px 1fr;gap:8px;align-items:end;">
            <div><label style="${lbl}">Série RPS</label><input id="pn-serie" value="1" style="${inp}"></div>
            <div><label style="${lbl}">Último RPS</label><input id="pn-ultimo" type="number" value="0" style="${inp}"></div>
            <div><label style="${lbl}">ISS Padrão (%)</label><input id="pn-iss" type="number" step="0.01" value="2.00" style="${inp}"></div>
            <div><label style="${lbl}">Ret. IRRF (%)</label><input id="pn-irrf" type="number" step="0.01" value="0.00" style="${inp}"></div>
            <div><label style="${lbl}">Ret. CSRF (%)</label><input id="pn-csrf" type="number" step="0.01" value="0.00" style="${inp}"></div>
            <div style="display:flex;gap:6px;justify-content:flex-end;">
              <button onclick="window.retParamNfse.limpar()" style="padding:6px 12px;background:#334155;color:#fff;border:none;border-radius:5px;cursor:pointer;font-size:12px;">Limpar</button>
              <button onclick="window.retParamNfse.salvar()" style="padding:6px 16px;background:#16a34a;color:#fff;border:none;border-radius:5px;font-weight:bold;cursor:pointer;font-size:12px;">💾 Salvar Município</button>
            </div>
          </div>
        </div>

        <div style="padding:12px 18px;overflow-y:auto;flex:1;">
          <table style="width:100%;border-collapse:collapse;font-size:12px;">
            <thead style="background:#1e293b;color:#94a3b8;">
              <tr><th style="padding:6px;">IBGE</th><th style="padding:6px;text-align:left;">Município / UF</th><th style="padding:6px;">Provedor</th><th style="padding:6px;">Série / Últ. RPS</th><th style="padding:6px;text-align:right;">ISS %</th><th style="padding:6px;text-align:right;">IRRF / CSRF</th><th style="padding:6px;">Ações</th></tr>
            </thead>
            <tbody id="pn-tbody-lista"></tbody>
          </table>
        </div>
      </div>
    </div>`;
    document.body.insertAdjacentHTML("beforeend", html);
    modal = document.getElementById("modal-param-nfse");
  }
  modal.style.display = "flex";
  limparParamNfse();
  await carregarParametrosNfse();
}
//Frontend: Lógica CRUD retaguarda/servico/parametros-nfse.js (Parte 2: JS)
async function carregarParametrosNfse() {
  const resp = await fetch(getApiParamNfse());
  const data = await resp.json();
  stateParamNfse.lista = data.parametros || [];
  const tbody = document.getElementById("pn-tbody-lista");
  if (!tbody) return;
  tbody.innerHTML = stateParamNfse.lista.map(p => `
    <tr style="border-bottom:1px solid #1e293b;">
      <td style="padding:6px;text-align:center;color:#38bdf8;font-weight:bold;">${p.cmun}</td>
      <td style="padding:6px;">${p.municipio} - ${p.uf}</td>
      <td style="padding:6px;text-align:center;">${p.provedor_nfse}</td>
      <td style="padding:6px;text-align:center;">${p.serie_rps} / #${p.ultimo_rps}</td>
      <td style="padding:6px;text-align:right;">${Number(p.aliquota_iss_padrao).toFixed(2)}%</td>
      <td style="padding:6px;text-align:right;">${Number(p.reter_irrf_pct).toFixed(2)}% / ${Number(p.reter_csrf_pct).toFixed(2)}%</td>
      <td style="padding:6px;text-align:center;">
        <button onclick="window.retParamNfse.editar('${p.id}')" style="background:#0284c7;border:none;color:#fff;padding:3px 8px;border-radius:4px;cursor:pointer;font-size:11px;">Editar</button>
        <button onclick="window.retParamNfse.excluir('${p.id}')" style="background:#dc2626;border:none;color:#fff;padding:3px 8px;border-radius:4px;cursor:pointer;font-size:11px;">Excluir</button>
      </td>
    </tr>`).join("");
}

export function editarParamNfse(id) {
  const p = stateParamNfse.lista.find(x => x.id === id);
  if (!p) return;
  stateParamNfse.editandoId = p.id;
  document.getElementById("pn-cmun").value = p.cmun;
  document.getElementById("pn-mun").value = p.municipio;
  document.getElementById("pn-uf").value = p.uf;
  document.getElementById("pn-prov").value = p.provedor_nfse;
  document.getElementById("pn-url-hom").value = p.url_homologacao || "";
  document.getElementById("pn-url-prod").value = p.url_producao || "";
  document.getElementById("pn-serie").value = p.serie_rps || "1";
  document.getElementById("pn-ultimo").value = p.ultimo_rps ?? 0;
  document.getElementById("pn-iss").value = p.aliquota_iss_padrao ?? "2.00";
  document.getElementById("pn-irrf").value = p.reter_irrf_pct ?? "0.00";
  document.getElementById("pn-csrf").value = p.reter_csrf_pct ?? "0.00";
}

export function limparParamNfse() {
  stateParamNfse.editandoId = null;
  ["pn-cmun", "pn-mun", "pn-uf", "pn-url-hom", "pn-url-prod"].forEach(id => document.getElementById(id).value = "");
  document.getElementById("pn-prov").value = "NACIONAL";
  document.getElementById("pn-serie").value = "1";
  document.getElementById("pn-ultimo").value = "0";
  document.getElementById("pn-iss").value = "2.00";
  document.getElementById("pn-irrf").value = "0.00";
  document.getElementById("pn-csrf").value = "0.00";
}

export async function salvarParamNfse() {
  const payload = {
    cmun: document.getElementById("pn-cmun").value.trim(),
    municipio: document.getElementById("pn-mun").value.trim(),
    uf: document.getElementById("pn-uf").value.trim().toUpperCase(),
    provedor_nfse: document.getElementById("pn-prov").value,
    url_homologacao: document.getElementById("pn-url-hom").value.trim() || null,
    url_producao: document.getElementById("pn-url-prod").value.trim() || null,
    serie_rps: document.getElementById("pn-serie").value.trim() || "1",
    ultimo_rps: parseInt(document.getElementById("pn-ultimo").value || "0", 10),
    aliquota_iss_padrao: parseFloat(document.getElementById("pn-iss").value || "0"),
    reter_irrf_pct: parseFloat(document.getElementById("pn-irrf").value || "0"),
    reter_csrf_pct: parseFloat(document.getElementById("pn-csrf").value || "0"),
  };
  if (!payload.cmun || !payload.municipio || !payload.uf) return alert("Informe Cód. IBGE, Município e UF.");
  const url = stateParamNfse.editandoId ? `${getApiParamNfse()}/${stateParamNfse.editandoId}` : getApiParamNfse();
  const method = stateParamNfse.editandoId ? "PUT" : "POST";
  const resp = await fetch(url, { method, headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) });
  const data = await resp.json();
  if (!resp.ok) return alert(data.detail || "Erro ao salvar parâmetro.");
  alert(data.mensagem);
  limparParamNfse();
  await carregarParametrosNfse();
}

export async function excluirParamNfse(id) {
  if (!confirm("Remover configuração deste município?")) return;
  const resp = await fetch(`${getApiParamNfse()}/${id}`, { method: "DELETE" });
  if (resp.ok) await carregarParametrosNfse();
}

window.retParamNfse = {
  abrir: abrirParametrosNfse,
  editar: editarParamNfse,
  limpar: limparParamNfse,
  salvar: salvarParamNfse,
  excluir: excluirParamNfse,
};

