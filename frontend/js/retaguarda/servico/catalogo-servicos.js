// ==========================================================================
// RETAGUARDA/SERVICO/CATALOGO-SERVICOS.JS - CRUD Serviços & Tabela Oficial NBS
// ==========================================================================
const getApiOs = () => `${window.API_URL || `${window.location.origin}/api/v1`}/retaguarda/os`;

let listaServicosCache = [];
let listaCnaesEmitente = [];
let listaCorrelacoesCache = [];
let servicoEditandoId = null;
let ramoAtual = "OFICINA_OS";
let corrEditandoId = null;

export async function abrirCatalogoServicos(ramo = "OFICINA_OS") {
  ramoAtual = ramo;
  let modal = document.getElementById("modal-crud-servicos");
  if (!modal) {
    const inp = `width:100%;padding:6px;background:#1e293b;border:1px solid #475569;border-radius:5px;color:#fff;box-sizing:border-box;min-width:0;font-size:12px;`;
    const lbl = `display:block;font-size:10px;color:#94a3b8;margin-bottom:2px;`;
    const html = `
    <div id="modal-crud-servicos" style="display:none;position:fixed;inset:0;background:rgba(2,6,23,0.92);z-index:9750;align-items:center;justify-content:center;font-family:sans-serif;">
      <div style="background:#0f172a;border:1px solid #34d399;border-radius:10px;width:95%;max-width:1120px;max-height:90vh;display:flex;flex-direction:column;color:#f8fafc;">
        <div style="display:flex;justify-content:space-between;align-items:center;padding:12px 18px;border-bottom:1px solid #1e293b;">
          <strong style="color:#34d399;font-size:15px;">📋 CATÁLOGO DE SERVIÇOS &amp; REGRAS LC 116 / NBS / LC 214/2025</strong>
          <div style="display:flex;gap:8px;">
            <button onclick="window.retOS.abrirTabelaCorrelacaoCnae()" style="background:#7c3aed;border:none;color:#fff;padding:5px 12px;border-radius:5px;cursor:pointer;font-size:12px;font-weight:bold;">⚙️ CRUD CNAE × LC 116 / NBS</button>
            <button onclick="document.getElementById('modal-crud-servicos').style.display='none'" style="background:#334155;border:none;color:#fff;padding:5px 12px;border-radius:5px;cursor:pointer;">✕ Fechar</button>
          </div>
        </div>

        <div style="padding:14px 18px;border-bottom:1px solid #1e293b;background:#090d16;">
          <div style="display:grid;grid-template-columns:100px 1fr 220px 100px 110px 110px;gap:8px;margin-bottom:8px;">
            <div><label style="${lbl}">Código *</label><input id="srv-codigo" placeholder="SRV-001" style="${inp}"></div>
            <div><label style="${lbl}">Descrição do Serviço / Procedimento *</label><input id="srv-descricao" style="${inp}"></div>
            <div><label style="${lbl}">CNAE Autorizado *</label><select id="srv-cnae" onchange="window.retOS.aoMudarCnaeServico(this.value)" style="${inp}"></select></div>
            <div><label style="${lbl}">Item LC 116 *</label><input id="srv-lc116" placeholder="14.01.01" maxlength="12" style="${inp}"></div>
            <div><label style="${lbl}">Código NBS</label><input id="srv-nbs" placeholder="120018100" maxlength="12" style="${inp}"></div>
            <div><label style="${lbl}">Valor Unit. (R$)</label><input id="srv-valor" type="number" step="0.01" value="0.00" style="${inp}"></div>
          </div>
          <div style="display:grid;grid-template-columns:100px 110px 90px 110px 130px 1fr;gap:8px;align-items:end;">
            <div><label style="${lbl}">Alíq. ISS (%)</label><input id="srv-iss" type="number" step="0.01" value="2.00" style="${inp}"></div>
            <div><label style="${lbl}">ISS Retido?</label><select id="srv-retido" style="${inp}"><option value="0">0 - Não</option><option value="1">1 - Sim</option></select></div>
            <div><label style="${lbl}">CST IBS/CBS</label><input id="srv-cst" maxlength="3" style="${inp}"></div>
            <div><label style="${lbl}">cClassTrib</label><input id="srv-cclass" maxlength="6" style="${inp}"></div>
            <div><label style="${lbl}">Redução LC 214 (%)</label><input id="srv-pred" type="number" step="0.01" style="${inp}"></div>
            <div style="display:flex;gap:6px;justify-content:flex-end;">
              <button onclick="window.retOS.limparFormServico()" style="padding:6px 12px;background:#334155;color:#fff;border:none;border-radius:5px;cursor:pointer;font-size:12px;">Limpar</button>
              <button onclick="window.retOS.salvarServico()" style="padding:6px 16px;background:#16a34a;color:#fff;border:none;border-radius:5px;font-weight:bold;cursor:pointer;font-size:12px;">💾 Salvar Serviço</button>
            </div>
          </div>
        </div>

        <div style="padding:12px 18px;overflow-y:auto;flex:1;">
          <table style="width:100%;border-collapse:collapse;font-size:12px;">
            <thead style="background:#1e293b;color:#94a3b8;">
              <tr>
                <th style="padding:6px;text-align:left;">Código</th><th style="padding:6px;text-align:left;">Descrição</th>
                <th style="padding:6px;">CNAE</th><th style="padding:6px;">LC 116 / NBS</th>
                <th style="padding:6px;text-align:right;">Valor</th><th style="padding:6px;text-align:right;">ISS %</th>
                <th style="padding:6px;text-align:right;">Red. LC 214</th><th style="padding:6px;">Ações</th>
              </tr>
            </thead>
            <tbody id="srv-tbody-lista"></tbody>
          </table>
        </div>
      </div>
    </div>`;
    document.body.insertAdjacentHTML("beforeend", html);
    modal = document.getElementById("modal-crud-servicos");
  }
  modal.style.display = "flex";
  await carregarOpcoesCnaeSelect();
  catalogoServicosActions.limparFormServico();
  await carregarListaServicos();
}

