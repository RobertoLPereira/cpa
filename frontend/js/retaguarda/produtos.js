// ==========================================================================
// RETAGUARDA/PRODUTOS.JS - CRUD de Produtos & Tributação (ICMS / IBS / CBS)
// ==========================================================================
import { formatarMoeda } from "../state.js";
import { analyzeNcm, sugerirNcmPorDescricao, carregarBaseFiscalJson } from "./ncm-setores.js";

function getApiRetaguarda() {
  return `${window.API_URL || `${window.location.origin}/api/v1`}/retaguarda/produtos`;
}

let filtroAtual = "TODOS";
let listaCache = [];
let timerBuscaRetaguarda = null;

function destacarTermos(texto, termoBusca) {
  const str = String(texto || "");
  if (!termoBusca) return str;

  const palavras = String(termoBusca)
    .trim()
    .split(/\s+/)
    .filter((p) => p.length >= 2)
    .map((p) => p.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"));

  if (palavras.length === 0) return str;

  const regexUnica = new RegExp(`(${palavras.join("|")})`, "gi");
  return str.replace(
    regexUnica,
    `<mark style="background:#fde047;color:#0f172a;padding:0 2px;border-radius:2px;">$1</mark>`
  );
}

export async function abrirCadastroProdutos() {
  carregarBaseFiscalJson();
  const container = document.getElementById("view-modulo-retaguarda");
  if (!container) return;

  container.innerHTML = `
    <div style="display:flex; justify-content:space-between; align-items:center; border-bottom:2px solid #cbd5e1; padding-bottom:10px; margin-bottom:12px;">
      <div>
        <h3 style="color:var(--cor-secundaria); font-size:18px; margin:0;">CADASTRO DE PRODUTOS &amp; TRIBUTAÇÃO</h3>
        <span style="font-size:11px; color:#475569;">Gerenciamento comercial, fiscal atual (ICMS/PIS/COFINS/IBPT) e Reforma Tributária (IBS/CBS)</span>
      </div>
      <div style="display:flex; gap:8px;">
        <button onclick="window.retProdutos.abrirLoteSn()" class="btn-pdv" style="height:36px; padding:0 14px; font-size:12px; color:#0f766e; font-weight:bold;">
          ⚡ Aplicar Alíquotas SN em Lote
        </button>
        <button onclick="window.retProdutos.abrirFormulario(null)" class="btn-pdv" style="height:36px; padding:0 16px; font-size:12px; color:#006600;">
          + NOVO PRODUTO
        </button>
      </div>
    </div>

    <div style="display:flex; gap:8px; align-items:center; margin-bottom:10px; flex-wrap:wrap;">
      <input id="ret-prod-busca" type="text" placeholder="Pesquisar por descrição, código interno, EAN ou NCM..."
             style="flex:1; min-width:240px; height:32px; padding:0 10px; border:2px inset #808080; background:#ffff99; font-weight:bold; color:#000080;" />
      <button onclick="window.retProdutos.buscar()" class="btn-pdv" style="height:32px; padding:0 14px;">Pesquisar</button>
      <button onclick="window.retProdutos.filtrar('TODOS')" class="btn-pdv" style="height:32px;">Todos</button>
      <button onclick="window.retProdutos.filtrar('SEM_PRECO')" class="btn-pdv" style="height:32px; color:#cc0000;">Preço Zerado</button>
      <button onclick="window.retProdutos.filtrar('SEM_IBSCBS')" class="btn-pdv" style="height:32px; color:#b45309;">Sem IBS/CBS</button>
    </div>

    <div style="border:2px inset #808080; max-height:calc(100vh - 245px); overflow-y:auto; background:#fff;">
      <table class="tabela-produtos">
        <thead>
          <tr>
            <th style="width:80px;">Cód.</th>
            <th style="width:125px;">EAN</th>
            <th>Descrição (xProd)</th>
            <th style="width:85px;">NCM</th>
            <th style="width:55px;">CFOP</th>
            <th style="width:45px; text-align:center;">Unid</th>
            <th style="width:95px; text-align:right;">Preço (R$)</th>
            <th style="width:75px; text-align:center;">IBS/CBS</th>
            <th style="width:110px; text-align:center;">Ações</th>
          </tr>
        </thead>
        <tbody id="ret-tbody-produtos">
          <tr><td colspan="9" style="text-align:center; padding:20px;">Carregando produtos...</td></tr>
        </tbody>
      </table>
    </div>
  `;

  const inputBusca = document.getElementById("ret-prod-busca");
  inputBusca.addEventListener("keydown", (e) => {
    if (e.key === "Enter") {
      clearTimeout(timerBuscaRetaguarda);
      buscarProdutosRetaguarda();
    }
  });
  inputBusca.addEventListener("input", (e) => {
    clearTimeout(timerBuscaRetaguarda);
    const termo = e.target.value.trim();
    if (termo.length >= 3 || termo.length === 0) {
      timerBuscaRetaguarda = setTimeout(() => buscarProdutosRetaguarda(), 250);
    }
  });

  await buscarProdutosRetaguarda();
}
export async function filtrarProdutosRetaguarda(novoFiltro) {
  filtroAtual = novoFiltro;
  await buscarProdutosRetaguarda();
}

export async function buscarProdutosRetaguarda() {
  const termo = document.getElementById("ret-prod-busca")?.value || "";
  const tbody = document.getElementById("ret-tbody-produtos");
  if (!tbody) return;

  tbody.innerHTML = `<tr><td colspan="9" style="text-align:center; padding:16px;">Consultando banco de dados...</td></tr>`;

  try {
    const params = new URLSearchParams({ q: termo, filtro: filtroAtual });
    const resp = await fetch(`${getApiRetaguarda()}?${params.toString()}`);
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.detail || "Erro ao listar produtos.");

    listaCache = data.produtos || [];
    if (listaCache.length === 0) {
      tbody.innerHTML = `<tr><td colspan="9" style="text-align:center; padding:20px; color:#666;">Nenhum produto encontrado.</td></tr>`;
      return;
    }

    tbody.innerHTML = listaCache.map((p) => {
      const preco = Number(p.vuncom || 0);
      const corPreco = preco <= 0 ? "color:#cc0000;" : "color:#000080;";
      const statusIva = p.ibscbs_cst
        ? `<span style="color:#16a34a;">CST ${p.ibscbs_cst}</span>`
        : `<span style="color:#b45309;">Pendente</span>`;

      return `
        <tr>
          <td>${p.cprod}</td>
          <td>${p.cean || "SEM GTIN"}</td>
          <td>${p.xprod}</td>
          <td>${p.ncm}</td>
          <td>${p.cfop_padrao}</td>
          <td style="text-align:center;">${p.ucom}</td>
          <td style="text-align:right; ${corPreco}">${formatarMoeda(preco)}</td>
          <td style="text-align:center;">${statusIva}</td>
          <td style="text-align:center;">
            <button onclick="window.retProdutos.abrirFormulario('${p.id}')" class="btn-pdv" style="padding:2px 6px;">Editar</button>
            <button onclick="window.retProdutos.excluir('${p.id}', '${p.xprod.replace(/'/g, "")}')" class="btn-pdv" style="padding:2px 6px; color:#cc0000;">X</button>
          </td>
        </tr>
      `;
    }).join("");
  } catch (e) {
    tbody.innerHTML = `<tr><td colspan="9" style="text-align:center; padding:16px; color:#cc0000;">${e.message}</td></tr>`;
  }
}

