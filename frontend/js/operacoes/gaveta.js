// ==========================================================================
// OPERACOES/GAVETA.JS - Suprimento, Sangria, Leitura X e Abre/Fecha Caixa
// ==========================================================================
import { estadoPDV, formatarMoeda, getOperador, getTerminal,NATUREZAS_PDV,getApiBaseUrl } from "../state.js";
import { pdvAPI } from "../api.js";
import { pedirDadoModal } from "../ui/modal-universal.js";
import { focarEAN, imprimirLeituraXNaBobina } from "../ui/bobina.js";
import {sincronizarCupom} from "../operacoes/venda.js";

let caixaEstaAberto = false;

function extrairNumeroCaixa() {
  const cod = (getTerminal()?.codigo || "CAIXA-01").toUpperCase();
  const num = parseInt(cod.replace(/\D/g, ""), 10);
  return isNaN(num) || num <= 0 ? 1 : num;
}
export async function sincronizarCadastrosManual() {
  const btn = document.getElementById("btn-sync-manual-pdv");
  const textoOriginal = btn ? btn.innerText : "[F9] Sincronizar Cadastros";

  if (btn) {
    btn.disabled = true;
    btn.innerText = "Sincronizando...";
  }

  try {
    const resp = await fetch(`${getApiBaseUrl()}/caixa/sincronizar-agora`, {
      method: "POST",
    });
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.detail || "Falha na sincronização.");

    // Fecha o submenu [F7] e devolve o foco para o leitor de código de barras
    toggleMenuAuxiliar(false);
    alert(data.mensagem);

    const scanner = document.getElementById("input-scanner");
    if (scanner) scanner.focus();
  } catch (err) {
    alert("Aviso de Sincronização: " + err.message);
  } finally {
    if (btn) {
      btn.disabled = false;
      btn.innerText = textoOriginal;
    }
  }
}

window.sincronizarCadastrosManual = sincronizarCadastrosManual;

export async function sincronizarBotaoStatusCaixa() {
  const numCaixa = extrairNumeroCaixa();
  const btnF5 = document.getElementById("btn-aux-f5")
    || Array.from(document.querySelectorAll("#painel-menu-aux button")).find(b => b.innerText.includes("[F5]"));

  try {
    const resp = await fetch(`${getApiBaseUrl()}/caixa/turno/status/${numCaixa}`);
    if (resp.ok) {
      const data = await resp.json();
      caixaEstaAberto = Boolean(data.aberto);
    }
  } catch {
    // Mantém último estado conhecido em caso de falha de rede
  }

  if (btnF5) {
    btnF5.innerText = caixaEstaAberto ? "[F5] FECHAR CAIXA" : "[F5] ABRE CAIXA";
    btnF5.style.background = caixaEstaAberto ? "#fee2e2" : "";
    btnF5.style.borderColor = caixaEstaAberto ? "#dc2626" : "";
    btnF5.style.color = caixaEstaAberto ? "#b91c1c" : "";
    btnF5.style.fontWeight = caixaEstaAberto ? "bold" : "";
  }
  return caixaEstaAberto;
}
export function isCaixaAberto() {
  return caixaEstaAberto;
}
export async function toggleMenuAuxiliar(forcarEstado) {
  estadoPDV.menuAuxiliarAberto = typeof forcarEstado === "boolean"
    ? forcarEstado
    : !estadoPDV.menuAuxiliarAberto;

  const painel = document.getElementById("painel-menu-aux");
  if (painel) {
    painel.classList.toggle("hidden", !estadoPDV.menuAuxiliarAberto);
  }

  // Atualiza automaticamente o botão [F5] (ABRE CAIXA / FECHAR CAIXA) sempre que abrir o submenu
  if (estadoPDV.menuAuxiliarAberto) {
    await sincronizarBotaoStatusCaixa();
  }
}

export async function verificarPermissaoGerente() {
  const operador = getOperador();
  const grupo = (operador?.grupo_geral || "").trim().toUpperCase();
  if (["GERENTE", "ADMIN", "SUPORTE"].includes(grupo)) {
    return operador.usua_nome;
  }
  const senha = await pedirDadoModal({
    titulo: "AUTORIZAÇÃO DE SUPERVISOR / GERENTE",
    label: "Digite a senha de autorização:",
    tipo: "senha",
    dica: "Operação restrita ao nível Gerente ou Administrador."
  });
  return senha && senha.trim() !== "" ? "GERENTE_AUTORIZADO" : null;
}

