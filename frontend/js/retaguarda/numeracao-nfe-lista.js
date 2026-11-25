// ==========================================================================
// RETAGUARDA/NUMERACAO-NFE-LISTA.JS - Listagem e Ações do Grid
// ==========================================================================
import { getApiNumeracao, toggleContingenciaCampos } from "./numeracao-nfe.js";

export async function carregarListaNumeracao() {
  const tbody = document.getElementById("tbody-numeracao-nfe");
  if (!tbody) return;

  try {
    const resp = await fetch(getApiNumeracao());
    const lista = await resp.json();
    if (!resp.ok) throw new Error(lista.detail || "Erro ao carregar séries.");

    if (!lista.length) {
      tbody.innerHTML = `<tr><td colspan="8" style="text-align:center; padding:20px; color:#666;">Nenhuma série cadastrada para este emitente.</td></tr>`;
      return;
    }

    tbody.innerHTML = lista.map((r) => {
      const ambBadge = r.tpamb === "1"
        ? `<span style="color:#16a34a; font-weight:bold;">1 - PRODUÇÃO</span>`
        : `<span style="color:#d97706; font-weight:bold;">2 - HOMOLOG.</span>`;
      const contBadge = r.em_contingencia === 1
        ? `<span style="background:#fee2e2; color:#991b1b; padding:2px 6px; border-radius:3px; font-weight:bold;">OFFLINE</span>`
        : `<span style="color:#475569;">Normal</span>`;

      const itemJson = encodeURIComponent(JSON.stringify(r));
      return `
        <tr>
          <td><b>${r.terminal_id}</b></td>
          <td style="text-align:center;">${r.modelo === "65" ? "65 (NFC-e)" : "55 (NF-e)"}</td>
          <td style="text-align:center;"><b>${r.serie}</b></td>
          <td style="text-align:center;">${ambBadge}</td>
          <td style="text-align:right;">${r.ultimo_nnf}</td>
          <td style="text-align:right; color:#000080; font-weight:bold;">${r.proxima_nota}</td>
          <td style="text-align:center;">${contBadge}</td>
          <td style="text-align:center; white-space:nowrap;">
            <button onclick="window.retNumeracaoNFe.editar('${itemJson}')" class="btn-pdv" style="padding:2px 6px;">Editar</button>
            <button onclick="window.retNumeracaoNFe.excluir('${r.id}', '${r.serie}')" class="btn-pdv" style="padding:2px 6px; color:#cc0000;">Excluir</button>
          </td>
        </tr>
      `;
    }).join("");
  } catch (e) {
    tbody.innerHTML = `<tr><td colspan="8" style="text-align:center; padding:16px; color:#cc0000;">${e.message}</td></tr>`;
  }
}

export function editarNumeracaoNFe(itemEncoded) {
  const r = JSON.parse(decodeURIComponent(itemEncoded));
  document.getElementById("num-terminal").value = r.terminal_id || "";
  document.getElementById("num-modelo").value = r.modelo || "65";
  document.getElementById("num-serie").value = r.serie || "1";
  document.getElementById("num-ultimo").value = r.ultimo_nnf ?? 0;
  document.getElementById("num-tpamb").value = r.tpamb || "2";
  document.getElementById("num-contingencia").value = String(r.em_contingencia ?? 0);
  document.getElementById("num-dh-contingencia").value = r.dh_inicio_contingencia || "";
  document.getElementById("num-just-contingencia").value = r.justificativa_contingencia || "";
  toggleContingenciaCampos();
}

export async function excluirNumeracaoNFe(id, serie) {
  if (!confirm(`Excluir a configuração da Série ${serie}?`)) return;
  try {
    const resp = await fetch(`${getApiNumeracao()}/${id}`, { method: "DELETE" });
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.detail || "Erro ao excluir.");
    await carregarListaNumeracao();
  } catch (e) {
    alert("Erro: " + e.message);
  }
}
