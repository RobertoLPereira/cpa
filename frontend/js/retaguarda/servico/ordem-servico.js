// ==========================================================================
// RETAGUARDA/ORDEM-SERVICO.JS - Pedidos/OS Multi-Ramo, Peças + Serviços e Fiscal
// ==========================================================================
import { abrirCatalogoServicos, catalogoServicosActions } from "./catalogo-servicos.js";

const getApiOS = () => `${window.API_URL || `${window.location.origin}/api/v1`}/retaguarda/os`;
const getApiProdutos = () => `${window.API_URL || `${window.location.origin}/api/v1`}/retaguarda/produtos`;
const getApiEmitente = () => `${window.API_URL || `${window.location.origin}/api/v1`}/caixa/retaguarda/emitente`;
const getApiDestinatarios = () => `${window.API_URL || `${window.location.origin}/api/v1`}/retaguarda/destinatarios`;

function fmtBRL(v) {
  return Number(v || 0).toLocaleString("pt-BR", { style: "currency", currency: "BRL" });
}

const CONFIG_RAMO = {
  COMERCIO: {
    titulo: "PEDIDOS DE SERVIÇO / INSTALAÇÃO & PEÇAS",
    subtitulo: "Venda de mercadorias com mão de obra técnica e emissão fiscal integrada",
    lblCliente: "Cliente / Tomador*",
    lblEquipamento: "Item / Referência",
    lblDefeito: "Observações / Solicitação",
    lblLaudo: "Execução Realizada (Sai na NFS-e)",
    permitePecas: true,
  },
  OFICINA_OS: {
    titulo: "ORDENS DE SERVIÇO & ORÇAMENTOS (PEÇAS + SERVIÇOS)",
    subtitulo: "Lançamento unificado com emissão desmembrada (NF-e/NFC-e para Peças + NFS-e para Serviços)",
    lblCliente: "Cliente / Proprietário*",
    lblEquipamento: "Equipamento / Veículo / Série",
    lblDefeito: "Defeito Relatado",
    lblLaudo: "Laudo Técnico (Sai na NFS-e)",
    permitePecas: true,
  },
  SERVICOS_SAUDE: {
    titulo: "ATENDIMENTOS & PROCEDIMENTOS DE SAÚDE (NFS-e)",
    subtitulo: "Registro clínico de procedimentos, redução LC 214/2025 (60%) e emissão de NFS-e",
    lblCliente: "Paciente / Tomador*",
    lblEquipamento: "Especialidade / Dente / Região",
    lblDefeito: "Queixa Principal / Anamnese",
    lblLaudo: "Evolução Clínica / Procedimento Realizado",
    permitePecas: false,
  },
};

let stateOs = { ramo: "OFICINA_OS", emitente: null };
let itensOSAtual = [];
let osEditandoId = null;

async function carregarContextoEmitente() {
  try {
    const resp = await fetch(getApiEmitente());
    const data = await resp.json();
    if (data?.emitente) {
      stateOs.emitente = data.emitente;
      const r = data.emitente.ramo_atividade;
      if (r && CONFIG_RAMO[r]) stateOs.ramo = r;
    }
  } catch (_) {}
}

export async function abrirOrdemServico() {
  const container = document.getElementById("view-modulo-retaguarda");
  if (!container) return;

  await carregarContextoEmitente();
  const cfg = CONFIG_RAMO[stateOs.ramo] || CONFIG_RAMO.OFICINA_OS;

  container.innerHTML = `
    <div style="display:flex; justify-content:space-between; align-items:center; border-bottom:2px solid #cbd5e1; padding-bottom:8px; margin-bottom:10px;">
      <div>
        <h3 style="color:var(--cor-secundaria); font-size:18px; margin:0;">${cfg.titulo}</h3>
        <span style="font-size:11px; color:#475569;">${cfg.subtitulo}</span>
      </div>
      <div style="display:flex; gap:6px; flex-wrap:wrap;">
        <button onclick="window.retOS.abrirLista()" class="btn-pdv" style="height:34px; padding:0 12px;">📋 Lista</button>
        <button onclick="window.retOS.abrirCatalogoServicos()" class="btn-pdv" style="height:34px; padding:0 12px;">🛠️ Serviços (LC 116 / RT)</button>
        <button onclick="window.retParamNfse && window.retParamNfse.abrir()" class="btn-pdv" style="height:34px; padding:0 12px;">🏛️ Config. NFS-e</button>
        <button onclick="window.ajudaSistema && window.ajudaSistema.abrir('nfse_contador')" class="btn-pdv" style="height:34px; padding:0 12px; color:#0369a1;">❓ Checklist Contador</button>
        <button onclick="window.retOS.novaOS()" class="btn-pdv" style="height:34px; padding:0 14px; color:#006600;">+ NOVO REGISTRO</button>
      </div>
    </div>
    <div id="host-conteudo-os"></div>
  `;

  await carregarListaOS();
}

