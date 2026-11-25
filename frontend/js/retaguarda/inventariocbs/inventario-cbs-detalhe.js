// ==========================================================================
// RETAGUARDA/INVENTARIO_CBS/INVENTARIO-CBS-DETALHE.JS - Memória de Cálculo
// ==========================================================================
import { formatarMoeda } from "../../state.js";
import { carregarListaInventarioCbs, getApiInventarioCbs } from "./inventario-cbs.js";

export async function abrirDetalheInventarioCbs(invId) {
  const host = document.getElementById("modal-inventario-cbs-container");
  if (!host) return;

  try {
    const resp = await fetch(`${getApiInventarioCbs()}/${invId}`);
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.detail || "Erro ao carregar itens.");

    const inv = data.inventario;
    const bloqueado = inv.status === "FECHADO_DEFINITIVO";

    const linhas = data.itens.map((it) => {
      const statusEl = it.elegivel_credito === 1
        ? `<span style="color:#16a34a; font-weight:bold;">F150 Cód.${it.codigo_tabela_f150} (${Number(it.aliquota_credito)}%)</span>`
        : `<span style="color:#dc2626;" title="${it.motivo_exclusao || ""}">Excluído: ${it.motivo_exclusao || "-"}</span>`;

      const chavesCurtas = it.chaves_nfe_lastro
        ? `<span title="${it.chaves_nfe_lastro}" style="font-family:monospace; font-size:10px;">${it.chaves_nfe_lastro.slice(0, 22)}...</span>`
        : `<span style="color:#dc2626;">Sem NF</span>`;

      const btnEdit = bloqueado
        ? "-"
        : `<button onclick="window.retInventarioCbs.editarItem('${invId}', '${it.id}', ${it.qtd_contada}, ${it.elegivel_credito})" class="btn-pdv" style="padding:1px 6px; background:#fef08a;">✎</button>`;

      return `
        <tr>
          <td><b>${it.cprod}</b></td>
          <td>${it.xprod}</td>
          <td style="text-align:center;">${it.ncm}</td>
          <td style="text-align:right;">${Number(it.qtd_sistema).toFixed(2)}</td>
          <td style="text-align:right; font-weight:bold;">${Number(it.qtd_contada).toFixed(2)}</td>
          <td style="text-align:right;">${formatarMoeda(it.custo_total)}</td>
          <td>${statusEl}</td>
          <td style="text-align:right; font-weight:bold; color:#000080;">${formatarMoeda(it.valor_credito_cbs)}</td>
          <td>${chavesCurtas}</td>
          <td style="text-align:center;">${btnEdit}</td>
        </tr>
      `;
    }).join("");

    host.innerHTML = `
      <div style="position:fixed; inset:0; background:rgba(0,0,0,0.65); z-index:9999; display:flex; align-items:center; justify-content:center;">
        <div class="bevel-panel" style="width:94%; max-width:1180px; max-height:88vh; background:#fff; padding:14px; display:flex; flex-direction:column;">
          <div style="display:flex; justify-content:space-between; align-items:center; border-bottom:1px solid #cbd5e1; padding-bottom:8px; margin-bottom:10px;">
            <div>
              <strong style="font-size:14px; color:var(--cor-secundaria);">${inv.descricao}</strong>
              <span style="font-size:12px; margin-left:10px;">Base Elegível: <b>R$ ${formatarMoeda(inv.valor_base_elegivel)}</b> | Crédito CBS: <b style="color:#000080;">R$ ${formatarMoeda(inv.valor_credito_cbs)}</b> | Parcela 1/12: <b style="color:#16a34a;">R$ ${formatarMoeda(inv.parcela_mensal_12x)}</b></span>
            </div>
            <button onclick="document.getElementById('modal-inventario-cbs-container').innerHTML=''" class="btn-pdv" style="color:#cc0000; font-weight:bold;">✖ Fechar</button>
          </div>
          <div style="overflow-y:auto; border:1px solid #94a3b8; flex:1;">
            <table class="tabela-produtos" style="font-size:11px;">
              <thead>
                <tr>
                  <th>Cód.</th><th>Produto</th><th>NCM</th><th style="text-align:right;">Sist.</th>
                  <th style="text-align:right;">Contada</th><th style="text-align:right;">Custo Total</th>
                  <th>Classificação F150</th><th style="text-align:right;">Crédito CBS</th><th>Lastro NF-e</th><th>Edit</th>
                </tr>
              </thead>
              <tbody>${linhas}</tbody>
            </table>
          </div>
        </div>
      </div>
    `;
  } catch (e) {
    alert("Erro: " + e.message);
  }
}

export async function editarItemInventarioCbs(invId, itemId, qtdAtual, elegivelAtual) {
  const novaQtd = prompt("Informe a Quantidade Contada fisicamente em 31/12/2026:", String(qtdAtual));
  if (novaQtd === null) return;
  const qtdNum = parseFloat(novaQtd.replace(",", "."));
  if (isNaN(qtdNum) || qtdNum < 0) return alert("Quantidade inválida.");

  const manterElegivel = confirm("Este item é ELEGÍVEL ao crédito presumido de CBS?\n\n[OK] = SIM (Elegível)\n[Cancelar] = NÃO (Excluir do crédito)") ? 1 : 0;
  const motivo = manterElegivel === 0 ? (prompt("Motivo da exclusão (ex: Mercadoria de terceiros, Uso/consumo):", "Excluído na conferência") || "Excluído") : null;

  try {
    const resp = await fetch(`${getApiInventarioCbs()}/itens/${itemId}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ qtd_contada: qtdNum, elegivel_credito: manterElegivel, motivo_exclusao: motivo }),
    });
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.detail || "Falha ao atualizar item.");
    await abrirDetalheInventarioCbs(invId);
    await carregarListaInventarioCbs();
  } catch (e) {
    alert("Erro: " + e.message);
  }
}

export function baixarCsvInventarioCbs(invId) {
  window.open(`${getApiInventarioCbs()}/${invId}/exportar-csv`, "_blank");
}

export async function fecharInventarioDefinitivo(invId) {
  if (!confirm("CONGELAR DEFINITIVAMENTE este inventário?\n\nApós o fechamento, as quantidades e créditos ficam bloqueados para guarda legal de 5 anos (Decreto 13.194/2026).")) return;
  try {
    const resp = await fetch(`${getApiInventarioCbs()}/${invId}/fechar`, { method: "POST" });
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.detail || "Erro ao fechar inventário.");
    alert(data.mensagem);
    await carregarListaInventarioCbs();
  } catch (e) {
    alert("Erro: " + e.message);
  }
}
export async function excluirPreviaInventarioCbs(invId) {
  if (!confirm("Excluir esta prévia de inventário em contagem?")) return;
  try {
    const resp = await fetch(`${getApiInventarioCbs()}/${invId}`, { method: "DELETE" });
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.detail || "Erro ao excluir prévia.");
    await carregarListaInventarioCbs();
  } catch (e) {
    alert("Erro: " + e.message);
  }
}

setTimeout(() => {
  if (window.retInventarioCbs) {
    window.retInventarioCbs.editarItem = editarItemInventarioCbs;
    window.retInventarioCbs.excluir = excluirPreviaInventarioCbs;
  }
}, 0);
