// ==========================================================================
// UI/MODAL-PAGAMENTO.JS - Tela de fechamento e cálculo de troco [F8]
// ==========================================================================
import { estadoPDV, formatarMoeda, NOMES_FORMA_PGTO, getOperador, getTerminal } from "../state.js";
import { pdvAPI } from "../api.js";
import { focarEAN } from "./bobina.js";
import { pedirDadoModal } from "./modal-universal.js";
import {imprimirDanfeNfce} from "./danfe-nfce.js";
let pagamentosLancados = [];
let trocoAtual = 0.00;
let onVendaConcluidaCallback = null;

export function abrirModalPagamento(onConcluida) {
  if (estadoPDV.carrinho.length === 0) {
    return alert("Não existe nenhum item digitado para esta venda! Escolha CANCELA VDA.");
  }
  onVendaConcluidaCallback = onConcluida;
  estadoPDV.modalAtivo = "PAGAMENTO";
  pagamentosLancados = [];
  trocoAtual = 0.00;

  document.getElementById("modal-efetua-pagamento").classList.remove("hidden");
  document.getElementById("select-forma-pgto").value = "01";
  atualizarTelaPagamento();

  const inpVal = document.getElementById("input-valor-pgto");
  inpVal.focus();
  inpVal.select();
}

export function fecharModalPagamento() {
  estadoPDV.modalAtivo = null;
  document.getElementById("modal-efetua-pagamento").classList.add("hidden");
  focarEAN();
}

function atualizarTelaPagamento() {
  const totalPago = pagamentosLancados.reduce((acc, p) => acc + p.vpag, 0);
  const restante = Math.max(0, Number((estadoPDV.totalLiquido - totalPago).toFixed(2)));
  trocoAtual = totalPago > estadoPDV.totalLiquido ? Number((totalPago - estadoPDV.totalLiquido).toFixed(2)) : 0.00;

  document.getElementById("pgto-total-cupom").innerText = formatarMoeda(estadoPDV.totalLiquido);
  document.getElementById("pgto-total-pago").innerText = formatarMoeda(totalPago);
  document.getElementById("pgto-restante").innerText = formatarMoeda(restante);
  document.getElementById("pgto-troco").innerText = formatarMoeda(trocoAtual);

  const inpVal = document.getElementById("input-valor-pgto");
  inpVal.value = formatarMoeda(restante);

  document.getElementById("tbody-pagamentos-lancados").innerHTML = pagamentosLancados.map((p, idx) => `
    <tr>
      <td>${NOMES_FORMA_PGTO[p.tpag] || p.tpag}</td>
      <td style="text-align:right;">${formatarMoeda(p.vpag)}</td>
      <td style="text-align:center;">
        <button onclick="window.pdvUI.removerPagamento(${idx})" style="color:#cc0000; font-weight:bold; cursor:pointer;">X</button>
      </td>
    </tr>
  `).join("");

  const btnConfirmar = document.getElementById("btn-confirmar-pgto-final");
  btnConfirmar.disabled = restante > 0.009;
  if (!btnConfirmar.disabled) {
    btnConfirmar.focus();
  } else {
    inpVal.focus();
    inpVal.select();
  }
}
export function removerPagamento(idx) {
  pagamentosLancados.splice(idx, 1);
  atualizarTelaPagamento();
}

