// ==========================================================================
// UI/MENU-RETAGUARDA.JS - Menu Lateral Organizado por Domínio e Perfil (RBAC)
// ==========================================================================

const MENU_DOMINIOS = [
  {
    titulo: "📊 Gerencial & Suprimentos",
    perfis: ["SUPORTE", "GERENTE", "ADMIN", "COMPRAS", "FINANCEIRO"],
    itens: [
      { label: "• Produtos & Tributação", acao: "window.retProdutos.abrirLista()", perfis: ["SUPORTE", "GERENTE", "ADMIN", "COMPRAS"] },
      { label: "🧮 Simulador Precificação (RT)", acao: "window.retPrecificacaoRT.abrir()", perfis: ["SUPORTE", "GERENTE", "ADMIN", "COMPRAS"] },
      { label: "📥 Importar XML(s) para Estoque", acao: "window.retImportaNFeCompra.abrir()", perfis: ["SUPORTE", "GERENTE", "ADMIN", "COMPRAS"] },
      { label: "• Importa NFe (Legado)", acao: "window.retImportaNFe.abrir()", perfis: ["SUPORTE"] },
      { label: "📊 Malha de Preços & Compras", acao: "window.retMalhaCompras.abrir()", perfis: ["SUPORTE", "GERENTE", "ADMIN", "COMPRAS"] },
      { label: "📦 Radar de Reposição & Fornecedores", acao: "window.retRadarCompras.abrir()", perfis: ["SUPORTE", "GERENTE", "ADMIN", "COMPRAS"] },
      { label: "⚖️ Simulador de Cotação (RT)", acao: "window.retSimuladorCotacao.abrir()", perfis: ["SUPORTE", "GERENTE", "ADMIN", "COMPRAS"] },
      { label: "• Contas a Pagar (Duplicatas)", acao: "window.retContasPagar.abrir()", perfis: ["SUPORTE", "GERENTE", "ADMIN", "FINANCEIRO"] },
      { label: "• Recebimentos Caderneta (Período)", acao: "window.retRecebimentos.abrir()", perfis: ["SUPORTE", "GERENTE", "ADMIN", "FINANCEIRO"] },
      { label: "• Movimento no Período", acao: "window.retMovimento.abrir()", perfis: ["SUPORTE", "GERENTE", "ADMIN", "FINANCEIRO"] },
    ],
  },
  {
    titulo: "⚖️ Módulo Contábil & Fiscal",
    perfis: ["SUPORTE", "GERENTE", "ADMIN", "CONTADOR", "FISCAL", "VENDAS"],
    itens: [
      { label: "📤 Emissor NF-e Saída (Mod. 55)", acao: "window.retNfeSaida.abrir()", perfis: ["SUPORTE", "GERENTE", "ADMIN", "FISCAL"] },
      { label: "🛠️ Ordem de Serviço & NFS-e", acao: "(window.retOS || window.retOs).abrir()", perfis: ["SUPORTE", "GERENTE", "ADMIN", "VENDAS"] },
      { label: "📋 Catálogo de Serviços (LC 116 / RT)", acao: "(window.retOS || window.retOs).abrirCatalogoServicos()", perfis: ["SUPORTE", "GERENTE", "ADMIN", "CONTADOR", "FISCAL"] },
      { label: "🏛️ Parâmetros NFS-e (Município / RPS)", acao: "window.retParamNfse.abrir()", perfis: ["SUPORTE", "GERENTE", "ADMIN", "CONTADOR", "FISCAL"] },
      { label: "⚖️ Cancelamento NF-e / NFC-e", acao: "window.retCancelamento.abrir()", perfis: ["SUPORTE", "GERENTE", "ADMIN", "FISCAL"] },
      { label: "📑 Notas Fiscais & Reenvio SEFAZ", acao: "window.retRelatorioNotas.abrir()", perfis: ["SUPORTE", "GERENTE", "ADMIN", "CONTADOR", "FISCAL"] },
      { label: "📄 Inventário Abertura CBS (2027)", acao: "window.retInventarioCbs.abrir()", perfis: ["SUPORTE", "GERENTE", "ADMIN", "CONTADOR"] },
      { label: "📦 Pacote Contador (ZIP / PDF)", acao: "window.retPacoteContador.abrir()", perfis: ["SUPORTE", "GERENTE", "ADMIN", "CONTADOR"] },
      { label: "📤 Fechamento Caderneta (Contador)", acao: "window.retCaderneta.abrir()", perfis: ["SUPORTE", "GERENTE", "ADMIN", "CONTADOR"] },
      { label: "⚖️ Naturezas Fiscais (LC 214/2025)", acao: "window.retNaturezasFiscais.abrir()", perfis: ["SUPORTE", "CONTADOR", "FISCAL"] },
      { label: "📚 Base NCM / LC 214", acao: "window.retBaseNcm.abrir()", perfis: ["SUPORTE", "GERENTE", "ADMIN", "CONTADOR", "FISCAL"] },
      { label: "📦 Cronograma Reforma (2026–2033)", acao: "window.retCronograma.abrir()", perfis: ["SUPORTE", "CONTADOR", "FISCAL"] },
      { label: "📚 Saneamento Fiscal (Implantação)", acao: "window.retSaneamento.abrir()", perfis: ["SUPORTE", "CONTADOR", "FISCAL"] },
      { label: "📄 Geração SPED (ICMS & F150 CBS)", acao: "window.retSpedFiscal.abrir()", perfis: ["SUPORTE", "GERENTE", "ADMIN", "CONTADOR"] },
    ],
  },
  {
    titulo: "🛒 Operação PDV & Caixas",
    perfis: ["SUPORTE", "GERENTE", "ADMIN", "FISCAL"],
    itens: [
      { label: "• Posição dos Caixas (Turnos)", acao: "window.retPosicaoCaixa.abrir()", perfis: ["SUPORTE", "GERENTE", "ADMIN", "FISCAL"] },
      { label: "• Cadastro / Turnos de Caixa", acao: "window.crudCaixa.abrir()", perfis: ["SUPORTE", "GERENTE", "ADMIN"] },
      { label: "• Numeração NF-e / NFC-e & Séries", acao: "window.retNumeracaoNFe.abrir()", perfis: ["SUPORTE", "GERENTE", "ADMIN"] },
    ],
  },
  {
    titulo: "🛠️ Suporte de TI & Implantação",
    perfis: ["SUPORTE", "GERENTE", "ADMIN"],
    itens: [
      { label: "🚀 Assistente de Implantação (Setup)", acao: "window.retImplantacao.abrir()", perfis: ["SUPORTE"] },
      { label: "• Dados do Emitente & Certificado", acao: "window.retEmitente.abrir()", perfis: ["SUPORTE", "GERENTE", "ADMIN"] },
      { label: "🔐 Parâmetro Digital", acao: "window.retPardigital.abrirLista()", perfis: ["SUPORTE", "GERENTE", "ADMIN"] },
      { label: "• Usuários & Permissões", acao: "window.retUsuarios.abrirLista()", perfis: ["SUPORTE", "GERENTE", "ADMIN"] },
      { label: "• Importar TIPI / IBPT", acao: "window.retSaneamento.abrir('importar_tipi')", perfis: ["SUPORTE"] },
      { label: "• Importar CCLASStRIB (CSV)", acao: "window.retSaneamento.abrir('importar_svrs')", perfis: ["SUPORTE"] },
      { label: "🔄 Sincronizar Bancos (MySQL ↔ SQLite)", acao: "window.retImportaNFeCompra.sincronizarAgora()", perfis: ["SUPORTE"] },
      { label: "↻ Reiniciar Servidor PDV", acao: "window.controlarServidorPdv('reiniciar')", perfis: ["SUPORTE", "GERENTE", "ADMIN"] },
      { label: "⏻ Encerrar Servidor PDV", acao: "window.controlarServidorPdv('encerrar')", perfis: ["SUPORTE", "GERENTE", "ADMIN"] },
    ],
  },
];

