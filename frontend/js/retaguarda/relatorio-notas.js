// ==========================================================================
// RETAGUARDA/RELATORIO-NOTAS.JS - Consulta de Notas Fiscais e Reenvio SEFAZ
// ==========================================================================
const API_REL_NOTAS = "http://localhost:8000/api/v1/relatorio-notas";
let cacheNotasFiscais = [];

function fmtBRL(val) {
  return Number(val || 0).toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

export function abrirRelatorioNotas() {
  let modal = document.getElementById("modal-ret-relatorio-notas");
  if (!modal) {
    injetarModalRelatorioNotas();
    modal = document.getElementById("modal-ret-relatorio-notas");
  }
  modal.style.display = "flex";
  carregarRelatorioNotas();
}

export function fecharRelatorioNotas() {
  const modal = document.getElementById("modal-ret-relatorio-notas");
  if (modal) modal.style.display = "none";
}

function injetarModalRelatorioNotas() {
  const hoje = new Date().toISOString().split("T")[0];
  const html = `
  <div id="modal-ret-relatorio-notas" style="display:none;position:fixed;inset:0;background:rgba(2,6,23,0.88);z-index:9800;align-items:center;justify-content:center;font-family:sans-serif;">
    <div style="background:#0f172a;border:1px solid #334155;border-radius:10px;width:96%;max-width:1300px;max-height:92vh;display:flex;flex-direction:column;color:#f8fafc;box-shadow:0 20px 50px rgba(0,0,0,0.7);">
      
      <!-- Cabeçalho -->
      <div style="display:flex;justify-content:space-between;align-items:center;padding:16px 22px;border-bottom:1px solid #1e293b;">
        <div>
          <strong style="color:#38bdf8;font-size:17px;">RELATÓRIO DE NOTAS FISCAIS (NFC-e / NF-e) & RETRANSMISSÃO SEFAZ</strong>
          <div style="font-size:11px;color:#94a3b8;">Acompanhe autorizações, protocolos, rejeições e reenvie notas pendentes ou em contingência</div>
        </div>
        <button onclick="window.retRelatorioNotas.fechar()" style="background:#1e293b;border:1px solid #475569;color:#f8fafc;padding:6px 12px;border-radius:6px;cursor:pointer;font-weight:bold;">✕ Fechar</button>
      </div>

      <!-- Barra de Filtros -->
      <div style="display:flex;gap:12px;align-items:flex-end;padding:12px 22px;background:#090d16;border-bottom:1px solid #1e293b;flex-wrap:wrap;">
        <div>
          <label style="display:block;font-size:11px;color:#94a3b8;margin-bottom:4px;">Situação SEFAZ</label>
          <select id="rn-filtro-status" onchange="window.retRelatorioNotas.carregar()" style="padding:7px 10px;background:#1e293b;border:1px solid #475569;border-radius:6px;color:#fff;font-size:12px;">
            <option value="TODOS">Todas as Situações</option>
            <option value="AUTORIZADA">Autorizadas (cStat 100)</option>
            <option value="CONTINGENCIA">Em Contingência</option>
            <option value="REJEITADA">Rejeitadas</option>
            <option value="PENDENTE">Pendentes</option>
          </select>
        </div>
        <div>
          <label style="display:block;font-size:11px;color:#94a3b8;margin-bottom:4px;">Modelo</label>
          <select id="rn-filtro-modelo" onchange="window.retRelatorioNotas.carregar()" style="padding:7px 10px;background:#1e293b;border:1px solid #475569;border-radius:6px;color:#fff;font-size:12px;">
            <option value="TODOS">Todos (65 e 55)</option>
            <option value="65">65 - NFC-e (Caixa)</option>
            <option value="55">55 - NF-e (Saídas/Transf.)</option>
          </select>
        </div>
        <div>
          <label style="display:block;font-size:11px;color:#94a3b8;margin-bottom:4px;">Data Inicial</label>
          <input id="rn-data-ini" type="date" value="${hoje}" style="padding:6px 10px;background:#1e293b;border:1px solid #475569;border-radius:6px;color:#fff;font-size:12px;">
        </div>
        <div>
          <label style="display:block;font-size:11px;color:#94a3b8;margin-bottom:4px;">Data Final</label>
          <input id="rn-data-fim" type="date" value="${hoje}" style="padding:6px 10px;background:#1e293b;border:1px solid #475569;border-radius:6px;color:#fff;font-size:12px;">
        </div>
        <button onclick="window.retRelatorioNotas.carregar()" style="padding:8px 16px;background:#0284c7;color:#fff;border:none;border-radius:6px;font-weight:bold;font-size:12px;cursor:pointer;">
          🔍 Pesquisar Notas
        </button>
      </div>

      <!-- Cards de Resumo -->
      <div id="rn-cards-resumo" style="display:grid;grid-template-columns:repeat(4,1fr);gap:10px;padding:12px 22px;"></div>

      <!-- Tabela Principal com Cabeçalho Fixo -->
      <div style="margin:0 22px 16px 22px;overflow-y:auto;overflow-x:auto;flex:1;border:1px solid #1e293b;border-radius:6px;">
        <table style="width:100%;border-collapse:separate;border-spacing:0;font-size:12px;">
          <thead style="position:sticky;top:0;z-index:10;background:#1e293b;">
            <tr style="color:#38bdf8;text-align:left;">
              <th style="padding:10px 9px;background:#1e293b;border-bottom:1px solid #334155;">Mod / Série / Nº</th>
              <th style="padding:10px 9px;background:#1e293b;border-bottom:1px solid #334155;">Data / Hora</th>
              <th style="padding:10px 9px;background:#1e293b;border-bottom:1px solid #334155;">Natureza / Destinatário</th>
              <th style="padding:10px 9px;background:#1e293b;border-bottom:1px solid #334155;text-align:right;">Valor Total</th>
              <th style="padding:10px 9px;background:#1e293b;border-bottom:1px solid #334155;text-align:right;">IBS / CBS</th>
              <th style="padding:10px 9px;background:#1e293b;border-bottom:1px solid #334155;text-align:center;">Situação</th>
              <th style="padding:10px 9px;background:#1e293b;border-bottom:1px solid #334155;">Protocolo / Retorno SEFAZ</th>
              <th style="padding:10px 9px;background:#1e293b;border-bottom:1px solid #334155;text-align:center;">Ação</th>
            </tr>
          </thead>
          <tbody id="rn-tbody"></tbody>
        </table>
      </div>

    </div>
  </div>`;
  document.body.insertAdjacentHTML("beforeend", html);
}
export async function carregarRelatorioNotas() {
  const tbody = document.getElementById("rn-tbody");
  if (tbody) tbody.innerHTML = `<tr><td colspan="8" style="padding:18px;text-align:center;color:#94a3b8;">Consultando notas fiscais...</td></tr>`;

  const status = document.getElementById("rn-filtro-status")?.value || "TODOS";
  const modelo = document.getElementById("rn-filtro-modelo")?.value || "TODOS";
  const dataIni = document.getElementById("rn-data-ini")?.value || "";
  const dataFim = document.getElementById("rn-data-fim")?.value || "";

  const params = new URLSearchParams({ status, modelo });
  if (dataIni) params.append("data_ini", dataIni);
  if (dataFim) params.append("data_fim", dataFim);

  try {
    const resp = await fetch(`${API_REL_NOTAS}?${params.toString()}`);
    const lista = await resp.json();
    if (!resp.ok) throw new Error(lista.detail || "Erro ao buscar notas.");

    cacheNotasFiscais = lista || [];
    atualizarCardsNotas(cacheNotasFiscais);
    renderizarTabelaNotas(cacheNotasFiscais);
  } catch (err) {
    if (tbody) tbody.innerHTML = `<tr><td colspan="8" style="padding:18px;text-align:center;color:#f87171;">Erro: ${err.message}</td></tr>`;
  }
}

function atualizarCardsNotas(lista) {
  const cards = document.getElementById("rn-cards-resumo");
  if (!cards) return;

  const aut = lista.filter(n => n.status_sefaz === "AUTORIZADA");
  const cont = lista.filter(n => n.status_sefaz === "CONTINGENCIA").length;
  const rej = lista.filter(n => ["REJEITADA", "PENDENTE"].includes(n.status_sefaz)).length;
  const valAut = aut.reduce((acc, n) => acc + Number(n.vnf || 0), 0);

  cards.innerHTML = `
    <div style="background:#1e293b;padding:10px;border-radius:6px;border-left:3px solid #4ade80;">
      <div style="font-size:10px;color:#94a3b8;">AUTORIZADAS (VALOR TOTAL)</div>
      <div style="font-size:16px;font-weight:bold;color:#4ade80;">${aut.length} notas (R$ ${fmtBRL(valAut)})</div>
    </div>
    <div style="background:#1e293b;padding:10px;border-radius:6px;border-left:3px solid #fbbf24;">
      <div style="font-size:10px;color:#94a3b8;">EM CONTINGÊNCIA (AGUARD. ENVIO)</div>
      <div style="font-size:16px;font-weight:bold;color:#fbbf24;">${cont} notas</div>
    </div>
    <div style="background:#1e293b;padding:10px;border-radius:6px;border-left:3px solid #f87171;">
      <div style="font-size:10px;color:#94a3b8;">REJEITADAS / PENDENTES</div>
      <div style="font-size:16px;font-weight:bold;color:#f87171;">${rej} notas</div>
    </div>
    <div style="background:#1e293b;padding:10px;border-radius:6px;border-left:3px solid #38bdf8;">
      <div style="font-size:10px;color:#94a3b8;">TOTAL DE DOCUMENTOS NO PERÍODO</div>
      <div style="font-size:16px;font-weight:bold;color:#38bdf8;">${lista.length} documentos</div>
    </div>
  `;
}

function renderizarTabelaNotas(lista) {
  const tbody = document.getElementById("rn-tbody");
  if (!tbody) return;

  if (lista.length === 0) {
    tbody.innerHTML = `<tr><td colspan="8" style="padding:20px;text-align:center;color:#94a3b8;">Nenhuma nota encontrada para os filtros selecionados.</td></tr>`;
    return;
  }

  const estilosStatus = {
    "AUTORIZADA": { bg: "#064e3b", cor: "#6ee7b7", texto: "AUTORIZADA" },
    "CONTINGENCIA": { bg: "#78350f", cor: "#fde68a", texto: "CONTINGÊNCIA" },
    "REJEITADA": { bg: "#7f1d1d", cor: "#fca5a5", texto: "REJEITADA" },
    "PENDENTE": { bg: "#1e3a8a", cor: "#93c5fd", texto: "PENDENTE" }
  };

  tbody.innerHTML = lista.map(n => {
    const st = String(n.status_sefaz || "PENDENTE").toUpperCase();
    const badgeInfo = estilosStatus[st] || estilosStatus["PENDENTE"];
    const podeReenviar = ["CONTINGENCIA", "REJEITADA", "PENDENTE"].includes(st);
    const dataFmt = (n.dhemi || "").replace("T", " ").substring(0, 16);
    const destInfo = n.destinatario_nome ? `${n.destinatario_nome} (${n.destinatario_doc || ""})` : "Consumidor Não Identificado";
    const retornoTxt = st === "AUTORIZADA"
      ? `<strong style="color:#4ade80;">Prot: ${n.nprot || "-"}</strong>`
      : `<span style="color:#fca5a5;font-size:11px;">${n.cstat ? `[${n.cstat}] ` : ""}${n.xmotivo || "Aguardando transmissão"}</span>`;
    const btnDanfe55 = String(n.modelo) === "55"
        ? `<button onclick="window.retDanfeA4.imprimir('${n.id}')" style="padding:5px 8px;background:#334155;color:#38bdf8;border:1px solid #0284c7;border-radius:4px;cursor:pointer;font-size:11px;font-weight:bold;margin-left:4px;">🖨️ DANFE</button>`
        : "";
    return `
      <tr style="border-bottom:1px solid #1e293b;">
        <td style="padding:8px;white-space:nowrap;"><strong style="color:#38bdf8;">Mod ${n.modelo}</strong> • Série ${n.serie}<br><strong>Nº ${n.nnf}</strong></td>
        <td style="padding:8px;font-size:11px;color:#cbd5e1;">${dataFmt}</td>
        <td style="padding:8px;"><strong>${n.natop || "-"}</strong><br><span style="font-size:10px;color:#94a3b8;">${destInfo}</span></td>
        <td style="padding:8px;text-align:right;font-weight:bold;">R$ ${fmtBRL(n.vnf)}</td>
        <td style="padding:8px;text-align:right;font-size:11px;color:#94a3b8;">IBS: ${fmtBRL(n.vibs)}<br>CBS: ${fmtBRL(n.vcbs)}</td>
        <td style="padding:8px;text-align:center;">
          <span style="background:${badgeInfo.bg};color:${badgeInfo.cor};padding:3px 8px;border-radius:4px;font-weight:bold;font-size:10px;white-space:nowrap;display:inline-block;">${badgeInfo.texto}</span>
        </td>
        <td style="padding:8px;max-width:260px;">${retornoTxt}</td>
        <td style="padding:8px;text-align:center;">
          ${podeReenviar
            ? `<button id="btn-reenv-${n.id}" onclick="window.retRelatorioNotas.reenviar('${n.id}')" style="padding:5px 10px;background:#0284c7;color:#fff;border:none;border-radius:4px;cursor:pointer;font-size:11px;font-weight:bold;white-space:nowrap;">🔄 Reenviar</button>`
            : `<span style="color:#64748b;font-size:11px;">✔ Concluída</span>`
            
          }
          ${btnDanfe55}
        </td>
      </tr>
    `;
  }).join("");
}

export async function reenviarNotaFiscal(nfeId) {
  const btn = document.getElementById(`btn-reenv-${nfeId}`);
  if (btn) {
    btn.disabled = true;
    btn.innerText = "⏳ Enviando...";
  }

  try {
    const resp = await fetch(`${API_REL_NOTAS}/reenviar/${nfeId}`, { method: "POST" });
    const res = await resp.json();
    if (!resp.ok) throw new Error(res.detail || "Falha ao retransmitir nota.");

    alert(`Retorno SEFAZ:\nStatus: ${res.status}\n${res.nprot ? "Protocolo: " + res.nprot : (res.motivo || "")}`);
    carregarRelatorioNotas();
  } catch (err) {
    alert("Erro no reenvio: " + err.message);
    if (btn) {
      btn.disabled = false;
      btn.innerText = "🔄 Reenviar";
    }
  }
}

window.retRelatorioNotas = {
  abrir: abrirRelatorioNotas,
  fechar: fecharRelatorioNotas,
  carregar: carregarRelatorioNotas,
  reenviar: reenviarNotaFiscal
};
