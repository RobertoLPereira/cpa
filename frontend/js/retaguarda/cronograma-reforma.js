// ==========================================================================
// RETAGUARDA/CRONOGRAMA-REFORMA.JS - Parâmetros Anuais LC 214/2025 (2026-2033)
// ==========================================================================
const API_CRONOGRAMA = "http://localhost:8000/api/v1/caixa/retaguarda/cronograma-reforma";
let anosCarregados = [];

export function abrirCronogramaReforma() {
  let modal = document.getElementById("modal-cronograma-reforma");
  if (!modal) {
    injetarModalCronogramaReforma();
    modal = document.getElementById("modal-cronograma-reforma");
  }
  modal.style.display = "flex";
  carregarCronogramaReforma();
}

export function fecharCronogramaReforma() {
  const modal = document.getElementById("modal-cronograma-reforma");
  if (modal) modal.style.display = "none";
}

function injetarModalCronogramaReforma() {
  const anoAtual = new Date().getFullYear();
  const html = `
  <div id="modal-cronograma-reforma" style="display:none;position:fixed;inset:0;background:rgba(2,6,23,0.88);z-index:9670;align-items:center;justify-content:center;font-family:sans-serif;">
    <div style="background:#0f172a;border:1px solid #334155;border-radius:10px;width:95%;max-width:1150px;max-height:90vh;display:flex;flex-direction:column;color:#f8fafc;box-shadow:0 20px 50px rgba(0,0,0,0.7);">
      
      <div style="display:flex;justify-content:space-between;align-items:center;padding:15px 22px;border-bottom:1px solid #1e293b;">
        <div>
          <strong style="color:#38bdf8;font-size:16px;">CRONOGRAMA REFORMA TRIBUTÁRIA (2026–2033 • LC 214/2025)</strong>
          <div style="font-size:11px;color:#94a3b8;">Ano vigente detectado no servidor: <b style="color:#4ade80;">${anoAtual}</b> • Clique em Editar para ajustar alíquotas de referência</div>
        </div>
        <button onclick="window.retCronograma.fechar()" style="background:#1e293b;border:1px solid #475569;color:#f8fafc;padding:6px 12px;border-radius:6px;cursor:pointer;font-weight:bold;">✕ Fechar</button>
      </div>

      <!-- Formulário de Edição do Ano -->
      <div id="cr-form-box" style="display:none;padding:14px 22px;background:#1e293b;border-bottom:1px solid #334155;">
        <div style="display:flex;justify-content:space-between;margin-bottom:10px;">
          <strong id="cr-form-titulo" style="color:#fbbf24;font-size:13px;">Editando Ano</strong>
          <button onclick="document.getElementById('cr-form-box').style.display='none'" style="background:none;border:none;color:#cbd5e1;cursor:pointer;">✕ Cancelar</button>
        </div>
        <input id="cr-ano" type="hidden">
        <div style="display:grid;grid-template-columns:repeat(6,1fr);gap:10px;font-size:11px;">
          <div style="grid-column:span 2;">
            <label>Descrição da Fase</label>
            <input id="cr-desc" type="text" maxlength="100" style="width:100%;padding:6px;background:#0f172a;border:1px solid #475569;border-radius:4px;color:#fff;box-sizing:border-box;">
          </div>
          <div>
            <label>IBS UF Ref. (%)</label>
            <input id="cr-ibs-uf" type="number" step="0.0001" style="width:100%;padding:6px;background:#0f172a;border:1px solid #475569;border-radius:4px;color:#fff;box-sizing:border-box;">
          </div>
          <div>
            <label>IBS Mun. Ref. (%)</label>
            <input id="cr-ibs-mun" type="number" step="0.0001" style="width:100%;padding:6px;background:#0f172a;border:1px solid #475569;border-radius:4px;color:#fff;box-sizing:border-box;">
          </div>
          <div>
            <label>CBS Ref. (%)</label>
            <input id="cr-cbs" type="number" step="0.0001" style="width:100%;padding:6px;background:#0f172a;border:1px solid #475569;border-radius:4px;color:#fff;box-sizing:border-box;">
          </div>
          <div>
            <label>Redução ICMS (%)</label>
            <input id="cr-red-icms" type="number" step="0.01" style="width:100%;padding:6px;background:#0f172a;border:1px solid #475569;border-radius:4px;color:#fff;box-sizing:border-box;">
          </div>
          <div style="grid-column:span 3;">
            <label>PIS / COFINS no Ano</label>
            <select id="cr-ext-pis" style="width:100%;padding:6px;background:#0f172a;border:1px solid #475569;border-radius:4px;color:#fff;box-sizing:border-box;">
              <option value="0">0 - Mantém cobrança normal de PIS/COFINS</option>
              <option value="1">1 - Extinto (Zera PIS/COFINS automaticamente)</option>
            </select>
          </div>
          <div style="grid-column:span 3;">
            <label>Composição do Total da Nota (vNF)</label>
            <select id="cr-soma-vnf" style="width:100%;padding:6px;background:#0f172a;border:1px solid #475569;border-radius:4px;color:#fff;box-sizing:border-box;">
              <option value="0">0 - Informativo (Não soma ao total a pagar - 2026)</option>
              <option value="1">1 - Efetivo (Soma IBS + CBS ao total da nota - 2027+)</option>
            </select>
          </div>
        </div>
        <div style="margin-top:12px;text-align:right;">
          <button onclick="window.retCronograma.salvar()" style="padding:7px 18px;background:#16a34a;color:#fff;border:none;border-radius:5px;font-weight:bold;font-size:12px;cursor:pointer;">💾 Salvar Parâmetros do Ano</button>
        </div>
      </div>

      <!-- Grade Anual -->
      <div style="padding:14px 22px;overflow-y:auto;flex:1;">
        <table style="width:100%;border-collapse:collapse;font-size:12px;">
          <thead>
            <tr style="background:#1e293b;color:#38bdf8;text-align:left;">
              <th style="padding:8px;">Ano</th>
              <th style="padding:8px;">Fase da Transição</th>
              <th style="padding:8px;text-align:right;">IBS UF</th>
              <th style="padding:8px;text-align:right;">IBS Mun</th>
              <th style="padding:8px;text-align:right;">CBS</th>
              <th style="padding:8px;text-align:right;">Red. ICMS</th>
              <th style="padding:8px;text-align:center;">PIS/COFINS</th>
              <th style="padding:8px;text-align:center;">Total vNF</th>
              <th style="padding:8px;text-align:center;">Ação</th>
            </tr>
          </thead>
          <tbody id="cr-tbody"></tbody>
        </table>
      </div>
    </div>
  </div>`;
  document.body.insertAdjacentHTML("beforeend", html);
}
export async function carregarCronogramaReforma() {
  const tbody = document.getElementById("cr-tbody");
  const anoAtual = new Date().getFullYear();
  tbody.innerHTML = `<tr><td colspan="9" style="padding:16px;text-align:center;color:#94a3b8;">Carregando cronograma...</td></tr>`;

  try {
    const resp = await fetch(API_CRONOGRAMA);
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.detail || "Erro ao carregar cronograma.");

    anosCarregados = data.anos || [];
    tbody.innerHTML = anosCarregados.map(a => {
      const ativo = Number(a.ano) === anoAtual;
      return `
        <tr style="border-bottom:1px solid #1e293b;background:${ativo ? "rgba(56,189,248,0.12)" : "transparent"};">
          <td style="padding:8px;font-weight:bold;color:${ativo ? "#4ade80" : "#38bdf8"};">
            ${a.ano} ${ativo ? "★" : ""}
          </td>
          <td style="padding:8px;">${a.descricao_fase}</td>
          <td style="padding:8px;text-align:right;">${Number(a.p_ibs_uf_ref).toFixed(4)}%</td>
          <td style="padding:8px;text-align:right;">${Number(a.p_ibs_mun_ref).toFixed(4)}%</td>
          <td style="padding:8px;text-align:right;">${Number(a.p_cbs_ref).toFixed(4)}%</td>
          <td style="padding:8px;text-align:right;color:#fbbf24;">${Number(a.perc_reducao_icms).toFixed(2)}%</td>
          <td style="padding:8px;text-align:center;">${Number(a.extinguir_pis_cofins) === 1 ? "Extinto" : "Vigente"}</td>
          <td style="padding:8px;text-align:center;">${Number(a.somar_ibscbs_vnf) === 1 ? "Soma no Total" : "Informativo"}</td>
          <td style="padding:8px;text-align:center;">
            <button onclick="window.retCronograma.editar(${a.ano})" style="padding:4px 10px;background:#0284c7;color:#fff;border:none;border-radius:4px;cursor:pointer;font-size:11px;">Editar</button>
          </td>
        </tr>
      `;
    }).join("");
  } catch (e) {
    tbody.innerHTML = `<tr><td colspan="9" style="padding:16px;text-align:center;color:#f87171;">${e.message}</td></tr>`;
  }
}