export async function adicionarPagamento() {
  const tpag = document.getElementById("select-forma-pgto").value;
  const valor = parseFloat(document.getElementById("input-valor-pgto").value.replace(/\./g, "").replace(",", "."));
  if (isNaN(valor) || valor <= 0) return alert("Informe um valor válido maior que zero!");

  const totalPago = pagamentosLancados.reduce((acc, p) => acc + p.vpag, 0);
  const restante = Number((estadoPDV.totalLiquido - totalPago).toFixed(2));
  if (tpag !== "01" && valor > restante + 0.009) {
    return alert("Para Cartão/PIX/Caderneta o valor não pode ser maior que o saldo restante!");
  }

  // Se escolheu 05 (Caderneta / Fiado) e o cliente ainda não foi identificado no [F4], exige identificação agora
  if (tpag === "05" && !estadoPDV.cpfCnpjCliente) {
    const doc = await pedirDadoModal({
      titulo: "VENDA NA CADERNETA — IDENTIFICAR CLIENTE",
      label: "CPF ou CNPJ do cliente da caderneta:",
      tipo: "cpfcnpj",
      dica: "Obrigatório para controle mensal da caderneta e emissão futura da NF-e."
    });
    if (!doc) return;
    const docLimpo = doc.replace(/\D/g, "");
    if (docLimpo.length !== 11 && docLimpo.length !== 14) {
      return alert("Documento inválido! Informe 11 dígitos (CPF) ou 14 dígitos (CNPJ).");
    }

    const nome = await pedirDadoModal({
      titulo: "NOME DO CLIENTE DA CADERNETA",
      label: "Nome completo / Razão Social:",
      valorInicial: estadoPDV.nomeCliente || "",
      tipo: "texto"
    });
    if (!nome || !nome.trim()) return alert("O nome do cliente é obrigatório na caderneta!");

    estadoPDV.cpfCnpjCliente = docLimpo;
    estadoPDV.nomeCliente = nome.trim().toUpperCase();
    const lblDoc = document.getElementById("lbl-doc-cliente");
    if (lblDoc) lblDoc.innerText = `Documento: ${doc} - ${estadoPDV.nomeCliente}`;
  }

  pagamentosLancados.push({ tpag, vpag: Number(valor.toFixed(2)) });
  atualizarTelaPagamento();
}