async function carregarListaOS(status = "TODOS") {
  const host = document.getElementById("host-conteudo-os");
  const cfg = CONFIG_RAMO[stateOs.ramo] || CONFIG_RAMO.OFICINA_OS;
  host.innerHTML = `<div style="padding:16px; text-align:center;">Carregando registros...</div>`;

  const resp = await fetch(`${getApiOS()}/ordens?status=${status}`);
  const lista = await resp.json();
  const cores = { ORCAMENTO: "#b45309", EM_EXECUCAO: "#0284c7", CONCLUIDA: "#7c3aed", FATURADA: "#16a34a", CANCELADA: "#dc2626" };

  host.innerHTML = `
    <div style="display:flex; gap:6px; margin-bottom:10px;">
      ${["TODOS", "ORCAMENTO", "EM_EXECUCAO", "CONCLUIDA", "FATURADA"].map((st) => `
        <button onclick="window.retOS.filtrarLista('${st}')" class="btn-pdv" style="height:30px; padding:0 10px; font-size:11px;">${st}</button>
      `).join("")}
    </div>
    <div style="border:2px inset #808080; max-height:calc(100vh - 230px); overflow-y:auto; background:#fff;">
      <table class="tabela-produtos">
        <thead>
          <tr>
            <th style="width:70px;">Nº</th><th>${cfg.lblCliente.replace("*", "")}</th><th>${cfg.lblEquipamento}</th>
            ${cfg.permitePecas ? '<th style="text-align:right;">Peças</th>' : ""}
            <th style="text-align:right;">Serviços</th>
            <th style="text-align:right;">Total Geral</th><th style="text-align:center;">Status</th>
            <th style="text-align:center; width:160px;">Ações</th>
          </tr>
        </thead>
        <tbody>
          ${lista.length ? lista.map((o) => `
            <tr>
              <td><b>#${o.numero_os}</b></td>
              <td>${o.cliente_nome}</td>
              <td>${o.equipamento || "-"}</td>
              ${cfg.permitePecas ? `<td style="text-align:right;">${fmtBRL(o.total_pecas)}</td>` : ""}
              <td style="text-align:right;">${fmtBRL(o.total_servicos)}</td>
              <td style="text-align:right; font-weight:bold; color:#0f172a;">${fmtBRL(o.total_geral)}</td>
              <td style="text-align:center; font-weight:bold; color:${cores[o.status] || "#333"};">${o.status}</td>
              <td style="text-align:center;">
                <button onclick="window.retOS.editarOS('${o.id}')" class="btn-pdv" style="padding:2px 8px;">${o.status === "FATURADA" ? "Visualizar" : "Abrir"}</button>
                ${o.status !== "FATURADA" ? `<button onclick="window.retOS.abrirModalFaturar('${o.id}')" class="btn-pdv" style="padding:2px 8px; color:#006600;">Faturar</button>` : ""}
              </td>
            </tr>
          `).join("") : `<tr><td colspan="8" style="text-align:center; padding:20px; color:#666;">Nenhum registro encontrado.</td></tr>`}
        </tbody>
      </table>
    </div>
  `;
}

