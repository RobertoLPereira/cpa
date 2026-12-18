// ==========================================================================
// UI/MENU-RETAGUARDA.JS - Menu Lateral Organizado por Domínio e Perfil (RBAC)
// ==========================================================================

const MENU_DOMINIOS = [
  {
    id: "operacao-vendas",
    titulo: "🛒 Operação & Vendas",
    abertoPorPadrao: true,
    perfis: ["SUPORTE", "GERENTE", "ADMIN", "VENDAS", "FISCAL"],
    itens: [
      { label: "Posição dos Caixas (Turnos)", acao: "window.retPosicaoCaixa.abrir()", perfis: ["SUPORTE", "GERENTE", "ADMIN", "FISCAL"] },
      { label: "Ordem de Serviço & NFS-e", acao: "(window.retOS || window.retOs).abrir()", perfis: ["SUPORTE", "GERENTE", "ADMIN", "VENDAS"] },
      { label: "Cadastro de Caixas & Terminais", acao: "window.crudCaixa.abrir()", perfis: ["SUPORTE", "GERENTE", "ADMIN"] },
      { label: "Numeração e Séries (NF-e / NFC-e)", acao: "window.retNumeracaoNFe.abrir()", perfis: ["SUPORTE", "GERENTE", "ADMIN"] },
      { label: "Cadastro de Clientes", acao: "window.crudDestinatario.abrir()", perfis: ["SUPORTE", "GERENTE", "ADMIN", "VENDAS", "FISCAL"] },
    ],
  },
  {
    id: "produtos-compras",
    titulo: "📦 Produtos & Compras",
    abertoPorPadrao: true,
    perfis: ["SUPORTE", "GERENTE", "ADMIN", "COMPRAS"],
    itens: [
      { label: "Catálogo de Produtos & Tributação", acao: "window.retProdutos.abrirLista()", perfis: ["SUPORTE", "GERENTE", "ADMIN", "COMPRAS"] },
      { label: "Radar de Reposição", acao: "window.retRadarCompras.abrir()", perfis: ["SUPORTE", "GERENTE", "ADMIN", "COMPRAS"] },
      { label: "Simulador de Cotação (Reforma)", acao: "window.retSimuladorCotacao.abrir()", perfis: ["SUPORTE", "GERENTE", "ADMIN", "COMPRAS"] },
      { label: "Malha de Preços & Compras", acao: "window.retMalhaCompras.abrir()", perfis: ["SUPORTE", "GERENTE", "ADMIN", "COMPRAS"] },
      { label: "Importar XML de Compra (Estoque)", acao: "window.retImportaNFeCompra.abrir()", perfis: ["SUPORTE", "GERENTE", "ADMIN", "COMPRAS"] },
      { label: "Importar NF-e (Legado)", acao: "window.retImportaNFe.abrir()", perfis: ["SUPORTE", "GERENTE", "ADMIN"] },
      { label: "Simulador de Precificação (Reforma)", acao: "window.retPrecificacaoRT.abrir()", perfis: ["SUPORTE", "GERENTE", "ADMIN", "COMPRAS"] },
      { label: "🔄 Sincronizar Bancos (MySQL ↔ SQLite)", acao: "window.retImportaNFeCompra.sincronizarAgora()", perfis: ["SUPORTE", "GERENTE", "ADMIN"], destaque: true },
    ],
  },
  {
    id: "financeiro-caixa",
    titulo: "💰 Financeiro & Caixa",
    abertoPorPadrao: false,
    perfis: ["SUPORTE", "GERENTE", "ADMIN", "FINANCEIRO", "CONTADOR"],
    itens: [
      { label: "Movimento Financeiro do Período", acao: "window.retMovimento.abrir()", perfis: ["SUPORTE", "GERENTE", "ADMIN", "FINANCEIRO"] },
      { label: "Contas a Pagar (Duplicatas)", acao: "window.retContasPagar.abrir()", perfis: ["SUPORTE", "GERENTE", "ADMIN", "FINANCEIRO"] },
      { label: "Recebimentos de Caderneta", acao: "window.retRecebimentos.abrir()", perfis: ["SUPORTE", "GERENTE", "ADMIN", "FINANCEIRO"] },
      { label: "Fechamento de Caderneta (Contador)", acao: "window.retCaderneta.abrir()", perfis: ["SUPORTE", "GERENTE", "ADMIN", "CONTADOR"] },
    ],
  },
  {
    id: "documentos-fiscais",
    titulo: "📑 Documentos Fiscais",
    abertoPorPadrao: false,
    perfis: ["SUPORTE", "GERENTE", "ADMIN", "FISCAL", "CONTADOR"],
    itens: [
      { label: "Emitir NF-e de Saída (Mod. 55)", acao: "window.retNfeSaida.abrir()", perfis: ["SUPORTE", "GERENTE", "ADMIN", "FISCAL"] },
      { label: "Consultar Notas & Reenvio SEFAZ", acao: "window.retRelatorioNotas.abrir()", perfis: ["SUPORTE", "GERENTE", "ADMIN", "CONTADOR", "FISCAL"] },
      { label: "Cancelar NF-e / NFC-e", acao: "window.retCancelamento.abrir()", perfis: ["SUPORTE", "GERENTE", "ADMIN", "FISCAL"] },
      { label: "Catálogo de Serviços (LC 116)", acao: "(window.retOS || window.retOs).abrirCatalogoServicos()", perfis: ["SUPORTE", "GERENTE", "ADMIN", "CONTADOR", "FISCAL"] },
      { label: "Parâmetros de NFS-e (Município/RPS)", acao: "window.retParamNfse.abrir()", perfis: ["SUPORTE", "GERENTE", "ADMIN", "CONTADOR", "FISCAL"] },
    ],
  },
  {
    id: "contabilidade-reforma",
    titulo: "⚖️ Contabilidade & Reforma (LC 214)",
    abertoPorPadrao: false,
    perfis: ["SUPORTE", "GERENTE", "ADMIN", "CONTADOR", "FISCAL"],
    itens: [
      { label: "Pacote do Contador (ZIP / PDF)", acao: "window.retPacoteContador.abrir()", perfis: ["SUPORTE", "GERENTE", "ADMIN", "CONTADOR"] },
      { label: "Gerar SPED Fiscal (ICMS & CBS)", acao: "window.retSpedFiscal.abrir()", perfis: ["SUPORTE", "GERENTE", "ADMIN", "CONTADOR"] },
      { label: "Inventário de Abertura CBS (2027)", acao: "window.retInventarioCbs.abrir()", perfis: ["SUPORTE", "GERENTE", "ADMIN", "CONTADOR"] },
      { label: "Naturezas Fiscais (LC 214/2025)", acao: "window.retNaturezasFiscais.abrir()", perfis: ["SUPORTE", "CONTADOR", "FISCAL"] },
      { label: "Tabela NCM / LC 214", acao: "window.retBaseNcm.abrir()", perfis: ["SUPORTE", "GERENTE", "ADMIN", "CONTADOR", "FISCAL"] },
      { label: "Cronograma da Reforma (2026–2033)", acao: "window.retCronograma.abrir()", perfis: ["SUPORTE", "CONTADOR", "FISCAL"] },
    ],
  },
  {
    id: "configuracoes-suporte",
    titulo: "⚙️ Configurações & Suporte",
    abertoPorPadrao: false,
    perfis: ["SUPORTE", "GERENTE", "ADMIN"],
    itens: [
      { label: "Dados da Empresa & Certificado Digital", acao: "window.retEmitente.abrir()", perfis: ["SUPORTE", "GERENTE", "ADMIN"] },
      { label: "Usuários & Permissões", acao: "window.retUsuarios.abrirLista()", perfis: ["SUPORTE", "GERENTE", "ADMIN"] },
      { label: "Parâmetros Digitais", acao: "window.retPardigital.abrirLista()", perfis: ["SUPORTE", "GERENTE", "ADMIN"] },
      { label: "↻ Reiniciar Servidor PDV", acao: "window.controlarServidorPdv('reiniciar')", perfis: ["SUPORTE", "GERENTE", "ADMIN"] },
      { label: "⏻ Encerrar Servidor PDV", acao: "window.controlarServidorPdv('encerrar')", perfis: ["SUPORTE", "GERENTE", "ADMIN"] },
      { label: "🚀 Assistente de Implantação (Setup)", acao: "window.retImplantacao.abrir()", perfis: ["SUPORTE"], separadorAntes: "Implantação (Suporte)" },
      { label: "Saneamento Fiscal (Implantação)", acao: "window.retSaneamento.abrir()", perfis: ["SUPORTE"] },
      { label: "Importar Tabelas TIPI / IBPT", acao: "window.retSaneamento.abrir('importar_tipi')", perfis: ["SUPORTE"] },
      { label: "Importar Tabela cClassTrib (CSV)", acao: "window.retSaneamento.abrir('importar_svrs')", perfis: ["SUPORTE"] },
    ],
  },
];