function editarAnoCronograma(ano) {
  const reg = anosCarregados.find(x => Number(x.ano) === Number(ano));
  if (!reg) return;

  document.getElementById("cr-form-titulo").innerText = `Editando Parâmetros Fiscais — Ano ${reg.ano}`;
  document.getElementById("cr-ano").value = reg.ano;
  document.getElementById("cr-desc").value = reg.descricao_fase;
  document.getElementById("cr-ibs-uf").value = reg.p_ibs_uf_ref;
  document.getElementById("cr-ibs-mun").value = reg.p_ibs_mun_ref;
  document.getElementById("cr-cbs").value = reg.p_cbs_ref;
  document.getElementById("cr-red-icms").value = reg.perc_reducao_icms;
  document.getElementById("cr-ext-pis").value = String(reg.extinguir_pis_cofins);
  document.getElementById("cr-soma-vnf").value = String(reg.somar_ibscbs_vnf);
  document.getElementById("cr-form-box").style.display = "block";
}

async function salvarAnoCronograma() {
  const ano = document.getElementById("cr-ano").value;
  const payload = {
    descricao_fase: document.getElementById("cr-desc").value.trim(),
    p_ibs_uf_ref: parseFloat(document.getElementById("cr-ibs-uf").value) || 0,
    p_ibs_mun_ref: parseFloat(document.getElementById("cr-ibs-mun").value) || 0,
    p_cbs_ref: parseFloat(document.getElementById("cr-cbs").value) || 0,
    perc_reducao_icms: parseFloat(document.getElementById("cr-red-icms").value) || 0,
    extinguir_pis_cofins: parseInt(document.getElementById("cr-ext-pis").value, 10) || 0,
    somar_ibscbs_vnf: parseInt(document.getElementById("cr-soma-vnf").value, 10) || 0
  };

  try {
    const resp = await fetch(`${API_CRONOGRAMA}/${ano}`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload)
    });
    const res = await resp.json();
    if (!resp.ok) throw new Error(res.detail || "Erro ao salvar.");

    document.getElementById("cr-form-box").style.display = "none";
    alert(res.mensagem);
    carregarCronogramaReforma();
  } catch (e) {
    alert("Erro: " + e.message);
  }
}

window.retCronograma = {
  abrir: abrirCronogramaReforma,
  fechar: fecharCronogramaReforma,
  carregar: carregarCronogramaReforma,
  editar: editarAnoCronograma,
  salvar: salvarAnoCronograma
};