async function abrirFormularioOS(osId = null) {
  osEditandoId = osId;
  itensOSAtual = [];
  const cfg = CONFIG_RAMO[stateOs.ramo] || CONFIG_RAMO.OFICINA_OS;
  let dados = { status: "ORCAMENTO", cliente_nome: "CONSUMIDOR FINAL", cliente_doc: "", equipamento: "", defeito_relatado: "", laudo_tecnico: "", desconto_total: 0 };
  let docsFiscais = { nfe: null, nfse: null };

  if (osId) {
    const resp = await fetch(`${getApiOS()}/ordens/${osId}`);
    const det = await resp.json();
    dados = det.os;
    itensOSAtual = det.itens || [];
    docsFiscais = { nfe: det.nfe_pecas, nfse: det.nfse };
  }

  const somenteLeitura = dados.status === "FATURADA";
  const host = document.getElementById("host-conteudo-os");
  const inp = "width:100%; height:28px; padding:0 6px; border:1px inset #808080; font-weight:bold;";
  const lbl = "display:block; font-size:11px; font-weight:bold; color:var(--cor-primaria); margin-bottom:2px;";

  host.innerHTML = `
    <div class="bevel-panel" style="padding:12px;">
      <div style="display:flex; justify-content:space-between; align-items:center; background:#1e293b; color:#38bdf8; padding:6px 10px; margin-bottom:10px;">
        <strong>${osId ? `REGISTRO #${dados.numero_os}` : "NOVO REGISTRO"}</strong>
        <span style="font-size:11px; color:#fbbf24;">Status: ${dados.status}</span>
      </div>

      ${somenteLeitura ? `
        <div style="background:#f0fdf4; border:1px solid #16a34a; padding:8px 10px; margin-bottom:10px; font-size:12px; color:#14532d;">
          <b>✅ FATURADO:</b>
          ${docsFiscais.nfe ? `Nota Peças Mod. ${docsFiscais.nfe.modelo} Nº <b>${docsFiscais.nfe.nnf}</b> (${fmtBRL(docsFiscais.nfe.vnf)}) | ` : ""}
          ${docsFiscais.nfse ? `NFS-e Nº <b>${docsFiscais.nfse.numero_nfse}</b> Cód. Verif: <b>${docsFiscais.nfse.codigo_verificacao}</b> (${fmtBRL(docsFiscais.nfse.v_liquido)})` : ""}
        </div>
      ` : ""}

            <div style="display:grid; grid-template-columns:2fr 1.3fr 1fr; gap:8px; margin-bottom:8px; position:relative;">
        <div style="position:relative;">
          <label style="${lbl}">${cfg.lblCliente}</label>
          <input id="os-cliente-nome" autocomplete="off" value="${dados.cliente_nome || ""}" ${somenteLeitura ? "disabled" : ""} style="${inp} background:#ffff99;" />
          <div id="os-dropdown-cliente" style="display:none; position:absolute; left:0; right:0; top:48px; z-index:50; background:#0f172a; color:#fff; border:1px solid #38bdf8; max-height:190px; overflow-y:auto;"></div>
        </div>
        <div>
          <label style="${lbl}">CPF / CNPJ Tomador</label>
          <div style="display:flex; gap:4px;">
            <input id="os-cliente-doc" autocomplete="off" placeholder="Digite CPF/CNPJ..." value="${dados.cliente_doc || ""}" ${somenteLeitura ? "disabled" : ""} style="${inp}" />
            ${!somenteLeitura ? `
              <button type="button" id="btn-os-cadastrar-cliente" onclick="window.retOS.cadastrarClienteRapido()" class="btn-pdv" style="height:28px; padding:0 8px; white-space:nowrap; color:#006600;" title="Cadastrar novo cliente">
                + Cadastrar
              </button>
            ` : ""}
          </div>
        </div>
        <div>
          <label style="${lbl}">Situação</label>
          <select id="os-status" ${somenteLeitura ? "disabled" : ""} style="${inp}">
            <option value="ORCAMENTO" ${dados.status === "ORCAMENTO" ? "selected" : ""}>Orçamento</option>
            <option value="EM_EXECUCAO" ${dados.status === "EM_EXECUCAO" ? "selected" : ""}>Em Execução</option>
            <option value="CONCLUIDA" ${dados.status === "CONCLUIDA" ? "selected" : ""}>Concluída (Pronta p/ Faturar)</option>
          </select>
        </div>
      </div>

      <div style="display:grid; grid-template-columns:1fr 1.5fr 1.5fr; gap:8px; margin-bottom:10px;">
        <div><label style="${lbl}">${cfg.lblEquipamento}</label><input id="os-equipamento" value="${dados.equipamento || ""}" ${somenteLeitura ? "disabled" : ""} style="${inp}" /></div>
        <div><label style="${lbl}">${cfg.lblDefeito}</label><input id="os-defeito" value="${dados.defeito_relatado || ""}" ${somenteLeitura ? "disabled" : ""} style="${inp}" /></div>
        <div><label style="${lbl}">${cfg.lblLaudo}</label><input id="os-laudo" value="${dados.laudo_tecnico || ""}" ${somenteLeitura ? "disabled" : ""} style="${inp}" /></div>
      </div>

      ${!somenteLeitura ? `
        <div style="background:#e2e8f0; padding:8px; border:1px solid #94a3b8; margin-bottom:10px; position:relative;">
          <div style="display:grid; grid-template-columns:140px 1fr 90px 110px 110px; gap:6px; align-items:end;">
            <div>
              <label style="${lbl}">Tipo Item</label>
              <select id="os-tipo-busca" style="${inp} background:#fff;">
                <option value="SERVICO">🛠️ Serviço</option>
                ${cfg.permitePecas ? '<option value="PECA">📦 Peça (Estoque)</option>' : ""}
              </select>
            </div>
            <div>
              <label style="${lbl}">Buscar Item (digite e selecione)</label>
              <input id="os-busca-item" placeholder="Digite nome ou código..." autocomplete="off" style="${inp} background:#ffff99;" />
            </div>
            <div><label style="${lbl}">Qtd.</label><input id="os-add-qtd" type="number" step="0.01" value="1" style="${inp} text-align:right;" /></div>
            <div><label style="${lbl}">Unitário (R$)</label><input id="os-add-vun" type="number" step="0.01" value="0.00" style="${inp} text-align:right;" /></div>
            <button type="button" onclick="window.retOS.adicionarItemManual()" class="btn-pdv" style="height:28px; color:#006600;">+ Incluir</button>
          </div>
          <div id="os-dropdown-busca" style="display:none; position:absolute; left:154px; right:320px; top:56px; z-index:40; background:#0f172a; color:#fff; border:1px solid #38bdf8; max-height:180px; overflow-y:auto;"></div>
        </div>
      ` : ""}

      <div style="border:2px inset #808080; max-height:200px; overflow-y:auto; background:#fff; margin-bottom:10px;">
        <table class="tabela-produtos">
          <thead>
            <tr>
              <th style="width:85px;">Tipo</th><th>Código</th><th>Descrição</th>
              <th style="text-align:right;">Qtd</th><th style="text-align:right;">Unitário</th>
              <th style="text-align:right;">Subtotal</th><th style="width:50px;"></th>
            </tr>
          </thead>
          <tbody id="os-tbody-itens"></tbody>
        </table>
      </div>

      <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;">
        <div id="os-resumo-totais" style="font-size:13px; font-weight:bold;"></div>
        <div style="display:flex; gap:8px;">
          <button type="button" onclick="window.retOS.abrirLista()" class="btn-pdv" style="height:36px; padding:0 14px;">Voltar</button>
          ${!somenteLeitura ? `
            <button type="button" onclick="window.retOS.salvarOS(false)" class="btn-pdv" style="height:36px; padding:0 16px; color:#1d4ed8;">💾 Salvar</button>
            <button type="button" onclick="window.retOS.salvarOS(true)" class="btn-pdv" style="height:36px; padding:0 18px; color:#006600;">💳 Concluir &amp; Emitir Fiscal</button>
          ` : `
                       <button type="button" onclick="window.retOS.reimprimirOS('${dados.id}')" class="btn-pdv" style="height:36px; padding:0 14px; color:#0f172a;">🖨️ Cupom 80mm</button>
            ${docsFiscais.nfse ? `
              <button type="button" onclick="window.open('${getApiOS()}/ordens/${dados.id}/danfse-pdf', '_blank')" class="btn-pdv" style="height:36px; padding:0 14px; color:#15803d;">📄 DANFSE A4 (PDF)</button>
              <button type="button" onclick="window.open('${getApiOS()}/ordens/${dados.id}/nfse-xml', '_blank')" class="btn-pdv" style="height:36px; padding:0 14px; color:#0369a1;">📥 XML NFS-e</button>
            ` : ""}
            ${docsFiscais.nfe ? (
              String(docsFiscais.nfe.modelo) === "55"
                ? `<button type="button" onclick="window.danfeA4 && window.danfeA4.abrir('${docsFiscais.nfe.id}')" class="btn-pdv" style="height:36px; padding:0 14px; color:#1d4ed8;">🧾 DANFE A4 (Mod. 55)</button>`
                : `<button type="button" onclick="window.open('${getApiOS()}/ordens/${dados.id}/danfe-pecas-pdf', '_blank')" class="btn-pdv" style="height:36px; padding:0 14px; color:#1d4ed8;">🧾 Cupom NFC-e (80mm)</button>`
            ) : ""}
          `}
        </div>
      </div>
    </div>
  `;

  configurarBuscaItensOS();
  configurarBuscaClienteOS();
  renderizarGradeItensOS(somenteLeitura);
}

let itemSelecionadoTemp = null;

function configurarBuscaItensOS() {
  const inp = document.getElementById("os-busca-item");
  const box = document.getElementById("os-dropdown-busca");
  if (!inp) return;

  inp.addEventListener("input", async () => {
    const q = inp.value.trim();
    const tipo = document.getElementById("os-tipo-busca").value;
    if (q.length < 2) { box.style.display = "none"; return; }

    let resultados = [];
    if (tipo === "SERVICO") {
      const resp = await fetch(`${getApiOS()}/servicos`);
      const data = await resp.json();
      const lista = Array.isArray(data) ? data : (data.servicos || []);
      const termo = q.toLowerCase();
      resultados = lista
        .filter((s) => s.codigo.toLowerCase().includes(termo) || s.descricao.toLowerCase().includes(termo))
        .map((s) => ({ tipo: "SERVICO", id: s.id, codigo: s.codigo, descricao: s.descricao, preco: Number(s.valor_unitario || 0) }));
    } else {
      const resp = await fetch(`${getApiProdutos()}?q=${encodeURIComponent(q)}`);
      const data = await resp.json();
      resultados = (data.produtos || []).map((p) => ({ tipo: "PECA", id: p.id, codigo: p.cprod, descricao: p.xprod, preco: Number(p.vuncom || 0) }));
    }

    if (!resultados.length) { box.style.display = "none"; return; }
    box.style.display = "block";
    box.innerHTML = resultados.map((r, i) => `
      <div data-i="${i}" style="padding:6px 10px; border-bottom:1px solid #1e293b; cursor:pointer; font-size:12px;">
        <b>${r.codigo}</b> - ${r.descricao} <span style="color:#4ade80; float:right;">${fmtBRL(r.preco)}</span>
      </div>
    `).join("");

    box.querySelectorAll("div").forEach((el) => {
      el.onclick = () => {
        itemSelecionadoTemp = resultados[Number(el.dataset.i)];
        inp.value = `${itemSelecionadoTemp.codigo} - ${itemSelecionadoTemp.descricao}`;
        document.getElementById("os-add-vun").value = itemSelecionadoTemp.preco.toFixed(2);
        box.style.display = "none";
      };
    });
  });
}
function configurarBuscaClienteOS() {
  const inpNome = document.getElementById("os-cliente-nome");
  const inpDoc = document.getElementById("os-cliente-doc");
  const box = document.getElementById("os-dropdown-cliente");
  const btnCad = document.getElementById("btn-os-cadastrar-cliente");
  if (!inpNome || !inpDoc || !box) return;

  const pesquisar = async (termoRaw) => {
    const termo = termoRaw.trim();
    if (termo.length < 2 || termo.toUpperCase() === "CONSUMIDOR FINAL") {
      box.style.display = "none";
      return;
    }

    try {
      const resp = await fetch(`${getApiDestinatarios()}?q=${encodeURIComponent(termo)}`);
      const lista = await resp.json();
      box.style.display = "block";

      if (!lista.length) {
        if (btnCad) btnCad.style.background = "#fef08a";
        box.innerHTML = `
          <div style="padding:8px 10px; display:flex; justify-content:space-between; align-items:center; gap:8px; font-size:12px;">
            <span style="color:#fbbf24;">Cliente não encontrado para "<b>${termo}</b>"</span>
            <button type="button" onclick="window.retOS.cadastrarClienteRapido()" class="btn-pdv" style="padding:3px 10px; color:#006600;">
              + Cadastrar Agora
            </button>
          </div>
        `;
        return;
      }

      if (btnCad) btnCad.style.background = "";
      window._cacheClientesOS = lista;
      box.innerHTML = lista.map((c, idx) => `
        <div onclick="window.retOS.selecionarClienteOS(${idx})" style="padding:6px 10px; border-bottom:1px solid #1e293b; cursor:pointer; font-size:12px;">
          <b>${c.xnome}</b> <span style="color:#38bdf8; float:right;">${c.cnpj_cpf}</span>
        </div>
      `).join("");
    } catch (_) {
      box.style.display = "none";
    }
  };

  inpNome.addEventListener("input", () => pesquisar(inpNome.value));
  inpDoc.addEventListener("input", () => pesquisar(inpDoc.value));
}

function cadastrarClienteRapidoOS() {
  document.getElementById("os-dropdown-cliente").style.display = "none";
  const docDigitado = document.getElementById("os-cliente-doc")?.value.trim();
  const nomeDigitado = document.getElementById("os-cliente-nome")?.value.trim();
  const termo = docDigitado || (nomeDigitado !== "CONSUMIDOR FINAL" ? nomeDigitado : "");

  if (!window.crudDestinatario) {
    return alert("Módulo de Cadastro de Clientes (crud-destinatario.js) não carregado.");
  }

  window.crudDestinatario.abrir({
    novoDireto: true,
    termoInicial: termo,
    aoSalvar: (clienteCriado) => {
      document.getElementById("os-cliente-nome").value = clienteCriado.xnome;
      document.getElementById("os-cliente-doc").value = clienteCriado.cnpj_cpf;
    },
  });
}

function adicionarItemOS() {
  if (!itemSelecionadoTemp) return alert("Selecione um item na lista de busca.");
  const qtd = parseFloat(document.getElementById("os-add-qtd").value || "1");
  const vun = parseFloat(document.getElementById("os-add-vun").value || "0");

  itensOSAtual.push({
    tipo_item: itemSelecionadoTemp.tipo,
    produto_id: itemSelecionadoTemp.tipo === "PECA" ? itemSelecionadoTemp.id : null,
    servico_id: itemSelecionadoTemp.tipo === "SERVICO" ? itemSelecionadoTemp.id : null,
    codigo: itemSelecionadoTemp.codigo,
    descricao: itemSelecionadoTemp.descricao,
    quantidade: qtd,
    valor_unitario: vun,
    desconto: 0,
    subtotal: +(qtd * vun).toFixed(2),
  });

  itemSelecionadoTemp = null;
  document.getElementById("os-busca-item").value = "";
  document.getElementById("os-add-qtd").value = "1";
  document.getElementById("os-add-vun").value = "0.00";
  renderizarGradeItensOS(false);
}

function renderizarGradeItensOS(somenteLeitura) {
  const tbody = document.getElementById("os-tbody-itens");
  const cfg = CONFIG_RAMO[stateOs.ramo] || CONFIG_RAMO.OFICINA_OS;
  let totPecas = 0, totSrv = 0;

  tbody.innerHTML = itensOSAtual.map((it, idx) => {
    const sub = Number(it.quantidade) * Number(it.valor_unitario);
    if (it.tipo_item === "PECA") totPecas += sub; else totSrv += sub;
    const badge = it.tipo_item === "PECA"
      ? `<span style="background:#dbeafe; color:#1e40af; padding:1px 5px; border-radius:3px; font-size:10px; font-weight:bold;">PEÇA</span>`
      : `<span style="background:#fef3c7; color:#92400e; padding:1px 5px; border-radius:3px; font-size:10px; font-weight:bold;">SERVIÇO</span>`;

    return `
      <tr>
        <td style="text-align:center;">${badge}</td>
        <td>${it.codigo}</td>
        <td>${it.descricao}</td>
        <td style="text-align:right;">${Number(it.quantidade).toFixed(2)}</td>
        <td style="text-align:right;">${fmtBRL(it.valor_unitario)}</td>
        <td style="text-align:right; font-weight:bold;">${fmtBRL(sub)}</td>
        <td style="text-align:center;">${!somenteLeitura ? `<button onclick="window.retOS.removerItem(${idx})" class="btn-pdv" style="padding:1px 6px; color:#cc0000;">X</button>` : ""}</td>
      </tr>
    `;
  }).join("");

  const resumo = document.getElementById("os-resumo-totais");
  if (resumo) {
    resumo.innerHTML = `
      ${cfg.permitePecas ? `Peças (NF-e/NFC-e): <span style="color:#1d4ed8;">${fmtBRL(totPecas)}</span> | ` : ""}
      Serviços (NFS-e): <span style="color:#b45309;">${fmtBRL(totSrv)}</span> |
      TOTAL: <span style="font-size:16px; color:#15803d;">${fmtBRL(totPecas + totSrv)}</span>
    `;
  }
}

async function salvarOrdemServico(abrirFaturamentoDepois = false) {
  const payload = {
    status: abrirFaturamentoDepois ? "CONCLUIDA" : document.getElementById("os-status").value,
    cliente_nome: document.getElementById("os-cliente-nome").value.trim() || "CONSUMIDOR FINAL",
    cliente_doc: document.getElementById("os-cliente-doc").value.replace(/\D/g, "") || null,
    equipamento: document.getElementById("os-equipamento").value.trim() || null,
    defeito_relatado: document.getElementById("os-defeito").value.trim() || null,
    laudo_tecnico: document.getElementById("os-laudo").value.trim() || null,
    itens: itensOSAtual,
  };

  const url = osEditandoId ? `${getApiOS()}/ordens/${osEditandoId}` : `${getApiOS()}/ordens`;
  const resp = await fetch(url, {
    method: osEditandoId ? "PUT" : "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const res = await resp.json();
  if (!resp.ok) return alert(res.detail || "Erro ao salvar registro.");

  osEditandoId = res.id;
  if (abrirFaturamentoDepois) abrirModalFaturarOS(res.id);
  else {
    alert(`Registro #${res.numero_os} salvo com sucesso!`);
    await carregarListaOS();
  }
}