export async function gerenciarAberturaFechamentoCaixa() {
  toggleMenuAuxiliar(false);
  const aberto = await sincronizarBotaoStatusCaixa();
  if (!aberto) {
    await executarAberturaCaixa();
  } else {
    await abrirModalFechamentoCego();
  }
}

async function executarAberturaCaixa() {
  const numCaixa = extrairNumeroCaixa();
  const operador = getOperador();

  const valStr = await pedirDadoModal({
    titulo: `ABERTURA DO CAIXA ${String(numCaixa).padStart(2, "0")} [F5]`,
    label: "Informe o valor em dinheiro (Fundo de Troco) sob seu domínio (R$):",
    valorInicial: "0,00",
    tipo: "moeda",
    dica: "Este valor ficará registrado para conferência no fechamento do turno."
  });
  if (valStr === null) return focarEAN();

  const valorAbertura = parseFloat(valStr.replace(/\./g, "").replace(",", ".")) || 0;
  if (valorAbertura < 0) return alert("O valor de abertura não pode ser negativo.");

  try {
    const resp = await fetch(`${getApiBaseUrl()}/caixa/turno/abrir`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        numero_caixa: numCaixa,
        pdv_id: numCaixa,
        usuario_id: operador?.id_usuario || null,
        operador_nome: operador?.usua_nome || "OPERADOR",
        valor_abertura: valorAbertura
      })
    });
    const res = await resp.json();
    if (!resp.ok) throw new Error(res.detail || "Erro ao abrir caixa.");

    caixaEstaAberto = true;
    await sincronizarBotaoStatusCaixa();
    alert(res.mensagem);
  } catch (e) {
    alert("Falha na Abertura de Caixa: " + e.message);
  } finally {
    focarEAN();
  }
}
function abrirModalFechamentoCego() {
  return new Promise((resolve) => {
    const numCaixa = extrairNumeroCaixa();
    const existente = document.getElementById("modal-fechamento-cego");
    if (existente) existente.remove();

    estadoPDV.modalAtivo = true;

    const campos = [
      { id: "fc-dinheiro", label: "1. Dinheiro físico na gaveta (R$):" },
      { id: "fc-fiado", label: "2. Vendas no Fiado / Caderneta (R$):" },
      { id: "fc-maquininha", label: "3. Comprovantes Maquininha Crédito/Débito (R$):" },
      { id: "fc-cheque", label: "4. Cheques recebidos (R$):" },
      { id: "fc-pix", label: "5. Recebimentos via PIX (R$):" },
      { id: "fc-outros", label: "6. Outros valores / Vales (R$):" }
    ];

    const html = `
    <div id="modal-fechamento-cego" style="position:fixed;inset:0;background:rgba(2,6,23,0.88);display:flex;align-items:center;justify-content:center;z-index:9998;font-family:sans-serif;">
      <div style="background:#0f172a;border:1px solid #334155;border-radius:10px;width:460px;padding:22px;color:#f8fafc;box-shadow:0 20px 40px rgba(0,0,0,0.6);">
        <div style="display:flex;justify-content:space-between;align-items:center;border-bottom:1px solid #1e293b;padding-bottom:10px;margin-bottom:14px;">
          <strong style="color:#f87171;font-size:15px;">FECHAMENTO DE CAIXA ÀS CEGAS — CAIXA ${String(numCaixa).padStart(2, "0")}</strong>
          <button id="fc-btn-x" style="background:none;border:none;color:#94a3b8;font-size:16px;cursor:pointer;">✕</button>
        </div>
        <p style="font-size:11px;color:#94a3b8;margin:0 0 12px 0;">
          Conte e informe os valores apurados em cada modalidade. O confronto com o sistema será gravado após a confirmação.
        </p>
        ${campos.map(c => `
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;">
            <label style="font-size:12px;color:#e2e8f0;">${c.label}</label>
            <input id="${c.id}" class="fc-moeda" type="text" value="0,00"
              style="width:130px;padding:6px 8px;text-align:right;background:#1e293b;border:1px solid #475569;border-radius:5px;color:#fff;font-weight:bold;font-size:13px;">
          </div>
        `).join("")}
        <div style="margin-top:10px;">
          <label style="display:block;font-size:11px;color:#cbd5e1;margin-bottom:4px;">Observação (opcional):</label>
          <input id="fc-obs" type="text" maxlength="120" style="width:100%;padding:6px 8px;background:#1e293b;border:1px solid #475569;border-radius:5px;color:#fff;font-size:12px;box-sizing:border-box;">
        </div>
        <div style="display:flex;justify-content:flex-end;gap:10px;margin-top:16px;border-top:1px solid #1e293b;padding-top:12px;">
          <button id="fc-btn-cancelar" style="padding:8px 14px;background:#334155;color:#fff;border:none;border-radius:5px;cursor:pointer;font-size:12px;">[ESC] Cancelar</button>
          <button id="fc-btn-confirmar" style="padding:8px 16px;background:#dc2626;color:#fff;border:none;border-radius:5px;cursor:pointer;font-weight:bold;font-size:12px;">[ENTER] Confirmar Fechamento</button>
        </div>
      </div>
    </div>`;

    document.body.insertAdjacentHTML("beforeend", html);
    const modal = document.getElementById("modal-fechamento-cego");
    const inputs = Array.from(modal.querySelectorAll(".fc-moeda"));
    const parseMoeda = (v) => parseFloat((v || "0").replace(/\./g, "").replace(",", ".")) || 0;

    inputs.forEach((inp, idx) => {
      inp.addEventListener("input", (e) => {
        const dig = e.target.value.replace(/\D/g, "");
        e.target.value = (parseInt(dig || "0", 10) / 100).toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
      });
      inp.addEventListener("keydown", (e) => {
        if (e.key === "Enter") {
          e.preventDefault();
          if (idx + 1 < inputs.length) {
            inputs[idx + 1].focus();
            inputs[idx + 1].select();
          } else {
            document.getElementById("fc-btn-confirmar").click();
          }
        }
      });
    });

    const fecharModal = () => {
      estadoPDV.modalAtivo = false;
      modal.remove();
      focarEAN();
      resolve();
    };

    const onEsc = (e) => {
      if (e.key === "Escape") {
        window.removeEventListener("keydown", onEsc, true);
        fecharModal();
      }
    };
    window.addEventListener("keydown", onEsc, true);

    document.getElementById("fc-btn-x").onclick = fecharModal;
    document.getElementById("fc-btn-cancelar").onclick = fecharModal;

    document.getElementById("fc-btn-confirmar").onclick = async () => {
      if (!confirm("Confirma o encerramento definitivo deste turno de caixa?")) return;
      const operador = getOperador();
      const terminal = getTerminal();

      try {
        const resp = await fetch(`${getApiBaseUrl()}/caixa/turno/fechar-cego`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            numero_caixa: numCaixa,
            usuario_id: operador?.id_usuario || null,
            operador_nome: operador?.usua_nome || "OPERADOR",
            serie: terminal?.serie || "1",
            valor_dinheiro: parseMoeda(document.getElementById("fc-dinheiro").value),
            valor_fiado: parseMoeda(document.getElementById("fc-fiado").value),
            valor_maquininha: parseMoeda(document.getElementById("fc-maquininha").value),
            valor_cheque: parseMoeda(document.getElementById("fc-cheque").value),
            valor_pix: parseMoeda(document.getElementById("fc-pix").value),
            valor_outros: parseMoeda(document.getElementById("fc-outros").value),
            observacao_extra: document.getElementById("fc-obs").value.trim() || null
          })
        });
        const res = await resp.json();
        if (!resp.ok) throw new Error(res.detail || "Falha ao fechar caixa.");

        caixaEstaAberto = false;
        await sincronizarBotaoStatusCaixa();
        imprimirComprovanteFechamentoNaBobina(res);
        window.removeEventListener("keydown", onEsc, true);
        fecharModal();
      } catch (err) {
        alert("Erro no Fechamento de Caixa: " + err.message);
      }
    };

    inputs[0].focus();
    inputs[0].select();
  });
}
function imprimirComprovanteFechamentoNaBobina(r) {
  const bobina = document.getElementById("bobina-cupom");
  if (!bobina) return;
  const d = r.detalhe_cego;
  bobina.innerText =
    "================================================\n" +
    "         COMPROVANTE DE FECHAMENTO DE CAIXA     \n" +
    "================================================\n" +
    `Caixa     : ${String(r.numero_caixa).padStart(2, "0")}\n` +
    `Operador  : ${r.operador}\n` +
    `Abertura  : ${r.data_abertura}\n` +
    `Fechamento: ${r.data_fechamento}\n` +
    "------------------------------------------------\n" +
    "VALORES INFORMADOS PELO OPERADOR:\n" +
    `  Dinheiro Gaveta    : R$ ${formatarMoeda(d.dinheiro).padStart(18, " ")}\n` +
    `  Fiado / Caderneta  : R$ ${formatarMoeda(d.fiado).padStart(18, " ")}\n` +
    `  Maquininha Cartão  : R$ ${formatarMoeda(d.maquininha).padStart(18, " ")}\n` +
    `  Cheques            : R$ ${formatarMoeda(d.cheque).padStart(18, " ")}\n` +
    `  PIX                : R$ ${formatarMoeda(d.pix).padStart(18, " ")}\n` +
    `  Outros             : R$ ${formatarMoeda(d.outros).padStart(18, " ")}\n` +
    "------------------------------------------------\n" +
    `TOTAL INFORMADO      : R$ ${formatarMoeda(r.total_informado).padStart(18, " ")}\n` +
    `TOTAL ESPERADO SIST. : R$ ${formatarMoeda(r.total_esperado).padStart(18, " ")}\n` +
    `DIFERENÇA APURADA    : R$ ${formatarMoeda(r.diferenca).padStart(18, " ")}\n` +
    "================================================\n";
    imprimirCupomFechamentoTermico(r);
}
export function imprimirCupomFechamentoTermico(r) {
  const d = r.detalhe_cego || {};
  const textoCupom =
    "================================================\n" +
    "       COMPROVANTE DE FECHAMENTO DE CAIXA       \n" +
    "               (CONFERENCIA CEGA)               \n" +
    "================================================\n" +
    `Caixa      : ${String(r.numero_caixa).padStart(2, "0")}\n` +
    `Operador   : ${r.operador}\n` +
    `Abertura   : ${r.data_abertura}\n` +
    `Fechamento : ${r.data_fechamento}\n` +
    "------------------------------------------------\n" +
    "VALORES CONTADOS PELO OPERADOR:\n" +
    `  Dinheiro Gaveta   : R$ ${formatarMoeda(d.dinheiro || 0).padStart(18, " ")}\n` +
    `  Fiado / Caderneta : R$ ${formatarMoeda(d.fiado || 0).padStart(18, " ")}\n` +
    `  Maquininha Cartao : R$ ${formatarMoeda(d.maquininha || 0).padStart(18, " ")}\n` +
    `  Cheques           : R$ ${formatarMoeda(d.cheque || 0).padStart(18, " ")}\n` +
    `  PIX               : R$ ${formatarMoeda(d.pix || 0).padStart(18, " ")}\n` +
    `  Outros            : R$ ${formatarMoeda(d.outros || 0).padStart(18, " ")}\n` +
    "------------------------------------------------\n" +
    `Fundo Abertura      : R$ ${formatarMoeda(r.valor_abertura || 0).padStart(18, " ")}\n` +
    `(+) Suprimentos     : R$ ${formatarMoeda(r.valor_suprimento || 0).padStart(18, " ")}\n` +
    `(-) Sangrias        : R$ ${formatarMoeda(r.valor_sangria || 0).padStart(18, " ")}\n` +
    `(+) Vendas Sistema  : R$ ${formatarMoeda(r.total_vendas_sistema ?? r.valor_vendas ?? 0).padStart(18, " ")}\n` +
    "------------------------------------------------\n" +
    `TOTAL INFORMADO     : R$ ${formatarMoeda(r.total_informado ?? r.valor_fechamento ?? 0).padStart(18, " ")}\n` +
    `TOTAL ESPERADO      : R$ ${formatarMoeda(r.total_esperado ?? r.valor_esperado ?? 0).padStart(18, " ")}\n` +
    `DIFERENCA APURADA   : R$ ${formatarMoeda(r.diferenca || 0).padStart(18, " ")}\n` +
    "================================================\n\n" +
    "Ass. Operador : ________________________________\n\n" +
    "Ass. Gerente  : ________________________________\n" +
    "================================================\n";

  const win = window.open("", "_blank", "width=380,height=640");
  if (!win) return;
  win.document.write(`
    <html>
      <head>
        <title>Fechamento Caixa ${String(r.numero_caixa).padStart(2, "0")}</title>
        <style>
          @page { margin: 4mm; size: 80mm auto; }
          body { font-family: 'Courier New', monospace; font-size: 11px; margin: 0; color: #000; }
          pre { white-space: pre-wrap; margin: 0; line-height: 1.35; }
        </style>
      </head>
      <body onload="window.print(); setTimeout(() => window.close(), 400);">
        <pre>${textoCupom}</pre>
      </body>
    </html>
  `);
  win.document.close();
}