// Estado dos grupos abertos/fechados na sessão
const estadoAcordeao = {};

function normalizarTexto(texto) {
  return String(texto || "")
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase()
    .trim();
}

export function alternarGrupoMenu(idGrupo) {
  const container = document.getElementById(`menu-itens-${idGrupo}`);
  const seta = document.getElementById(`menu-seta-${idGrupo}`);
  if (!container || !seta) return;

  const estaOculto = container.style.display === "none";
  container.style.display = estaOculto ? "block" : "none";
  seta.textContent = estaOculto ? "▾" : "▸";
  estadoAcordeao[idGrupo] = estaOculto;
}

export function filtrarMenuRetaguarda(termoBusca) {
  const termo = normalizarTexto(termoBusca);
  const grupos = document.querySelectorAll(".menu-dominio-bloco");

  grupos.forEach((grupo) => {
    const idGrupo = grupo.dataset.dominioId;
    const itens = grupo.querySelectorAll(".menu-dominio-item");
    const containerItens = document.getElementById(`menu-itens-${idGrupo}`);
    const seta = document.getElementById(`menu-seta-${idGrupo}`);
    let visiveisNoGrupo = 0;

    itens.forEach((item) => {
      const textoItem = normalizarTexto(item.textContent);
      const corresponde = !termo || textoItem.includes(termo);
      item.style.display = corresponde ? "block" : "none";
      if (corresponde) visiveisNoGrupo++;
    });

    if (visiveisNoGrupo === 0) {
      grupo.style.display = "none";
    } else {
      grupo.style.display = "block";
      if (termo) {
        // Durante a busca, expande automaticamente os grupos que têm resultados
        if (containerItens) containerItens.style.display = "block";
        if (seta) seta.textContent = "▾";
      } else {
        // Ao limpar a busca, restaura o estado anterior do acordeão
        const deveAbrir = estadoAcordeao[idGrupo] ?? (grupo.dataset.padraoAberto === "true");
        if (containerItens) containerItens.style.display = deveAbrir ? "block" : "none";
        if (seta) seta.textContent = deveAbrir ? "▾" : "▸";
      }
    }
  });
}