async function abrirModalFaturarOS(osId) {
  const resp = await fetch(`${getApiOS()}/ordens/${osId}`);
  const det = await resp.json();
  const os = det.os;
  const cfg = CONFIG_RAMO[stateOs.ramo] || CONFIG_RAMO.OFICINA_OS;
  const temPecas = cfg.permitePecas && Number(os.total_pecas) > 0;
  const temServicos = Number(os.total_servicos) > 0;
  const localMun = stateOs.emitente ? `${stateOs.emitente.xmun}/${stateOs.emitente.uf}` : "Município do Emitente";
  const ieEmit = String(stateOs.emitente?.ie || "").trim().toUpperCase();
  const semIeAtiva = !ieEmit || ieEmit === "ISENTO";
  const docTomador = String(os.cliente_doc || "").replace(/\D/g, "");
  const modeloPadraoPecas = docTomador.length === 14 ? "55" : "65";

  let modal = document.getElementById("modal-faturar-os");
  if (!modal) {
    modal = document.createElement("div");
    modal.id = "modal-faturar-os";
    modal.style.cssText = "position:fixed; inset:0; background:rgba(15,23,42,0.8); z-index:9999; display:flex; align-items:center; justify-content:center;";
    document.body.appendChild(modal);
  }

  modal.innerHTML = `
    <div style="background:#f1f5f9; border:2px solid #334155; width:94%; max-width:540px; padding:16px; border-radius:6px;">
      <div style="display:flex; justify-content:space-between; align-items:center; border-bottom:2px solid #cbd5e1; padding-bottom:8px; margin-bottom:12px;">
        <strong style="color:#0f172a; font-size:15px;">💳 FECHAMENTO &amp; EMISSÃO FISCAL — #${os.numero_os}</strong>
        <button onclick="document.getElementById('modal-faturar-os').remove()" class="btn-pdv" style="padding:2px 8px; color:#cc0000;">✕</button>
      </div>

      <div style="background:#0f172a; color:#fff; padding:10px; border-radius:4px; margin-bottom:12px; font-size:12px;">
        <div>Tomador: <b>${os.cliente_nome}</b> ${docTomador ? `(${docTomador})` : ""}</div>
        <div style="margin-top:4px;">
          ${cfg.permitePecas ? `Peças: <b style="color:#38bdf8;">${fmtBRL(os.total_pecas)}</b> | ` : ""}
          Serviços: <b style="color:#fbbf24;">${fmtBRL(os.total_servicos)}</b> |
          Total a Receber: <b style="color:#4ade80; font-size:15px;">${fmtBRL(os.total_geral)}</b>
        </div>
      </div>

      ${temPecas && semIeAtiva ? `
        <div style="background:#fef2f2; border:1px solid #dc2626; color:#991b1b; padding:8px; border-radius:4px; margin-bottom:12px; font-size:11px;">
          ⚠️ <b>Atenção (IE ISENTO):</b> Este emitente não possui Inscrição Estadual ativa para emitir NF-e/NFC-e de peças. Lance o valor total como Serviço na NFS-e ou atualize a IE no cadastro do Emitente.
        </div>
      ` : ""}

      <div style="display:grid; grid-template-columns:1fr 1fr; gap:10px; margin-bottom:12px;">
        <div>
          <label style="display:block; font-size:11px; font-weight:bold; margin-bottom:2px;">Forma de Pagamento*</label>
          <select id="fat-os-tpag" style="width:100%; height:32px; font-weight:bold; background:#ffff99; border:1px inset #808080;">
            <option value="01">01 - Dinheiro</option>
            <option value="17">17 - PIX</option>
            <option value="03">03 - Cartão de Crédito</option>
            <option value="04">04 - Cartão de Débito</option>
            <option value="05">05 - Caderneta / Fiado</option>
          </select>
        </div>

        <div>
          <label style="display:block; font-size:11px; font-weight:bold; margin-bottom:2px;">Ambiente Fiscal (tpAmb)*</label>
          <select id="fat-os-tpamb" style="width:100%; height:32px; font-weight:bold; background:#e0f2fe; border:1px inset #808080;">
            <option value="2" selected>2 - Homologação (Teste)</option>
            <option value="1">1 - Produção (Validade Fiscal)</option>
          </select>
        </div>

        <div style="${cfg.permitePecas ? "grid-column:span 2;" : "display:none;"}">
          <label style="display:block; font-size:11px; font-weight:bold; margin-bottom:2px;">Documento das Peças</label>
          <select id="fat-os-modelo" ${!temPecas || semIeAtiva ? "disabled" : ""} style="width:100%; height:32px; font-weight:bold; border:1px inset #808080;">
            <option value="65" ${modeloPadraoPecas === "65" ? "selected" : ""}>NFC-e (Modelo 65 - Cupom Consumidor)</option>
            <option value="55" ${modeloPadraoPecas === "55" ? "selected" : ""}>NF-e (Modelo 55 - Nota Grande / PJ / Sem CSC)</option>
          </select>
        </div>
      </div>

      <div style="background:#fff; border:1px solid #cbd5e1; padding:8px; font-size:11px; color:#334155; margin-bottom:14px;">
        <b>Documentos que serão gerados nesta operação:</b><br/>
        ${cfg.permitePecas ? `• Peças: ${temPecas ? (semIeAtiva ? "❌ Bloqueado (Emitente sem IE)." : `✅ Emitirá Mod. ${modeloPadraoPecas} e baixará estoque.`) : "⚪ Nenhum item de peça."}<br/>` : ""}
        • Serviços: ${temServicos ? `✅ Emitirá NFS-e (${localMun} — Padrão configurado).` : "⚪ Nenhum item de serviço."}
      </div>

      <div style="display:flex; justify-content:flex-end; gap:8px;">
        <button onclick="document.getElementById('modal-faturar-os').remove()" class="btn-pdv" style="height:36px; padding:0 14px;">Cancelar</button>
        <button id="btn-confirmar-fat-os" ${temPecas && semIeAtiva ? "disabled" : ""} onclick="window.retOS.confirmarFaturamento('${os.id}')" class="btn-pdv" style="height:36px; padding:0 18px; color:#006600; font-size:13px;">
          ⚡ CONFIRMAR PAGAMENTO &amp; EMITIR
        </button>
      </div>
    </div>
  `;
}

