// ==========================================================================
// RETAGUARDA/SPED_FISCAL/SPED-FISCAL.JS - Gerador SPED EFD-ICMS & Contribuições
// ==========================================================================

function getApiSped() {
  const base = window.API_URL || "http://localhost:8000/api/v1";
  return `${base}/retaguarda/sped-fiscal`;
}

export async function abrirSpedFiscal() {
  const container = document.getElementById("view-modulo-retaguarda");
  if (!container) return;

  const hoje = new Date();
  const anoAtual = hoje.getFullYear();
  const mesAtual = String(hoje.getMonth() + 1).padStart(2, "0");

  // Busca inventários CBS fechados/salvos para permitir vincular ao Bloco H ou F150
  let opcoesInv = `<option value="">-- Não incluir Inventário neste arquivo --</option>`;
  try {
    const base = window.API_URL || "http://localhost:8000/api/v1";
    const resp = await fetch(`${base}/retaguarda/inventario-cbs`);
    if (resp.ok) {
      const invs = await resp.json();
      opcoesInv += invs.map((i) => `<option value="${i.id}">${i.data_inventario} - ${i.descricao} (Créd. CBS: R$ ${Number(i.valor_credito_cbs).toFixed(2)})</option>`).join("");
    }
  } catch (_) {}

  container.innerHTML = `
    <div style="border-bottom:2px solid #cbd5e1; padding-bottom:10px; margin-bottom:14px;">
      <h3 style="color:var(--cor-secundaria); font-size:18px; margin:0;">📄 CENTRAL DE GERAÇÃO SPED (PVA RECEITA FEDERAL)</h3>
      <span style="font-size:11px; color:#475569;">Exportação dos arquivos digitais EFD-ICMS/IPI (Blocos 0, C, E, H, 9) e EFD-Contribuições (com Registro F150 CBS)</span>
    </div>

    <div class="bevel-panel" style="padding:14px; margin-bottom:14px; background:#f8fafc;">
      <div style="display:grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); gap:12px; align-items:end;">
        <div>
          <label style="display:block; font-size:11px; font-weight:bold;">Mês de Apuração:</label>
          <select id="sped-mes" style="width:100%; height:32px; border:1px inset #808080; background:#fff;">
            ${["01","02","03","04","05","06","07","08","09","10","11","12"].map((m) => `<option value="${parseInt(m, 10)}" ${m === mesAtual ? "selected" : ""}>${m}</option>`).join("")}
          </select>
        </div>
        <div>
          <label style="display:block; font-size:11px; font-weight:bold;">Ano:</label>
          <input id="sped-ano" type="number" value="${anoAtual}" min="2024" max="2035" style="width:100%; height:32px; padding:0 8px; border:1px inset #808080;" />
        </div>
        <div>
          <label style="display:block; font-size:11px; font-weight:bold;">Perfil EFD-ICMS/IPI:</label>
          <select id="sped-perfil" style="width:100%; height:32px; border:1px inset #808080; background:#fff;">
            <option value="B" selected>Perfil B (Varejo / NFC-e)</option>
            <option value="A">Perfil A (Detalhamento Total)</option>
          </select>
        </div>
        <div style="grid-column: span 2;">
          <label style="display:block; font-size:11px; font-weight:bold;">Vincular Inventário (Bloco H / Registro F150 CBS):</label>
          <select id="sped-inventario" style="width:100%; height:32px; border:1px inset #808080; background:#fff;">${opcoesInv}</select>
        </div>
      </div>
    </div>

    <div style="display:grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap:14px;">
      <div class="bevel-panel" style="padding:16px; background:#fff;">
        <h4 style="margin:0 0 6px 0; color:#0f172a;">1. EFD-ICMS/IPI (SPED Fiscal)</h4>
        <p style="font-size:12px; color:#475569; margin:0 0 14px 0;">
          Gera os registros de abertura (0000–0200), entradas de fornecedores (C100/C170/C190), saídas NFC-e/NF-e (C100/C190), apuração ICMS (Bloco E) e Bloco H opcional.
        </p>
        <button onclick="window.retSpedFiscal.baixarIcms()" class="btn-pdv" style="width:100%; height:38px; color:#006600; font-weight:bold;">
          ⬇️ BAIXAR EFD-ICMS/IPI (.TXT)
        </button>
      </div>

      <div class="bevel-panel" style="padding:16px; background:#fff;">
        <h4 style="margin:0 0 6px 0; color:#0f172a;">2. EFD-Contribuições (PIS/COFINS + F150 CBS)</h4>
        <p style="font-size:12px; color:#475569; margin:0 0 14px 0;">
          Gera créditos de aquisição, receitas consolidadas NFC-e (C180/C181/C185), <b>Registro F150</b> (parcela 1/12 do estoque de abertura CBS) e Bloco M.
        </p>
        <button onclick="window.retSpedFiscal.baixarContrib()" class="btn-pdv" style="width:100%; height:38px; color:#0284c7; font-weight:bold;">
          ⬇️ BAIXAR EFD-CONTRIBUIÇÕES (.TXT)
        </button>
      </div>
    </div>
  `;
}

export function baixarArquivoSped(tipo) {
  const mes = document.getElementById("sped-mes")?.value || "12";
  const ano = document.getElementById("sped-ano")?.value || "2026";
  const perfil = document.getElementById("sped-perfil")?.value || "B";
  const invId = document.getElementById("sped-inventario")?.value || "";

  const params = new URLSearchParams({ ano, mes });
  if (tipo === "icms") {
    params.append("perfil", perfil);
    if (invId) params.append("inventario_id", invId);
    window.open(`${getApiSped()}/efd-icms?${params.toString()}`, "_blank");
  } else {
    if (invId) params.append("inventario_cbs_id", invId);
    window.open(`${getApiSped()}/efd-contribuicoes?${params.toString()}`, "_blank");
  }
}

window.retSpedFiscal = {
  abrir: abrirSpedFiscal,
  baixarIcms: () => baixarArquivoSped("icms"),
  baixarContrib: () => baixarArquivoSped("contrib"),
};
