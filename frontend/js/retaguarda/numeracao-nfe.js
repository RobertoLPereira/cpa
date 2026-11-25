// ==========================================================================
// RETAGUARDA/NUMERACAO-NFE.JS - Controle de Série, Número e Ambiente SEFAZ
// ==========================================================================
const API_NUMERACAO = "http://localhost:8000/api/v1/caixa/retaguarda/numeracao";
let listaNumeracoes = [];

export function abrirNumeracaoNfe() {
  let modal = document.getElementById("modal-ret-numeracao");
  if (!modal) {
    injetarModalNumeracao();
    modal = document.getElementById("modal-ret-numeracao");
  }
  modal.style.display = "flex";
  carregarNumeracoes();
}

export function fecharNumeracaoNfe() {
  const modal = document.getElementById("modal-ret-numeracao");
  if (modal) modal.style.display = "none";
}

function injetarModalNumeracao() {
  const html = `
  <div id="modal-ret-numeracao" style="display:none;position:fixed;inset:0;background:rgba(2,6,23,0.9);z-index:9695;align-items:center;justify-content:center;font-family:sans-serif;">
    <div style="background:#0f172a;border:1px solid #38bdf8;border-radius:10px;width:94%;max-width:960px;max-height:88vh;display:flex;flex-direction:column;color:#f8fafc;box-shadow:0 20px 50px rgba(0,0,0,0.75);">
      
      <div style="display:flex;justify-content:space-between;align-items:center;padding:15px 22px;border-bottom:1px solid #1e293b;">
        <div>
          <strong style="color:#38bdf8;font-size:16px;">🔢 NUMERAÇÃO NF-e / NFC-e & AMBIENTE SEFAZ</strong>
          <div style="font-size:11px;color:#94a3b8;">Configure a Série, o Último Número Emitido e alterne entre Homologação (2) e Produção (1)</div>
        </div>
        <div style="display:flex;gap:10px;">
          <button onclick="window.retNumeracao.novo()" style="padding:7px 14px;background:#16a34a;color:#fff;border:none;border-radius:6px;font-weight:bold;font-size:12px;cursor:pointer;">+ Nova Série</button>
          <button onclick="window.retNumeracao.fechar()" style="background:#1e293b;border:1px solid #475569;color:#f8fafc;padding:6px 12px;border-radius:6px;cursor:pointer;font-weight:bold;">✕ Fechar</button>
        </div>
      </div>

      <!-- Formulário -->
      <div id="num-form-box" style="display:none;padding:16px 22px;background:#1e293b;border-bottom:1px solid #334155;">
        <div style="display:flex;justify-content:space-between;margin-bottom:10px;">
          <strong id="num-form-titulo" style="color:#fbbf24;font-size:13px;">Nova Sequência Fiscal</strong>
          <button onclick="document.getElementById('num-form-box').style.display='none'" style="background:none;border:none;color:#cbd5e1;cursor:pointer;">✕ Cancelar</button>
        </div>
        <input id="num-id" type="hidden">
        <div style="display:grid;grid-template-columns:repeat(5,1fr);gap:10px;font-size:11px;">
          <div>
            <label>Terminal (ex: CAIXA-01)</label>
            <input id="num-terminal" type="text" value="CAIXA-01" style="width:100%;padding:7px;background:#0f172a;border:1px solid #475569;border-radius:4px;color:#fff;text-transform:uppercase;box-sizing:border-box;">
          </div>
          <div>
            <label>Modelo Fiscal</label>
            <select id="num-modelo" style="width:100%;padding:7px;background:#0f172a;border:1px solid #475569;border-radius:4px;color:#fff;box-sizing:border-box;">
              <option value="65">65 - NFC-e (Cupom)</option>
              <option value="55">55 - NF-e (Modelo 55)</option>
            </select>
          </div>
          <div>
            <label>Série</label>
            <input id="num-serie" type="number" min="1" max="999" value="1" style="width:100%;padding:7px;background:#0f172a;border:1px solid #475569;border-radius:4px;color:#fff;box-sizing:border-box;">
          </div>
          <div>
            <label>Último Nº Emitido</label>
            <input id="num-ultimo" type="number" min="0" value="0" style="width:100%;padding:7px;background:#0f172a;border:1px solid #475569;border-radius:4px;color:#fff;box-sizing:border-box;">
          </div>
          <div>
            <label>Ambiente SEFAZ (tpAmb)</label>
            <select id="num-tpamb" style="width:100%;padding:7px;background:#0f172a;border:1px solid #475569;border-radius:4px;color:#fff;box-sizing:border-box;">
              <option value="2">2 - Homologação (Testes)</option>
              <option value="1">1 - Produção (Validade Fiscal)</option>
            </select>
          </div>
        </div>
        <div style="margin-top:12px;display:flex;justify-content:space-between;align-items:center;">
          <span style="font-size:11px;color:#fbbf24;">⚠️ A próxima nota emitida receberá o número <b>(Último Nº + 1)</b>.</span>
          <button onclick="window.retNumeracao.salvar()" style="padding:7px 18px;background:#0284c7;color:#fff;border:none;border-radius:5px;font-weight:bold;font-size:12px;cursor:pointer;">💾 Salvar Configuração</button>
        </div>
      </div>

      <!-- Grade -->
      <div style="padding:14px 22px;overflow-y:auto;flex:1;">
        <table style="width:100%;border-collapse:collapse;font-size:12px;">
          <thead>
            <tr style="background:#1e293b;color:#38bdf8;text-align:left;">
              <th style="padding:8px;">Terminal</th>
              <th style="padding:8px;">Modelo</th>
              <th style="padding:8px;">Série</th>
              <th style="padding:8px;text-align:right;">Último Nº Emitido</th>
              <th style="padding:8px;text-align:right;">Próxima Nota</th>
              <th style="padding:8px;text-align:center;">Ambiente SEFAZ</th>
              <th style="padding:8px;text-align:center;">Ação</th>
            </tr>
          </thead>
          <tbody id="num-tbody"></tbody>
        </table>
      </div>
    </div>
  </div>`;
  document.body.insertAdjacentHTML("beforeend", html);
}
export async function carregarNumeracoes() {
  const tbody = document.getElementById("num-tbody");
  tbody.innerHTML = `<tr><td colspan="7" style="padding:16px;text-align:center;color:#94a3b8;">Carregando numerações...</td></tr>`;

  try {
    const resp = await fetch(API_NUMERACAO);
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.detail || "Erro ao listar numerações.");

    listaNumeracoes = data.numeracoes || [];
    if (listaNumeracoes.length === 0) {
      tbody.innerHTML = `<tr><td colspan="7" style="padding:18px;text-align:center;color:#94a3b8;">Nenhuma série configurada. Clique em "+ Nova Série".</td></tr>`;
      return;
    }

    tbody.innerHTML = listaNumeracoes.map((n, idx) => {
      const ehProd = String(n.tpamb) === "1";
      const badgeAmb = ehProd
        ? `<span style="background:#065f46;color:#6ee7b7;padding:3px 8px;border-radius:4px;font-weight:bold;font-size:10px;">1 - PRODUÇÃO</span>`
        : `<span style="background:#78350f;color:#fde68a;padding:3px 8px;border-radius:4px;font-weight:bold;font-size:10px;">2 - HOMOLOGAÇÃO</span>`;

      return `
        <tr style="border-bottom:1px solid #1e293b;">
          <td style="padding:8px;font-weight:bold;color:#38bdf8;">${n.terminal_id}</td>
          <td style="padding:8px;">${n.modelo === "65" ? "65 (NFC-e)" : "55 (NF-e)"}</td>
          <td style="padding:8px;font-weight:bold;">Série ${n.serie}</td>
          <td style="padding:8px;text-align:right;">${n.ultimo_nnf}</td>
          <td style="padding:8px;text-align:right;font-weight:bold;color:#4ade80;">${Number(n.ultimo_nnf) + 1}</td>
          <td style="padding:8px;text-align:center;">${badgeAmb}</td>
          <td style="padding:8px;text-align:center;">
            <button onclick="window.retNumeracao.editar(${idx})" style="padding:4px 10px;background:#0284c7;color:#fff;border:none;border-radius:4px;cursor:pointer;font-size:11px;">Editar</button>
          </td>
        </tr>
      `;
    }).join("");
  } catch (e) {
    tbody.innerHTML = `<tr><td colspan="7" style="padding:16px;text-align:center;color:#f87171;">${e.message}</td></tr>`;
  }
}

