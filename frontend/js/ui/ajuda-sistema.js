// ==========================================================================
// UI/AJUDA-SISTEMA.JS - Central de Ajuda Interativa e Manual Operacional v2.0
// ==========================================================================

const TOPICOS_AJUDA = [
  {
    aba: "atalhos",
    titulo: "F1 — Pesquisar Produto no PDV",
    tags: "f1 busca pesquisa produto ean codigo descricao",
    conteudo: "Abre a janela de busca rápida de produtos por descrição, código interno ou EAN. Use Setas ↑/↓ para navegar e ENTER para lançar na venda."
  },
  {
    aba: "atalhos",
    titulo: "F2 — Alterar Quantidade antes de Bipar",
    tags: "f2 quantidade peso fracionado balanca",
    conteudo: "Permite informar a quantidade (inclusive fracionada, ex: 1,500) antes de ler o código de barras do próximo item."
  },
  {
    aba: "atalhos",
    titulo: "F4 — Identificar Cliente (CPF / CNPJ)",
    tags: "f4 cpf cnpj cliente destinatario nfe 55 nfce 65",
    conteudo: "Vincula CPF ou CNPJ ao cupom. Se informar CNPJ de 14 dígitos, o sistema alterna automaticamente para emissão de NF-e Modelo 55."
  },
  {
    aba: "atalhos",
    titulo: "F5 — Cancelar Item da Venda",
    tags: "f5 cancelar item excluir produto cupom",
    conteudo: "Solicita o número sequencial do item impresso na bobina e realiza o estorno imediato do subtotal."
  },
  {
    aba: "atalhos",
    titulo: "F6 — Cancelar Venda Atual",
    tags: "f6 cancelar venda cupom limpar carrinho",
    conteudo: "Cancela toda a venda em andamento antes da transmissão fiscal e limpa o carrinho para o próximo atendimento."
  },
  {
    aba: "atalhos",
    titulo: "F7 — Menu Auxiliar (Suprimento, Sangria, Reimpressão e Caixa)",
    tags: "f7 menu auxiliar suprimento sangria reimpressao leitura x abre fecha caixa",
    conteudo: "Abre o painel de operações administrativas do PDV: [F1] Suprimento, [F2] Sangria, [F3] Reimpressão/Pendentes, [F5] Abre/Fecha Caixa e [F6] Leitura X."
  },
  {
    aba: "atalhos",
    titulo: "F8 — Finalizar Venda e Pagamento (DANFE 80mm + QR Code)",
    tags: "f8 finalizar pagamento dinheiro pix cartao troco caderneta danfe impressao",
    conteudo: "Abre a tela de recebimento com cálculo automático de troco, transmissão à SEFAZ, download do XML e impressão automática do DANFE NFC-e 80mm com QR Code."
  },
  {
    aba: "atalhos",
    titulo: "F10 — Logoff / Trocar Operador",
    tags: "f10 sair logoff trocar operador login",
    conteudo: "Encerra a sessão atual do operador (bloqueado se houver venda aberta) e retorna à tela de login."
  },
  {
    aba: "atalhos",
    titulo: "F11 e F12 — Desconto no Total e Acréscimo",
    tags: "f11 f12 desconto acrescimo gerente supervisor",
    conteudo: "F11 aplica desconto no total (exige senha de supervisor). F12 define acréscimo percentual antes do lançamento do 1º item."
  },
  {
    aba: "caixa",
    titulo: "Abertura de Caixa ([F7] → [F5])",
    tags: "abrir caixa turno fundo troco f5",
    conteudo: "Antes de iniciar vendas, o operador informa o Fundo de Troco em dinheiro. O turno fica registrado como ABERTO e o botão [F5] muda para FECHAR CAIXA (vermelho)."
  },
  {
    aba: "caixa",
    titulo: "Suprimento ([F7] → [F1]) e Sangria ([F7] → [F2])",
    tags: "suprimento sangria retirada dinheiro gerente",
    conteudo: "Suprimento registra entrada de troco; Sangria registra retirada de dinheiro da gaveta. Ambos exigem autorização de Gerente/Admin e compõem o saldo esperado no fechamento."
  },
  {
    aba: "caixa",
    titulo: "Fechamento de Caixa às Cegas e Cupom 80mm",
    tags: "fechar caixa cego conferencia quebra diferenca cupom 80mm",
    conteudo: "No encerramento do turno, o operador informa os valores contados em cada modalidade (Dinheiro, Fiado/Caderneta, Maquininha, Cheques, PIX, Outros) sem ver o saldo esperado. O sistema grava a diferença e imprime o Cupom de Fechamento 80mm."
  },
  {
    aba: "especiais",
    titulo: "Produto com Preço Zerado (0,00) no PDV",
    tags: "preco zerado 0,00 unitario cadastro automatico",
    conteudo: "Ao bipar um item com preço 0,00, o cursor vai direto para o campo Preço Unitário (destaque âmbar). Digite o valor, pressione ENTER para lançar na venda e o cadastro do produto é atualizado automaticamente em segundo plano."
  },
  {
    aba: "especiais",
    titulo: "Venda na Caderneta / Fiado (Pagamento 05)",
    tags: "caderneta fiado 05 cliente mensal contador",
    conteudo: "Na tela [F8], selecione '05 - Caderneta / Fiado'. O sistema exige CPF/CNPJ e Nome, baixa o estoque, imprime o vale de assinatura na bobina e reserva a venda para faturamento mensal pelo contador."
  },
  {
    aba: "especiais",
    titulo: "Recebimentos de Caderneta & Baixa de Saldo",
    tags: "recebimento caderneta contas receber baixar pagamento recibo",
    conteudo: "Na Retaguarda (Relatórios → Recebimentos Caderneta), visualize o saldo devedor de cada cliente, registre pagamentos totais ou parciais (Dinheiro, PIX, Cartão) e imprima o Recibo de Quitação 80mm."
  },
  {
    aba: "especiais",
    titulo: "Fechamento Mensal da Caderneta para o Contador",
    tags: "contador csv planilha exportar faturar mensal",
    conteudo: "Na Retaguarda (Relatórios → Fechamento Caderneta), consolide o mês por cliente com todos os tributos (ICMS, PIS, COFINS, IBS/CBS), baixe o CSV para o contador e marque como Faturado."
  },
  {
    aba: "fiscal",
    titulo: "Cancelamento de NF-e / NFC-e (Evento 110111) e Prazos SEFAZ",
    tags: "cancelar nota cancelamento 110111 prazo 30 minutos 24 horas estorno estoque",
    conteudo: "Na Retaguarda (Movimentações Fiscais → Cancelamento NF-e/NFC-e), cancele notas autorizadas informando justificativa (mín. 15 caracteres). Prazo legal SEFAZ: até 30 minutos para NFC-e (Mod. 65) e até 24 horas para NF-e (Mod. 55). O estoque é estornado automaticamente."
  },
  {
    aba: "fiscal",
    titulo: "Dados do Emitente & Numeração / Ambiente SEFAZ",
    tags: "emitente cnpj ie crt csc token numeracao serie homologacao producao",
    conteudo: "Em Cadastros Base → Dados do Emitente, configure CNPJ, IE, CRT e Token CSC do QR Code. Em Administração → Numeração NF-e/NFC-e, gerencie séries por caixa e alterne entre Homologação (2) e Produção (1)."
  },
  {
    aba: "fiscal",
    titulo: "Relatório de Movimento no Período & Posição de Caixa",
    tags: "movimento periodo faturamento relatorio csv posicao caixa",
    conteudo: "Acompanhe o faturamento consolidado por data, modalidade de pagamento e totais de IBS/CBS em Relatórios → Movimento no Período (com exportação CSV) e audite turnos em Posição Caixa."
  },
  {
    aba: "reforma",
    titulo: "Assistente de Saneamento Fiscal (Implantação Novos Clientes)",
    tags: "saneamento fiscal implantacao normalizar lote gtin ncm lc 214",
    conteudo: "Em Administração → Saneamento Fiscal (Implantação), audite toda a base de produtos recém-migrada: corrige cEAN inválido para SEM GTIN, alinha CST/CSOSN e CFOP ao CRT da loja e classifica IBS/CBS em lote."
  },
  {
    aba: "reforma",
    titulo: "Classificador Inteligente de NCM no Cadastro de Produtos",
    tags: "ncm setor cesta basica anexo 1 anexo 7 anexo 15 reducao 60 100",
    conteudo: "Na Aba 2 do Cadastro de Produtos, ao digitar o NCM, o sistema identifica o setor do supermercado, alerta exceções (ex: salmão/bacalhau) e preenche CST, cClassTrib e redução (100% ou 60%) com 1 clique."
  },
  {
    aba: "reforma",
    titulo: "Cronograma da Reforma Tributária (2026–2033)",
    tags: "cronograma 2026 2027 2029 2033 transicao ibs cbs pis cofins icms",
    conteudo: "Em Administração → Cronograma Reforma (2026–2033), o sistema gerencia automaticamente cada fase: 2026 (0,1% IBS + 0,9% CBS informativo), 2027 (extinção PIS/COFINS e soma ao total vNF) e 2029–2033 (redução gradual do ICMS)."
  },
  {
    aba: "reforma",
    titulo: "Operação Híbrida Offline-First (SQLite + MySQL)",
    tags: "offline contingencia sqlite mysql sincronizacao",
    conteudo: "Se a rede ou o MySQL central ficar indisponível, o PDV opera normalmente no banco local SQLite e sincroniza vendas, turnos, cancelamentos e recebimentos assim que a conexão retornar."
  },
  {
    aba: "fiscal",
    titulo: "Primeiro Acesso & Inicialização da Loja (Usuário SUPORTE)",
    tags: "primeiro acesso login suporte inicializacao banco emitente xml",
    conteudo: "Na inicialização do banco limpo, entre na Retaguarda com Usuário 'SUPORTE', Grupo 'SUPORTE' e a senha inicial configurada no .env. Ao importar a primeira NF-e de compra da loja, os dados cadastrais do Emitente são preenchidos automaticamente."
  },
  {
    aba: "fiscal",
    titulo: "Entrada de Mercadorias via XML NF-e (Movimentações → Importa NFe)",
    tags: "importa nfe entrada xml compra estoque custo medio fornecedor",
    conteudo: "Selecione 1 ou mais arquivos .xml de compra (Mod. 55). O sistema salva o XML original íntegro (disponível no botão 'XML'), cadastra o fornecedor, registra duplicatas e atualiza o custo médio. Itens novos recebem preço pela margem padrão; recompras preservam o preço de venda do PDV."
  },
  {
    aba: "fiscal",
    titulo: "Conversão Caixa / Fardo (CX/FD/DP) e Derivação de GTIN-13",
    tags: "caixa fardo display fator conversao gtin 14 dun 14 gtin 13 unidade",
    conteudo: "Compras em CX, FD, DP, PCT ou SC geram 2 cadastros: o item Unitário (que recebe o estoque convertido e o GTIN-13 derivado automaticamente do GTIN-14) e o item Caixa (-CX/-DP, estoque 0, vinculado ao unitário). O sistema detecta fatores na descrição (ex: 12X, 20X) e permite ajuste retroativo em 'Itens' pelo botão de edição."
  },
  {
    aba: "fiscal",
    titulo: "Estornar ou Desfazer Importação de NF-e",
    tags: "estornar cancelar desfazer excluir reimportar xml estoque",
    conteudo: "Use 'Estornar' para manter a nota como CANCELADA no histórico e reverter o estoque. Use 'Desfazer' para remover completamente uma importação de teste (nota, itens, duplicatas e produtos sem vendas) e permitir reimportar o mesmo XML."
  },
  {
    aba: "fiscal",
    titulo: "Sincronização de Entradas e Estoque (MySQL ↔ SQLite)",
    tags: "sincronizar bancos sync_entradas_auto offline contingencia sqlite mysql",
    conteudo: "Quando SYNC_ENTRADAS_AUTO=True no .env, toda importação, ajuste de fator ou estorno replica automaticamente entre MySQL e SQLite local. Se estiver configurado como False, utilize o botão '🔄 SINCRONIZAR BANCOS' na tela de Entrada de NF-e para atualizar os terminais PDV."
  },
  {
    aba: "fiscal",
    titulo: "Contas a Pagar (Duplicatas de NF-e de Entrada)",
    tags: "contas pagar duplicatas parcelas vencimento baixar estornar fornecedor",
    conteudo: "As parcelas (<cobr>/<dup>) extraídas automaticamente na importação do XML de compra alimentam o módulo Contas a Pagar. Filtre por situação (Em Aberto, Pagas, Todas) ou período de vencimento e utilize 'Baixar' ou 'Estornar' para controlar a quitação junto aos fornecedores."
  },
  {
    aba: "fiscal",
    titulo: "Inventário de Estoque & Crédito Presumido CBS (Decreto 13.194/2026)",
    tags: "inventario estoque abertura cbs credito presumido 2027 f150 csv 5 anos",
    conteudo: "Apura o estoque de abertura em 31/12/2026 para aproveitamento de crédito presumido de CBS (9,25% em 12 parcelas mensais na EFD-Contribuições Registro F150). Rastreia automaticamente as chaves das NF-es de compra como lastro, permite ajustar a contagem física e exporta a memória de cálculo CSV exigida para guarda legal de 5 anos."
  },
  {
    aba: "fiscal",
    titulo: "Geração SPED (EFD-ICMS/IPI & EFD-Contribuições / F150 CBS)",
    tags: "sped efd icms ipi contribuicoes pis cofins f150 bloco h pva txt",
    conteudo: "Gera os arquivos digitais oficiais (.txt codificado em ISO-8859-1) prontos para importação no PVA da Receita Federal. Permite exportar a EFD-ICMS/IPI (Blocos 0, C, E, H e 9) e a EFD-Contribuições (Blocos 0, C, F com Registro F150 para apropriação em 12 parcelas do crédito presumido de CBS sobre o estoque de abertura, M e 9)."
  },

];
let abaAjudaAtual = "atalhos";