async function carregarOpcoesCnaeSelect() {
  const sel = document.getElementById("srv-cnae");
  const resp = await fetch(`${getApiOs()}/emitente-cnaes`);
  const data = await resp.json();
  listaCnaesEmitente = data.cnaes || [];
  if (sel) {
    sel.innerHTML = listaCnaesEmitente.length
      ? listaCnaesEmitente.map((c) => `<option value="${c.cnae}">${c.cnae} - ${c.descricao}</option>`).join("")
      : `<option value="4322302">4322302 - Padrão</option>`;
  }
}
async function carregarListaServicos() {
  const resp = await fetch(`${getApiOs()}/servicos`);
  const data = await resp.json();
  listaServicosCache = Array.isArray(data) ? data : (data.servicos || []);
  const tbody = document.getElementById("srv-tbody-lista");
  if (!tbody) return;
  tbody.innerHTML = listaServicosCache.map(s => `
    <tr style="border-bottom:1px solid #1e293b;">
      <td style="padding:6px;font-weight:bold;color:#38bdf8;">${s.codigo}</td>
      <td style="padding:6px;">${s.descricao}</td>
      <td style="padding:6px;text-align:center;">${s.cnae}</td>
      <td style="padding:6px;text-align:center;">${s.item_lc116}${s.codigo_nbs ? ` / ${s.codigo_nbs}` : ""}</td>
      <td style="padding:6px;text-align:right;">R$ ${Number(s.valor_unitario).toFixed(2)}</td>
      <td style="padding:6px;text-align:right;">${Number(s.aliquota_iss).toFixed(2)}%</td>
      <td style="padding:6px;text-align:right;color:#34d399;font-weight:bold;">${Number(s.ibscbs_pred || 0).toFixed(2)}%</td>
      <td style="padding:6px;text-align:center;">
        <button onclick="window.retOS.editarServico('${s.id}')" style="background:#0284c7;border:none;color:#fff;padding:3px 8px;border-radius:4px;cursor:pointer;font-size:11px;">Editar</button>
        <button onclick="window.retOS.excluirServico('${s.id}')" style="background:#dc2626;border:none;color:#fff;padding:3px 8px;border-radius:4px;cursor:pointer;font-size:11px;">Excluir</button>
      </td>
    </tr>`).join("");
}