export function renderizarMenuRetaguardaPorPerfil(operador) {
  const host = document.getElementById("drawer-menu-dinamico");
  if (!host) return;

  const op = operador || window.operadorAtivo || {};
  const perfil = String(op.grupo_geral || op.grupo_informado || "SUPORTE").trim().toUpperCase();

  const secoesHtml = MENU_DOMINIOS
    .filter((dom) => dom.perfis.includes(perfil))
    .map((dom) => {
      const itensPermitidos = dom.itens.filter((it) => it.perfis.includes(perfil));
      if (!itensPermitidos.length) return "";

      const aberto = estadoAcordeao[dom.id] ?? dom.abertoPorPadrao;

      const links = itensPermitidos
        .map((it) => {
          const separadorHtml = it.separadorAntes
            ? `<div style="font-size:10px;text-transform:uppercase;letter-spacing:0.5px;color:#64748b;margin:8px 0 4px 6px;border-top:1px dashed #334155;padding-top:6px;">${it.separadorAntes}</div>`
            : "";

          const estiloExtra = it.destaque
            ? "color:#38bdf8;font-weight:600;margin-top:4px;"
            : "color:#e2e8f0;";

                    return `
            ${separadorHtml}
            <div class="menu-dominio-item" onclick="${it.acao}"
                 onmouseover="this.style.background='#1e293b';this.style.paddingLeft='12px';"
                 onmouseout="this.style.background='transparent';this.style.paddingLeft='8px';"
                 style="cursor:pointer;padding:5px 8px;border-radius:4px;font-size:12.5px;transition:all 0.15s ease;${estiloExtra}">
              ${it.label}
            </div>
          `;
        })
        .join("");

      return `
        <div class="menu-dominio-bloco" data-dominio-id="${dom.id}" data-padrao-aberto="${dom.abertoPorPadrao}" style="margin-bottom:8px;border-bottom:1px solid #1e293b;padding-bottom:6px;">
          <div onclick="window.alternarGrupoMenu('${dom.id}')"
               style="display:flex;justify-content:space-between;align-items:center;cursor:pointer;color:#38bdf8;font-weight:bold;font-size:12.5px;padding:4px 2px;user-select:none;">
            <span>${dom.titulo}</span>
            <span id="menu-seta-${dom.id}" style="font-size:11px;color:#94a3b8;">${aberto ? "▾" : "▸"}</span>
          </div>
          <div id="menu-itens-${dom.id}" style="display:${aberto ? "block" : "none"};margin-top:4px;">
            ${links}
          </div>
        </div>
      `;
    })
    .join("");

  host.innerHTML = `
    <div style="background:#1e293b;padding:6px 8px;border-radius:4px;margin-bottom:8px;font-size:11px;color:#94a3b8;display:flex;justify-content:space-between;align-items:center;">
      <span>Perfil ativo: <strong style="color:#38bdf8;">${perfil}</strong></span>
    </div>

    <div style="margin-bottom:10px;">
      <input type="text"
             id="busca-menu-retaguarda"
             placeholder="🔍 Buscar tela (ex: SPED, XML, Caixa)..."
             oninput="window.filtrarMenuRetaguarda(this.value)"
             style="width:100%;box-sizing:border-box;background:#0f172a;border:1px solid #334155;color:#f8fafc;padding:6px 8px;border-radius:4px;font-size:12px;outline:none;" />
    </div>

    ${secoesHtml || `<div style="color:#94a3b8;font-size:12px;">Nenhum módulo habilitado para o perfil ${perfil}.</div>`}

    <div onclick="window.ajudaSistema && window.ajudaSistema.abrir('atalhos')"
         style="cursor:pointer;color:#38bdf8;margin-top:10px;padding:6px 4px;font-size:12px;font-weight:bold;border-top:1px solid #1e293b;">
      ❓ Ajuda / Manual do Sistema
    </div>
  `;
}

window.alternarGrupoMenu = alternarGrupoMenu;
window.filtrarMenuRetaguarda = filtrarMenuRetaguarda;
window.renderizarMenuRetaguardaPorPerfil = renderizarMenuRetaguardaPorPerfil;