export function abrirAjudaSistema(abaInicial = "atalhos") {
  abaAjudaAtual = abaInicial;
  let modal = document.getElementById("modal-ajuda-sistema");
  if (!modal) {
    injetarModalAjuda();
    modal = document.getElementById("modal-ajuda-sistema");
  }
  modal.style.display = "flex";
  const inp = document.getElementById("ajuda-busca-input");
  if (inp) {
    inp.value = "";
    inp.focus();
  }
  renderizarTopicosAjuda();
}

export function fecharAjudaSistema() {
  const modal = document.getElementById("modal-ajuda-sistema");
  if (modal) modal.style.display = "none";
}

function injetarModalAjuda() {
  const abas = [
    { id: "atalhos", label: "⌨️ Atalhos PDV (F1..F12)" },
    { id: "caixa", label: "🔐 Abertura & Fechamento" },
    { id: "especiais", label: "🧾 Caderneta & Preço 0,00" },
    { id: "fiscal", label: "🚫 Cancelamento & Fiscal" },
    { id: "reforma", label: "⚖️ Reforma 2026–2033 & Implantação" }
  ];

  const html = `
  <div id="modal-ajuda-sistema" style="display:none;position:fixed;inset:0;background:rgba(2,6,23,0.9);z-index:10050;align-items:center;justify-content:center;font-family:sans-serif;">
    <div style="background:#0f172a;border:1px solid #38bdf8;border-radius:12px;width:94%;max-width:940px;max-height:88vh;display:flex;flex-direction:column;color:#f8fafc;box-shadow:0 24px 60px rgba(0,0,0,0.8);">
      
      <div style="display:flex;justify-content:space-between;align-items:center;padding:16px 22px;border-bottom:1px solid #1e293b;">
        <div>
          <strong style="color:#38bdf8;font-size:17px;">📘 MANUAL OPERACIONAL & CENTRAL DE AJUDA (v2.0)</strong>
          <div style="font-size:11px;color:#94a3b8;">Guia rápido do PDV, Retaguarda Fiscal, Cancelamento SEFAZ e Reforma Tributária (2026–2033)</div>
        </div>
        <button onclick="window.fecharAjudaSistema()" style="background:#1e293b;border:1px solid #475569;color:#f8fafc;padding:6px 12px;border-radius:6px;cursor:pointer;font-weight:bold;">✕ [ESC] Fechar</button>
      </div>

      <div style="padding:12px 22px;background:#090d16;border-bottom:1px solid #1e293b;">
        <input id="ajuda-busca-input" type="text" placeholder="🔍 Pesquisar dúvida (ex: cancelar nota, 30 minutos, caderneta, saneamento, NCM, sangria...)"
          style="width:100%;padding:9px 12px;background:#1e293b;border:1px solid #475569;border-radius:6px;color:#fff;font-size:13px;box-sizing:border-box;">
      </div>

      <div id="ajuda-abas-bar" style="display:flex;gap:6px;padding:10px 22px;background:#0f172a;border-bottom:1px solid #1e293b;flex-wrap:wrap;">
        ${abas.map(a => `
          <button data-aba="${a.id}" onclick="window.selecionarAbaAjuda('${a.id}')"
            style="padding:7px 11px;border-radius:6px;border:1px solid #334155;background:#1e293b;color:#cbd5e1;font-size:11.5px;font-weight:bold;cursor:pointer;">
            ${a.label}
          </button>
        `).join("")}
      </div>

      <div id="ajuda-conteudo-lista" style="padding:16px 22px;overflow-y:auto;flex:1;display:flex;flex-direction:column;gap:10px;"></div>
    </div>
  </div>`;

  document.body.insertAdjacentHTML("beforeend", html);

  document.getElementById("ajuda-busca-input").addEventListener("input", () => renderizarTopicosAjuda());
  window.addEventListener("keydown", (e) => {
    const modal = document.getElementById("modal-ajuda-sistema");
    if (e.key === "Escape" && modal && modal.style.display === "flex") {
      e.preventDefault();
      fecharAjudaSistema();
    }
  });
}

