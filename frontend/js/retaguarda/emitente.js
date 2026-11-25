// ==========================================================================
// RETAGUARDA/EMITENTE.JS - Cadastro e Parametrização Fiscal do Emitente
// ==========================================================================
const API_EMITENTE = "http://localhost:8000/api/v1/caixa/retaguarda/emitente";

export function abrirDadosEmitente() {
  let modal = document.getElementById("modal-ret-emitente");
  if (!modal) {
    injetarModalEmitente();
    modal = document.getElementById("modal-ret-emitente");
  }
  modal.style.display = "flex";
  carregarDadosEmitente();
}

export function fecharDadosEmitente() {
  const modal = document.getElementById("modal-ret-emitente");
  if (modal) modal.style.display = "none";
}

function injetarModalEmitente() {
  const html = `
  <div id="modal-ret-emitente" style="display:none;position:fixed;inset:0;background:rgba(2,6,23,0.9);z-index:9690;align-items:center;justify-content:center;font-family:sans-serif;">
    <div style="background:#0f172a;border:1px solid #38bdf8;border-radius:10px;width:94%;max-width:960px;max-height:90vh;display:flex;flex-direction:column;color:#f8fafc;box-shadow:0 20px 50px rgba(0,0,0,0.75);">
      
      <div style="display:flex;justify-content:space-between;align-items:center;padding:15px 22px;border-bottom:1px solid #1e293b;">
        <div>
          <strong style="color:#38bdf8;font-size:16px;">🏢 DADOS DO EMITENTE & PARÂMETROS FISCAIS</strong>
          <div style="font-size:11px;color:#94a3b8;">Configuração cadastral, Regime Tributário (CRT) e Token CSC para emissão de NFC-e/NF-e</div>
        </div>
        <button onclick="window.retEmitente.fechar()" style="background:#1e293b;border:1px solid #475569;color:#f8fafc;padding:6px 12px;border-radius:6px;cursor:pointer;font-weight:bold;">✕ Fechar</button>
      </div>

      <div style="padding:18px 22px;overflow-y:auto;flex:1;font-size:12px;">
        <div style="color:#38bdf8;font-weight:bold;margin-bottom:8px;border-bottom:1px solid #1e293b;padding-bottom:4px;">1. IDENTIFICAÇÃO E REGIME TRIBUTÁRIO</div>
        <div style="display:grid;grid-template-columns:repeat(4,1fr);gap:10px;margin-bottom:16px;">
          <div>
            <label style="display:block;font-size:11px;color:#94a3b8;margin-bottom:3px;">CNPJ *</label>
            <input id="em-cnpj" type="text" maxlength="18" style="width:100%;padding:7px;background:#1e293b;border:1px solid #475569;border-radius:5px;color:#fff;box-sizing:border-box;">
          </div>
          <div style="grid-column:span 2;">
            <label style="display:block;font-size:11px;color:#94a3b8;margin-bottom:3px;">Razão Social *</label>
            <input id="em-xnome" type="text" maxlength="60" style="width:100%;padding:7px;background:#1e293b;border:1px solid #475569;border-radius:5px;color:#fff;box-sizing:border-box;">
          </div>
          <div>
            <label style="display:block;font-size:11px;color:#94a3b8;margin-bottom:3px;">Inscrição Estadual (IE) *</label>
            <input id="em-ie" type="text" maxlength="14" style="width:100%;padding:7px;background:#1e293b;border:1px solid #475569;border-radius:5px;color:#fff;box-sizing:border-box;">
          </div>
          <div style="grid-column:span 2;">
            <label style="display:block;font-size:11px;color:#94a3b8;margin-bottom:3px;">Nome Fantasia</label>
            <input id="em-xfant" type="text" maxlength="60" style="width:100%;padding:7px;background:#1e293b;border:1px solid #475569;border-radius:5px;color:#fff;box-sizing:border-box;">
          </div>
          <div>
            <label style="display:block;font-size:11px;color:#94a3b8;margin-bottom:3px;">Regime Tributário (CRT) *</label>
            <select id="em-crt" style="width:100%;padding:7px;background:#1e293b;border:1px solid #475569;border-radius:5px;color:#fff;box-sizing:border-box;">
              <option value="1">1 - Simples Nacional</option>
              <option value="2">2 - Simples Nacional (Excesso Sublimite)</option>
              <option value="3">3 - Regime Normal (Lucro Presumido / Real)</option>
            </select>
          </div>
          <div>
            <label style="display:block;font-size:11px;color:#94a3b8;margin-bottom:3px;">CNAE Principal</label>
            <input id="em-cnae" type="text" maxlength="7" style="width:100%;padding:7px;background:#1e293b;border:1px solid #475569;border-radius:5px;color:#fff;box-sizing:border-box;">
          </div>
        </div>

        <div style="color:#38bdf8;font-weight:bold;margin-bottom:8px;border-bottom:1px solid #1e293b;padding-bottom:4px;">2. ENDEREÇO FISCAL (PADRÃO IBGE)</div>
        <div style="display:grid;grid-template-columns:repeat(6,1fr);gap:10px;margin-bottom:16px;">
          <div>
            <label style="display:block;font-size:11px;color:#94a3b8;margin-bottom:3px;">CEP *</label>
            <input id="em-cep" type="text" maxlength="9" style="width:100%;padding:7px;background:#1e293b;border:1px solid #475569;border-radius:5px;color:#fff;box-sizing:border-box;">
          </div>
          <div style="grid-column:span 3;">
            <label style="display:block;font-size:11px;color:#94a3b8;margin-bottom:3px;">Logradouro *</label>
            <input id="em-xlgr" type="text" maxlength="60" style="width:100%;padding:7px;background:#1e293b;border:1px solid #475569;border-radius:5px;color:#fff;box-sizing:border-box;">
          </div>
          <div>
            <label style="display:block;font-size:11px;color:#94a3b8;margin-bottom:3px;">Número *</label>
            <input id="em-nro" type="text" maxlength="10" style="width:100%;padding:7px;background:#1e293b;border:1px solid #475569;border-radius:5px;color:#fff;box-sizing:border-box;">
          </div>
          <div>
            <label style="display:block;font-size:11px;color:#94a3b8;margin-bottom:3px;">Bairro *</label>
            <input id="em-xbairro" type="text" maxlength="60" style="width:100%;padding:7px;background:#1e293b;border:1px solid #475569;border-radius:5px;color:#fff;box-sizing:border-box;">
          </div>
          <div style="grid-column:span 2;">
            <label style="display:block;font-size:11px;color:#94a3b8;margin-bottom:3px;">Município *</label>
            <input id="em-xmun" type="text" maxlength="60" style="width:100%;padding:7px;background:#1e293b;border:1px solid #475569;border-radius:5px;color:#fff;box-sizing:border-box;">
          </div>
          <div>
            <label style="display:block;font-size:11px;color:#94a3b8;margin-bottom:3px;">Cód. IBGE Mun. *</label>
            <input id="em-cmun" type="text" maxlength="7" style="width:100%;padding:7px;background:#1e293b;border:1px solid #475569;border-radius:5px;color:#fff;box-sizing:border-box;">
          </div>
          <div>
            <label style="display:block;font-size:11px;color:#94a3b8;margin-bottom:3px;">UF *</label>
            <input id="em-uf" type="text" maxlength="2" style="width:100%;padding:7px;background:#1e293b;border:1px solid #475569;border-radius:5px;color:#fff;text-transform:uppercase;box-sizing:border-box;">
          </div>
          <div style="grid-column:span 2;">
            <label style="display:block;font-size:11px;color:#94a3b8;margin-bottom:3px;">Telefone</label>
            <input id="em-fone" type="text" maxlength="14" style="width:100%;padding:7px;background:#1e293b;border:1px solid #475569;border-radius:5px;color:#fff;box-sizing:border-box;">
          </div>
        </div>

        <div style="color:#fbbf24;font-weight:bold;margin-bottom:8px;border-bottom:1px solid #1e293b;padding-bottom:4px;">3. CREDENCIAIS NFC-e (QR CODE SEFAZ)</div>
        <div style="display:grid;grid-template-columns:1fr 3fr;gap:10px;">
          <div>
            <label style="display:block;font-size:11px;color:#94a3b8;margin-bottom:3px;">ID Token CSC (ex: 000001)</label>
            <input id="em-csc-id" type="text" maxlength="6" style="width:100%;padding:7px;background:#1e293b;border:1px solid #475569;border-radius:5px;color:#fff;box-sizing:border-box;">
          </div>
          <div>
            <label style="display:block;font-size:11px;color:#94a3b8;margin-bottom:3px;">Código de Segurança do Contribuinte (CSC Token)</label>
            <input id="em-csc-token" type="text" maxlength="60" style="width:100%;padding:7px;background:#1e293b;border:1px solid #475569;border-radius:5px;color:#fff;box-sizing:border-box;">
          </div>
        </div>
      </div>

      <div style="padding:14px 22px;border-top:1px solid #1e293b;display:flex;justify-content:flex-end;gap:10px;background:#090d16;">
        <button onclick="window.retEmitente.fechar()" style="padding:8px 16px;background:#334155;color:#fff;border:none;border-radius:6px;cursor:pointer;font-size:12px;">Cancelar</button>
        <button onclick="window.retEmitente.salvar()" style="padding:8px 20px;background:#16a34a;color:#fff;border:none;border-radius:6px;font-weight:bold;cursor:pointer;font-size:12px;">💾 Salvar Dados do Emitente</button>
      </div>
    </div>
  </div>`;
  document.body.insertAdjacentHTML("beforeend", html);
}
export async function carregarDadosEmitente() {
  try {
    const resp = await fetch(API_EMITENTE);
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.detail || "Erro ao carregar emitente.");

    const e = data.emitente;
    if (!e) return;

    document.getElementById("em-cnpj").value = e.cnpj || "";
    document.getElementById("em-xnome").value = e.xnome || "";
    document.getElementById("em-xfant").value = e.xfant || "";
    document.getElementById("em-ie").value = e.ie || "";
    document.getElementById("em-cnae").value = e.cnae || "";
    document.getElementById("em-crt").value = String(e.crt || "1");
    document.getElementById("em-cep").value = e.cep || "";
    document.getElementById("em-xlgr").value = e.xlgr || "";
    document.getElementById("em-nro").value = e.nro || "";
    document.getElementById("em-xbairro").value = e.xbairro || "";
    document.getElementById("em-xmun").value = e.xmun || "";
    document.getElementById("em-cmun").value = e.cmun || "";
    document.getElementById("em-uf").value = e.uf || "";
    document.getElementById("em-fone").value = e.fone || "";
    document.getElementById("em-csc-id").value = e.csc_id || "";
    document.getElementById("em-csc-token").value = e.csc_token || "";
  } catch (err) {
    alert("Erro: " + err.message);
  }
}

