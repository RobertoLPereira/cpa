// ==========================================================================
// UI/BOBINA.JS - Atualiza a bobina amarela, campos do produto e visores
// ==========================================================================
import { estadoPDV, formatarMoeda, NOMES_FORMA_PGTO } from "../state.js";

export function focarEAN() {
  const inp = document.getElementById("input-scanner");
  if (inp) {
    inp.disabled = false;
    inp.focus();
    inp.select();
  }
}

export function atualizarVisoresTotais() {
  estadoPDV.totalLiquido = Math.max(0, estadoPDV.totalBruto - estadoPDV.totalDesconto);
  document.getElementById("visor-desconto").value = formatarMoeda(estadoPDV.totalDesconto);
  document.getElementById("visor-total").value = formatarMoeda(estadoPDV.totalLiquido);
}

export function limparTelaVisual() {
  document.getElementById("txt-descricao").value = "CAIXA LIVRE";
  document.getElementById("input-quantidade").value = "1.00";
  document.getElementById("txt-unidade").value = "UN";
  document.getElementById("txt-preco-unit").value = "0,00";
  document.getElementById("txt-total-prod").value = "0,00";
  document.getElementById("lbl-doc-cliente").innerText = "Documento: Não informado";
  document.getElementById("lbl-perc-acrescimo").innerText = "";
  document.getElementById("btn-iniciar").disabled = false;
  document.getElementById("btn-acrescimo").disabled = false;

  document.getElementById("bobina-cupom").innerText =
    "*---------------- Venda Aberta ----------------*\n" +
    "ITEM  QTDE    UNIT    TOTAL DESCRIÇÃO\n" +
    "------------------------------------------------\n";

  atualizarVisoresTotais();
  desativarModoPrecoManual();
}

export function renderizarItensBobina(itensAprovados, resumo = null) {
  let texto =
    "*---------------- Venda Aberta ----------------*\n" +
    "ITEM  QTDE    UNIT    TOTAL DESCRIÇÃO\n" +
    "------------------------------------------------\n";

  itensAprovados.forEach((item, index) => {
    const num = String(index + 1).padStart(3, "0");
    const qtdStr = item.qCom.toFixed(2).padStart(7, " ");
    const unitStr = item.vUnCom.toFixed(2).padStart(8, " ");
    const totStr = item.vProd.toFixed(2).padStart(8, " ");
    const desc = item.nome_produto.substring(0, 22);

    texto += `${num}${qtdStr}${unitStr}${totStr} ${desc}\n`;

    if (index === itensAprovados.length - 1) {
      document.getElementById("txt-descricao").value = item.nome_produto;
      document.getElementById("txt-unidade").value = item.uCom || "UN";
      document.getElementById("txt-preco-unit").value = formatarMoeda(item.vUnCom);
      document.getElementById("txt-total-prod").value = formatarMoeda(item.vProd);
    }
  });

  // Quadro Informativo Reforma Tributária 2026 (Art. 348 §1º LC 214/2025)
  if (resumo && itensAprovados.length > 0) {
    const baseIbs = resumo.vBC_IBSCBS_Total ?? resumo.vProd;
    const vIbs = resumo.vIBS_Total ?? 0;
    const vCbs = resumo.vCBS_Total ?? 0;
    const vIbpt = resumo.vTotTrib ?? 0;

    texto +=
      "------------------------------------------------\n" +
      `SUBTOTAL A PAGAR : R$ ${formatarMoeda(resumo.vNF).padStart(23, " ")}\n` +
      "------------------------------------------------\n" +
      "TRIBUTOS REFORMA 2026 (LC 214/2025 - INFORMATIVO)\n" +
      `  Base IBS/CBS   : R$ ${formatarMoeda(baseIbs).padStart(23, " ")}\n` +
      `  IBS (0,1%)     : R$ ${formatarMoeda(vIbs).padStart(23, " ")}\n` +
      `  CBS (0,9%)     : R$ ${formatarMoeda(vCbs).padStart(23, " ")}\n` +
      "  * Nao somados ao Total da Nota em 2026\n" +
      `Val. Aprox. Trib. (IBPT): R$ ${formatarMoeda(vIbpt)}\n`;
  }

  document.getElementById("btn-acrescimo").disabled = itensAprovados.length > 0;

  const bobinaEl = document.getElementById("bobina-cupom");
  bobinaEl.innerText = texto;
  bobinaEl.scrollTop = bobinaEl.scrollHeight;
}

export function imprimirLeituraXNaBobina(r, operadorNome, serie) {
  let linhasPgtos = "";
  if (r.detalhe_pagamentos && r.detalhe_pagamentos.length > 0) {
    r.detalhe_pagamentos.forEach((p) => {
      const label = `${p.tpag} - ${p.descricao}`.padEnd(22, " ");
      const val = `R$ ${formatarMoeda(p.valor)}`.padStart(16, " ");
      linhasPgtos += `  ${label}${val}\n`;
    });
  } else {
    linhasPgtos = "  Nenhuma venda registrada hoje.\n";
  }

  const bobina = document.getElementById("bobina-cupom");
  bobina.innerText =
    "================================================\n" +
    "              RELATÓRIO LEITURA X               \n" +
    "================================================\n" +
    `Terminal : ${r.terminal_id} (Série ${serie})\n` +
    `Operador : ${operadorNome}\n` +
    `Emissão  : ${r.data_emissao}\n` +
    "------------------------------------------------\n" +
    "VENDAS POR FORMA DE PAGAMENTO:\n" +
    linhasPgtos +
    "------------------------------------------------\n" +
    `TOTAL VENDAS DO DIA     : R$ ${formatarMoeda(r.total_vendas)}\n` +
    "------------------------------------------------\n" +
    "MOVIMENTAÇÃO DE GAVETA (DINHEIRO):\n" +
    `(+) Suprimentos (${r.qtd_suprimentos})     : R$ ${formatarMoeda(r.total_suprimentos)}\n` +
    `(+) Vendas em Dinheiro  : R$ ${formatarMoeda(r.total_dinheiro)}\n` +
    `(-) Sangrias    (${r.qtd_sangrias})     : R$ ${formatarMoeda(r.total_sangrias)}\n` +
    "------------------------------------------------\n" +
    `(=) SALDO EM GAVETA     : R$ ${formatarMoeda(r.saldo_gaveta)}\n` +
    "================================================\n";
}