function renderizarTopicosAjuda() {
  const termo = (document.getElementById("ajuda-busca-input")?.value || "").trim().toLowerCase();
  const container = document.getElementById("ajuda-conteudo-lista");

  document.querySelectorAll("#ajuda-abas-bar button").forEach(btn => {
    const ativo = !termo && btn.getAttribute("data-aba") === abaAjudaAtual;
    btn.style.background = ativo ? "#0284c7" : "#1e293b";
    btn.style.color = ativo ? "#ffffff" : "#cbd5e1";
    btn.style.borderColor = ativo ? "#38bdf8" : "#334155";
  });

  const filtrados = TOPICOS_AJUDA.filter(t => {
    if (termo) {
      return (
        t.titulo.toLowerCase().includes(termo) ||
        t.tags.toLowerCase().includes(termo) ||
        t.conteudo.toLowerCase().includes(termo)
      );
    }
    return t.aba === abaAjudaAtual;
  });

  if (filtrados.length === 0) {
    container.innerHTML = `<div style="text-align:center;padding:24px;color:#94a3b8;">Nenhum tópico encontrado para "${termo}".</div>`;
    return;
  }

  container.innerHTML = filtrados.map(t => `
    <div style="background:#1e293b;border:1px solid #334155;border-left:4px solid #38bdf8;border-radius:6px;padding:12px 14px;">
      <div style="font-weight:bold;color:#38bdf8;font-size:13.5px;margin-bottom:4px;">${t.titulo}</div>
      <div style="color:#e2e8f0;font-size:12.5px;line-height:1.5;">${t.conteudo}</div>
    </div>
  `).join("");
}

window.abrirAjudaSistema = abrirAjudaSistema;
window.fecharAjudaSistema = fecharAjudaSistema;
window.ajudaSistema = {
  abrir: abrirAjudaSistema,
  fechar: fecharAjudaSistema,
};
window.selecionarAbaAjuda = (aba) => {
  abaAjudaAtual = aba;
  const inp = document.getElementById("ajuda-busca-input");
  if (inp) inp.value = "";
  renderizarTopicosAjuda();
};
