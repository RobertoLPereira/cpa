// ==========================================================================
// MAIN.JS - Orquestrador do PDV: inicializa eventos, relógio e teclas F1..F12
// ==========================================================================
import { estadoPDV, getOperador } from "./state.js";
import { focarEAN } from "./ui/bobina.js";
import "./ui/menu-retaguarda.js";
import "./ui/validadores.js";
import { inicializarModalUniversal, fecharModalUniversal } from "./ui/modal-universal.js";
import { inicializarModalBusca, abrirModalBusca, fecharModalBusca, consultarProdutos, selecionarLinhaBusca, confirmarProdutoBusca } from "./ui/modal-busca.js";
import { inicializarModalPagamento, abrirModalPagamento, fecharModalPagamento, adicionarPagamento, removerPagamento, confirmarEncerramentoVenda } from "./ui/modal-pagamento.js";
import { inicializarModalReimpressao, abrirModalReimpressao, fecharModalReimpressao, carregarNotas, selecionarLinhaReimp, executarReimpressao, transmitirPendente } from "./ui/modal-reimp.js";
import { iniciarVenda, registrarItem, alterarQuantidade, aplicarAcrescimo, aplicarDesconto, informarCpfNota, cancelarItem, cancelarVenda, limparVendaCompleta,confirmarPrecoManual, cancelarPrecoManual } from "./operacoes/venda.js";
import "./retaguarda/posicao-caixa.js";
import { toggleMenuAuxiliar, executarSuprimento, executarSangria, emitirLeituraX, gerenciarAberturaFechamentoCaixa,enquadrarBalcaoLC214} from "./operacoes/gaveta.js";
import "./retaguarda/produtos.js";
import "./retaguarda/importa-nfe.js";
import "./retaguarda/usuarios.js";
import "./retaguarda/posicao-caixa.js";
import "./retaguarda/crud-caixa.js";
import "./retaguarda/caderneta-contador.js";
import "./retaguarda/cronograma-reforma.js";
import "./retaguarda/cancelamento-nfe.js";
import "./retaguarda/emitente.js";
import "./retaguarda/numeracao-nfe-lista.js";
import "./retaguarda/numeracao-nfe.js";
import "./retaguarda/movimento-periodo.js";
import "./retaguarda/recebimentos-periodo.js";
import "./retaguarda/saneamento-fiscal.js";
import "./retaguarda/base-ncm-admin.js";
import "./retaguarda/malha-compras.js";
import "./retaguarda/simulador-cotacao.js";
import "./retaguarda/radar-compras.js";
import "./retaguarda/naturezas-fiscais.js";
import "./retaguarda/emissor-nfe-saida.js";
import "./retaguarda/relatorio-notas.js";
import "./retaguarda/pacote-contador.js";
import "./retaguarda/danfe-a4.js";
import {abrirImportaNFeCompra,enviarXmlsNfe,carregarListaEntradas,baixarXmlEntrada,cancelarEntrada} from "./retaguarda/entradaEstoque/importa-nfe_compra.js";
import "./retaguarda/entradaEstoque/importa-nfe-detalhe.js";
import "./retaguarda/implantacaoSistema/assistente-implantacao.js";
import "./retaguarda/contas_pagar/contas-pagar.js";
import "./retaguarda/inventariocbs/inventario-cbs-detalhe.js";
import "./retaguarda/inventariocbs/inventario-cbs.js";
import "./retaguarda/sped_fiscal/sped-fiscal.js";
import "./retaguarda/pardigital/pardigital.js";
import "./retaguarda/precificacao/precificacao-rt.js";
import "./retaguarda/precificacao/precificacao-rt-cadastros.js";
import "./retaguarda/servico/ordem-servico.js";
import "./retaguarda/servico/catalogo-servicos.js";
import "./retaguarda/servico/parametros-nfse.js";
import "./ui/destinatario/crud-destinatario.js";
import "./ui/ajuda-sistema.js";


// Expõe ações para os botões onclick do HTML
window.pdvUI = {
  iniciarVenda,
  focarEAN,
  alterarQuantidade,
  aplicarAcrescimo,
  aplicarDesconto,
  informarCpfNota,
  cancelarItem,
  cancelarVenda,
  toggleMenuAuxiliar,
  executarSuprimento,
  executarSangria,
  emitirLeituraX,
  abrirBusca: () => abrirModalBusca((codigo) => registrarItem(codigo)),
  fecharBusca: fecharModalBusca,
  consultarProdutos,
  selecionarLinhaBusca,
  confirmarProdutoBusca,
  abrirPagamento: () => abrirModalPagamento(() => {
    limparVendaCompleta();
    document.getElementById("lbl-status-venda").innerText = "Venda Finalizada";
    focarEAN();
  }),
  fecharPagamento: fecharModalPagamento,
  adicionarPagamento,
  removerPagamento,
  confirmarEncerramentoVenda,
  abrirReimpressao: abrirModalReimpressao,
  fecharReimpressao: fecharModalReimpressao,
  carregarNotas,
  selecionarLinhaReimp,
  executarReimpressao,
  transmitirPendente,
  fecharUniversal: fecharModalUniversal,
  confirmarUniversal: () => fecharModalUniversal(document.getElementById("modal-univ-campo").value),
  abrirCalculadora: () => { toggleMenuAuxiliar(false); alert("Data/Hora: " + new Date().toLocaleString("pt-BR")); },
  abrirCaixa: gerenciarAberturaFechamentoCaixa,
  enquadrarBalcaoLC214,
  abrirImportaNFeCompra,
  enviarXmlsNfe,
  carregarListaEntradas,
  baixarXmlEntrada,
  cancelarEntrada
};