export function imprimirReimpressaoNaBobina({ nota, itens, pagamentos }) {
  let texto =
    "================================================\n" +
    "        REIMPRESSÃO - VIA CONSUMIDOR            \n" +
    "================================================\n" +
    `NFC-e Nº: ${String(nota.nnf).padStart(6, "0")}  Série: ${nota.serie}  Mod: ${nota.modelo}\n` +
    `Emissão : ${(nota.dhemi || "").replace("T", " ").substring(0, 19)}\n` +
    `Status  : ${nota.status_sefaz} ${nota.nprot ? "(Prot: " + nota.nprot + ")" : ""}\n` +
    `Cliente : ${nota.cliente_nome} ${nota.cliente_doc ? "(" + nota.cliente_doc + ")" : ""}\n` +
    "------------------------------------------------\n" +
    "ITEM  QTDE    UNIT    TOTAL DESCRIÇÃO\n" +
    "------------------------------------------------\n";

  itens.forEach((it) => {
    const num = String(it.nitem).padStart(3, "0");
    const qtd = it.qcom.toFixed(2).padStart(7, " ");
    const unit = it.vuncom.toFixed(2).padStart(8, " ");
    const tot = it.vprod.toFixed(2).padStart(8, " ");
    texto += `${num}${qtd}${unit}${tot} ${(it.xprod || "").substring(0, 22)}\n`;
  });

  texto +=
    "------------------------------------------------\n" +
    `SUBTOTAL R$ : ${formatarMoeda(nota.vprod).padStart(33, " ")}\n` +
    `DESCONTO R$ : ${formatarMoeda(nota.vdesc).padStart(33, " ")}\n` +
    `TOTAL R$    : ${formatarMoeda(nota.vnf).padStart(33, " ")}\n`;

  // Quadro Informativo Reforma Tributária 2026 (Art. 348 §1º LC 214/2025)
  const baseIbsCbs = Number(nota.vbcibscbs ?? nota.vprod ?? 0);
  const valIbs = Number(nota.vibs ?? 0);
  const valCbs = Number(nota.vcbs ?? 0);

  if (baseIbsCbs > 0) {
    texto +=
      "------------------------------------------------\n" +
      "TRIBUTOS REFORMA 2026 (LC 214/2025 - INFORMATIVO)\n" +
      `  Base IBS/CBS : R$ ${formatarMoeda(baseIbsCbs).padStart(25, " ")}\n` +
      `  IBS (0,1%)   : R$ ${formatarMoeda(valIbs).padStart(25, " ")}\n` +
      `  CBS (0,9%)   : R$ ${formatarMoeda(valCbs).padStart(25, " ")}\n` +
      "  * Nao somados ao Total da Nota em 2026\n";
  }

  texto +=
    "------------------------------------------------\n" +
    "PAGAMENTOS:\n";

  pagamentos.forEach((pg) => {
    const nomePg = (NOMES_FORMA_PGTO[pg.tpag] || pg.tpag).padEnd(25, " ");
    const valPg = `R$ ${formatarMoeda(pg.vpag)}`.padStart(20, " ");
    texto += `  ${nomePg}${valPg}\n`;
  });

  texto +=
    "------------------------------------------------\n" +
    `Chave: ${nota.chnfe || "EM CONTINGÊNCIA"}\n` +
    "================================================\n";

  const bobina = document.getElementById("bobina-cupom");
  bobina.innerText = texto;
  bobina.scrollTop = 0;
}
export function ativarModoPrecoManual(nomeProduto) {
  const inpPreco = document.getElementById("txt-preco-unit");
  const inpDesc = document.getElementById("txt-descricao");
  const inpTotal = document.getElementById("txt-total-prod");

  if (inpDesc) {
    inpDesc.value = `${nomeProduto} [INFORME O PREÇO UNITÁRIO]`;
    inpDesc.style.color = "#b45309";
  }
  if (inpTotal) inpTotal.value = "0,00";

  if (inpPreco) {
    inpPreco.readOnly = false;
    inpPreco.disabled = false;
    inpPreco.value = "0,00";
    // Alerta visual sutil (âmbar suave sem modal)
    inpPreco.style.backgroundColor = "#fef3c7";
    inpPreco.style.border = "2px solid #f59e0b";
    inpPreco.style.color = "#92400e";
    inpPreco.title = "Produto sem preço cadastrado. Digite o valor e pressione ENTER (ESC para cancelar).";
    inpPreco.focus();
    inpPreco.select();
  }
}

export function desativarModoPrecoManual() {
  const inpPreco = document.getElementById("txt-preco-unit");
  const inpDesc = document.getElementById("txt-descricao");

  if (inpDesc) inpDesc.style.color = "";
  if (inpPreco) {
    inpPreco.readOnly = true;
    inpPreco.style.backgroundColor = "";
    inpPreco.style.border = "";
    inpPreco.style.color = "";
    inpPreco.title = "";
  }
}
