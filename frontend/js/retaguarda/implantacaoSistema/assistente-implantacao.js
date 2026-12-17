// ==========================================================================
// RETAGUARDA/ASSISTENTE-IMPLANTACAO.JS - Roteiro Guiado de Implantação
// ==========================================================================

function getApiImplantacao() {
  const base = typeof API_URL !== "undefined" ? API_URL :`${window.location.origin}/api/v1`;
  return `${base}/retaguarda/instalacao/implantacao`;
}

export async function abrirAssistenteImplantacao() {
  const container = document.getElementById("view-modulo-retaguarda");
  if (!container) return;

  container.innerHTML = `<div style="padding:24px; font-weight:bold;">Analisando prontidão do banco de dados...</div>`;

  try {
    const resp = await fetch(`${getApiImplantacao()}/checklist`);
    const dados = await resp.json();
    if (!resp.ok) throw new Error(dados.detail || "Erro ao consultar checklist.");

    const pct = Math.round((dados.concluidas / dados.total_etapas) * 100);
    const bannerCor = dados.pronto_para_venda ? "#dcfce7" : "#fef9c3";
    const bannerTexto = dados.pronto_para_venda
      ? "✅ AMBIENTE 100% IMPLANTADO — O Frente de Caixa está liberado para operar!"
      : `⚠️ IMPLANTAÇÃO EM ANDAMENTO (${dados.concluidas} de ${dados.total_etapas} etapas concluídas — ${pct}%)`;

    let primeiraPendenteAchada = false;

    const cardsHtml = dados.etapas.map((et) => {
      const ehProxima = !et.concluido && !primeiraPendenteAchada;
      if (ehProxima) primeiraPendenteAchada = true;

      const borda = et.concluido ? "#16a34a" : ehProxima ? "#0284c7" : "#cbd5e1";
      const bg = et.concluido ? "#f0fdf4" : ehProxima ? "#f0f9ff" : "#fff";
      const badge = et.concluido
        ? `<span style="background:#16a34a; color:#fff; padding:2px 8px; border-radius:4px; font-size:11px; font-weight:bold;">✔ CONCLUÍDO</span>`
        : ehProxima
        ? `<span style="background:#0284c7; color:#fff; padding:2px 8px; border-radius:4px; font-size:11px; font-weight:bold;">▶ PRÓXIMO PASSO</span>`
        : `<span style="background:#e2e8f0; color:#475569; padding:2px 8px; border-radius:4px; font-size:11px; font-weight:bold;">AGUARDANDO</span>`;

      const btnSec = et.acao_sec_label
        ? `<button onclick="${et.acao_sec_js}" class="btn-pdv" style="padding:5px 10px; font-size:11px;">${et.acao_sec_label}</button>`
        : "";

      return `
        <div style="border-left:5px solid ${borda}; background:${bg}; border-top:1px solid #cbd5e1; border-right:1px solid #cbd5e1; border-bottom:1px solid #cbd5e1; padding:10px 14px; margin-bottom:8px; display:flex; justify-content:space-between; align-items:center; gap:12px;">
          <div style="flex:1;">
            <div style="display:flex; align-items:center; gap:8px; margin-bottom:4px;">
              <strong style="font-size:13px; color:#0f172a;">Passo ${et.ordem}: ${et.titulo}</strong>
              ${badge}
            </div>
            <div style="font-size:11px; color:#475569; margin-bottom:3px;">${et.descricao}</div>
            <div style="font-size:11px; font-weight:bold; color:#1e293b;">Status atual: ${et.detalhe}</div>
          </div>
          <div style="display:flex; gap:6px; white-space:nowrap;">
            <button onclick="${et.acao_js}" class="btn-pdv" style="padding:5px 12px; font-size:11px; font-weight:bold; color:${ehProxima ? "#006600" : "#0f172a"};">
              ${et.acao_label}
            </button>
            ${btnSec}
          </div>
        </div>
      `;
    }).join("");

    container.innerHTML = `
      <div style="display:flex; justify-content:space-between; align-items:center; border-bottom:2px solid #cbd5e1; padding-bottom:10px; margin-bottom:12px;">
        <div>
          <h3 style="color:var(--cor-secundaria); font-size:18px; margin:0;">🚀 ASSISTENTE DE IMPLANTAÇÃO & DIAGNÓSTICO DO SISTEMA</h3>
          <span style="font-size:11px; color:#475569;">Roteiro sequencial de preparação fiscal e operacional para novas instalações</span>
        </div>
        <button onclick="window.retImplantacao.abrir()" class="btn-pdv" style="padding:6px 14px; font-weight:bold;">🔄 Atualizar Status</button>
      </div>

      <div style="background:${bannerCor}; border:1px solid #94a3b8; padding:10px 14px; border-radius:4px; font-weight:bold; font-size:13px; margin-bottom:12px;">
        ${bannerTexto}
      </div>

      <div style="max-height:calc(100vh - 240px); overflow-y:auto; padding-right:4px;">
        ${cardsHtml}
      </div>
    `;
  } catch (e) {
    container.innerHTML = `<div style="padding:20px; color:#cc0000;">Erro ao carregar assistente: ${e.message}</div>`;
  }
}

window.retImplantacao = { abrir: abrirAssistenteImplantacao };
