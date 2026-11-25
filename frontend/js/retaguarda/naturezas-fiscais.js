// ==========================================================================
// RETAGUARDA/NATUREZAS-FISCAIS.JS - Parametrização LC 214/2025 & Tabela SVRS
// ==========================================================================
const API_NATUREZAS = "http://localhost:8000/naturezas";
let naturezaAlvoCodigo = null;

export function abrirNaturezasFiscais() {
  let modal = document.getElementById("modal-ret-naturezas-fiscais");
  if (!modal) {
    injetarModalNaturezas();
    modal = document.getElementById("modal-ret-naturezas-fiscais");
  }
  modal.style.display = "flex";
  carregarNaturezasFiscais();
}

export function fecharNaturezasFiscais() {
  const modal = document.getElementById("modal-ret-naturezas-fiscais");
  if (modal) modal.style.display = "none";
}

function injetarModalNaturezas() {
  const html = `
  <div id="modal-ret-naturezas-fiscais" style="display:none;position:fixed;inset:0;background:rgba(2,6,23,0.88);z-index:9750;align-items:center;justify-content:center;font-family:sans-serif;">
    <div style="background:#0f172a;border:1px solid #334155;border-radius:10px;width:96%;max-width:1280px;max-height:92vh;display:flex;flex-direction:column;color:#f8fafc;box-shadow:0 20px 50px rgba(0,0,0,0.7);">
      
      <!-- Cabeçalho -->
      <div style="display:flex;justify-content:space-between;align-items:center;padding:16px 22px;border-bottom:1px solid #1e293b;">
        <div>
          <strong style="color:#38bdf8;font-size:17px;">PARAMETRIZAÇÃO FISCAL — NATUREZAS DE OPERAÇÃO (LC 214/2025)</strong>
          <div style="font-size:11px;color:#94a3b8;">Configure CFOP, CST e cClassTrib (SVRS) para Vendas, Bonificações, Funcionários, Transferências e Amostras</div>
        </div>
        <div style="display:flex;gap:8px;">
          <button onclick="window.retNaturezasFiscais.carregar()" style="background:#0284c7;border:none;color:#fff;padding:6px 12px;border-radius:6px;cursor:pointer;font-weight:bold;font-size:12px;">🔄 Atualizar</button>
          <button onclick="window.retNaturezasFiscais.fechar()" style="background:#1e293b;border:1px solid #475569;color:#f8fafc;padding:6px 12px;border-radius:6px;cursor:pointer;font-weight:bold;">✕ Fechar</button>
        </div>
      </div>

      <!-- Tabela Principal de Naturezas -->
      <div style="margin:14px 22px;overflow-y:auto;overflow-x:auto;flex:1;border:1px solid #1e293b;border-radius:6px;">
        <table style="width:100%;border-collapse:separate;border-spacing:0;font-size:12px;">
          <thead style="position:sticky;top:0;z-index:10;background:#1e293b;">
            <tr style="color:#38bdf8;text-align:left;">
              <th style="padding:10px 9px;background:#1e293b;border-bottom:1px solid #334155;">Código / Descrição Operação</th>
              <th style="padding:10px 9px;background:#1e293b;border-bottom:1px solid #334155;text-align:center;">CFOP</th>
              <th style="padding:10px 9px;background:#1e293b;border-bottom:1px solid #334155;text-align:center;">CST</th>
              <th style="padding:10px 9px;background:#1e293b;border-bottom:1px solid #334155;text-align:center;">cClassTrib</th>
              <th style="padding:10px 9px;background:#1e293b;border-bottom:1px solid #334155;">Enquadramento Oficial SVRS</th>
              <th style="padding:10px 9px;background:#1e293b;border-bottom:1px solid #334155;text-align:center;">Tributa IBS/CBS?</th>
              <th style="padding:10px 9px;background:#1e293b;border-bottom:1px solid #334155;text-align:center;">vBC Mercado (Art. 5º)</th>
              <th style="padding:10px 9px;background:#1e293b;border-bottom:1px solid #334155;text-align:center;">Ações</th>
            </tr>
          </thead>
          <tbody id="nf-tbody"></tbody>
        </table>
      </div>

      <!-- Painel Inferior: Buscador Oficial da Tabela SVRS -->
      <div id="nf-painel-svrs" style="display:none;padding:14px 22px;background:#090d16;border-top:1px solid #334155;">
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;gap:10px;flex-wrap:wrap;">
          <strong id="nf-svrs-titulo" style="color:#38bdf8;font-size:13px;">CONSULTA TABELA OFICIAL SVRS (CST / cClassTrib)</strong>
          <div style="display:flex;gap:6px;flex:1;max-width:460px;">
            <input id="nf-svrs-input" oninput="window.retNaturezasFiscais.buscarSvrs()" type="text" placeholder="Buscar por código ou palavra (ex: bonificação, amostra, 410)..." style="flex:1;padding:6px 10px;background:#1e293b;border:1px solid #475569;border-radius:5px;color:#fff;font-size:12px;">
            <button onclick="document.getElementById('nf-painel-svrs').style.display='none'" style="background:#1e293b;border:1px solid #475569;color:#94a3b8;padding:5px 10px;border-radius:5px;cursor:pointer;font-size:11px;">✕ Fechar Busca</button>
          </div>
        </div>
        <div style="max-height:190px;overflow-y:auto;border:1px solid #1e293b;border-radius:5px;">
          <table style="width:100%;border-collapse:collapse;font-size:11px;">
            <thead>
              <tr style="background:#1e293b;color:#94a3b8;text-align:left;">
                <th style="padding:6px;">CST</th>
                <th style="padding:6px;">cClassTrib</th>
                <th style="padding:6px;">Descrição Oficial SVRS</th>
                <th style="padding:6px;text-align:right;">Red. IBS/CBS</th>
                <th style="padding:6px;text-align:center;">Selecionar</th>
              </tr>
            </thead>
            <tbody id="nf-svrs-tbody"></tbody>
          </table>
        </div>
      </div>

    </div>
  </div>`;
  document.body.insertAdjacentHTML("beforeend", html);
}
export async function carregarNaturezasFiscais() {
  const tbody = document.getElementById("nf-tbody");
  if (tbody) tbody.innerHTML = `<tr><td colspan="8" style="padding:18px;text-align:center;color:#94a3b8;">Carregando naturezas de operação...</td></tr>`;

  try {
    const resp = await fetch(API_NATUREZAS);
    const lista = await resp.json();
    if (!resp.ok) throw new Error(lista.detail || "Erro ao carregar naturezas.");

    if (!lista || lista.length === 0) {
      tbody.innerHTML = `<tr><td colspan="8" style="padding:18px;text-align:center;color:#94a3b8;">Nenhuma natureza cadastrada. Reinicie o servidor para rodar o seed.</td></tr>`;
      return;
    }

    tbody.innerHTML = lista.map(n => `
      <tr style="border-bottom:1px solid #1e293b;">
        <td style="padding:8px;">
          <strong style="color:#38bdf8;">${n.codigo}</strong><br>
          <span style="font-size:11px;color:#cbd5e1;">${n.descricao}</span>
        </td>
        <td style="padding:8px;text-align:center;">
          <input id="nf-cfop-${n.codigo}" type="text" maxlength="4" value="${n.cfop_padrao || ""}"
            style="width:54px;padding:4px;background:#1e293b;border:1px solid #475569;border-radius:4px;color:#fff;text-align:center;font-weight:bold;">
        </td>
        <td style="padding:8px;text-align:center;">
          <input id="nf-cst-${n.codigo}" type="text" maxlength="3" value="${n.ibscbs_cst || ""}"
            style="width:48px;padding:4px;background:#1e293b;border:1px solid #38bdf8;border-radius:4px;color:#38bdf8;text-align:center;font-weight:bold;">
        </td>
        <td style="padding:8px;text-align:center;">
          <input id="nf-cclass-${n.codigo}" type="text" maxlength="6" value="${n.ibscbs_cclasstrib || ""}"
            style="width:68px;padding:4px;background:#1e293b;border:1px solid #38bdf8;border-radius:4px;color:#38bdf8;text-align:center;font-weight:bold;">
        </td>
        <td style="padding:8px;font-size:11px;color:#94a3b8;max-width:260px;">
          ${n.svrs_descricao || "<em>Código manual / não vinculado à SVRS</em>"}
        </td>
        <td style="padding:8px;text-align:center;">
          <select id="nf-trib-${n.codigo}" style="padding:4px 6px;background:#1e293b;border:1px solid #475569;border-radius:4px;color:#fff;font-size:11px;">
            <option value="1" ${Number(n.tributar_ibscbs) === 1 ? "selected" : ""}>Sim (Tributa)</option>
            <option value="0" ${Number(n.tributar_ibscbs) === 0 ? "selected" : ""}>Não (Isento/N.Inc.)</option>
          </select>
        </td>
        <td style="padding:8px;text-align:center;">
          <select id="nf-vbc-${n.codigo}" style="padding:4px 6px;background:#1e293b;border:1px solid #475569;border-radius:4px;color:#fff;font-size:11px;">
            <option value="0" ${Number(n.usar_valor_mercado_vbc) === 0 ? "selected" : ""}>Valor Cobrado</option>
            <option value="1" ${Number(n.usar_valor_mercado_vbc) === 1 ? "selected" : ""}>Preço Mercado (Art. 5º)</option>
          </select>
        </td>
        <td style="padding:8px;text-align:center;white-space:nowrap;">
          <button onclick="window.retNaturezasFiscais.abrirSvrs('${n.codigo}')" title="Pesquisar na Tabela SVRS" style="padding:4px 7px;background:#0284c7;color:#fff;border:none;border-radius:4px;cursor:pointer;font-size:11px;">🔍 SVRS</button>
          <button onclick="window.retNaturezasFiscais.salvar('${n.codigo}')" title="Salvar no SQLite e MySQL" style="padding:4px 8px;background:#059669;color:#fff;border:none;border-radius:4px;cursor:pointer;font-size:11px;font-weight:bold;">💾 Salvar</button>
        </td>
      </tr>
    `).join("");
  } catch (err) {
    if (tbody) tbody.innerHTML = `<tr><td colspan="8" style="padding:18px;text-align:center;color:#f87171;">Erro: ${err.message}</td></tr>`;
  }
}