export function renderizarMenuRetaguardaPorPerfil(operador) {
  const host = document.getElementById("drawer-menu-dinamico");
  if (!host) return;

  const op = operador || window.operadorAtivo || {};
  const perfil = String(op.grupo_geral || op.grupo_informado || "SUPORTE").trim().toUpperCase();

  const secoesHtml = MENU_DOMINIOS
    .filter((dom) => dom.perfis.includes(perfil))
    .map((dom) => {
      const links = dom.itens
        .filter((it) => it.perfis.includes(perfil))
        .map((it) => `<div onclick="${it.acao}" style="cursor:pointer;padding:3px 0 3px 8px;text-decoration:underline;color:#e2e8f0;">${it.label}</div>`)
        .join("");
      if (!links) return "";
      return `
        <div style="margin-bottom:10px;border-bottom:1px solid #1e293b;padding-bottom:8px;">
          <div style="color:#38bdf8;font-weight:bold;font-size:12px;margin-bottom:4px;">${dom.titulo}</div>
          ${links}
        </div>
      `;
    })
    .join("");

  host.innerHTML = `
    <div style="background:#1e293b;padding:6px 8px;border-radius:4px;margin-bottom:10px;font-size:11px;color:#94a3b8;">
      Perfil ativo: <strong style="color:#38bdf8;">${perfil}</strong>
    </div>
    ${secoesHtml || `<div style="color:#94a3b8;">Nenhum módulo habilitado para o perfil ${perfil}.</div>`}
    <div onclick="window.ajudaSistema && window.ajudaSistema.abrir('atalhos')" style="cursor:pointer;text-decoration:underline;color:#38bdf8;margin-top:8px;font-weight:bold;">
      ❓ Ajuda / Manual do Sistema
    </div>
  `;
}

window.renderizarMenuRetaguardaPorPerfil = renderizarMenuRetaguardaPorPerfil;