export async function confirmarEncerramentoVenda() {
  const totalPago = pagamentosLancados.reduce((acc, p) => acc + p.vpag, 0);
  if (totalPago + 0.009 < estadoPDV.totalLiquido) return alert("O valor pago ainda é menor que o total da venda!");

  const ehCaderneta = pagamentosLancados.some(p => p.tpag === "05");

  const btnConfirmar = document.getElementById("btn-confirmar-pgto-final");
  btnConfirmar.disabled = true;
  btnConfirmar.innerText = ehCaderneta ? "GRAVANDO CADERNETA..." : "TRANSMITINDO NFC-e...";

  const operador = getOperador();
  const terminal = getTerminal();
  const modeloNota = (estadoPDV.cpfCnpjCliente && estadoPDV.cpfCnpjCliente.length === 14)
    ? "55"
    : (operador?.modelonfe || "65");

  // Regra Art. 5º LC 214/2025: Bonificação na NFC-e exige pelo menos 1 item vendido junto
  const temBonificacao = estadoPDV.carrinho.some(i => i.eh_bonificacao);
  const temItemPago = estadoPDV.carrinho.some(i => !i.eh_bonificacao);
  if (temBonificacao && !temItemPago) {
    btnConfirmar.disabled = false;
    return alert("Regra Fiscal (Art. 5º LC 214/2025): Uma bonificação no PDV só pode ser emitida acompanhada de pelo menos 1 item vendido na mesma nota!");
  }

  const payload = {
    tpamb: window.terminalAtivo?.tpamb || "2",
    terminal_id: window.terminalAtivo?.codigo || "CAIXA-01",
    modelo: modeloNota,
    serie: window.terminalAtivo?.serie || "1",
    natureza_codigo: estadoPDV.naturezaCodigo || "VENDA",
    cpf_cnpj_destinatario: estadoPDV.cpfCnpjCliente,
    nome_destinatario: estadoPDV.nomeCliente,
    desconto_total: estadoPDV.totalDesconto,
    venda_caderneta: ehCaderneta,
    itens_carrinho: estadoPDV.carrinho,
    pagamentos: pagamentosLancados.map((p, idx) => ({
      tpag: p.tpag,
      vpag: p.vpag,
      vtroco: idx === pagamentosLancados.length - 1 ? trocoAtual : 0.00
    }))
  };

  try {
    const resultado = await pdvAPI.finalizarVenda(payload);

    if (ehCaderneta || resultado.status_sefaz === "CADERNETA") {
      const bobina = document.getElementById("bobina-cupom");
      if (bobina) {
        bobina.innerText =
          "================================================\n" +
          "        COMPROVANTE DE VENDA - CADERNETA        \n" +
          "          (SEM VALOR FISCAL - FAT. MENSAL)      \n" +
          "================================================\n" +
          `Registro Nº : ${String(resultado.numero_nota).padStart(6, "0")}\n` +
          `Data/Hora   : ${new Date().toLocaleString("pt-BR")}\n` +
          `Cliente     : ${estadoPDV.nomeCliente}\n` +
          `CPF/CNPJ    : ${estadoPDV.cpfCnpjCliente}\n` +
          `Valor Total : R$ ${formatarMoeda(estadoPDV.totalLiquido)}\n` +
          "------------------------------------------------\n" +
          "Assinatura: ____________________________________\n" +
          "================================================\n";
      }
      alert(`[Venda na Caderneta Registrada!]\nRegistro Nº: ${resultado.numero_nota}\nCliente: ${estadoPDV.nomeCliente}\nTotal: R$ ${formatarMoeda(estadoPDV.totalLiquido)}\n\nEstoque baixado. Faturamento NF-e reservado para o fechamento mensal do contador.`);
    } else {
      if (resultado.xml) {
        const blob = new Blob([resultado.xml], { type: "application/xml" });
        const url = window.URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = url;
        a.download = resultado.chave_acesso ? `NFe${resultado.chave_acesso}.xml` : `nota_${resultado.numero_nota}.xml`;
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
        window.URL.revokeObjectURL(url);
      }
      if (resultado.nfe_id) {
        try {
          const det = await pdvAPI.obterDetalhesReimpressao(resultado.nfe_id);
          imprimirDanfeNfce(det);
        } catch (errImp) {
          console.warn("Falha ao abrir impressão DANFE:", errImp);
        }
      }
      const msgTroco = trocoAtual > 0 ? `\nTROCO: R$ ${formatarMoeda(trocoAtual)}` : "";
      const msgMotivo = resultado.motivo ? `\nMotivo: ${resultado.motivo}` : "";
      //alert(`[Venda Finalizada!]\nTerminal: ${terminal.codigo}\nNota Nº: ${resultado.numero_nota}\nStatus SEFAZ: ${resultado.status_sefaz}${msgMotivo}${msgTroco}`);
    }

    fecharModalPagamento();
    if (onVendaConcluidaCallback) onVendaConcluidaCallback();
  } catch (e) {
    alert(`Falha ao finalizar venda: ${e.message}`);
  } finally {
    btnConfirmar.innerText = "[F8] CONFIRMAR E EMITIR NFC-e";
    atualizarTelaPagamento();
  }
}


export function inicializarModalPagamento() {
  const inpVal = document.getElementById("input-valor-pgto");
  const selForma = document.getElementById("select-forma-pgto");

  // Garante que a opção 05 - Caderneta / Fiado exista no combo
  if (selForma && !Array.from(selForma.options).some(o => o.value === "05")) {
    const opt = document.createElement("option");
    opt.value = "05";
    opt.text = "05 - Caderneta / Fiado";
    selForma.add(opt);
  }

  inpVal.addEventListener("keydown", async (e) => {
    if (e.key === "Enter") {
      e.preventDefault();
      const totalPago = pagamentosLancados.reduce((acc, p) => acc + p.vpag, 0);
      if (totalPago + 0.009 >= estadoPDV.totalLiquido && pagamentosLancados.length > 0) {
        confirmarEncerramentoVenda();
      } else {
        await adicionarPagamento();
      }
    } else if (e.key === "Escape") {
      e.preventDefault();
      fecharModalPagamento();
    }
  });

  selForma.addEventListener("keydown", (e) => {
    if (e.key === "Enter") { e.preventDefault(); inpVal.focus(); inpVal.select(); }
    if (e.key === "Escape") { e.preventDefault(); fecharModalPagamento(); }
  });
}
