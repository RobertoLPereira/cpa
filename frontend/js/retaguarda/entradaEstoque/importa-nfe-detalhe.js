// ==========================================================================
// RETAGUARDA/IMPORTA-NFE-DETALHE.JS - Modal de Detalhes e Ajuste de Fator
// ==========================================================================
import { formatarMoeda } from "../../state.js";

function getApiEntradas() {
  const base = typeof API_URL !== "undefined" ? API_URL : "http://localhost:8000/api/v1";
  return `${base}/retaguarda/estoque/entradas-nfe`;
}

export async function abrirDetalheEntradaNFe(entradaId) {
  let modal = document.getElementById("modal-detalhe-nfe-entrada");
  if (!modal) {
    modal = document.createElement("div");
    modal.id = "modal-detalhe-nfe-entrada";
    modal.style.cssText = "position:fixed; inset:0; background:rgba(0,0,0,0.75); z-index:9999; display:flex; align-items:center; justify-content:center; padding:16px;";
    document.body.appendChild(modal);
  }

  modal.style.display = "flex";
  modal.innerHTML = `<div style="background:#fff; padding:24px; border-radius:6px; font-weight:bold;">Carregando detalhes da NF-e...</div>`;

  try {
    const [respNota, respDePara] = await Promise.all([
      fetch(`${getApiEntradas()}/${entradaId}`),
      fetch(`${getApiEntradas()}/de-para/listar?limit=500`),
    ]);
    const dados = await respNota.json();
    const listaDePara = respDePara.ok ? await respDePara.json() : [];
    if (!respNota.ok) throw new Error(dados.detail || "Erro ao carregar detalhes.");

    const { nota, fornecedor, itens, duplicatas } = dados;
    const mapaDePara = {};
    listaDePara
      .filter((dp) => dp.fornecedor_id === fornecedor.id)
      .forEach((dp) => { mapaDePara[dp.cprod_fornecedor] = dp.id; });

    const htmlDuplicatas = duplicatas.length
      ? duplicatas.map((d) => `<span style="background:#e2e8f0; padding:3px 8px; border-radius:4px; font-size:11px;">Parc. <b>${d.ndup}</b> • Venc: ${d.dvenc} • <b>R$ ${formatarMoeda(d.vdup)}</b></span>`).join(" ")
      : `<span style="font-size:11px; color:#64748b;">Sem duplicatas/parcelas informadas no XML.</span>`;

    modal.innerHTML = `
      <div style="background:#f8fafc; border:2px solid #0284c7; border-radius:8px; width:100%; max-width:1050px; max-height:90vh; display:flex; flex-direction:column; box-shadow:0 20px 40px rgba(0,0,0,0.8);">
        <div style="padding:12px 16px; background:#0f172a; color:#f8fafc; display:flex; justify-content:space-between; align-items:center;">
          <div>
            <strong style="color:#38bdf8; font-size:14px;">NF-e Nº ${nota.nnf} (Série ${nota.serie}) &mdash; ${fornecedor.xnome}</strong>
            <div style="font-size:11px; color:#94a3b8;">Chave: ${nota.chnfe} | Protocolo SEFAZ: ${nota.nprot || "N/A"}</div>
          </div>
          <button onclick="document.getElementById('modal-detalhe-nfe-entrada').style.display='none'"
                  style="background:#ef4444; color:#fff; border:none; border-radius:4px; padding:5px 12px; cursor:pointer; font-weight:bold;">✕ Fechar</button>
        </div>

        <div style="padding:12px 16px; overflow-y:auto; flex:1;">
          <!-- Resumo de Totais -->
          <div style="display:grid; grid-template-columns:repeat(6, 1fr); gap:8px; margin-bottom:10px; font-size:11px;">
            <div class="bevel-panel" style="padding:6px; background:#fff;">Produtos: <b>R$ ${formatarMoeda(nota.vprod)}</b></div>
            <div class="bevel-panel" style="padding:6px; background:#fff;">Frete: <b>R$ ${formatarMoeda(nota.vfrete)}</b></div>
            <div class="bevel-panel" style="padding:6px; background:#fff;">IPI / ST: <b>R$ ${formatarMoeda(Number(nota.vipi) + Number(nota.vst))}</b></div>
            <div class="bevel-panel" style="padding:6px; background:#fff;">Desconto: <b>R$ ${formatarMoeda(nota.vdesc)}</b></div>
            <div class="bevel-panel" style="padding:6px; background:#fff;">Outras Desp.: <b>R$ ${formatarMoeda(nota.voutro)}</b></div>
            <div class="bevel-panel" style="padding:6px; background:#dcfce7; color:#166534;">Total NF: <b>R$ ${formatarMoeda(nota.vnf)}</b></div>
          </div>

          <div style="margin-bottom:10px; display:flex; gap:6px; flex-wrap:wrap; align-items:center;">
            <strong style="font-size:11px; color:#334155;">Financeiro:</strong> ${htmlDuplicatas}
          </div>

          <!-- Tabela de Itens e Fator de Conversão -->
          <div style="border:1px solid #94a3b8; background:#fff; overflow-x:auto;">
            <table class="tabela-produtos" style="font-size:11px;">
              <thead>
                <tr>
                  <th>#</th>
                  <th>Cód. Forn</th>
                  <th>Descrição na Nota</th>
                  <th>NCM / CFOP</th>
                  <th style="text-align:right;">Compra (XML)</th>
                  <th style="text-align:center; width:130px;">Fator Conv.</th>
                  <th style="text-align:right;">Entrou Estoque</th>
                  <th style="text-align:right;">Custo Efetivo Un.</th>
                </tr>
              </thead>
              <tbody>
                ${itens.map((it) => {
                  const pfId = mapaDePara[it.cprod_forn];
                  const btnFator = pfId && nota.status_entrada !== "CANCELADA"
                    ? `<button onclick="window.retImportaNFeCompra.ajustarFator('${pfId}', '${nota.id}', ${it.fator_conversao}, '${it.xprod_forn.replace(/'/g, "")}')"
                               class="btn-pdv" style="padding:1px 6px; font-size:11px; background:#ffff99;" title="Alterar fator e recalcular estoque">
                         <b>${Number(it.fator_conversao)}</b> ✎
                       </button>`
                    : `<b>${Number(it.fator_conversao)}</b>`;

                  return `
                    <tr>
                      <td>${it.nitem}</td>
                      <td>${it.cprod_forn}</td>
                      <td>${it.xprod_forn}</td>
                      <td>${it.ncm} / ${it.cfop_nota}</td>
                      <td style="text-align:right;">${Number(it.qcom)} ${it.ucom}</td>
                      <td style="text-align:center;">${btnFator}</td>
                      <td style="text-align:right; color:#16a34a; font-weight:bold;">+${Number(it.qtd_estoque_entrada)}</td>
                      <td style="text-align:right; font-weight:bold;">R$ ${Number(it.custo_unitario_efetivo).toFixed(4)}</td>
                    </tr>
                  `;
                }).join("")}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    `;
  } catch (e) {
    modal.innerHTML = `<div style="background:#fff; padding:20px; color:#cc0000;">Erro: ${e.message}</div>`;
  }
}