async function carregarCorrelacoesCnae() {
  const resp = await fetch(`${getApiOs()}/correlacao-cnae`);
  const data = await resp.json();
  listaCorrelacoesCache = data.correlacoes || [];
  const tbody = document.getElementById("corr-tbody-lista");
  if (!tbody) return;
  tbody.innerHTML = listaCorrelacoesCache.map((r) => `
    <tr style="border-bottom:1px solid #1e293b;">
      <td style="padding:6px;text-align:center;color:#38bdf8;font-weight:bold;">${r.cnae}</td>
      <td style="padding:6px;">${r.descricao_cnae}</td>
      <td style="padding:6px;text-align:center;font-weight:bold;">${r.item_lc116}</td>
      <td style="padding:6px;text-align:center;">${r.codigo_nbs || "-"}</td>
      <td style="padding:6px;text-align:right;color:#34d399;">${Number(r.ibscbs_pred || 0).toFixed(2)}%</td>
      <td style="padding:6px;text-align:center;">
        <button onclick="window.retOS.editarCorrelacaoCnae('${r.id}')" style="background:#0284c7;border:none;color:#fff;padding:3px 7px;border-radius:4px;cursor:pointer;font-size:11px;">Editar</button>
        <button onclick="window.retOS.excluirCorrelacaoCnae('${r.id}')" style="background:#dc2626;border:none;color:#fff;padding:3px 7px;border-radius:4px;cursor:pointer;font-size:11px;">Excluir</button>
      </td>
    </tr>
  `).join("");
}