export async function executarSuprimento() {
  toggleMenuAuxiliar(false);
  const autorizador = await verificarPermissaoGerente();
  if (!autorizador) return;

  const valStr = await pedirDadoModal({
    titulo: "SUPRIMENTO DE CAIXA [F1]",
    label: "Informe o valor do suprimento (R$):",
    valorInicial: "0,00",
    tipo: "moeda"
  });
  if (valStr === null) return;

  const valor = parseFloat(valStr.replace(/\./g, "").replace(",", "."));
  if (isNaN(valor) || valor <= 0) return alert("Valor inválido para suprimento!");

  try {
    const res = await pdvAPI.registrarSuprimento({
      terminal_id: getTerminal().codigo,
      operador: getOperador().usua_nome,
      gerente_autorizador: autorizador,
      valor
    });
    alert(`Suprimento de R$ ${formatarMoeda(valor)} registrado com sucesso! (ID: ${res.id})`);
  } catch (e) {
    alert("Falha no Suprimento: " + e.message);
  } finally {
    focarEAN();
  }
}

export async function executarSangria() {
  toggleMenuAuxiliar(false);
  const autorizador = await verificarPermissaoGerente();
  if (!autorizador) return;

  const valStr = await pedirDadoModal({
    titulo: "SANGRIA DE CAIXA [F2]",
    label: "Informe o valor da sangria (R$):",
    valorInicial: "0,00",
    tipo: "moeda"
  });
  if (valStr === null) return;

  const valor = parseFloat(valStr.replace(/\./g, "").replace(",", "."));
  if (isNaN(valor) || valor <= 0) return alert("Valor inválido para sangria!");

  try {
    const res = await pdvAPI.registrarSangria({
      terminal_id: getTerminal().codigo,
      operador: getOperador().usua_nome,
      gerente_autorizador: autorizador,
      valor
    });
    alert(`Sangria de R$ ${formatarMoeda(valor)} registrada com sucesso! (ID: ${res.id})`);
  } catch (e) {
    alert("Falha na Sangria: " + e.message);
  } finally {
    focarEAN();
  }
}