export async function ajustarFatorItemEntrada(pfId, entradaId, fatorAtual, nomeProduto) {
  const novoVal = prompt(
    `Informe o novo Fator de Conversão para:\n"${nomeProduto}"\n\n(Ex: se 1 caixa vem com 12 unidades, digite 12)\nO estoque desta nota será recalculado automaticamente:`,
    String(fatorAtual)
  );
  if (!novoVal) return;

  const fatorNum = parseFloat(novoVal.replace(",", "."));
  if (isNaN(fatorNum) || fatorNum <= 0) {
    return alert("Fator de conversão inválido.");
  }

  try {
    const resp = await fetch(`${getApiEntradas()}/de-para/${pfId}/fator`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        fator_conversao: fatorNum,
        recalcular_entrada_id: entradaId,
      }),
    });
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.detail || "Falha ao atualizar fator.");

    alert(`${data.mensagem}\nAjuste aplicado no estoque: ${data.ajuste_estoque_aplicado > 0 ? "+" : ""}${data.ajuste_estoque_aplicado}`);
    await abrirDetalheEntradaNFe(entradaId);
  } catch (e) {
    alert("Erro: " + e.message);
  }
}

// Anexa o helper de ajuste no namespace global já existente
setTimeout(() => {
  if (window.retImportaNFeCompra) {
    window.retImportaNFeCompra.ajustarFator = ajustarFatorItemEntrada;
  }
}, 0);