export const catalogoServicosActions = {
  async buscarOficialLc116Nbs(termo) {
    const box = document.getElementById("corr-dropdown-oficial");
    if (!box) return;
    if (termo.trim().length < 2) {
      box.style.display = "none";
      return;
    }
    const resp = await fetch(`${getApiOs()}/catalogo-oficial-nbs?q=${encodeURIComponent(termo)}`);
    const data = await resp.json();
    const itens = data.itens || [];
    if (!itens.length) {
      box.style.display = "none";
      return;
    }
    window._cacheOficialNbs = itens;
    box.style.display = "block";
    box.innerHTML = itens.map((it, i) => `
      <div onclick="window.retOS.selecionarItemOficialNbs(${i})" style="padding:6px 10px;border-bottom:1px solid #1e293b;cursor:pointer;font-size:11.5px;">
        <b style="color:#38bdf8;">LC 116: ${it.item_lc116}</b> | <b style="color:#34d399;">NBS: ${it.codigo_nbs}</b> — ${it.descricao_nbs}
      </div>
    `).join("");
  },
  selecionarItemOficialNbs(idx) {
    const it = (window._cacheOficialNbs || [])[idx];
    if (!it) return;
    document.getElementById("cr-lc116").value = it.item_lc116;
    document.getElementById("cr-nbs").value = it.codigo_nbs;
    document.getElementById("cr-pred").value = Number(it.ibscbs_pred || 0).toFixed(2);
    document.getElementById("corr-dropdown-oficial").style.display = "none";
  },
  async importarCsvOficialNbs(evt) {
    const file = evt.target.files?.[0];
    if (!file) return;
    const fd = new FormData();
    fd.append("arquivo", file);
    const resp = await fetch(`${getApiOs()}/catalogo-oficial-nbs/importar-csv`, { method: "POST", body: fd });
    const data = await resp.json();
    alert(data.mensagem || data.detail || "Importação concluída.");
  },
  async aoMudarCnaeServico(cnae) {
    if (!cnae) return;
    const resp = await fetch(`${getApiOs()}/correlacao-cnae?cnae=${encodeURIComponent(cnae)}`);
    const data = await resp.json();
    const reg = (data.correlacoes || [])[0];
    if (reg) {
      document.getElementById("srv-lc116").value = reg.item_lc116 || "";
      document.getElementById("srv-nbs").value = reg.codigo_nbs || "";
      document.getElementById("srv-cst").value = reg.ibscbs_cst || "000";
      document.getElementById("srv-cclass").value = reg.ibscbs_cclasstrib || "000001";
      document.getElementById("srv-pred").value = Number(reg.ibscbs_pred || 0).toFixed(2);
    }
  },
  aoSelecionarCnaeCorrelacao(cnae) {
    const encontrado = listaCnaesEmitente.find((c) => c.cnae === cnae);
    if (encontrado) {
      document.getElementById("cr-desc").value = encontrado.descricao;
    }
  },
  editarCorrelacaoCnae(id) {
    const r = listaCorrelacoesCache.find((x) => x.id === id);
    if (!r) return;
    corrEditandoId = r.id;
    const sel = document.getElementById("cr-cnae");
    if (!Array.from(sel.options).some((o) => o.value === r.cnae)) {
      sel.insertAdjacentHTML("beforeend", `<option value="${r.cnae}">${r.cnae} — ${r.descricao_cnae}</option>`);
    }
    sel.value = r.cnae;
    document.getElementById("cr-desc").value = r.descricao_cnae;
    document.getElementById("cr-lc116").value = r.item_lc116;
    document.getElementById("cr-nbs").value = r.codigo_nbs || "";
    document.getElementById("cr-pred").value = Number(r.ibscbs_pred || 0).toFixed(2);
  },
  async abrirTabelaCorrelacaoCnae() {
    corrEditandoId = null;
    await carregarOpcoesCnaeSelect();
    let modal = document.getElementById("modal-correlacao-cnae");
    if (modal) modal.remove();

    const inp = `width:100%;padding:6px;background:#1e293b;border:1px solid #475569;border-radius:5px;color:#fff;box-sizing:border-box;font-size:12px;`;
    const lbl = `display:block;font-size:10px;color:#94a3b8;margin-bottom:2px;`;
    const opcoesCnae = listaCnaesEmitente.map((c) => `<option value="${c.cnae}">${c.cnae} — ${c.descricao}</option>`).join("");

    const html = `
    <div id="modal-correlacao-cnae" style="display:flex;position:fixed;inset:0;background:rgba(2,6,23,0.94);z-index:9800;align-items:center;justify-content:center;font-family:sans-serif;">
      <div style="background:#0f172a;border:1px solid #a78bfa;border-radius:10px;width:92%;max-width:1040px;max-height:88vh;display:flex;flex-direction:column;color:#f8fafc;">
        <div style="display:flex;justify-content:space-between;align-items:center;padding:12px 18px;border-bottom:1px solid #1e293b;">
          <strong style="color:#a78bfa;font-size:14px;">⚙️ TABELA DE CORRELAÇÃO: CNAE × ITEM LC 116 × CÓDIGO NBS × LC 214</strong>
          <div style="display:flex;gap:8px;align-items:center;">
            <label style="background:#0284c7;color:#fff;padding:5px 12px;border-radius:5px;cursor:pointer;font-size:11.5px;font-weight:bold;">
              📥 Importar Tabela Oficial (CSV)
              <input type="file" accept=".csv,.txt" onchange="window.retOS.importarCsvOficialNbs(event)" style="display:none;">
            </label>
            <button onclick="document.getElementById('modal-correlacao-cnae').style.display='none'" style="background:#334155;border:none;color:#fff;padding:5px 12px;border-radius:5px;cursor:pointer;">✕ Fechar</button>
          </div>
        </div>

        <div style="padding:10px 18px 0 18px;background:#090d16;position:relative;">
          <input id="cr-busca-oficial" oninput="window.retOS.buscarOficialLc116Nbs(this.value)" placeholder="🔍 Buscar na Tabela Oficial LC 116 / NBS importada (ex: refrigeração, elétrica, 14.01, 120018100)..." style="${inp}border-color:#38bdf8;">
          <div id="corr-dropdown-oficial" style="display:none;position:absolute;left:18px;right:18px;top:42px;z-index:9900;background:#0f172a;border:1px solid #38bdf8;max-height:180px;overflow-y:auto;border-radius:5px;"></div>
        </div>

        <div style="padding:10px 18px 12px 18px;background:#090d16;border-bottom:1px solid #1e293b;display:grid;grid-template-columns:230px 1fr 100px 110px 95px 115px;gap:8px;align-items:end;">
          <div><label style="${lbl}">CNAE Autorizado *</label><select id="cr-cnae" onchange="window.retOS.aoSelecionarCnaeCorrelacao(this.value)" style="${inp}">${opcoesCnae}</select></div>
          <div><label style="${lbl}">Descrição Atividade *</label><input id="cr-desc" style="${inp}"></div>
          <div><label style="${lbl}">Item LC 116 *</label><input id="cr-lc116" placeholder="14.01.01" style="${inp}"></div>
          <div><label style="${lbl}">Código NBS</label><input id="cr-nbs" placeholder="120018100" style="${inp}"></div>
          <div><label style="${lbl}">Red. LC 214 %</label><input id="cr-pred" type="number" step="0.01" value="0.00" style="${inp}"></div>
          <button onclick="window.retOS.salvarCorrelacaoCnae()" style="padding:6px 12px;background:#16a34a;color:#fff;border:none;border-radius:5px;font-weight:bold;cursor:pointer;">💾 Salvar</button>
        </div>

        <div style="padding:12px 18px;overflow-y:auto;flex:1;">
          <table style="width:100%;border-collapse:collapse;font-size:12px;">
            <thead style="background:#1e293b;color:#94a3b8;">
              <tr><th style="padding:6px;">CNAE</th><th style="padding:6px;text-align:left;">Atividade</th><th style="padding:6px;">Item LC 116</th><th style="padding:6px;">NBS</th><th style="padding:6px;text-align:right;">Red. LC 214</th><th style="padding:6px;">Ações</th></tr>
            </thead>
            <tbody id="corr-tbody-lista"></tbody>
          </table>
        </div>
      </div>
    </div>`;
    document.body.insertAdjacentHTML("beforeend", html);
    if (listaCnaesEmitente.length > 0) {
      catalogoServicosActions.aoSelecionarCnaeCorrelacao(listaCnaesEmitente[0].cnae);
    }
    await carregarCorrelacoesCnae();
  },
  async salvarCorrelacaoCnae() {
    const payload = {
      cnae: document.getElementById("cr-cnae").value.replace(/\D/g, "").slice(0, 7),
      descricao_cnae: document.getElementById("cr-desc").value.trim(),
      item_lc116: document.getElementById("cr-lc116").value.trim(),
      codigo_nbs: document.getElementById("cr-nbs").value.trim() || null,
      ibscbs_pred: parseFloat(document.getElementById("cr-pred").value || "0"),
    };
    if (payload.cnae.length !== 7 || !payload.descricao_cnae || !payload.item_lc116) {
      return alert("Selecione o CNAE, confira a descrição e informe o Item LC 116.");
    }
    if (corrEditandoId) {
      await fetch(`${getApiOs()}/correlacao-cnae/${corrEditandoId}`, { method: "DELETE" });
      corrEditandoId = null;
    }
    const resp = await fetch(`${getApiOs()}/correlacao-cnae`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) });
    const data = await resp.json();
    if (!resp.ok) return alert(data.detail || "Erro ao salvar correlação.");
    document.getElementById("cr-lc116").value = "";
    document.getElementById("cr-nbs").value = "";
    await carregarCorrelacoesCnae();
  },
  async excluirCorrelacaoCnae(id) {
    await fetch(`${getApiOs()}/correlacao-cnae/${id}`, { method: "DELETE" });
    await carregarCorrelacoesCnae();
  },
  editarServico(id) {
    const s = listaServicosCache.find(x => x.id === id);
    if (!s) return;
    servicoEditandoId = s.id;
    document.getElementById("srv-codigo").value = s.codigo;
    document.getElementById("srv-descricao").value = s.descricao;
    document.getElementById("srv-cnae").value = s.cnae;
    document.getElementById("srv-lc116").value = s.item_lc116;
    document.getElementById("srv-nbs").value = s.codigo_nbs || "";
    document.getElementById("srv-valor").value = s.valor_unitario;
    document.getElementById("srv-iss").value = s.aliquota_iss;
    document.getElementById("srv-retido").value = String(s.iss_retido || 0);
    document.getElementById("srv-cst").value = s.ibscbs_cst || "000";
    document.getElementById("srv-cclass").value = s.ibscbs_cclasstrib || "000001";
    document.getElementById("srv-pred").value = s.ibscbs_pred ?? "0.00";
  },
  limparFormServico() {
    servicoEditandoId = null;
    const isSaude = ramoAtual === "SERVICOS_SAUDE";
    document.getElementById("srv-codigo").value = "";
    document.getElementById("srv-descricao").value = "";
    document.getElementById("srv-valor").value = "0.00";
    document.getElementById("srv-iss").value = "2.00";
    document.getElementById("srv-retido").value = "0";
    document.getElementById("srv-cst").value = isSaude ? "200" : "000";
    document.getElementById("srv-cclass").value = isSaude ? "200029" : "000001";
    document.getElementById("srv-pred").value = isSaude ? "60.00" : "0.00";
    const cnaeSel = document.getElementById("srv-cnae")?.value;
    if (cnaeSel) catalogoServicosActions.aoMudarCnaeServico(cnaeSel);
  },
  async salvarServico() {
    const payload = {
      codigo: document.getElementById("srv-codigo").value.trim(),
      descricao: document.getElementById("srv-descricao").value.trim(),
      cnae: document.getElementById("srv-cnae").value.trim(),
      item_lc116: document.getElementById("srv-lc116").value.trim(),
      codigo_nbs: document.getElementById("srv-nbs").value.trim() || null,
      valor_unitario: parseFloat(document.getElementById("srv-valor").value || "0"),
      aliquota_iss: parseFloat(document.getElementById("srv-iss").value || "0"),
      iss_retido: parseInt(document.getElementById("srv-retido").value || "0", 10),
      ibscbs_cst: document.getElementById("srv-cst").value.trim(),
      ibscbs_cclasstrib: document.getElementById("srv-cclass").value.trim(),
      ibscbs_pred: parseFloat(document.getElementById("srv-pred").value || "0"),
    };
    if (!payload.codigo || !payload.descricao) return alert("Informe código e descrição do serviço.");
    const url = servicoEditandoId ? `${getApiOs()}/servicos/${servicoEditandoId}` : `${getApiOs()}/servicos`;
    const method = servicoEditandoId ? "PUT" : "POST";
    const resp = await fetch(url, { method, headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) });
    const data = await resp.json();
    if (!resp.ok) return alert(data.detail || "Erro ao salvar serviço.");
    alert(data.mensagem);
    catalogoServicosActions.limparFormServico();
    await carregarListaServicos();
  },
  async excluirServico(id) {
    if (!confirm("Deseja inativar este serviço do catálogo?")) return;
      const resp = await fetch(`${getApiOs()}/servicos/${id}`, { method: "DELETE" });
    if (resp.ok) await carregarListaServicos();
    },
};