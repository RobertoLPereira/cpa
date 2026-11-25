// ==========================================================================
// RETAGUARDA/IMPORTA-NFE.JS - Entrada de Mercadorias via XML NF-e
// ==========================================================================
import { formatarMoeda, getOperador } from "../../state.js";
import { abrirDetalheEntradaNFe } from "./importa-nfe-detalhe.js";

function getApiEntradas() {
  const base = typeof API_URL !== "undefined" ? API_URL : "http://localhost:8000/api/v1";
  return `${base}/retaguarda/estoque/entradas-nfe`;
}

export async function abrirImportaNFeCompra() {
  const container = document.getElementById("view-modulo-retaguarda");
  if (!container) return;

  container.innerHTML = `
    <div style="display:flex; justify-content:space-between; align-items:center; border-bottom:2px solid #cbd5e1; padding-bottom:10px; margin-bottom:12px;">
      <div>
        <h3 style="color:var(--cor-secundaria); font-size:18px; margin:0;">ENTRADA DE MERCADORIAS (XML NF-e)</h3>
        <span style="font-size:11px; color:#475569;">Importação de NF-e de compra, conversão Caixa/Fardo → Unidade, custo médio e armazenamento fiscal</span>
      </div>
    </div>

    <!-- Painel de Upload -->
    <div class="bevel-panel" style="padding:12px; margin-bottom:12px; background:#f8fafc;">
      <div style="display:flex; gap:12px; align-items:flex-end; flex-wrap:wrap;">
        <div style="flex:1; min-width:260px;">
          <label style="display:block; font-size:11px; font-weight:bold; color:var(--cor-primaria); margin-bottom:3px;">
            Selecionar Arquivo(s) XML da NF-e (Modelo 55):
          </label>
          <input id="inp-arquivos-xml-nfe" type="file" accept=".xml" multiple
                 style="width:100%; height:32px; padding:4px; border:1px inset #808080; background:#ffff99; font-size:12px;" />
        </div>

        <div style="width:140px;">
          <label style="display:block; font-size:11px; font-weight:bold; color:var(--cor-primaria); margin-bottom:3px;">
            Margem Novos (Ex: 1.40)
          </label>
          <input id="inp-margem-xml-nfe" type="number" step="0.01" value="1.40"
                 style="width:100%; height:32px; padding:0 8px; border:1px inset #808080; text-align:right; font-weight:bold;" />
        </div>

        <button id="btn-enviar-xml-nfe" onclick="window.retImportaNFeCompra.enviarXmls()" class="btn-pdv"
                style="height:34px; padding:0 18px; color:#006600; font-size:12px; font-weight:bold;">
          📥 IMPORTAR XML(S) PARA ESTOQUE
        </button>
        <button onclick="window.retImportaNFeCompra.sincronizarAgora()" class="btn-pdv" style="height:34px; padding:0 14px; color:#0284c7; font-size:12px; font-weight:bold;">🔄 SINCRONIZAR BANCOS</button>
      </div>
      <div id="box-resultado-importacao-xml" style="display:none; margin-top:10px; padding:8px 10px; border-radius:4px; font-size:12px;"></div>
    </div>

    <!-- Grid de Notas Lançadas -->
    <div style="border:2px inset #808080; max-height:calc(100vh - 290px); overflow-y:auto; background:#fff;">
      <table class="tabela-produtos">
        <thead>
          <tr>
            <th style="width:85px;">NF-e / Série</th>
            <th>Fornecedor (Emitente)</th>
            <th style="width:125px;">CNPJ</th>
            <th style="width:95px; text-align:center;">Emissão</th>
            <th style="width:95px; text-align:center;">Entrada</th>
            <th style="width:105px; text-align:right;">Total NF (R$)</th>
            <th style="width:90px; text-align:center;">Status</th>
            <th style="width:175px; text-align:center;">Ações</th>
          </tr>
        </thead>
        <tbody id="tbody-entradas-nfe">
          <tr><td colspan="8" style="text-align:center; padding:20px;">Carregando notas de entrada...</td></tr>
        </tbody>
      </table>
    </div>
  `;

  await carregarListaEntradas();
}

export async function enviarXmlsNfe() {
  const inpFiles = document.getElementById("inp-arquivos-xml-nfe");
  const inpMargem = document.getElementById("inp-margem-xml-nfe");
  const boxRes = document.getElementById("box-resultado-importacao-xml");
  const btn = document.getElementById("btn-enviar-xml-nfe");

  if (!inpFiles.files || inpFiles.files.length === 0) {
    return alert("Selecione pelo menos um arquivo .xml antes de importar.");
  }

  const operador = getOperador();
  const formData = new FormData();
  for (const file of inpFiles.files) {
    formData.append("arquivos", file);
  }
  formData.append("margem_lucro", inpMargem.value || "1.40");
  formData.append("usuario", operador?.usua_nome || "RETAGUARDA");

  btn.disabled = true;
  btn.innerText = "Processando XML...";

  try {
    const resp = await fetch(`${getApiEntradas()}/importar-xml`, {
      method: "POST",
      body: formData,
    });
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.detail || "Falha ao importar XML.");

    boxRes.style.display = "block";
    boxRes.style.background = "#0f172a";
    boxRes.style.color = "#f8fafc";
    boxRes.innerHTML = (data.resultados || []).map((r) => {
      const cor = r.status === "IMPORTADA" ? "#4ade80" : r.status === "IGNORADA" ? "#fbbf24" : "#f87171";
      const info = r.status === "IMPORTADA"
        ? `NF-e ${r.nnf} lançada (Total: R$ ${formatarMoeda(r.vnf)})`
        : r.motivo;
      return `<div><b style="color:${cor};">[${r.status}]</b> ${r.arquivo}: ${info}</div>`;
    }).join("");

    inpFiles.value = "";
    await carregarListaEntradas();
  } catch (e) {
    alert("Erro na importação: " + e.message);
  } finally {
    btn.disabled = false;
    btn.innerText = "📥 IMPORTAR XML(S) PARA ESTOQUE";
  }
}