// Compatibilidade com auth_retaguarda.js ao fazer logoff
window.limparExibicaoTelas = limparVendaCompleta;

// Relógio em tempo real
setInterval(() => {
  const agora = new Date();
  document.getElementById("lbl-data").innerText = "Data: " + agora.toLocaleDateString("pt-BR");
  document.getElementById("lbl-hora").innerText = "Hora: " + agora.toLocaleTimeString("pt-BR");
}, 1000);

// Inicializa todos os modais e o leitor de código de barras
document.addEventListener("DOMContentLoaded", () => {
  inicializarModalUniversal();
  inicializarModalBusca();
  inicializarModalPagamento();
  inicializarModalReimpressao();

  document.getElementById("input-scanner").addEventListener("keypress", (e) => {
    if (e.key === "Enter") {
      e.preventDefault();
      registrarItem();
    }
  });
  const inpPrecoUnit = document.getElementById("txt-preco-unit");
  if (inpPrecoUnit) {
    // Formatação automática de moeda enquanto digita (ex: 1250 -> 12,50)
    inpPrecoUnit.addEventListener("input", (e) => {
      if (e.target.readOnly) return;
      const digitos = e.target.value.replace(/\D/g, "");
      const centavos = (parseInt(digitos || "0", 10) / 100);
      e.target.value = centavos.toLocaleString("pt-BR", {
        minimumFractionDigits: 2,
        maximumFractionDigits: 2
      });
      // Atualiza preview do Total do Produto em tempo real
      const qtdAtual = parseFloat(document.getElementById("input-quantidade").value.replace(",", ".")) || 1;
      document.getElementById("txt-total-prod").value = (centavos * qtdAtual).toLocaleString("pt-BR", {
        minimumFractionDigits: 2,
        maximumFractionDigits: 2
      });
    });

    // ENTER confirma o preço manual | ESC cancela e volta ao EAN
    inpPrecoUnit.addEventListener("keydown", (e) => {
      if (e.target.readOnly) return;
      if (e.key === "Enter") {
        e.preventDefault();
        confirmarPrecoManual();
      } else if (e.key === "Escape") {
        e.preventDefault();
        cancelarPrecoManual();
      }
    });
  }
});

// Atalhos globais do teclado (F1..F12)
window.addEventListener("keydown", (e) => {
  const operador = getOperador();
  if (!operador) return;

  if (e.key === "F10") {
    e.preventDefault();
    if (typeof window.fazerLogoff === "function") window.fazerLogoff();
    return;
  }

  // Se algum modal estiver aberto, deixa o próprio modal tratar as teclas
  if (estadoPDV.modalAtivo) return;

  const ehCaixa = (operador.grupo_geral || "").trim().toUpperCase() === "CAIXA";
  if (!ehCaixa) return;

  if (e.key === "F7") { e.preventDefault(); toggleMenuAuxiliar(); return; }

  if (estadoPDV.menuAuxiliarAberto) {
    if (e.key === "F1") { e.preventDefault(); executarSuprimento(); }
    if (e.key === "F2") { e.preventDefault(); executarSangria(); }
    if (e.key === "F3") { e.preventDefault(); abrirModalReimpressao(); }
    if (e.key === "F4") { e.preventDefault(); window.pdvUI.abrirCalculadora(); }
    if (e.key === "F5") { e.preventDefault(); gerenciarAberturaFechamentoCaixa(); }
    if (e.key === "F6") { e.preventDefault(); emitirLeituraX(); }
    if (e.key === "F8") { e.preventDefault(); enquadrarBalcaoLC214(); }
    if (e.key === "F9") { e.preventDefault(); sincronizarCadastrosManual();}
    return;
  }

  if (e.key === "F1")  { e.preventDefault(); window.pdvUI.abrirBusca(); }
  if (e.key === "F2")  { e.preventDefault(); alterarQuantidade(); }
  if (e.key === "F4")  { e.preventDefault(); informarCpfNota(); }
  if (e.key === "F5")  { e.preventDefault(); cancelarItem(); }
  if (e.key === "F6")  { e.preventDefault(); cancelarVenda(); }
  if (e.key === "F8")  { e.preventDefault(); window.pdvUI.abrirPagamento(); }
  if (e.key === "F9")  { e.preventDefault(); focarEAN(); }
  if (e.key === "F11") { e.preventDefault(); aplicarDesconto(); }
  if (e.key === "F12") { e.preventDefault(); aplicarAcrescimo(); }
});