export function abrirBuscadorSvrs(codigoNatureza) {
  naturezaAlvoCodigo = codigoNatureza;
  const painel = document.getElementById("nf-painel-svrs");
  const titulo = document.getElementById("nf-svrs-titulo");
  const input = document.getElementById("nf-svrs-input");
  if (painel) painel.style.display = "block";
  if (titulo) titulo.textContent = `SELECIONAR CST / cClassTrib SVRS PARA: ${codigoNatureza}`;
  if (input) {
    input.value = "";
    input.focus();
  }
  buscarTabelaSvrs();
}

export async function buscarTabelaSvrs() {
  const termo = document.getElementById("nf-svrs-input")?.value || "";
  const tbody = document.getElementById("nf-svrs-tbody");
  if (!tbody) return;

  try {
    const resp = await fetch(`${API_NATUREZAS}/svrs-busca?termo=${encodeURIComponent(termo)}`);
    const itens = await resp.json();

    tbody.innerHTML = (itens || []).map(s => `
      <tr style="border-bottom:1px solid #1e293b;">
        <td style="padding:5px 6px;font-weight:bold;color:#38bdf8;">${s.cst}</td>
        <td style="padding:5px 6px;font-weight:bold;color:#4ade80;">${s.cclasstrib}</td>
        <td style="padding:5px 6px;">${s.descricao_oficial}</td>
        <td style="padding:5px 6px;text-align:right;">${Number(s.red_ibs || 0)}% / ${Number(s.red_cbs || 0)}%</td>
        <td style="padding:5px 6px;text-align:center;">
          <button onclick="window.retNaturezasFiscais.aplicarSvrs('${s.cst}', '${s.cclasstrib}')" style="padding:3px 8px;background:#059669;color:#fff;border:none;border-radius:4px;cursor:pointer;font-size:10px;font-weight:bold;">✔ Aplicar</button>
        </td>
      </tr>
    `).join("");
  } catch (err) {
    tbody.innerHTML = `<tr><td colspan="5" style="padding:8px;color:#f87171;">Erro: ${err.message}</td></tr>`;
  }
}

