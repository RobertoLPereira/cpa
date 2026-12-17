// ==========================================================================
// RETAGUARDA/EMITENTE.JS - Cadastro Fiscal do Emitente & CNAEs Autorizados
// ==========================================================================
const getApiEmitente = () => `${window.API_URL || `${window.location.origin}/api/v1`}/caixa/retaguarda/emitente`;
const getApiOsBase = () => `${window.API_URL || `${window.location.origin}/api/v1`}/retaguarda/os`;

export function abrirDadosEmitente() {
  let modal = document.getElementById("modal-ret-emitente");
  if (modal) modal.remove();
  injetarModalEmitente();
  modal = document.getElementById("modal-ret-emitente");
  modal.style.display = "flex";
  carregarDadosEmitente();
  carregarCnaesEmitente();
}

export function fecharDadosEmitente() {
  const modal = document.getElementById("modal-ret-emitente");
  if (modal) modal.style.display = "none";
}

function injetarModalEmitente() {
  const inp = `width:100%;padding:7px;background:#1e293b;border:1px solid #475569;border-radius:5px;color:#fff;box-sizing:border-box;min-width:0;`;
  const lbl = `display:block;font-size:11px;color:#94a3b8;margin-bottom:3px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;`;

  const html = `
  <div id="modal-ret-emitente" style="display:none;position:fixed;inset:0;background:rgba(2,6,23,0.9);z-index:9690;align-items:center;justify-content:center;font-family:sans-serif;">
    <div style="background:#0f172a;border:1px solid #38bdf8;border-radius:10px;width:95%;max-width:1040px;max-height:92vh;display:flex;flex-direction:column;color:#f8fafc;box-shadow:0 20px 50px rgba(0,0,0,0.75);">
      <div style="display:flex;justify-content:space-between;align-items:center;padding:14px 22px;border-bottom:1px solid #1e293b;">
        <div>
          <strong style="color:#38bdf8;font-size:16px;">🏢 DADOS DO EMITENTE &amp; PARÂMETROS FISCAIS</strong>
          <div style="font-size:11px;color:#94a3b8;">Configuração cadastral, Regime Tributário (CRT), CNAEs Secundários e LC 214/2025</div>
        </div>
        <button onclick="window.retEmitente.fechar()" style="background:#1e293b;border:1px solid #475569;color:#f8fafc;padding:6px 12px;border-radius:6px;cursor:pointer;font-weight:bold;">✕ Fechar</button>
      </div>

      <div style="padding:16px 22px;overflow-y:auto;flex:1;font-size:12px;">
        <div style="color:#38bdf8;font-weight:bold;margin-bottom:8px;border-bottom:1px solid #1e293b;padding-bottom:4px;">1. IDENTIFICAÇÃO, REGIME TRIBUTÁRIO E RAMO DE ATIVIDADE</div>
        <div style="display:grid;grid-template-columns:150px 1fr 140px 140px;gap:10px;margin-bottom:10px;">
          <div><label style="${lbl}">CNPJ *</label><input id="em-cnpj" type="text" maxlength="18" style="${inp}"></div>
          <div><label style="${lbl}">Razão Social *</label><input id="em-xnome" type="text" maxlength="60" style="${inp}"></div>
          <div><label style="${lbl}">Inscr. Estadual (IE) *</label><input id="em-ie" type="text" maxlength="14" style="${inp}"></div>
          <div><label style="${lbl}">Inscr. Municipal (IM)</label><input id="em-im" type="text" maxlength="20" style="${inp}"></div>
        </div>
        <div style="display:grid;grid-template-columns:1.3fr 1.4fr 1.1fr 110px;gap:10px;margin-bottom:14px;">
          <div><label style="${lbl}">Nome Fantasia</label><input id="em-xfant" type="text" maxlength="60" style="${inp}"></div>
          <div>
            <label style="${lbl}">Regime Tributário (CRT) *</label>
            <select id="em-crt" style="${inp}">
              <option value="1">1 - Simples Nacional</option>
              <option value="2">2 - Simples Nacional (Excesso Sublimite)</option>
              <option value="3">3 - Regime Normal (Lucro Presumido / Real)</option>
              <option value="4">4 - MEI (Microempreendedor Individual)</option>
            </select>
          </div>
          <div>
            <label style="${lbl}">Ramo de Atividade *</label>
            <select id="em-ramo" style="${inp}">
              <option value="COMERCIO">Comércio / Varejo</option>
              <option value="OFICINA_OS">Oficina / Assistência (OS + Peças)</option>
              <option value="SERVICOS_SAUDE">Saúde / Odontologia / Clínica</option>
            </select>
          </div>
          <div><label style="${lbl}">CNAE Principal</label><input id="em-cnae" type="text" maxlength="12" style="${inp}"></div>
        </div>

        <div style="background:#090d16;border:1px solid #1e293b;border-radius:6px;padding:10px;margin-bottom:16px;">
          <div style="color:#a78bfa;font-weight:bold;margin-bottom:6px;font-size:11px;">1B. ATIVIDADES ECONÔMICAS AUTORIZADAS (CNAE PRINCIPAL &amp; SECUNDÁRIOS PARA NFS-e)</div>
          <div style="display:grid;grid-template-columns:110px 1fr 130px 110px;gap:8px;margin-bottom:8px;">
            <input id="em-sec-cnae" placeholder="CNAE (7 díg)" maxlength="12" style="${inp}">
            <input id="em-sec-desc" placeholder="Descrição da atividade (ex: Instalação e manutenção elétrica)" style="${inp}">
            <select id="em-sec-prin" style="${inp}"><option value="0">Secundário</option><option value="1">Principal</option></select>
            <button type="button" onclick="window.retEmitente.adicionarCnae()" style="background:#0284c7;border:none;color:#fff;border-radius:5px;font-weight:bold;cursor:pointer;">+ Vincular</button>
          </div>
          <div id="em-lista-cnaes" style="max-height:110px;overflow-y:auto;font-size:11px;"></div>
        </div>
        <div style="color:#38bdf8;font-weight:bold;margin-bottom:8px;border-bottom:1px solid #1e293b;padding-bottom:4px;">2. ENDEREÇO FISCAL (PADRÃO IBGE)</div>
        <div style="display:grid;grid-template-columns:110px 1fr 95px 180px;gap:10px;margin-bottom:10px;">
          <div><label style="${lbl}">CEP *</label><input id="em-cep" type="text" maxlength="9" style="${inp}"></div>
          <div><label style="${lbl}">Logradouro *</label><input id="em-xlgr" type="text" maxlength="60" style="${inp}"></div>
          <div><label style="${lbl}">Número *</label><input id="em-nro" type="text" maxlength="10" style="${inp}"></div>
          <div><label style="${lbl}">Bairro *</label><input id="em-xbairro" type="text" maxlength="60" style="${inp}"></div>
        </div>
        <div style="display:grid;grid-template-columns:1.5fr 120px 70px 160px;gap:10px;margin-bottom:16px;">
          <div><label style="${lbl}">Município *</label><input id="em-xmun" type="text" maxlength="60" style="${inp}"></div>
          <div><label style="${lbl}">Cód. IBGE Mun. *</label><input id="em-cmun" type="text" maxlength="7" style="${inp}"></div>
          <div><label style="${lbl}">UF *</label><input id="em-uf" type="text" maxlength="2" style="${inp}text-transform:uppercase;"></div>
          <div><label style="${lbl}">Telefone</label><input id="em-fone" type="text" maxlength="14" style="${inp}"></div>
        </div>

        <div style="color:#fbbf24;font-weight:bold;margin-bottom:8px;border-bottom:1px solid #1e293b;padding-bottom:4px;">3. CREDENCIAIS NFC-e (LEGADO) &amp; PARÂMETROS PADRÃO DE PRECIFICAÇÃO</div>
        <div style="display:grid;grid-template-columns:140px 1.6fr 1fr 1fr;gap:10px;margin-bottom:16px;">
          <div><label style="${lbl}">ID Token CSC</label><input id="em-csc-id" type="text" maxlength="6" style="${inp}"></div>
          <div><label style="${lbl}">CSC Token</label><input id="em-csc-token" type="text" maxlength="60" style="${inp}"></div>
          <div><label style="${lbl}">Desp. Operacionais Padrão (%)</label><input id="em-desp-pct" type="number" step="0.01" style="${inp}"></div>
          <div><label style="${lbl}">Margem Lucro Padrão (%)</label><input id="em-margem-pct" type="number" step="0.01" style="${inp}"></div>
        </div>

        <div style="color:#34d399;font-weight:bold;margin-bottom:8px;border-bottom:1px solid #1e293b;padding-bottom:4px;">4. REFORMA TRIBUTÁRIA 2027 (SIMPLES NACIONAL — CRT 1)</div>
        <div style="display:grid;grid-template-columns:1fr 1fr;gap:10px;">
          <div>
            <label style="${lbl}">Regime Apuração IBS/CBS (tpRegimIBSCBS)</label>
            <select id="em-tpregim-ibscbs" style="${inp}">
              <option value="1">1 - Apuração pelo Simples Nacional (gTribSN)</option>
              <option value="2">2 - Regime Regular IBS/CBS (Fora do DAS)</option>
            </select>
          </div>
          <div>
            <label style="${lbl}">Atividade Simples Nacional Padrão (cAtivSN)</label>
            <select id="em-cativsn" style="${inp}">
              <option value="1">1 - Comércio / Revenda de Mercadorias (Anexo I)</option>
              <option value="2">2 - Indústria / Fabricação (Anexo II)</option>
              <option value="3">3 - Prestação de Serviços (Anexo III/IV/V)</option>
            </select>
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
async function carregarCnaesEmitente() {
  const host = document.getElementById("em-lista-cnaes");
  if (!host) return;
  try {
    const resp = await fetch(`${getApiOsBase()}/emitente-cnaes`);
    const data = await resp.json();
    const lista = data.cnaes || [];
    if (!lista.length) {
      host.innerHTML = `<div style="color:#64748b;">Nenhum CNAE vinculado ainda.</div>`;
      return;
    }
    host.innerHTML = lista.map((c) => `
      <div style="display:flex;justify-content:space-between;align-items:center;padding:4px 6px;border-bottom:1px solid #1e293b;">
        <span>
          <b style="color:#38bdf8;">${c.cnae}</b>
          ${c.principal === 1 ? '<span style="background:#065f46;color:#6ee7b7;padding:1px 5px;border-radius:3px;font-size:10px;margin:0 4px;">PRINCIPAL</span>' : ""}
          — ${c.descricao}
        </span>
        ${c.principal !== 1 ? `<button type="button" onclick="window.retEmitente.removerCnae('${c.id}')" style="background:#dc2626;border:none;color:#fff;padding:2px 7px;border-radius:4px;cursor:pointer;font-size:10px;">Remover</button>` : ""}
      </div>
    `).join("");
  } catch (_) {}
}

export async function adicionarCnaeEmitente() {
  const payload = {
    cnae: document.getElementById("em-sec-cnae").value.replace(/\D/g, "").slice(0, 7),
    descricao: document.getElementById("em-sec-desc").value.trim(),
    principal: parseInt(document.getElementById("em-sec-prin").value || "0", 10),
  };
  if (payload.cnae.length !== 7 || !payload.descricao) {
    return alert("Informe o CNAE (7 dígitos) e a descrição da atividade.");
  }
  const resp = await fetch(`${getApiOsBase()}/emitente-cnaes`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const data = await resp.json();
  if (!resp.ok) return alert(data.detail || "Erro ao vincular CNAE.");
  document.getElementById("em-sec-cnae").value = "";
  document.getElementById("em-sec-desc").value = "";
  await carregarCnaesEmitente();
}

export async function removerCnaeEmitente(id) {
  await fetch(`${getApiOsBase()}/emitente-cnaes/${id}`, { method: "DELETE" });
  await carregarCnaesEmitente();
}

export async function carregarDadosEmitente() {
  try {
    const resp = await fetch(getApiEmitente());
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.detail || "Erro ao carregar emitente.");
    const e = data.emitente;
    if (!e) return;

    document.getElementById("em-cnpj").value = e.cnpj || "";
    document.getElementById("em-xnome").value = e.xnome || "";
    document.getElementById("em-xfant").value = e.xfant || "";
    document.getElementById("em-ie").value = e.ie || "";
    document.getElementById("em-im").value = e.im || "";
    document.getElementById("em-cnae").value = e.cnae || "";
    document.getElementById("em-crt").value = String(e.crt || "1");
    document.getElementById("em-ramo").value = (e.ramo_atividade || "COMERCIO").toUpperCase();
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
    document.getElementById("em-desp-pct").value = e.despesas_operacionais_padrao_pct ?? "15.00";
    document.getElementById("em-margem-pct").value = e.margem_lucro_padrao_pct ?? "25.00";
    document.getElementById("em-tpregim-ibscbs").value = String(e.tpregim_ibscbs || "1");
    document.getElementById("em-cativsn").value = String(e.cativsn || "1");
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
    im: document.getElementById("em-im").value.trim() || null,
    cnae: document.getElementById("em-cnae").value.replace(/\D/g, "").slice(0, 7) || null,
    crt: document.getElementById("em-crt").value,
    ramo_atividade: document.getElementById("em-ramo").value.trim(),
    cep: document.getElementById("em-cep").value.trim(),
    xlgr: document.getElementById("em-xlgr").value.trim(),
    nro: document.getElementById("em-nro").value.trim(),
    xbairro: document.getElementById("em-xbairro").value.trim(),
    xmun: document.getElementById("em-xmun").value.trim(),
    cmun: document.getElementById("em-cmun").value.trim(),
    uf: document.getElementById("em-uf").value.trim().toUpperCase(),
    fone: document.getElementById("em-fone").value.trim() || null,
    csc_id: document.getElementById("em-csc-id").value.trim() || null,
    csc_token: document.getElementById("em-csc-token").value.trim() || null,
    despesas_operacionais_padrao_pct: parseFloat(document.getElementById("em-desp-pct").value || "0"),
    margem_lucro_padrao_pct: parseFloat(document.getElementById("em-margem-pct").value || "0"),
    tpregim_ibscbs: document.getElementById("em-tpregim-ibscbs").value,
    cativsn: document.getElementById("em-cativsn").value,
  };

  if (!payload.cnpj || !payload.xnome || !payload.ie || !payload.xlgr || !payload.cmun || !payload.uf) {
    return alert("Preencha todos os campos obrigatórios (*).");
  }

  try {
    const resp = await fetch(getApiEmitente(), {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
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
  salvar: salvarDadosEmitente,
  adicionarCnae: adicionarCnaeEmitente,
  removerCnae: removerCnaeEmitente,
};