export async function emitirLeituraX() {
  toggleMenuAuxiliar(false);
  const terminal = getTerminal();
  try {
    const dados = await pdvAPI.emitirLeituraX(terminal.codigo, terminal.serie);
    imprimirLeituraXNaBobina(dados, getOperador().usua_nome, terminal.serie);
  } catch (e) {
    alert("Falha ao emitir Leitura X: " + e.message);
  } finally {
    focarEAN();
  }
}
export function atualizarBadgeNaturezaPDV() {
  const nat = NATUREZAS_PDV[estadoPDV.naturezaCodigo] || NATUREZAS_PDV["VENDA"];
  let badge = document.getElementById("lbl-natureza-operacao");

  if (!badge) {
    const lblDoc = document.getElementById("lbl-doc-cliente");
    if (lblDoc && lblDoc.parentElement) {
      badge = document.createElement("div");
      badge.id = "lbl-natureza-operacao";
      badge.style.cssText = "font-size:11px;font-weight:bold;padding:3px 8px;border-radius:4px;margin-top:4px;display:inline-block;background:#0f172a;border:1px solid #334155;";
      lblDoc.parentElement.appendChild(badge);
    }
  }

  if (badge) {
    badge.innerText = `Operação: ${nat.label}`;
    badge.style.color = nat.cor;
    badge.style.borderColor = estadoPDV.naturezaCodigo === "VENDA" ? "#334155" : nat.cor;
  }
}