export async function carregarListaEntradas() {
  const tbody = document.getElementById("tbody-entradas-nfe");
  if (!tbody) return;

  try {
    const resp = await fetch(`${getApiEntradas()}?limit=100`);
    const lista = await resp.json();
    if (!resp.ok) throw new Error(lista.detail || "Erro ao consultar entradas.");

    if (!lista.length) {
      tbody.innerHTML = `<tr><td colspan="8" style="text-align:center; padding:20px; color:#666;">Nenhuma NF-e de entrada importada ainda.</td></tr>`;
      return;
    }

    tbody.innerHTML = lista.map((n) => {
      const cancelada = n.status_entrada === "CANCELADA";
      const badgeStatus = cancelada
        ? `<span style="color:#cc0000; font-weight:bold;">CANCELADA</span>`
        : `<span style="color:#16a34a; font-weight:bold;">${n.status_entrada}</span>`;

      const dtEmi = n.dhemi ? n.dhemi.substring(0, 10).split("-").reverse().join("/") : "-";
      const dtEnt = n.data_entrada_estoque ? n.data_entrada_estoque.substring(0, 10).split("-").reverse().join("/") : "-";

      return `
        <tr style="${cancelada ? "opacity:0.65; background:#fef2f2;" : ""}">
          <td><b>${n.nnf}</b> / ${n.serie}</td>
          <td>${n.fornecedor_nome}</td>
          <td>${n.fornecedor_cnpj}</td>
          <td style="text-align:center;">${dtEmi}</td>
          <td style="text-align:center;">${dtEnt}</td>
          <td style="text-align:right; font-weight:bold; color:#000080;">${formatarMoeda(n.vnf)}</td>
          <td style="text-align:center;">${badgeStatus}</td>
          <td style="text-align:center; white-space:nowrap;">
            <button onclick="window.retImportaNFeCompra.detalhar('${n.id}')" class="btn-pdv" style="padding:2px 6px;">Itens</button>
            <button onclick="window.retImportaNFeCompra.baixarXml('${n.id}')" class="btn-pdv" style="padding:2px 6px; color:#0284c7;">XML</button>
            ${!cancelada ? `<button onclick="window.retImportaNFeCompra.cancelar('${n.id}', '${n.nnf}')" class="btn-pdv" style="padding:2px 6px; color:#cc0000;">Estornar</button>` : ""}
            <button onclick="window.retImportaNFeCompra.excluir('${n.id}', '${n.nnf}')" class="btn-pdv" style="padding:2px 6px; background:#fee2e2; color:#991b1b;" title="Apaga a importação para reimportar o XML">Desfazer</button>
          </td>
        </tr>
      `;
    }).join("");
  } catch (e) {
    tbody.innerHTML = `<tr><td colspan="8" style="text-align:center; padding:16px; color:#cc0000;">${e.message}</td></tr>`;
  }
}

export function baixarXmlEntrada(entradaId) {
  window.open(`${getApiEntradas()}/${entradaId}/xml`, "_blank");
}

export async function cancelarEntrada(entradaId, nnf) {
  if (!confirm(`Confirma o cancelamento da NF-e ${nnf}? O estoque adicionado por esta nota será estornado.`)) return;
  try {
    const resp = await fetch(`${getApiEntradas()}/${entradaId}/cancelar`, { method: "POST" });
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.detail || "Erro ao cancelar entrada.");
    alert(data.mensagem);
    await carregarListaEntradas();
  } catch (e) {
    alert("Falha ao estornar: " + e.message);
  }
}
export async function excluirEntrada(entradaId, nnf) {
  if (!confirm(`DESFAZER IMPORTAÇÃO da NF-e ${nnf}?\n\nIsso removerá a nota, estornará o estoque e permitirá importar o XML novamente.`)) return;
  try {
    const resp = await fetch(`${getApiEntradas()}/${entradaId}?limpar_produtos=true`, { method: "DELETE" });
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.detail || "Erro ao desfazer importação.");
    alert(data.mensagem);
    await carregarListaEntradas();
  } catch (e) {
    alert("Falha ao desfazer: " + e.message);
  }
}
export async function sincronizarBancosEntradas() {
  try {
    const resp = await fetch(`${getApiEntradas()}/sincronizar-agora`, { method: "POST" });
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.detail || "Falha ao sincronizar.");
    const d = data.detalhes?.mysql_para_sqlite || {};
    alert(`Sincronização concluída!\nProdutos: ${d.produtos || 0} | Notas: ${d.notas_entrada || 0}`);
  } catch (e) {
    alert("Erro na sincronização: " + e.message);
  }
}

window.retImportaNFeCompra = {
  abrir: abrirImportaNFeCompra,
  enviarXmls: enviarXmlsNfe,
  detalhar: abrirDetalheEntradaNFe,
  baixarXml: baixarXmlEntrada,
  cancelar: cancelarEntrada,
  recarregarLista: carregarListaEntradas,
  excluir: excluirEntrada,
  sincronizarAgora: sincronizarBancosEntradas,
};