function novaNumeracao() {
  document.getElementById("num-form-titulo").innerText = "Nova Sequência Fiscal";
  document.getElementById("num-id").value = "";
  document.getElementById("num-terminal").value = "CAIXA-01";
  document.getElementById("num-modelo").value = "65";
  document.getElementById("num-serie").value = "1";
  document.getElementById("num-ultimo").value = "0";
  document.getElementById("num-tpamb").value = "2";
  document.getElementById("num-form-box").style.display = "block";
}

function editarNumeracao(idx) {
  const n = listaNumeracoes[idx];
  if (!n) return;

  document.getElementById("num-form-titulo").innerText = `Editando ${n.terminal_id} • Modelo ${n.modelo} • Série ${n.serie}`;
  document.getElementById("num-id").value = n.id;
  document.getElementById("num-terminal").value = n.terminal_id;
  document.getElementById("num-modelo").value = n.modelo;
  document.getElementById("num-serie").value = n.serie;
  document.getElementById("num-ultimo").value = n.ultimo_nnf;
  document.getElementById("num-tpamb").value = String(n.tpamb || "2");
  document.getElementById("num-form-box").style.display = "block";
}

async function salvarNumeracao() {
  const id = document.getElementById("num-id").value;
  const payload = {
    terminal_id: document.getElementById("num-terminal").value.trim().toUpperCase(),
    modelo: document.getElementById("num-modelo").value,
    serie: String(parseInt(document.getElementById("num-serie").value, 10) || 1),
    ultimo_nnf: parseInt(document.getElementById("num-ultimo").value, 10) || 0,
    tpamb: document.getElementById("num-tpamb").value
  };

  if (payload.tpamb === "1") {
    if (!confirm("ATENÇÃO: Você selecionou AMBIENTE 1 (PRODUÇÃO).\nAs notas emitidas nesta série terão validade jurídica e fiscal perante a SEFAZ.\n\nDeseja confirmar?")) {
      return;
    }
  }

  try {
    const url = id ? `${API_NUMERACAO}/${id}` : API_NUMERACAO;
    const method = id ? "PUT" : "POST";
    const resp = await fetch(url, {
      method,
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload)
    });
    const res = await resp.json();
    if (!resp.ok) throw new Error(res.detail || "Falha ao salvar numeração.");

    document.getElementById("num-form-box").style.display = "none";
    alert(res.mensagem + "\n\nObs.: Caso tenha alterado a Série, faça Logoff/Login no terminal para atualizar a sessão.");
    carregarNumeracoes();
  } catch (e) {
    alert("Erro: " + e.message);
  }
}

window.retNumeracao = {
  abrir: abrirNumeracaoNfe,
  fechar: fecharNumeracaoNfe,
  carregar: carregarNumeracoes,
  novo: novaNumeracao,
  editar: editarNumeracao,
  salvar: salvarNumeracao
};