export async function enquadrarBalcaoLC214() {
  toggleMenuAuxiliar(false);

  const modo = await pedirDadoModal({
    titulo: "OPERAÇÕES DE BALCÃO — LC 214/2025 [F8]",
    label: "1 = Marcar Item como Bonificação na Venda (Art. 5º) | 2 = Venda Funcionário/Sócio (Art. 5º) | 0 = Venda Normal",
    valorInicial: "1",
    tipo: "inteiro",
    dica: "Bipe todos os itens normalmente primeiro e use a opção 1 para marcar o item brinde."
  });

  if (modo === null) return focarEAN();
  const op = String(modo).trim();

  // Opção 1: Marcar/Desmarcar item específico da bobina como Bonificação (estilo Cancelar Item [F5])
  if (op === "1") {
    if (estadoPDV.carrinho.length === 0) {
      alert("Bipe pelo menos um item na venda antes de marcar bonificação!");
      return focarEAN();
    }

    const numStr = await pedirDadoModal({
      titulo: "ITEM BONIFICADO NA VENDA (ART. 5º)",
      label: "Digite o número do ITEM na bobina (ex: 1 ou 002):",
      tipo: "inteiro",
      dica: `Itens lançados: 1 até ${estadoPDV.carrinho.length}`
    });
    if (!numStr) return focarEAN();

    const idx = parseInt(numStr, 10) - 1;
    if (isNaN(idx) || idx < 0 || idx >= estadoPDV.carrinho.length) {
      alert("Número de item inválido.");
      return focarEAN();
    }

    const aut = await verificarPermissaoGerente();
    if (!aut) return focarEAN();

    const jaEraBonif = Boolean(estadoPDV.carrinho[idx].eh_bonificacao);
    estadoPDV.carrinho[idx].eh_bonificacao = !jaEraBonif;
    await sincronizarCupom();
    return focarEAN();
  }

  // Opção 2: Alternar nota para Venda Funcionário / Sócio (Base de cálculo pelo preço de mercado)
  if (op === "2") {
    const aut = await verificarPermissaoGerente();
    if (!aut) return focarEAN();

    estadoPDV.naturezaCodigo = "VENDA_FUNC";
    atualizarBadgeNaturezaPDV();
    if (estadoPDV.carrinho.length > 0) await sincronizarCupom();
    return focarEAN();
  }

  // Opção 0: Restaurar para Venda Normal
  if (op === "0") {
    estadoPDV.naturezaCodigo = "VENDA";
    atualizarBadgeNaturezaPDV();
    if (estadoPDV.carrinho.length > 0) await sincronizarCupom();
    return focarEAN();
  }

  alert("Opção inválida! Digite 0, 1 ou 2.");
  return focarEAN();
}

