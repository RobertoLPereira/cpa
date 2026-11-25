// ==========================================================================
// RETAGUARDA/BASE-NCM-ADMIN.JS - Manutenção da Base Mestra NCM/TIPI/LC 214
// ==========================================================================
import { recompilarBaseFiscalJsonNoServidor } from "./ncm-setores.js";
import {getApiBaseUrl} from "../state.js";
function getApiFiscal() {
  return typeof API_URL !== "undefined" ? `${getApiBaseUrl()}/retaguarda/fiscal` : "http://localhost:8000/api/v1/retaguarda/fiscal";
}

let apenasCondicionais = false;
let listaNcmCache = [];
let timerBuscaNcm = null;

export async function abrirBaseNcmAdmin() {
  const container = document.getElementById("view-modulo-retaguarda");
  if (!container) return;

  container.innerHTML = `
    <div style="display:flex; justify-content:space-between; align-items:center; border-bottom:2px solid #cbd5e1; padding-bottom:10px; margin-bottom:12px;">
      <div>
        <h3 style="color:var(--cor-secundaria); font-size:18px; margin:0;">BASE MESTRA FISCAL (TIPI 2026 + NESH + OMA + LC 214)</h3>
        <span style="font-size:11px; color:#475569;">Consulta e manutenção de regras NCM/Ex, exigências legais da Cesta Básica e compilação do JSON offline</span>
      </div>
      <div style="display:flex; gap:8px;">
        <button onclick="window.retBaseNcm.novoEx()" class="btn-pdv" style="height:36px; padding:0 14px; font-size:12px; color:#000080; font-weight:bold;">
            + NOVO EX TARIFÁRIO
        </button>
        <button id="btn-admin-gerar-json" onclick="window.retBaseNcm.gerarJson()" class="btn-pdv" style="height:36px; padding:0 16px; font-size:12px; color:#006600; font-weight:bold;">
            ⚡ GERAR BASE JSON
        </button>
      </div>
    </div>

    <div style="display:flex; gap:8px; align-items:center; margin-bottom:10px; flex-wrap:wrap;">
      <input id="ret-ncm-busca" type="text" placeholder="Pesquisar por NCM (ex: 19059090), descrição TIPI ou Anexo LC 214..."
             style="flex:1; min-width:240px; height:32px; padding:0 10px; border:2px inset #808080; background:#ffff99; font-weight:bold; color:#000080;" />
      <button onclick="window.retBaseNcm.buscar()" class="btn-pdv" style="height:32px; padding:0 14px;">Pesquisar</button>
      <button onclick="window.retBaseNcm.filtrar(false)" class="btn-pdv" style="height:32px;">Todos NCMs</button>
      <button onclick="window.retBaseNcm.filtrar(true)" class="btn-pdv" style="height:32px; color:#b45309;">Somente Condicionais (LC 214)</button>
    </div>

    <div style="border:2px inset #808080; max-height:calc(100vh - 245px); overflow-y:auto; background:#fff;">
      <table class="tabela-produtos">
        <thead>
          <tr>
            <th style="width:85px;">NCM</th>
            <th style="width:45px; text-align:center;">Ex</th>
            <th>Descrição Hierárquica Reversa (TIPI 2026)</th>
            <th style="width:170px;">Enquadramento LC 214</th>
            <th style="width:95px; text-align:center;">CST / Red.</th>
            <th style="width:95px; text-align:right;">IBPT F/E</th>
            <th style="width:75px; text-align:center;">Ação</th>
          </tr>
        </thead>
        <tbody id="ret-tbody-ncm">
          <tr><td colspan="7" style="text-align:center; padding:20px;">Carregando base fiscal...</td></tr>
        </tbody>
      </table>
    </div>
  `;

  const inp = document.getElementById("ret-ncm-busca");
  inp.addEventListener("keydown", (e) => {
    if (e.key === "Enter") {
      clearTimeout(timerBuscaNcm);
      buscarNcmConhecimento();
    }
  });
  inp.addEventListener("input", () => {
    clearTimeout(timerBuscaNcm);
    timerBuscaNcm = setTimeout(() => buscarNcmConhecimento(), 280);
  });

  await buscarNcmConhecimento();
}

