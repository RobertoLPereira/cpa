// ==========================================================================
// RETAGUARDA/NUMERACAO-NFE.JS - Tela de Séries, Ambiente e Contingência
// ==========================================================================
import { carregarListaNumeracao, editarNumeracaoNFe, excluirNumeracaoNFe } from "./numeracao-nfe-lista.js";

export function getApiNumeracao() {
  const base = typeof API_URL !== "undefined" ? API_URL : "http://localhost:8000";
  return `${base}/retaguarda/nfe/numeracao`;
}

export async function abrirNumeracaoNFe() {
  const container = document.getElementById("view-modulo-retaguarda");
  if (!container) return;

  container.innerHTML = `
    <div style="border-bottom:2px solid #cbd5e1; padding-bottom:10px; margin-bottom:12px;">
      <h3 style="color:var(--cor-secundaria); font-size:18px; margin:0;">NUMERAÇÃO NF-e / NFC-e & AMBIENTE SEFAZ</h3>
      <span style="font-size:11px; color:#475569;">Gerenciamento de séries por terminal, última nota emitida, ambiente e contingência</span>
    </div>

    <div class="bevel-panel" style="padding:12px; margin-bottom:12px; background:#f8fafc;">
      <div style="display:grid; grid-template-columns: repeat(auto-fit, minmax(145px, 1fr)); gap:10px; align-items:end;">
        <div>
          <label style="display:block; font-size:11px; font-weight:bold; color:var(--cor-primaria);">Terminal / Caixa:</label>
          <input id="num-terminal" type="text" value="CAIXA-01" style="width:100%; height:30px; padding:0 6px; border:1px inset #808080; text-transform:uppercase;" />
        </div>
        <div>
          <label style="display:block; font-size:11px; font-weight:bold; color:var(--cor-primaria);">Modelo Fiscal:</label>
          <select id="num-modelo" style="width:100%; height:30px; border:1px inset #808080; background:#fff;">
            <option value="65">65 - NFC-e (Cupom)</option>
            <option value="55">55 - NF-e (Grande)</option>
          </select>
        </div>
        <div>
          <label style="display:block; font-size:11px; font-weight:bold; color:var(--cor-primaria);">Série:</label>
          <input id="num-serie" type="number" min="1" max="999" value="1" style="width:100%; height:30px; padding:0 6px; border:1px inset #808080; text-align:right;" />
        </div>
        <div>
          <label style="display:block; font-size:11px; font-weight:bold; color:var(--cor-primaria);">Última Nota Emitida:</label>
          <input id="num-ultimo" type="number" min="0" value="0" style="width:100%; height:30px; padding:0 6px; border:1px inset #808080; text-align:right; background:#ffff99; font-weight:bold;" />
        </div>
        <div>
          <label style="display:block; font-size:11px; font-weight:bold; color:var(--cor-primaria);">Ambiente SEFAZ:</label>
          <select id="num-tpamb" style="width:100%; height:30px; border:1px inset #808080; background:#fff;">
            <option value="2">2 - Homologação (Testes)</option>
            <option value="1">1 - Produção (Validade Jurídica)</option>
          </select>
        </div>
        <div>
          <label style="display:block; font-size:11px; font-weight:bold; color:var(--cor-primaria);">Modo Contingência:</label>
          <select id="num-contingencia" onchange="window.retNumeracaoNFe.toggleContingencia()" style="width:100%; height:30px; border:1px inset #808080; background:#fff;">
            <option value="0">0 - Normal (Online)</option>
            <option value="1">1 - Em Contingência Offline</option>
          </select>
        </div>
      </div>

      <div id="box-contingencia-campos" style="display:none; margin-top:10px; padding:8px; background:#fef2f2; border:1px solid #fca5a5; border-radius:4px;">
        <div style="display:flex; gap:10px; flex-wrap:wrap;">
          <div style="width:210px;">
            <label style="display:block; font-size:11px; font-weight:bold; color:#991b1b;">Início Contingência (ISO):</label>
            <input id="num-dh-contingencia" type="text" style="width:100%; height:28px; padding:0 6px; border:1px inset #808080; font-size:11px;" />
          </div>
          <div style="flex:1; min-width:250px;">
            <label style="display:block; font-size:11px; font-weight:bold; color:#991b1b;">Justificativa (Mín. 15 caracteres):</label>
            <input id="num-just-contingencia" type="text" maxlength="255" placeholder="Ex: Falha de comunicacao com a SEFAZ" style="width:100%; height:28px; padding:0 6px; border:1px inset #808080; font-size:12px;" />
          </div>
        </div>
      </div>

      <div style="margin-top:10px; display:flex; justify-content:flex-end; gap:8px;">
        <button onclick="window.retNumeracaoNFe.limpar()" class="btn-pdv" style="height:32px; padding:0 14px;">Limpar</button>
        <button onclick="window.retNumeracaoNFe.salvar()" class="btn-pdv" style="height:32px; padding:0 18px; color:#006600; font-weight:bold;">💾 SALVAR CONFIGURAÇÃO</button>
      </div>
    </div>

    <div style="border:2px inset #808080; max-height:calc(100vh - 330px); overflow-y:auto; background:#fff;">
      <table class="tabela-produtos">
        <thead>
          <tr>
            <th>Terminal</th>
            <th style="width:95px; text-align:center;">Modelo</th>
            <th style="width:65px; text-align:center;">Série</th>
            <th style="width:120px; text-align:center;">Ambiente</th>
            <th style="width:95px; text-align:right;">Última NF</th>
            <th style="width:95px; text-align:right;">Próxima</th>
            <th style="width:110px; text-align:center;">Contingência</th>
            <th style="width:125px; text-align:center;">Ações</th>
          </tr>
        </thead>
        <tbody id="tbody-numeracao-nfe"></tbody>
      </table>
    </div>
  `;

  await carregarListaNumeracao();
}