export async function salvarDadosEmitente() {
  const payload = {
    cnpj: document.getElementById("em-cnpj").value.trim(),
    xnome: document.getElementById("em-xnome").value.trim(),
    xfant: document.getElementById("em-xfant").value.trim() || null,
    ie: document.getElementById("em-ie").value.trim(),
    cnae: document.getElementById("em-cnae").value.trim() || null,
    crt: document.getElementById("em-crt").value,
    cep: document.getElementById("em-cep").value.trim(),
    xlgr: document.getElementById("em-xlgr").value.trim(),
    nro: document.getElementById("em-nro").value.trim(),
    xbairro: document.getElementById("em-xbairro").value.trim(),
    xmun: document.getElementById("em-xmun").value.trim(),
    cmun: document.getElementById("em-cmun").value.trim(),
    uf: document.getElementById("em-uf").value.trim().toUpperCase(),
    fone: document.getElementById("em-fone").value.trim() || null,
    csc_id: document.getElementById("em-csc-id").value.trim() || null,
    csc_token: document.getElementById("em-csc-token").value.trim() || null
  };

  if (!payload.cnpj || !payload.xnome || !payload.ie || !payload.xlgr || !payload.cmun || !payload.uf) {
    return alert("Preencha todos os campos obrigatórios (*).");
  }

  try {
    const resp = await fetch(API_EMITENTE, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload)
    });
    const res = await resp.json();
    if (!resp.ok) throw new Error(res.detail || "Falha ao salvar emitente.");

    alert(res.mensagem);
    fecharDadosEmitente();
  } catch (err) {
    alert("Erro ao salvar: " + err.message);
  }
}

window.retEmitente = {
  abrir: abrirDadosEmitente,
  fechar: fecharDadosEmitente,
  carregar: carregarDadosEmitente,
  salvar: salvarDadosEmitente
};
