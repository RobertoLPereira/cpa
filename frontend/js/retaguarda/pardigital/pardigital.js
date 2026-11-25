// ==========================================================================
// RETAGUARDA/PARDIGITAL.JS - Parâmetros Digitais (CSC Homolog/Prod, Séries)
// ==========================================================================

function getApiPardigital() {
  return typeof API_URL !== "undefined"
    ? `${API_URL}/retaguarda/pardigital`
    : "http://localhost:8000/api/v1/retaguarda/pardigital";
}

function getApiEmitente() {
  return typeof API_URL !== "undefined"
    ? `${API_URL}/retaguarda/emitente`
    : "http://localhost:8000/api/v1/retaguarda/emitente";
}

function mascararChave(valor) {
  const str = String(valor || "").trim();
  if (str.length <= 8) return str;
  return `${str.slice(0, 6)}...${str.slice(-4)}`;
}

export async function abrirParametrosDigitais() {
  const container = document.getElementById("view-modulo-retaguarda");
  if (!container) return;

  container.innerHTML = `
    <div style="display:flex; justify-content:space-between; align-items:center; border-bottom:2px solid #cbd5e1; padding-bottom:10px; margin-bottom:12px;">
      <div>
        <h3 style="color:var(--cor-secundaria); font-size:18px; margin:0;">PARÂMETROS DIGITAIS &amp; CREDENCIAIS SEFAZ</h3>
        <span style="font-size:11px; color:#475569;">Configuração de CSC (Homologação e Produção), ID Token, Séries NF-e/NFC-e e Senhas de Certificado</span>
      </div>
      <button onclick="window.retPardigital.abrirFormulario(null)" class="btn-pdv" style="height:36px; padding:0 16px; font-size:12px; color:#006600;">
        + NOVO PARÂMETRO
      </button>
    </div>

    <div style="border:2px inset #808080; max-height:calc(100vh - 210px); overflow-y:auto; background:#fff;">
      <table class="tabela-produtos">
        <thead>
          <tr>
            <th style="width:60px; text-align:center;">ID</th>
            <th style="width:80px; text-align:center;">Série 55</th>
            <th style="width:80px; text-align:center;">Série 65</th>
            <th style="width:90px; text-align:center;">ID Token</th>
            <th>CSC Homologação (tpAmb=2)</th>
            <th>CSC Produção (tpAmb=1)</th>
            <th style="width:140px;">Versão (verProc)</th>
            <th style="width:110px; text-align:center;">Ações</th>
          </tr>
        </thead>
        <tbody id="ret-tbody-pardigital">
          <tr><td colspan="8" style="text-align:center; padding:20px;">Carregando parâmetros digitais...</td></tr>
        </tbody>
      </table>
    </div>
  `;

  await carregarListaPardigital();
}

export async function carregarListaPardigital() {
  const tbody = document.getElementById("ret-tbody-pardigital");
  if (!tbody) return;

  try {
    const resp = await fetch(getApiPardigital());
    const lista = await resp.json();
    if (!resp.ok) throw new Error(lista.detail || "Erro ao listar parâmetros digitais.");

    if (!Array.isArray(lista) || lista.length === 0) {
      tbody.innerHTML = `
        <tr>
          <td colspan="8" style="text-align:center; padding:24px; color:#666;">
            Nenhum parâmetro digital cadastrado. Clique em <b>+ NOVO PARÂMETRO</b> para configurar o CSC e as séries.
          </td>
        </tr>`;
      return;
    }

    tbody.innerHTML = lista.map((item) => `
      <tr>
        <td style="text-align:center; font-weight:bold;">${item.id}</td>
        <td style="text-align:center;">${item.serie55 || "1"}</td>
        <td style="text-align:center;">${item.serie65 || "1"}</td>
        <td style="text-align:center; font-weight:bold; color:#000080;">${item.idtoken || "-"}</td>
        <td style="font-family:monospace; font-size:11px;">${item.csc ? mascararChave(item.csc) : '<span style="color:#b45309;">Não informado</span>'}</td>
        <td style="font-family:monospace; font-size:11px;">${item.csc_prod ? mascararChave(item.csc_prod) : '<span style="color:#cc0000;">Não informado</span>'}</td>
        <td>${item.verproc || "PDV_REFORMA_1.0"}</td>
        <td style="text-align:center;">
          <button onclick="window.retPardigital.abrirFormulario(${item.id})" class="btn-pdv" style="padding:2px 6px;">Editar</button>
          <button onclick="window.retPardigital.excluir(${item.id})" class="btn-pdv" style="padding:2px 6px; color:#cc0000;">X</button>
        </td>
      </tr>
    `).join("");
  } catch (e) {
    tbody.innerHTML = `<tr><td colspan="8" style="text-align:center; padding:16px; color:#cc0000;">${e.message}</td></tr>`;
  }
}