export function toggleContingenciaCampos() {
  const emCont = document.getElementById("num-contingencia")?.value === "1";
  const box = document.getElementById("box-contingencia-campos");
  if (!box) return;
  box.style.display = emCont ? "block" : "none";
  if (emCont && !document.getElementById("num-dh-contingencia").value) {
    document.getElementById("num-dh-contingencia").value = new Date(Date.now() - 3 * 3600000).toISOString().slice(0, 19) + "-03:00";
  }
}

export async function salvarNumeracaoNFe() {
  const emContingencia = parseInt(document.getElementById("num-contingencia").value, 10) || 0;
  const justificativa = document.getElementById("num-just-contingencia").value.trim();

  if (emContingencia === 1 && justificativa.length < 15) {
    return alert("Em modo contingência, a justificativa deve ter no mínimo 15 caracteres.");
  }

  const payload = {
    terminal_id: document.getElementById("num-terminal").value.trim().toUpperCase(),
    modelo: document.getElementById("num-modelo").value,
    serie: document.getElementById("num-serie").value.trim(),
    ultimo_nnf: parseInt(document.getElementById("num-ultimo").value, 10) || 0,
    tpamb: document.getElementById("num-tpamb").value,
    em_contingencia: emContingencia,
    dh_inicio_contingencia: emContingencia === 1 ? document.getElementById("num-dh-contingencia").value.trim() : null,
    justificativa_contingencia: emContingencia === 1 ? justificativa : null,
  };

  if (!payload.terminal_id || !payload.serie) return alert("Informe o Terminal e a Série.");

  try {
    const resp = await fetch(getApiNumeracao(), {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.detail || "Erro ao salvar numeração.");
    alert(data.mensagem);
    await carregarListaNumeracao();
  } catch (e) {
    alert("Falha ao salvar: " + e.message);
  }
}

export function limparFormNumeracao() {
  document.getElementById("num-serie").value = "1";
  document.getElementById("num-ultimo").value = "0";
  document.getElementById("num-contingencia").value = "0";
  document.getElementById("num-dh-contingencia").value = "";
  document.getElementById("num-just-contingencia").value = "";
  toggleContingenciaCampos();
}

window.retNumeracaoNFe = {
  abrir: abrirNumeracaoNFe,
  salvar: salvarNumeracaoNFe,
  editar: editarNumeracaoNFe,
  excluir: excluirNumeracaoNFe,
  limpar: limparFormNumeracao,
  toggleContingencia: toggleContingenciaCampos,
};