export async function filtrarNcmConhecimento(somenteCond) {
  apenasCondicionais = somenteCond;
  await buscarNcmConhecimento();
}

export async function buscarNcmConhecimento() {
  const q = document.getElementById("ret-ncm-busca")?.value || "";
  const tbody = document.getElementById("ret-tbody-ncm");
  if (!tbody) return;

  tbody.innerHTML = `<tr><td colspan="7" style="text-align:center; padding:16px;">Consultando base mestra...</td></tr>`;
  try {
    const params = new URLSearchParams({ q, apenas_condicionais: String(apenasCondicionais), limite: "80" });
    const resp = await fetch(`${getApiFiscal()}/conhecimento?${params.toString()}`);
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.detail || "Erro ao consultar NCMs.");

    listaNcmCache = data.itens || [];
    if (listaNcmCache.length === 0) {
      tbody.innerHTML = `<tr><td colspan="7" style="text-align:center; padding:20px; color:#666;">Nenhum NCM encontrado.</td></tr>`;
      return;
    }

    tbody.innerHTML = listaNcmCache.map((it) => {
      const corRegra = it.lc214_tipo_regra === "CONDICIONAL_EX" ? "color:#b45309; font-weight:bold;" : it.lc214_pred > 0 ? "color:#16a34a;" : "";
      return `
        <tr>
          <td style="font-weight:bold; color:#000080;">${it.ncm}</td>
          <td style="text-align:center;">${it.ex || "-"}</td>
          <td style="font-size:11px;">${it.descricao_reversa}</td>
          <td style="font-size:11px; ${corRegra}">${it.lc214_anexo}</td>
          <td style="text-align:center;">${it.lc214_cst} (${Number(it.lc214_pred).toFixed(0)}%)</td>
          <td style="text-align:right; font-size:11px;white-space:nowrap;">${Number(it.ibpt_nac_fed).toFixed(1)}% / ${Number(it.ibpt_est).toFixed(1)}%</td>
          <td style="text-align:center;">
            <button onclick="window.retBaseNcm.editar(${it.id})" class="btn-pdv" style="padding:2px 8px;">Editar</button>
          </td>
        </tr>
      `;
    }).join("");
  } catch (e) {
    tbody.innerHTML = `<tr><td colspan="7" style="text-align:center; padding:16px; color:#cc0000;">${e.message}</td></tr>`;
  }
}
export function editarNcmConhecimento(id) {
  const reg = listaNcmCache.find((x) => x.id === id);
  if (!reg) return;

  const container = document.getElementById("view-modulo-retaguarda");
  const estiloInput = "width:100%; height:30px; padding:0 6px; border:1px inset #808080; font-weight:bold;";
  const estiloLabel = "display:block; font-size:11px; font-weight:bold; color:var(--cor-primaria); margin-bottom:2px;";

  container.innerHTML = `
    <div style="display:flex; justify-content:space-between; align-items:center; border-bottom:2px solid #cbd5e1; padding-bottom:8px; margin-bottom:12px;">
      <h3 style="color:var(--cor-secundaria); margin:0;">EDITAR REGRA FISCAL: NCM ${reg.ncm} ${reg.ex ? `(Ex ${reg.ex})` : ""}</h3>
      <button onclick="window.retBaseNcm.abrir()" class="btn-pdv" style="height:32px; padding:0 14px;">← Voltar para Base NCM</button>
    </div>

    <form id="form-ncm-conhecimento" class="bevel-panel" style="padding:14px;">
      <div style="display:grid; grid-template-columns:repeat(4, 1fr); gap:12px;">
        <div style="grid-column:span 2;"><label style="${estiloLabel}">Descrição Curta (TIPI)*</label><input name="descricao_curta" value="${(reg.descricao_curta || "").replace(/"/g, "&quot;")}" required style="${estiloInput} background:#ffff99;" /></div>
        <div><label style="${estiloLabel}">Setor Varejo</label><input name="setor_varejo" value="${reg.setor_varejo || "Geral"}" style="${estiloInput}" /></div>
        <div>
          <label style="${estiloLabel}">Tipo de Regra LC 214/2025</label>
          <select name="lc214_tipo_regra" style="${estiloInput} background:#ffff99;">
            <option value="INTEGRAL" ${reg.lc214_tipo_regra === "INTEGRAL" ? "selected" : ""}>INTEGRAL (Padrão)</option>
            <option value="INCONDICIONAL" ${reg.lc214_tipo_regra === "INCONDICIONAL" ? "selected" : ""}>INCONDICIONAL (Todo o NCM)</option>
            <option value="CONDICIONAL_EX" ${reg.lc214_tipo_regra === "CONDICIONAL_EX" ? "selected" : ""}>CONDICIONAL_EX (Exige Descrição Legal)</option>
          </select>
        </div>

        <div style="grid-column:span 4;"><label style="${estiloLabel}">Descrição Hierárquica Reversa Completa (TIPI 2026)*</label><input name="descricao_reversa" value="${(reg.descricao_reversa || "").replace(/"/g, "&quot;")}" required style="${estiloInput}" /></div>

        <div style="grid-column:span 2;"><label style="${estiloLabel}">Anexo / Enquadramento LC 214/2025*</label><input name="lc214_anexo" value="${reg.lc214_anexo || ""}" required style="${estiloInput} background:#ffff99;" /></div>
        <div><label style="${estiloLabel}">CST IBS/CBS*</label><input name="lc214_cst" maxlength="3" value="${reg.lc214_cst || "000"}" required style="${estiloInput} background:#ffff99;" /></div>
        <div><label style="${estiloLabel}">cClassTrib*</label><input name="lc214_cclasstrib" maxlength="10" value="${reg.lc214_cclasstrib || "000001"}" required style="${estiloInput}" /></div>

        <div><label style="${estiloLabel}">Redução Alíquota (%)</label><input name="lc214_pred" type="number" step="0.01" value="${Number(reg.lc214_pred || 0).toFixed(2)}" style="${estiloInput} text-align:right;" /></div>
        <div>
          <label style="${estiloLabel}">Monofásico?</label>
          <select name="ind_monofasico" style="${estiloInput}">
            <option value="0" ${Number(reg.ind_monofasico) === 0 ? "selected" : ""}>0 - Não</option>
            <option value="1" ${Number(reg.ind_monofasico) === 1 ? "selected" : ""}>1 - Sim</option>
          </select>
        </div>
        <div><label style="${estiloLabel}">IBPT Federal (%)</label><input name="ibpt_nac_fed" type="number" step="0.01" value="${Number(reg.ibpt_nac_fed || 0).toFixed(2)}" style="${estiloInput} text-align:right;" /></div>
        <div><label style="${estiloLabel}">IBPT Estadual (%)</label><input name="ibpt_est" type="number" step="0.01" value="${Number(reg.ibpt_est || 0).toFixed(2)}" style="${estiloInput} text-align:right;" /></div>

        <div style="grid-column:span 4;">
          <label style="${estiloLabel}">Exigência Legal para Benefício (usada pelo motor semântico quando CONDICIONAL_EX)</label>
          <input name="lc214_exigencia_legal" value="${(reg.lc214_exigencia_legal || "").replace(/"/g, "&quot;")}" placeholder="Ex: Pão comum cocção massa farinha de trigo fermento biológico água e sal" style="${estiloInput} background:#ffff99;" />
        </div>
        <div style="grid-column:span 4;">
          <label style="${estiloLabel}">Palavras-Chave / Sinônimos Populares do Varejo (separados por vírgula)</label>
          <input name="palavras_chave_varejo" value="${(reg.palavras_chave_varejo || "").replace(/"/g, "&quot;")}" placeholder="Ex: moringa, cha de ervas, folhas secas, ora pro nobis" style="${estiloInput}" />
        </div>
        <div style="grid-column:span 2;">
          <label style="${estiloLabel}">Notas Explicativas (NESH 7ª Ed.)</label>
          <textarea name="regras_nesh_posicao" rows="3" style="width:100%; padding:6px; border:1px inset #808080; font-size:11px;">${reg.regras_nesh_posicao || ""}</textarea>
        </div>
        <div style="grid-column:span 2;">
          <label style="${estiloLabel}">Pareceres de Classificação (OMA)</label>
          <textarea name="pareceres_oma" rows="3" style="width:100%; padding:6px; border:1px inset #808080; font-size:11px;">${reg.pareceres_oma || ""}</textarea>
        </div>
      </div>

      <div style="margin-top:16px; display:flex; justify-content:flex-end; gap:10px; border-top:1px solid #cbd5e1; padding-top:12px;">
        <button type="button" onclick="window.retBaseNcm.abrir()" class="btn-pdv" style="height:36px; width:110px; color:#cc0000;">Cancelar</button>
        <button type="submit" class="btn-pdv" style="height:36px; width:190px; color:#006600; font-size:13px;">SALVAR REGRA NCM</button>
      </div>
    </form>
  `;

  document.getElementById("form-ncm-conhecimento").addEventListener("submit", async (e) => {
    e.preventDefault();
    const raw = Object.fromEntries(new FormData(e.target).entries());
    const payload = {
      ...raw,
      lc214_pred: parseFloat(raw.lc214_pred || "0"),
      ind_monofasico: parseInt(raw.ind_monofasico || "0", 10),
      ibpt_nac_fed: parseFloat(raw.ibpt_nac_fed || "0"),
      ibpt_est: parseFloat(raw.ibpt_est || "0"),
    };
    try {
      const resp = await fetch(`${getApiFiscal()}/conhecimento/${id}`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const res = await resp.json();
      if (!resp.ok) throw new Error(res.detail || "Erro ao salvar regra NCM.");
      alert(`${res.mensagem}\n\nLembre-se de clicar em "⚡ GERAR BASE JSON" para publicar a alteração no PDV!`);
      await abrirBaseNcmAdmin();
    } catch (err) {
      alert("Erro: " + err.message);
    }
  });
}

export async function gerarBaseJsonPeloAdmin() {
  const btn = document.getElementById("btn-admin-gerar-json");
  if (btn) {
    btn.disabled = true;
    btn.innerText = "⏳ COMPILANDO JSON...";
  }
  try {
    const res = await recompilarBaseFiscalJsonNoServidor();
    alert(`Base JSON compilada com sucesso!\n• NCMs ativos: ${res.total_ncms}\n• Arquivo: ${res.arquivo}`);
  } catch (e) {
    alert("Erro ao compilar JSON: " + e.message);
  } finally {
    if (btn) {
      btn.disabled = false;
      btn.innerText = "⚡ GERAR BASE JSON";
    }
  }
}
export function abrirFormularioNovoEx() {
  const container = document.getElementById("view-modulo-retaguarda");
  const estiloInput = "width:100%; height:30px; padding:0 6px; border:1px inset #808080; font-weight:bold;";
  const estiloLabel = "display:block; font-size:11px; font-weight:bold; color:var(--cor-primaria); margin-bottom:2px;";

  container.innerHTML = `
    <div style="display:flex; justify-content:space-between; align-items:center; border-bottom:2px solid #cbd5e1; padding-bottom:8px; margin-bottom:12px;">
      <h3 style="color:var(--cor-secundaria); margin:0;">CADASTRAR NOVO EX TARIFÁRIO / EXCEÇÃO LC 214</h3>
      <button onclick="window.retBaseNcm.abrir()" class="btn-pdv" style="height:32px; padding:0 14px;">← Voltar para Base NCM</button>
    </div>

    <form id="form-novo-ex-ncm" class="bevel-panel" style="padding:14px;">
      <div style="display:grid; grid-template-columns:repeat(4, 1fr); gap:12px;">
        <div><label style="${estiloLabel}">NCM Base (8 dígitos)*</label><input name="ncm" maxlength="8" required placeholder="Ex: 19059090" style="${estiloInput} background:#ffff99;" /></div>
        <div><label style="${estiloLabel}">Código Ex (2 dígitos)*</label><input name="ex" maxlength="2" required placeholder="Ex: 01" style="${estiloInput} background:#ffff99;" /></div>
        <div><label style="${estiloLabel}">Setor Varejo</label><input name="setor_varejo" value="Padaria / Mercearia" style="${estiloInput}" /></div>
        <div>
          <label style="${estiloLabel}">Tipo de Regra LC 214</label>
          <select name="lc214_tipo_regra" style="${estiloInput}">
            <option value="INCONDICIONAL" selected>INCONDICIONAL (Exceção Beneficiada)</option>
            <option value="INTEGRAL">INTEGRAL (Tributação Padrão)</option>
          </select>
        </div>

        <div style="grid-column:span 4;"><label style="${estiloLabel}">Descrição Específica do Ex (Texto Legal)*</label><input name="descricao_curta" required placeholder="Ex: Pão do tipo comum (farinha de trigo, fermento biológico, água e sal)" style="${estiloInput} background:#ffff99;" /></div>

        <div style="grid-column:span 2;"><label style="${estiloLabel}">Anexo / Enquadramento LC 214/2025*</label><input name="lc214_anexo" value="Anexo I - Cesta Básica" required style="${estiloInput} background:#ffff99;" /></div>
        <div><label style="${estiloLabel}">CST IBS/CBS*</label><input name="lc214_cst" maxlength="3" value="200" required style="${estiloInput}" /></div>
        <div><label style="${estiloLabel}">cClassTrib*</label><input name="lc214_cclasstrib" maxlength="10" value="200001" required style="${estiloInput}" /></div>

        <div><label style="${estiloLabel}">Redução Alíquota (%)</label><input name="lc214_pred" type="number" step="0.01" value="100.00" style="${estiloInput} text-align:right;" /></div>
        <div><label style="${estiloLabel}">IBPT Federal (%)</label><input name="ibpt_nac_fed" type="number" step="0.01" value="4.20" style="${estiloInput} text-align:right;" /></div>
        <div><label style="${estiloLabel}">IBPT Estadual (%)</label><input name="ibpt_est" type="number" step="0.01" value="7.00" style="${estiloInput} text-align:right;" /></div>
      </div>

      <div style="margin-top:16px; display:flex; justify-content:flex-end; gap:10px; border-top:1px solid #cbd5e1; padding-top:12px;">
        <button type="button" onclick="window.retBaseNcm.abrir()" class="btn-pdv" style="height:36px; width:110px; color:#cc0000;">Cancelar</button>
        <button type="submit" class="btn-pdv" style="height:36px; width:190px; color:#006600; font-size:13px;">SALVAR NOVO EX</button>
      </div>
    </form>
  `;

  document.getElementById("form-novo-ex-ncm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const raw = Object.fromEntries(new FormData(e.target).entries());
    const payload = {
      ...raw,
      descricao_reversa: "",
      lc214_pred: parseFloat(raw.lc214_pred || "0"),
      ibpt_nac_fed: parseFloat(raw.ibpt_nac_fed || "0"),
      ibpt_est: parseFloat(raw.ibpt_est || "0"),
    };
    try {
      const resp = await fetch(`${getApiFiscal()}/conhecimento`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const res = await resp.json();
      if (!resp.ok) throw new Error(res.detail || "Erro ao criar Ex.");
      alert(`${res.mensagem}\n\nClique em "⚡ GERAR BASE JSON" para publicar no PDV!`);
      await abrirBaseNcmAdmin();
    } catch (err) {
      alert("Erro: " + err.message);
    }
  });
}

window.retBaseNcm = {
  abrir: abrirBaseNcmAdmin,
  buscar: buscarNcmConhecimento,
  filtrar: filtrarNcmConhecimento,
  editar: editarNcmConhecimento,
  gerarJson: gerarBaseJsonPeloAdmin,
  novoEx: abrirFormularioNovoEx
};