export async function excluirPardigital(id) {
  if (!confirm(`Deseja realmente excluir o parâmetro digital #${id}?`)) return;
  try {
    const resp = await fetch(`${getApiPardigital()}/${id}`, { method: "DELETE" });
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.detail || "Erro ao excluir.");
    alert(data.mensagem);
    await carregarListaPardigital();
  } catch (e) {
    alert("Falha ao excluir: " + e.message);
  }
}
export async function abrirFormularioPardigital(parId = null) {
  let dados = {
    id: null,
    emitente_id: "",
    serie55: "1",
    serie65: "1",
    verproc: "PDV_REFORMA_1.0",
    idtoken: "",
    csc: "",
    csc_prod: "",
    senha_keystore: "",
    senha_truststore: "",
    senha_token: "",
  };

  let emitentes = [];
  try {
    const respEmit = await fetch(getApiEmitente());
    if (respEmit.ok) {
      const resJson = await respEmit.json();
      emitentes = Array.isArray(resJson) ? resJson : (resJson.emitentes || (resJson.id ? [resJson] : []));
    }
  } catch (_) {}

  if (parId) {
    try {
      const resp = await fetch(`${getApiPardigital()}/${parId}`);
      if (resp.ok) dados = await resp.json();
    } catch (e) {
      return alert("Erro ao carregar parâmetro digital: " + e.message);
    }
  }

  const container = document.getElementById("view-modulo-retaguarda");
  const estiloInput = "width:100%; height:30px; padding:0 6px; border:1px inset #808080; font-weight:bold;";
  const estiloLabel = "display:block; font-size:11px; font-weight:bold; color:var(--cor-primaria); margin-bottom:2px;";

  const optionsEmitente = emitentes.length > 0
    ? emitentes.map((em) => `<option value="${em.id}" ${em.id === dados.emitente_id ? "selected" : ""}>${em.cnpj} - ${em.xnome}</option>`).join("")
    : `<option value="${dados.emitente_id || ""}">Emitente Padrão da Loja</option>`;

  container.innerHTML = `
    <div style="display:flex; justify-content:space-between; align-items:center; border-bottom:2px solid #cbd5e1; padding-bottom:8px; margin-bottom:12px;">
      <h3 style="color:var(--cor-secundaria); margin:0;">${parId ? `EDITAR PARÂMETRO DIGITAL #${parId}` : "NOVO PARÂMETRO DIGITAL"}</h3>
      <button onclick="window.retPardigital.abrirLista()" class="btn-pdv" style="height:32px; padding:0 14px;">← Voltar para Lista</button>
    </div>

    <form id="form-pardigital-retaguarda" class="bevel-panel" style="padding:14px;">
      <div style="display:grid; grid-template-columns:repeat(4, 1fr); gap:12px;">
        <div style="grid-column:span 4;">
          <label style="${estiloLabel}">Empresa / Emitente Vinculado*</label>
          <select name="emitente_id" style="${estiloInput} background:#ffff99;">${optionsEmitente}</select>
        </div>

        <div>
          <label style="${estiloLabel}">Série NF-e (Mod. 55)*</label>
          <input name="serie55" maxlength="3" value="${dados.serie55 || "1"}" required style="${estiloInput} background:#ffff99;" />
        </div>
        <div>
          <label style="${estiloLabel}">Série NFC-e (Mod. 65)*</label>
          <input name="serie65" maxlength="3" value="${dados.serie65 || "1"}" required style="${estiloInput} background:#ffff99;" />
        </div>
        <div style="grid-column:span 2;">
          <label style="${estiloLabel}">Versão do Aplicativo (verProc)</label>
          <input name="verproc" maxlength="30" value="${dados.verproc || "PDV_REFORMA_1.0"}" style="${estiloInput}" />
        </div>

        <div style="grid-column:span 4; background:#1e293b; color:#f8fafc; padding:10px 12px; border-radius:6px; border-left:4px solid #38bdf8; margin-top:4px;">
          <strong style="color:#38bdf8; font-size:12px;">🔐 CREDENCIAIS QR CODE NFC-e (SEFAZ)</strong>
          <div style="font-size:11px; color:#cbd5e1; margin-top:2px;">
            O sistema selecionará automaticamente o <b>CSC de Homologação</b> ou <b>Produção</b> conforme o <code>tpAmb</code> da emissão.
          </div>
        </div>

        <div>
          <label style="${estiloLabel}">ID Token (6 dígitos)</label>
          <input name="idtoken" maxlength="6" placeholder="Ex: 000001" value="${dados.idtoken || ""}" style="${estiloInput} background:#ffff99;" />
        </div>
        <div style="grid-column:span 3;">
          <label style="${estiloLabel}">CSC Homologação (tpAmb = 2)</label>
          <input name="csc" maxlength="40" value="${dados.csc || ""}" style="${estiloInput} background:#ffff99; font-family:monospace;" />
        </div>

        <div style="grid-column:span 4;">
          <label style="${estiloLabel}">CSC Produção (tpAmb = 1)</label>
          <input name="csc_prod" maxlength="40" value="${dados.csc_prod || ""}" style="${estiloInput} background:#dcfce7; font-family:monospace;" />
        </div>

        <div>
          <label style="${estiloLabel}">Senha Keystore (.pfx)</label>
          <input name="senha_keystore" type="password" maxlength="20" value="${dados.senha_keystore || ""}" style="${estiloInput}" />
        </div>
        <div>
          <label style="${estiloLabel}">Senha Truststore</label>
          <input name="senha_truststore" type="password" maxlength="20" value="${dados.senha_truststore || ""}" style="${estiloInput}" />
        </div>
        <div>
          <label style="${estiloLabel}">Senha Token (A3)</label>
          <input name="senha_token" type="password" maxlength="20" value="${dados.senha_token || ""}" style="${estiloInput}" />
        </div>
      </div>

      <div style="display:flex; justify-content:flex-end; gap:10px; margin-top:16px; border-top:1px solid #cbd5e1; padding-top:12px;">
        <button type="button" onclick="window.retPardigital.abrirLista()" class="btn-pdv" style="height:36px; width:110px; color:#cc0000;">Cancelar</button>
        <button type="submit" class="btn-pdv" style="height:36px; width:170px; color:#006600; font-size:13px;">Salvar Parâmetros</button>
      </div>
    </form>
  `;

  document.getElementById("form-pardigital-retaguarda").addEventListener("submit", async (e) => {
    e.preventDefault();
    const payload = Object.fromEntries(new FormData(e.target).entries());
    try {
      const url = parId ? `${getApiPardigital()}/${parId}` : getApiPardigital();
      const resp = await fetch(url, {
        method: parId ? "PUT" : "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const res = await resp.json();
      if (!resp.ok) throw new Error(res.detail || "Erro ao salvar parâmetros digitais.");
      alert(res.mensagem || "Salvo com sucesso!");
      await abrirParametrosDigitais();
    } catch (err) {
      alert("Erro ao salvar: " + err.message);
    }
  });
}

window.retPardigital = {
  abrirLista: abrirParametrosDigitais,
  abrirFormulario: abrirFormularioPardigital,
  excluir: excluirPardigital,
};