export async function excluirProdutoRetaguarda(id, nome) {
  if (!confirm(`Deseja realmente excluir o produto "${nome}"?`)) return;
  try {
    const resp = await fetch(`${getApiRetaguarda()}/${id}`, { method: "DELETE" });
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.detail || "Erro ao excluir.");
    alert(data.mensagem);
    await buscarProdutosRetaguarda();
  } catch (e) {
    alert("Falha ao excluir: " + e.message);
  }
}

export async function abrirFormularioProduto(produtoId = null) {
  await carregarBaseFiscalJson();

  let p = {
    cprod: "", cean: "", xprod: "", ucom: "UN", vuncom: "0.00",
    utrib: "UN", vuntrib: "0.00", ceantrib: "", fator_conversao: "1.0000", estoque_atual: "0.0000",
    ncm: "", cest: "", cbenef: "", cfop_padrao: "5102", ind_monofasico: 0,
    icms_orig: "0", icms_cst: "102", icms_picms: "0.00",
    pis_cst: "49", pis_ppis: "0.00", cofins_cst: "49", cofins_pcofins: "0.00",
    ibpt_fed: "0.00", ibpt_est: "0.00",
    ibscbs_cst: "000", ibscbs_cclasstrib: "000001", ibscbs_pred: "0.00",
    ibs_pibsuf: "0.10", cbs_pcbs: "0.90",
    cativsn: "", ibs_psn: "0.0000", cbs_psn: "0.0000"
  };

  if (produtoId) {
    try {
      const resp = await fetch(`${getApiRetaguarda()}/${produtoId}`);
      if (resp.ok) p = await resp.json();
    } catch (e) {
      return alert("Erro ao carregar produto: " + e.message);
    }
  }
  const container = document.getElementById("view-modulo-retaguarda");
  const estiloInput = "width:100%; height:30px; padding:0 6px; border:1px inset #808080; font-weight:bold;";
  const estiloLabel = "display:block; font-size:11px; font-weight:bold; color:var(--cor-primaria); margin-bottom:2px;";

  const htmlAba1 = `
    <div id="tab-pane-1" style="display:grid; grid-template-columns:repeat(4, 1fr); gap:12px;">
      <div><label style="${estiloLabel}">Código Interno (cProd)*</label><input name="cprod" value="${p.cprod || ""}" required style="${estiloInput} background:#ffff99;" /></div>
      <div><label style="${estiloLabel}">Código Barras (cEAN)</label><input name="cean" value="${p.cean || ""}" style="${estiloInput}" /></div>
      <div style="grid-column:span 2;"><label style="${estiloLabel}">Descrição do Produto (xProd)*</label><input name="xprod" value="${p.xprod || ""}" required style="${estiloInput} background:#ffff99; text-transform:uppercase;" /></div>
      <div id="box-sugestao-descricao" style="grid-column:span 4; display:none; padding:10px 12px; background:#0f172a; color:#f8fafc; border:1px solid #10b981; border-radius:6px; font-size:12px;"></div>
      <div><label style="${estiloLabel}">Unidade Com. (uCom)*</label><input name="ucom" value="${p.ucom || "UN"}" required style="${estiloInput}" /></div>
      <div><label style="${estiloLabel}">Preço Venda (vUnCom)*</label><input name="vuncom" type="number" step="0.01" value="${Number(p.vuncom || 0).toFixed(2)}" required style="${estiloInput} background:#ffff99; text-align:right;" /></div>
      <div><label style="${estiloLabel}">Estoque Atual</label><input name="estoque_atual" type="number" step="0.001" value="${Number(p.estoque_atual || 0).toFixed(3)}" style="${estiloInput} text-align:right;" /></div>
      <div><label style="${estiloLabel}">Fator Conversão</label><input name="fator_conversao" type="number" step="0.0001" value="${Number(p.fator_conversao || 1).toFixed(4)}" style="${estiloInput} text-align:right;" /></div>
      <div><label style="${estiloLabel}">Unidade Trib. (uTrib)</label><input name="utrib" value="${p.utrib || p.ucom || "UN"}" style="${estiloInput}" /></div>
      <div><label style="${estiloLabel}">Valor Unit. Trib. (vUnTrib)</label><input name="vuntrib" type="number" step="0.01" value="${Number(p.vuntrib || 0).toFixed(2)}" style="${estiloInput} text-align:right;" /></div>
      <div style="grid-column:span 2;"><label style="${estiloLabel}">EAN Tributável (cEANTrib)</label><input name="ceantrib" value="${p.ceantrib || ""}" style="${estiloInput}" /></div>
    </div>
  `;
  const htmlAba2 = `
    <div id="tab-pane-2" class="hidden" style="display:grid; grid-template-columns:repeat(4, 1fr); gap:12px;">
      <div><label style="${estiloLabel}">NCM (8 dígitos)*</label><input id="inp-prod-ncm" name="ncm" maxlength="8" value="${p.ncm || ""}" required style="${estiloInput} background:#ffff99;" /></div>
      <div><label style="${estiloLabel}">CEST</label><input name="cest" maxlength="7" value="${p.cest || ""}" style="${estiloInput}" /></div>
      <div><label style="${estiloLabel}">CFOP Padrão*</label><input name="cfop_padrao" maxlength="4" value="${p.cfop_padrao || "5102"}" required style="${estiloInput} background:#ffff99;" /></div>
      <div><label style="${estiloLabel}">Cód. Benefício (cBenef)</label><input name="cbenef" value="${p.cbenef || ""}" style="${estiloInput}" /></div>

      <div style="grid-column:span 4; position:relative;">
        <label style="${estiloLabel}">🔍 Pesquisar NCM na TIPI 2026 / NESH (digite palavras-chave para refinar):</label>
        <div style="display:flex; gap:6px;">
          <input id="inp-busca-ncm-aba2" type="text" autocomplete="off" placeholder="Digite para filtrar automaticamente os NCMs coincidentes..."
                 style="${estiloInput} background:#fff; color:#000080; flex:1;" />
          <button type="button" id="btn-abrir-consultor-nesh" class="btn-pdv"
                  style="height:30px; padding:0 12px; background:#1e293b; color:#38bdf8; border:1px solid #38bdf8; white-space:nowrap;">
            📘 Tirar Dúvidas (NESH / OMA)
          </button>
        </div>
        <div id="box-resultados-ncm-aba2" style="display:none; position:absolute; left:0; right:0; top:52px; z-index:50; max-height:220px; overflow-y:auto; background:#0f172a; color:#f8fafc; border:2px solid #38bdf8; border-radius:6px; box-shadow:0 12px 28px rgba(0,0,0,0.65);"></div>
      </div>

      <div id="box-analise-ncm" style="grid-column:span 4; display:none; padding:10px 12px; background:#0f172a; color:#f8fafc; border:1px solid #38bdf8; border-radius:6px; font-size:12px;"></div>

      <div><label style="${estiloLabel}">Origem (icms_orig)</label><input name="icms_orig" maxlength="1" value="${p.icms_orig || "0"}" style="${estiloInput}" /></div>
      <div><label style="${estiloLabel}">CST / CSOSN ICMS</label><input name="icms_cst" maxlength="3" value="${p.icms_cst || "102"}" style="${estiloInput}" /></div>
      <div><label style="${estiloLabel}">Alíquota ICMS (%)</label><input name="icms_picms" type="number" step="0.01" value="${Number(p.icms_picms || 0).toFixed(2)}" style="${estiloInput} text-align:right;" /></div>
      <div>
        <label style="${estiloLabel}">Monofásico PIS/COFINS?</label>
        <select name="ind_monofasico" style="${estiloInput}">
          <option value="0" ${Number(p.ind_monofasico) === 0 ? "selected" : ""}>0 - Não</option>
          <option value="1" ${Number(p.ind_monofasico) === 1 ? "selected" : ""}>1 - Sim (Monofásico)</option>
        </select>
      </div>
      <div><label style="${estiloLabel}">CST PIS</label><input name="pis_cst" maxlength="2" value="${p.pis_cst || "49"}" style="${estiloInput}" /></div>
      <div><label style="${estiloLabel}">Alíquota PIS (%)</label><input name="pis_ppis" type="number" step="0.01" value="${Number(p.pis_ppis || 0).toFixed(2)}" style="${estiloInput} text-align:right;" /></div>
      <div><label style="${estiloLabel}">CST COFINS</label><input name="cofins_cst" maxlength="2" value="${p.cofins_cst || "49"}" style="${estiloInput}" /></div>
      <div><label style="${estiloLabel}">Alíquota COFINS (%)</label><input name="cofins_pcofins" type="number" step="0.01" value="${Number(p.cofins_pcofins || 0).toFixed(2)}" style="${estiloInput} text-align:right;" /></div>
      <div><label style="${estiloLabel}">IBPT Federal (%)</label><input name="ibpt_fed" type="number" step="0.01" value="${Number(p.ibpt_fed || 0).toFixed(2)}" style="${estiloInput} text-align:right;" /></div>
      <div><label style="${estiloLabel}">IBPT Estadual (%)</label><input name="ibpt_est" type="number" step="0.01" value="${Number(p.ibpt_est || 0).toFixed(2)}" style="${estiloInput} text-align:right;" /></div>
    </div>
  `;
  const htmlAba3 = `
    <div id="tab-pane-3" class="hidden" style="display:grid; grid-template-columns:repeat(5, 1fr); gap:12px;">
      <div><label style="${estiloLabel}">CST IBS/CBS (ibscbs_cst)</label><input name="ibscbs_cst" maxlength="3" value="${p.ibscbs_cst || "000"}" style="${estiloInput} background:#ffff99;" /></div>
      <div><label style="${estiloLabel}">Class. Tributária (cClassTrib)</label><input name="ibscbs_cclasstrib" maxlength="6" value="${p.ibscbs_cclasstrib || "000001"}" style="${estiloInput}" /></div>
      <div><label style="${estiloLabel}">Redução Alíquota (%)</label><input name="ibscbs_pred" type="number" step="0.01" value="${Number(p.ibscbs_pred || 0).toFixed(2)}" style="${estiloInput} text-align:right;" /></div>
      <div><label style="${estiloLabel}">Alíquota IBS UF (%)</label><input name="ibs_pibsuf" type="number" step="0.01" value="${Number(p.ibs_pibsuf || 0).toFixed(2)}" style="${estiloInput} text-align:right;" /></div>
      <div><label style="${estiloLabel}">Alíquota CBS (%)</label><input name="cbs_pcbs" type="number" step="0.01" value="${Number(p.cbs_pcbs || 0).toFixed(2)}" style="${estiloInput} text-align:right;" /></div>

      <div style="grid-column:span 5; margin-top:6px; padding-top:8px; border-top:1px solid #cbd5e1; font-size:11px; font-weight:bold; color:#0f766e;">
        Exceção Simples Nacional 2027 (Deixe em branco/0 para herdar a atividade padrão do Emitente)
      </div>
      <div style="grid-column:span 3;">
        <label style="${estiloLabel}">Atividade SN Específica (cAtivSN)</label>
        <select name="cativsn" style="${estiloInput}">
          <option value="" ${!p.cativsn ? "selected" : ""}>(Herdar padrão do Emitente)</option>
          <option value="1" ${String(p.cativsn) === "1" ? "selected" : ""}>1 - Comércio / Revenda (Anexo I)</option>
          <option value="2" ${String(p.cativsn) === "2" ? "selected" : ""}>2 - Indústria / Fabricação Própria (Anexo II)</option>
          <option value="3" ${String(p.cativsn) === "3" ? "selected" : ""}>3 - Prestação de Serviços (Anexo III/IV/V)</option>
        </select>
      </div>
      <div><label style="${estiloLabel}">Alíquota IBS SN 2027 (%)</label><input name="ibs_psn" type="number" step="0.0001" value="${Number(p.ibs_psn || 0).toFixed(4)}" style="${estiloInput} text-align:right;" /></div>
      <div><label style="${estiloLabel}">Alíquota CBS SN 2027 (%)</label><input name="cbs_psn" type="number" step="0.0001" value="${Number(p.cbs_psn || 0).toFixed(4)}" style="${estiloInput} text-align:right;" /></div>
    </div>
  `;

  container.innerHTML = `
    <div style="display:flex; justify-content:space-between; align-items:center; border-bottom:2px solid #cbd5e1; padding-bottom:8px; margin-bottom:12px;">
      <h3 style="color:var(--cor-secundaria); margin:0;">${produtoId ? "EDITAR PRODUTO" : "NOVO PRODUTO"}</h3>
      <button onclick="window.retProdutos.abrirLista()" class="btn-pdv" style="height:32px; padding:0 14px;">← Voltar para Lista</button>
    </div>

    <div style="display:flex; gap:6px; margin-bottom:12px;">
      <button type="button" onclick="window.retProdutos.trocarAba(1)" id="tab-btn-1" class="btn-pdv" style="height:34px; padding:0 16px; background:#ffff99;">1. Dados Gerais &amp; Preço</button>
      <button type="button" onclick="window.retProdutos.trocarAba(2)" id="tab-btn-2" class="btn-pdv" style="height:34px; padding:0 16px;">2. Fiscal (ICMS / PIS / COFINS / IBPT)</button>
      <button type="button" onclick="window.retProdutos.trocarAba(3)" id="tab-btn-3" class="btn-pdv" style="height:34px; padding:0 16px;">3. Reforma Tributária (IBS / CBS)</button>
    </div>

    <form id="form-produto-retaguarda" class="bevel-panel" style="padding:14px;">
      <div id="barra-ref-produto" class="hidden" style="background:#1e293b; color:#f8fafc; padding:8px 12px; border-radius:5px; margin-bottom:12px; border-left:4px solid #38bdf8; font-size:12px; display:flex; justify-content:space-between; align-items:center;">
        <div>
          <span style="color:#94a3b8; font-size:10px; text-transform:uppercase;">Produto em edição:</span><br>
          <strong id="lbl-ref-cprod" style="color:#38bdf8;">${p.cprod || "NOVO"}</strong> &mdash;
          <strong id="lbl-ref-xprod" style="color:#ffffff;">${p.xprod || "(Sem descrição informada)"}</strong>
        </div>
        <span style="font-size:11px; color:#cbd5e1;">Preço: <strong id="lbl-ref-preco" style="color:#4ade80;">R$ ${formatarMoeda(p.vuncom || 0)}</strong></span>
      </div>

      ${htmlAba1}
      ${htmlAba2}
      ${htmlAba3}

      <div style="margin-top:16px; padding-top:10px; border-top:1px solid #cbd5e1; display:flex; justify-content:flex-end; gap:10px;">
        <button type="button" onclick="window.retProdutos.abrirLista()" class="btn-pdv" style="height:36px; width:110px; color:#cc0000;">Cancelar</button>
        <button type="button" id="btn-simular-rt-produto" class="btn-pdv" style="height:36px; padding:0 14px; color:#1d4ed8; font-size:12px;">
          🧮 Simular Preço RT
        </button>

        <button type="submit" class="btn-pdv" style="height:36px; width:160px; color:#006600; font-size:13px;">Salvar Produto</button>
      </div>
    </form>
  `;
  trocarAbaProduto(1);

  const formEl = document.getElementById("form-produto-retaguarda");
  document.getElementById("btn-simular-rt-produto")?.addEventListener("click", () => {
    if (!window.retPrecificacaoRT?.abrirModalProduto) {
      return alert("Módulo Simulador RT não carregado.");
    }
    window.retPrecificacaoRT.abrirModalProduto(
      {
        xprod: formEl.querySelector('[name="xprod"]')?.value,
        vuncom: formEl.querySelector('[name="vuncom"]')?.value,
        icms_picms: formEl.querySelector('[name="icms_picms"]')?.value,
        pis_ppis: formEl.querySelector('[name="pis_ppis"]')?.value,
        cofins_pcofins: formEl.querySelector('[name="cofins_pcofins"]')?.value,
        ibscbs_pred: formEl.querySelector('[name="ibscbs_pred"]')?.value,
        ind_monofasico: formEl.querySelector('[name="ind_monofasico"]')?.value,
      },
      (precoCalculado) => {
        const valFmt = Number(precoCalculado).toFixed(2);
        formEl.querySelector('[name="vuncom"]').value = valFmt;
        formEl.querySelector('[name="vuntrib"]').value = valFmt;
        window._callbackAplicarPrecoProduto = null;
        document.getElementById("modal-simulador-rt-overlay")?.remove();
      }
    );
  });
  const inpNcm = document.getElementById("inp-prod-ncm");
  const inpXprod = formEl.querySelector('[name="xprod"]');
  const boxAnalise = document.getElementById("box-analise-ncm");
  const boxSugDesc = document.getElementById("box-sugestao-descricao");

  const aplicarEnquadramentoNoForm = (res, exibirAlerta = true) => {
    if (!res || !res.sugestaoFiscal) return;
    const sf = res.sugestaoFiscal;
    formEl.querySelector('[name="ibscbs_cst"]').value = sf.cst;
    formEl.querySelector('[name="ibscbs_cclasstrib"]').value = sf.cClassTrib;
    formEl.querySelector('[name="ibscbs_pred"]').value = Number(sf.pRedAliq).toFixed(2);
    formEl.querySelector('[name="ind_monofasico"]').value = String(sf.indMonofasico);
    if (res.ibptFed != null) formEl.querySelector('[name="ibpt_fed"]').value = Number(res.ibptFed).toFixed(2);
    if (res.ibptEst != null) formEl.querySelector('[name="ibpt_est"]').value = Number(res.ibptEst).toFixed(2);
    if (sf.indMonofasico === 1) {
      formEl.querySelector('[name="ibs_pibsuf"]').value = "0.00";
      formEl.querySelector('[name="cbs_pcbs"]').value = "0.00";
    }
    if (exibirAlerta) {
      alert(
        `Tributação aplicada (LC 214/2025 + IBPT)!\n` +
        `• NCM: ${res.digits} - ${res.descricaoCurta}\n` +
        `• Enquadramento: ${sf.enquadramento}\n` +
        `• CST: ${sf.cst} | cClassTrib: ${sf.cClassTrib} | Redução: ${sf.pRedAliq}%\n` +
        `• IBPT: Fed ${Number(res.ibptFed || 0).toFixed(2)}% | Est ${Number(res.ibptEst || 0).toFixed(2)}%`
      );
    }
  };

  const atualizarDiagnosticoNcm = () => {
    const res = analyzeNcm(inpNcm.value, inpXprod.value);
    if (!res) {
      boxAnalise.style.display = "none";
      return;
    }
    const sf = res.sugestaoFiscal;
    const alertaHtml = res.alertaCondicional
      ? `<div style="color:#fbbf24;margin-top:4px;font-weight:bold;">${res.alertaCondicional}</div>`
      : "";

    boxAnalise.style.display = "block";
    boxAnalise.innerHTML = `
      <div style="display:flex; justify-content:space-between; align-items:center; gap:10px; flex-wrap:wrap;">
        <div>
          <span style="color:#94a3b8;">Setor:</span> <b style="color:#fff;">${res.sector.setor}</b>
          &bull; <b style="color:${sf.corBadge};">${sf.enquadramento}</b> (CST ${sf.cst} / ${sf.cClassTrib})
          &bull; <span style="color:#94a3b8;">IBPT:</span> <b>${res.ibptFed}% Fed / ${res.ibptEst}% Est</b>
        </div>
        <button type="button" id="btn-aplicar-sug-ncm" style="padding:4px 10px; background:#16a34a; color:#fff; border:none; border-radius:4px; cursor:pointer; font-size:11px; font-weight:bold;">✨ Aplicar LC 214 + IBPT</button>
      </div>
      <div style="color:#38bdf8; margin-top:4px; font-size:11px;"><b>TIPI 2026:</b> ${res.descricaoReversa}</div>
      <div style="color:#cbd5e1; margin-top:2px; font-size:11px;">${res.sector.cestaBasicaResumo}</div>
      ${alertaHtml}
    `;
    document.getElementById("btn-aplicar-sug-ncm").onclick = () => aplicarEnquadramentoNoForm(res, true);
  };
  const inpBuscaAba2 = document.getElementById("inp-busca-ncm-aba2");
  const boxResAba2 = document.getElementById("box-resultados-ncm-aba2");
  document.getElementById("btn-abrir-consultor-nesh").onclick = () => {
    abrirModalConsultorFiscal(inpNcm.value.trim(), inpBuscaAba2.value.trim());
  };

  let listaAutocomplete = [];
  let idxAutocomplete = -1;
  const selecionarItemAutocomplete = (item) => {
    if (!item) return;
    inpNcm.value = item.digits;
    boxResAba2.style.display = "none";
    listaAutocomplete = [];
    idxAutocomplete = -1;
    atualizarDiagnosticoNcm();
    const analise = analyzeNcm(item.digits, inpXprod.value);
    if (analise) aplicarEnquadramentoNoForm(analise, true);
  };

  const renderizarAutocompleteAba2 = () => {
    const termo = inpBuscaAba2.value.trim();
    if (termo.length < 2) {
      boxResAba2.style.display = "none";
      return;
    }
    listaAutocomplete = sugerirNcmPorDescricao(termo, 12);
    if (listaAutocomplete.length === 0) {
      boxResAba2.style.display = "block";
      boxResAba2.innerHTML = `<div style="padding:10px;font-size:11px;color:#94a3b8;">Nenhum NCM coincidente para "${termo}".</div>`;
      return;
    }
    boxResAba2.style.display = "block";
    boxResAba2.innerHTML = listaAutocomplete.map((item, i) => `
      <div class="item-ac-ncm" data-idx="${i}"
           style="padding:7px 10px; border-bottom:1px solid #1e293b; cursor:pointer; font-size:11px; background:${i === idxAutocomplete ? "#1e293b" : "transparent"};">
        <div style="display:flex; justify-content:space-between; align-items:center; gap:8px;">
          <span><b style="color:#38bdf8;">${item.digits}</b> &mdash; <b style="color:#fff;">${destacarTermos(item.descricaoCurta, termo)}</b></span>
          <span style="color:${item.sugestaoFiscal.corBadge}; font-weight:bold; white-space:nowrap;">${item.sugestaoFiscal.enquadramento}</span>
        </div>
        <div style="color:#94a3b8; font-size:10px; margin-top:2px;">${destacarTermos(item.descricaoReversa, termo)}</div>
      </div>
    `).join("");

    boxResAba2.querySelectorAll(".item-ac-ncm").forEach((el) => {
      el.onmouseenter = () => { idxAutocomplete = Number(el.dataset.idx); };
      el.onclick = () => selecionarItemAutocomplete(listaAutocomplete[Number(el.dataset.idx)]);
    });
  };

  inpBuscaAba2.addEventListener("input", () => { idxAutocomplete = 0; renderizarAutocompleteAba2(); });
  inpBuscaAba2.addEventListener("keydown", (e) => {
    if (boxResAba2.style.display === "none") return;
    if (e.key === "ArrowDown" && idxAutocomplete < listaAutocomplete.length - 1) {
      e.preventDefault(); idxAutocomplete++; renderizarAutocompleteAba2();
    } else if (e.key === "ArrowUp" && idxAutocomplete > 0) {
      e.preventDefault(); idxAutocomplete--; renderizarAutocompleteAba2();
    } else if (e.key === "Enter" && idxAutocomplete >= 0) {
      e.preventDefault(); selecionarItemAutocomplete(listaAutocomplete[idxAutocomplete]);
    } else if (e.key === "Escape") {
      boxResAba2.style.display = "none";
    }
  });

  const atualizarSugestaoPorDescricao = () => {
    atualizarDiagnosticoNcm();
    const candidatos = sugerirNcmPorDescricao(inpXprod.value, 6);
    if (!candidatos || candidatos.length === 0) {
      boxSugDesc.style.display = "none";
      return;
    }
    boxSugDesc.style.display = "block";
    boxSugDesc.innerHTML = `
      <div style="color:#34d399; font-weight:bold; font-size:11px; margin-bottom:6px;">🤖 Sugestões TIPI 2026 + LC 214/2025 pela descrição:</div>
      <div style="display:flex; gap:6px; flex-wrap:wrap;">
        ${candidatos.map((item) => `
          <button type="button" class="btn-pick-ncm-desc" data-ncm="${item.digits}"
            style="padding:4px 9px; background:#1e293b; border:1px solid ${item.sugestaoFiscal.corBadge}; color:#e2e8f0; border-radius:4px; cursor:pointer; font-size:11px; text-align:left;">
            <b style="color:#38bdf8;">${item.digits}</b> &mdash; ${item.descricaoCurta}
            <span style="color:${item.sugestaoFiscal.corBadge}; font-weight:bold;">[${item.sugestaoFiscal.enquadramento}]</span>
          </button>
        `).join("")}
      </div>
    `;
    boxSugDesc.querySelectorAll(".btn-pick-ncm-desc").forEach((btn) => {
      btn.onclick = () => {
        const ncmEscolhido = btn.getAttribute("data-ncm");
        inpNcm.value = ncmEscolhido;
        atualizarDiagnosticoNcm();
        const analise = analyzeNcm(ncmEscolhido, inpXprod.value);
        if (analise) aplicarEnquadramentoNoForm(analise, true);
      };
    });
  };

  inpNcm.addEventListener("input", atualizarDiagnosticoNcm);
  inpXprod.addEventListener("input", atualizarSugestaoPorDescricao);
  if (inpXprod.value && !inpNcm.value) atualizarSugestaoPorDescricao();
  if (inpNcm.value) atualizarDiagnosticoNcm();

  formEl.addEventListener("submit", async (e) => {
    e.preventDefault();
    const payload = Object.fromEntries(new FormData(e.target).entries());
    payload.ind_monofasico = parseInt(payload.ind_monofasico || "0", 10);
    try {
      const url = produtoId ? `${getApiRetaguarda()}/${produtoId}` : getApiRetaguarda();
      const resp = await fetch(url, {
        method: produtoId ? "PUT" : "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const res = await resp.json();
      if (!resp.ok) throw new Error(res.detail || "Erro ao salvar produto.");
      alert(res.mensagem);
      await abrirCadastroProdutos();
    } catch (err) {
      alert("Erro ao salvar: " + err.message);
    }
  });
}
export function trocarAbaProduto(numAba) {
  [1, 2, 3].forEach((n) => {
    const pane = document.getElementById(`tab-pane-${n}`);
    const btn = document.getElementById(`tab-btn-${n}`);
    if (pane) pane.classList.toggle("hidden", n !== numAba);
    if (btn) btn.style.background = n === numAba ? "#ffff99" : "";
  });
  const barraRef = document.getElementById("barra-ref-produto");
  if (barraRef) {
    barraRef.classList.toggle("hidden", numAba === 1);
    if (numAba !== 1) {
      const formEl = document.getElementById("form-produto-retaguarda");
      document.getElementById("lbl-ref-cprod").innerText = formEl?.querySelector('[name="cprod"]')?.value.trim() || "NOVO";
      document.getElementById("lbl-ref-xprod").innerText = formEl?.querySelector('[name="xprod"]')?.value.trim().toUpperCase() || "(Sem descrição informada)";
      document.getElementById("lbl-ref-preco").innerText = `R$ ${formatarMoeda(parseFloat(formEl?.querySelector('[name="vuncom"]')?.value || "0") || 0)}`;
    }
  }
}

const abrirModalConsultorFiscal = async (ncmInicial = "", termoInicial = "") => {
  let modal = document.getElementById("modal-consultor-nesh");
  if (!modal) {
    modal = document.createElement("div");
    modal.id = "modal-consultor-nesh";
    modal.style.cssText = "position:fixed; inset:0; background:rgba(0,0,0,0.75); z-index:9999; display:flex; align-items:center; justify-content:center; padding:16px;";
    document.body.appendChild(modal);
  }

  modal.style.display = "flex";
  modal.innerHTML = `
    <div style="background:#0f172a; color:#f8fafc; border:2px solid #38bdf8; border-radius:8px; width:100%; max-width:860px; max-height:85vh; display:flex; flex-direction:column; box-shadow:0 20px 40px rgba(0,0,0,0.8);">
      <div style="padding:12px 16px; border-bottom:1px solid #1e293b; display:flex; justify-content:space-between; align-items:center;">
        <div>
          <strong style="color:#38bdf8; font-size:14px;">📘 CONSULTOR TÉCNICO FISCAL (NESH + PARECERES OMA + LC 214/2025)</strong>
          <div style="font-size:11px; color:#94a3b8;">Pesquise critérios de enquadramento, exclusões de capítulo e notas explicativas</div>
        </div>
        <button type="button" id="btn-fechar-consultor" style="background:#ef4444; color:#fff; border:none; border-radius:4px; padding:4px 10px; cursor:pointer; font-weight:bold;">✕ Fechar</button>
      </div>
      <div style="padding:12px 16px; background:#1e293b; display:flex; gap:8px;">
        <input id="inp-duvida-fiscal" type="text" value="${termoInicial}"
               placeholder="Ex: diferenca suco nectar, pao congelado, agua de coco, 20091100..."
               style="flex:1; height:34px; padding:0 10px; border-radius:4px; border:1px solid #38bdf8; background:#0f172a; color:#fff; font-size:12px;" />
        <button type="button" id="btn-executar-duvida" style="height:34px; padding:0 16px; background:#0284c7; color:#fff; border:none; border-radius:4px; font-weight:bold; cursor:pointer;">🔍 Consultar Notas</button>
      </div>
      <div id="corpo-consultor-nesh" style="padding:16px; overflow-y:auto; font-size:12px; line-height:1.5;">
        <div style="color:#94a3b8;">Digite uma dúvida ou código NCM acima para consultar as Notas Explicativas (NESH) e Pareceres da OMA.</div>
      </div>
    </div>
  `;

  document.getElementById("btn-fechar-consultor").onclick = () => { modal.style.display = "none"; };

  const executarConsulta = async () => {
    const q = document.getElementById("inp-duvida-fiscal").value.trim();
    const corpo = document.getElementById("corpo-consultor-nesh");
    if (!q && !ncmInicial) return;

    corpo.innerHTML = `<div style="color:#38bdf8;">Consultando NESH e Pareceres OMA no banco...</div>`;
    try {
      const params = new URLSearchParams({ q, ncm: ncmInicial });
      const resp = await fetch(`${window.API_URL || `${window.location.origin}/api/v1`}/retaguarda/fiscal/consultar-duvida?${params.toString()}`);
      const dados = await resp.json();
      if (!resp.ok) throw new Error(dados.detail || "Erro na consulta.");

      if (!dados.resultados || dados.resultados.length === 0) {
        corpo.innerHTML = `<div style="color:#fbbf24;">Nenhuma nota explicativa encontrada para essa consulta.</div>`;
        return;
      }

      corpo.innerHTML = dados.resultados.map((r) => `
        <div style="background:#1e293b; border-left:4px solid #38bdf8; padding:10px 12px; border-radius:4px; margin-bottom:10px;">
          <div style="display:flex; justify-content:space-between; align-items:center;">
            <strong style="color:#38bdf8; font-size:13px;">Posição ${r.posicao} &bull; NCM ${r.ncm} (${r.descricao_curta})</strong>
            <span style="font-size:11px; color:#4ade80;">${r.lc214_anexo || ""}</span>
          </div>
          <div style="color:#e2e8f0; font-size:11px; margin:4px 0;"><b>Hierarquia TIPI:</b> ${r.descricao_reversa}</div>
          ${r.regras_nesh_posicao ? `<div style="margin-top:6px; padding:8px; background:#0f172a; border-radius:4px; color:#cbd5e1; font-size:11px;"><b style="color:#fbbf24;">📘 Notas Explicativas (NESH):</b><br>${destacarTermos(r.regras_nesh_posicao, q)}</div>` : ""}
          ${r.pareceres_oma ? `<div style="margin-top:6px; padding:8px; background:#0f172a; border-radius:4px; color:#cbd5e1; font-size:11px;"><b style="color:#34d399;">🌐 Pareceres OMA:</b><br>${destacarTermos(r.pareceres_oma, q)}</div>` : ""}
        </div>
      `).join("");
    } catch (err) {
      corpo.innerHTML = `<div style="color:#f87171;">${err.message}</div>`;
    }
  };

  document.getElementById("btn-executar-duvida").onclick = executarConsulta;
  document.getElementById("inp-duvida-fiscal").addEventListener("keydown", (e) => {
    if (e.key === "Enter") { e.preventDefault(); executarConsulta(); }
  });

  if (ncmInicial || termoInicial) executarConsulta();
};
export function abrirModalLoteSn() {
  let modal = document.getElementById("modal-lote-sn-produtos");
  if (!modal) {
    modal = document.createElement("div");
    modal.id = "modal-lote-sn-produtos";
    modal.style.cssText = "position:fixed; inset:0; background:rgba(2,6,23,0.85); z-index:9800; display:flex; align-items:center; justify-content:center; padding:16px;";
    document.body.appendChild(modal);
  }

  modal.style.display = "flex";
  modal.innerHTML = `
    <div style="background:#0f172a; color:#f8fafc; border:2px solid #14b8a6; border-radius:8px; width:100%; max-width:520px; padding:18px; box-shadow:0 20px 45px rgba(0,0,0,0.8); font-family:sans-serif;">
      <div style="display:flex; justify-content:space-between; align-items:center; border-bottom:1px solid #1e293b; padding-bottom:10px; margin-bottom:14px;">
        <strong style="color:#2dd4bf; font-size:14px;">⚡ APLICAR ALÍQUOTAS SN EM LOTE (LC 214/2025)</strong>
        <button type="button" id="btn-fechar-lote-sn" style="background:#334155; color:#fff; border:none; border-radius:4px; padding:4px 10px; cursor:pointer;">✕</button>
      </div>

      <p style="font-size:11px; color:#cbd5e1; margin:0 0 12px 0; line-height:1.4;">
        Calcula automaticamente <b>IBS SN</b> e <b>CBS SN</b> para todo o catálogo respeitando <b>Cesta Básica (0%)</b>, <b>Reduções (30%/60%)</b>, <b>Monofásicos (0%)</b> e <b>Imposto Seletivo / Regra Geral (100%)</b>.
      </p>

      <div style="display:grid; grid-template-columns:1fr 1fr; gap:10px; font-size:12px;">
        <div>
          <label style="display:block; font-size:11px; color:#94a3b8; margin-bottom:3px;">Ano de Vigência</label>
          <select id="lote-sn-ano" style="width:100%; height:32px; background:#1e293b; color:#fff; border:1px solid #475569; border-radius:4px; padding:0 6px;">
            <option value="2027" selected>2027 (Início Cobrança CBS/SN)</option>
            <option value="2028">2028</option>
            <option value="2029">2029 (Transição 10%)</option>
            <option value="2030">2030 (Transição 20%)</option>
            <option value="2031">2031 (Transição 30%)</option>
            <option value="2032">2032 (Transição 40%)</option>
            <option value="2033">2033 (Integral)</option>
          </select>
        </div>
        <div>
          <label style="display:block; font-size:11px; color:#94a3b8; margin-bottom:3px;">Atividade SN Padrão (cAtivSN)</label>
          <select id="lote-sn-cativ" style="width:100%; height:32px; background:#1e293b; color:#fff; border:1px solid #475569; border-radius:4px; padding:0 6px;">
            <option value="1" selected>1 - Comércio (Anexo I)</option>
            <option value="2">2 - Indústria (Anexo II)</option>
            <option value="3">3 - Serviços (Anexo III/IV/V)</option>
          </select>
        </div>
        <div>
          <label style="display:block; font-size:11px; color:#94a3b8; margin-bottom:3px;">Alíquota Base IBS SN (%)</label>
          <input id="lote-sn-ibs" type="number" step="0.0001" value="0.0500" style="width:100%; height:32px; background:#1e293b; color:#fff; border:1px solid #475569; border-radius:4px; padding:0 8px; box-sizing:border-box;" />
        </div>
        <div>
          <label style="display:block; font-size:11px; color:#94a3b8; margin-bottom:3px;">Alíquota Base CBS SN (%)</label>
          <input id="lote-sn-cbs" type="number" step="0.0001" value="0.8800" style="width:100%; height:32px; background:#1e293b; color:#fff; border:1px solid #475569; border-radius:4px; padding:0 8px; box-sizing:border-box;" />
        </div>
      </div>

      <label style="display:flex; align-items:center; gap:8px; margin-top:12px; font-size:11px; color:#fbbf24; cursor:pointer;">
        <input id="lote-sn-sobrescrever" type="checkbox" />
        Sobrescrever produtos que já possuem alíquotas SN preenchidas manualmente
      </label>

      <div style="display:flex; justify-content:flex-end; gap:8px; margin-top:16px; border-top:1px solid #1e293b; padding-top:12px;">
        <button type="button" id="btn-cancelar-lote-sn" style="padding:8px 14px; background:#334155; color:#fff; border:none; border-radius:5px; cursor:pointer; font-size:12px;">Cancelar</button>
        <button type="button" id="btn-confirmar-lote-sn" style="padding:8px 16px; background:#0d9488; color:#fff; border:none; border-radius:5px; font-weight:bold; cursor:pointer; font-size:12px;">⚡ Processar Catálogo Agora</button>
      </div>
    </div>
  `;

  const fechar = () => { modal.style.display = "none"; };
  document.getElementById("btn-fechar-lote-sn").onclick = fechar;
  document.getElementById("btn-cancelar-lote-sn").onclick = fechar;

  document.getElementById("btn-confirmar-lote-sn").onclick = async () => {
    const btn = document.getElementById("btn-confirmar-lote-sn");
    btn.disabled = true;
    btn.innerText = "Processando...";

    try {
      const payload = {
        ano_vigencia: parseInt(document.getElementById("lote-sn-ano").value, 10),
        cativsn_padrao: document.getElementById("lote-sn-cativ").value,
        aliq_ibs_sn_base: parseFloat(document.getElementById("lote-sn-ibs").value || "0"),
        aliq_cbs_sn_base: parseFloat(document.getElementById("lote-sn-cbs").value || "0"),
        sobrescrever_manuais: document.getElementById("lote-sn-sobrescrever").checked,
      };
      const resp = await fetch(`${getApiRetaguarda()}/regras-ncm/aplicar-sn-lote`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const data = await resp.json();
      if (!resp.ok) throw new Error(data.detail || "Falha ao processar lote SN.");

      fechar();
      alert(data.mensagem);
      await buscarProdutosRetaguarda();
    } catch (err) {
      alert("Erro: " + err.message);
    } finally {
      btn.disabled = false;
      btn.innerText = "⚡ Processar Catálogo Agora";
    }
  };
  
}

window.retProdutos = {
  abrirLista: abrirCadastroProdutos,
  buscar: buscarProdutosRetaguarda,
  filtrar: filtrarProdutosRetaguarda,
  abrirFormulario: abrirFormularioProduto,
  excluir: excluirProdutoRetaguarda,
  trocarAba: trocarAbaProduto,
  abrirLoteSn : abrirModalLoteSn,
};