export async function enquadrarItemOuOperacao() {
  toggleMenuAuxiliar(false);

  const modo = await pedirDadoModal({
    titulo: "ENQUADRAMENTO FISCAL LC 214/2025 [F8]",
    label: "1 = Marcar Item da Bobina (Bônus / Amostra / Doação) | 2 = Tipo da Nota Inteira (Func. / Transf.)",
    valorInicial: "1",
    tipo: "inteiro",
    dica: "Bipe os itens normalmente no caixa e use a opção 1 para enquadrar o número do item."
  });

  if (modo === null) return focarEAN();

  // MODO 1: Enquadrar um item específico já bipado (estilo Cancelar Item [F5])
  if (String(modo).trim() === "1") {
    if (estadoPDV.carrinho.length === 0) {
      alert("Bipe pelo menos um item na venda antes de enquadrar!");
      return focarEAN();
    }

    const numStr = await pedirDadoModal({
      titulo: "SELECIONAR ITEM DA BOBINA",
      label: "Digite o número do ITEM (ex: 1 ou 001):",
      tipo: "inteiro",
      dica: `Itens lançados: 1 até ${estadoPDV.carrinho.length}`
    });
    if (!numStr) return focarEAN();

    const idx = parseInt(numStr, 10) - 1;
    if (isNaN(idx) || idx < 0 || idx >= estadoPDV.carrinho.length) {
      alert("Número de item inválido.");
      return focarEAN();
    }

    const tipoItem = await pedirDadoModal({
      titulo: `ENQUADRAR ITEM [ ${String(idx + 1).padStart(3, "0")} ]`,
      label: "1 = Bonificação na Venda (Art. 5º) | 2 = Amostra Grátis (Art. 6º) | 3 = Doação (Art. 5º) | 0 = Normal",
      valorInicial: "1",
      tipo: "inteiro"
    });
    if (tipoItem === null) return focarEAN();

    const aut = await verificarPermissaoGerente();
    if (!aut) return focarEAN();

    const mapaItem = {
      "0": "NORMAL",
      "1": "BONIFICACAO",
      "2": "AMOSTRA",
      "3": "DOACAO"
    };
    const escolhaItem = mapaItem[String(tipoItem).trim()];
    if (!escolhaItem) {
      alert("Opção inválida!");
      return focarEAN();
    }

    estadoPDV.carrinho[idx].tipo_enquadramento = escolhaItem;
    estadoPDV.carrinho[idx].eh_bonificacao = (escolhaItem !== "NORMAL");

    await sincronizarCupom();
    return focarEAN();
  }

  // MODO 2: Alterar a natureza da nota inteira (Venda Funcionário ou Transferência)
  if (String(modo).trim() === "2") {
    const tipoNota = await pedirDadoModal({
      titulo: "NATUREZA DA NOTA INTEIRA — LC 214/2025",
      label: "1 = Venda Normal | 2 = Venda Funcionário/Sócio (Art. 5º) | 3 = Transferência entre Lojas (Art. 6º)",
      valorInicial: "1",
      tipo: "inteiro"
    });
    if (tipoNota === null) return focarEAN();

    const mapaNota = { "1": "VENDA", "2": "VENDA_FUNC", "3": "TRANSF" };
    const novaNat = mapaNota[String(tipoNota).trim()];
    if (!novaNat) {
      alert("Opção inválida!");
      return focarEAN();
    }

    if (novaNat !== "VENDA") {
      const aut = await verificarPermissaoGerente();
      if (!aut) return focarEAN();
    }

    estadoPDV.naturezaCodigo = novaNat;
    atualizarBadgeNaturezaPDV();
    if (estadoPDV.carrinho.length > 0) await sincronizarCupom();
    return focarEAN();
  }
}