export function aplicarCodigoSvrs(cst, cclasstrib) {
  if (!naturezaAlvoCodigo) return;
  const elCst = document.getElementById(`nf-cst-${naturezaAlvoCodigo}`);
  const elCclass = document.getElementById(`nf-cclass-${naturezaAlvoCodigo}`);
  if (elCst) elCst.value = cst;
  if (elCclass) elCclass.value = cclasstrib;
  document.getElementById("nf-painel-svrs").style.display = "none";
}

export async function salvarNaturezaFiscal(codigo) {
  const payload = {
    cfop_padrao: document.getElementById(`nf-cfop-${codigo}`)?.value || "5102",
    ibscbs_cst: document.getElementById(`nf-cst-${codigo}`)?.value || "000",
    ibscbs_cclasstrib: document.getElementById(`nf-cclass-${codigo}`)?.value || "000001",
    tributar_ibscbs: parseInt(document.getElementById(`nf-trib-${codigo}`)?.value || "1", 10),
    usar_valor_mercado_vbc: parseInt(document.getElementById(`nf-vbc-${codigo}`)?.value || "0", 10)
  };

  try {
    const resp = await fetch(`${API_NATUREZAS}/${encodeURIComponent(codigo)}`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload)
    });
    const dados = await resp.json();
    if (!resp.ok) throw new Error(dados.detail || "Erro ao salvar.");
    carregarNaturezasFiscais();
  } catch (err) {
    alert("Falha ao salvar natureza: " + err.message);
  }
}

window.retNaturezasFiscais = {
  abrir: abrirNaturezasFiscais,
  fechar: fecharNaturezasFiscais,
  carregar: carregarNaturezasFiscais,
  abrirSvrs: abrirBuscadorSvrs,
  buscarSvrs: buscarTabelaSvrs,
  aplicarSvrs: aplicarCodigoSvrs,
  salvar: salvarNaturezaFiscal
};