async function confirmarFaturamentoOS(osId) {
  const btn = document.getElementById("btn-confirmar-fat-os");
  btn.disabled = true;
  btn.innerText = "Emitindo notas...";

  try {
     const payload = {
        modelo_pecas: document.getElementById("fat-os-modelo")?.value || "65",
        tpag: document.getElementById("fat-os-tpag").value,
        tpamb: document.getElementById("fat-os-tpamb")?.value || "2",
        terminal_id: localStorage.getItem("terminal_id") || "CAIXA-01",
      };
    const resp = await fetch(`${getApiOS()}/ordens/${osId}/faturar`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const res = await resp.json();
    if (!resp.ok) throw new Error(res.detail || "Falha ao faturar.");

    const detAtualizado = await (await fetch(`${getApiOS()}/ordens/${osId}`)).json();
    imprimirComprovanteOS80mm(detAtualizado.os, res.nfe_pecas, res.nfse_servico);

    if (res.nfe_pecas && res.nfe_pecas.tem_xml) {
      window.open(`${getApiOS()}/ordens/${osId}/danfe-pecas-pdf`, "_blank");
    }

    document.getElementById("modal-faturar-os")?.remove();
    let msg = `${res.mensagem}\n`;
    if (res.nfe_pecas) msg += `• Nota Peças (Mod. ${res.nfe_pecas.modelo}): Nº ${res.nfe_pecas.nnf} — ${fmtBRL(res.nfe_pecas.vnf)}\n`;
    if (res.nfse_servico) msg += `• NFS-e Serviço: Nº ${res.nfse_servico.numero_nfse} (Verif: ${res.nfse_servico.codigo_verificacao}) — ${fmtBRL(res.nfse_servico.v_liquido)}`;
    alert(msg);
    await abrirFormularioOS(osId);
  } catch (e) {
    alert("Erro: " + e.message);
    btn.disabled = false;
    btn.innerText = "⚡ CONFIRMAR PAGAMENTO & EMITIR";
  }
}

function imprimirComprovanteOS80mm(osDados, nfePecas, nfseSrv) {
  const jan = window.open("", "_blank", "width=380,height=680");
  if (!jan) return alert("Habilite pop-ups para imprimir o DANFSE / Comprovante.");

  const blocoPecas = nfePecas ? `
    <div style="border-top:1px dashed #000; margin-top:6px; padding-top:6px;">
      <b>NOTA FISCAL DE PEÇAS (Mod. ${nfePecas.modelo})</b><br/>
      Nº ${nfePecas.nnf} Série ${nfePecas.serie || 1} — <b>${nfePecas.status_sefaz || "GERADA"}</b><br/>
      Valor Peças: <b>${fmtBRL(nfePecas.vnf)}</b><br/>
      ${nfePecas.nprot ? `Protocolo: ${nfePecas.nprot}<br/>` : ""}
      ${nfePecas.chnfe ? `<span style="font-size:9px; word-break:break-all;">Chave: ${nfePecas.chnfe}</span><br/>` : ""}
    </div>
  ` : "";

  const blocoNfse = nfseSrv ? `
    <div style="border-top:1px dashed #000; margin-top:6px; padding-top:6px;">
      <b>DANFSE — NOTA FISCAL DE SERVIÇOS</b><br/>
      NFS-e Nº: <b>${nfseSrv.numero_nfse}</b> | Cód. Verif: <b>${nfseSrv.codigo_verificacao}</b><br/>
      Competência: ${nfseSrv.competencia} | Local: ${nfseSrv.xmun_prestacao}/${nfseSrv.uf_prestacao}<br/>
      Serviço LC 116: ${nfseSrv.item_lc116} | CNAE: ${nfseSrv.cnae}<br/>
      <div style="margin:4px 0; font-size:10px; white-space:pre-line;">${nfseSrv.discriminacao}</div>
      Valor Serviços: ${fmtBRL(nfseSrv.v_servicos)} | ISS (${Number(nfseSrv.aliq_iss).toFixed(2)}%): ${fmtBRL(nfseSrv.v_iss)}<br/>
      IBS/CBS (Ref. LC 214): ${fmtBRL((nfseSrv.v_ibs || 0) + (nfseSrv.v_cbs || 0))}<br/>
      <b>VALOR LÍQUIDO NFS-e: ${fmtBRL(nfseSrv.v_liquido)}</b>
    </div>
  ` : "";

  jan.document.write(`
    <html><head><title>Registro #${osDados.numero_os}</title>
    <style>body { font-family: 'Courier New', monospace; font-size: 11px; width: 76mm; margin: 0 auto; padding: 6px; color: #000; } @media print { @page { margin: 0; } }</style></head><body>
      <div style="text-align:center; border-bottom:1px dashed #000; padding-bottom:6px;">
        <b style="font-size:13px;">COMPROVANTE DE ATENDIMENTO / OS</b><br/>
        Nº <b>#${osDados.numero_os}</b> — ${new Date().toLocaleString("pt-BR")}
      </div>
      <div style="margin-top:6px;">
        <b>Tomador:</b> ${osDados.cliente_nome}<br/>
        ${osDados.cliente_doc ? `<b>CPF/CNPJ:</b> ${osDados.cliente_doc}<br/>` : ""}
        ${osDados.equipamento ? `<b>Ref.:</b> ${osDados.equipamento}<br/>` : ""}
      </div>
      ${blocoPecas}
      ${blocoNfse}
      <div style="border-top:1px dashed #000; margin-top:8px; padding-top:6px; text-align:right; font-size:13px;">
        <b>TOTAL GERAL: ${fmtBRL(osDados.total_geral)}</b>
      </div>
      <div style="margin-top:24px; text-align:center; font-size:10px;">____________________________________<br/>Assinatura do Tomador</div>
      <script>window.onload = () => { window.print(); };</script>
    </body></html>
  `);
  jan.document.close();
}

const apiGlobalOS = {
   async sincronizar() {
    const resp = await fetch(`${getApiOS()}/sincronizar`, { method: "POST" });
    const data = await resp.json();
    alert(data.mensagem || "Sincronização concluída.");
  },
  abrir: abrirOrdemServico,
  abrirLista: () => carregarListaOS("TODOS"),
  filtrarLista: carregarListaOS,
  novaOS: () => abrirFormularioOS(null),
  editarOS: abrirFormularioOS,
  adicionarItemManual: adicionarItemOS,
  removerItem: (idx) => { itensOSAtual.splice(idx, 1); renderizarGradeItensOS(false); },
  salvarOS: salvarOrdemServico,
  abrirModalFaturar: abrirModalFaturarOS,
  confirmarFaturamento: confirmarFaturamentoOS,
  abrirCatalogoServicos: () => abrirCatalogoServicos(stateOs.ramo),
  reimprimirOS: async (id) => {
    const det = await (await fetch(`${getApiOS()}/ordens/${id}`)).json();
    imprimirComprovanteOS80mm(det.os, det.nfe_pecas, det.nfse);
  },
  selecionarClienteOS: (idx) => {
    const c = (window._cacheClientesOS || [])[idx];
    if (!c) return;
    document.getElementById("os-cliente-nome").value = c.xnome;
    document.getElementById("os-cliente-doc").value = c.cnpj_cpf;
    document.getElementById("os-dropdown-cliente").style.display = "none";
  },
  cadastrarClienteRapido: cadastrarClienteRapidoOS,
  ...catalogoServicosActions,
};

window.retOS = apiGlobalOS;
window.retOs = apiGlobalOS;