export async function selecionarNaturezaOperacao() {
  toggleMenuAuxiliar(false);

  const escolha = await pedirDadoModal({
    titulo: "NATUREZA DA OPERAÇÃO — LC 214/2025 [F8]",
    label: "Escolha o tipo: 1=Venda Normal | 2=Venda Funcionário/Sócio | 3=Transferência | 4=Amostra/Doação",
    valorInicial: "1",
    tipo: "inteiro",
    dica: "Use * antes do EAN no caixa para lançar item bonificado na mesma venda (Art. 5º)."
  });

  if (escolha === null) return focarEAN();

  const mapa = {
    "1": "VENDA",
    "2": "VENDA_FUNC",
    "3": "TRANSF",
    "4": "AMOSTRA"
  };

  const novoCodigo = mapa[String(escolha).trim()];
  if (!novoCodigo) {
    alert("Opção inválida! Digite 1, 2, 3 ou 4.");
    return focarEAN();
  }

  // Exige senha de supervisor se não for Venda Normal
  if (novoCodigo !== "VENDA") {
    const aut = await verificarPermissaoGerente();
    if (!aut) return focarEAN();
  }

  estadoPDV.naturezaCodigo = novoCodigo;
  atualizarBadgeNaturezaPDV();

  if (estadoPDV.carrinho.length > 0) {
    await sincronizarCupom();
  }
  focarEAN();
}
