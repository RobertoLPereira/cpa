// ==========================================================================
// RETAGUARDA/EMISSOR-NFE-SAIDA.JS - Emissão NF-e Mod. 55 (Transf./Amostra/Doação)
// ==========================================================================
const API_NFE_SAIDA = "http://localhost:8000/api/v1/nfe-saida";
let itensNfeSaida = [];
let cacheDestinatarios = [];

function fmtBRL(val) {
  return Number(val || 0).toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

export function abrirEmissorNfeSaida() {
  let modal = document.getElementById("modal-ret-nfe-saida");
  if (!modal) {
    injetarModalNfeSaida();
    modal = document.getElementById("modal-ret-nfe-saida");
  }
  modal.style.display = "flex";
  carregarAuxiliaresNfeSaida();
}

export function fecharEmissorNfeSaida() {
  const modal = document.getElementById("modal-ret-nfe-saida");
  if (modal) modal.style.display = "none";
}

function injetarModalNfeSaida() {
  const html = `
  <div id="modal-ret-nfe-saida" style="display:none;position:fixed;inset:0;background:rgba(2,6,23,0.88);z-index:9780;align-items:center;justify-content:center;font-family:sans-serif;">
    <div style="background:#0f172a;border:1px solid #334155;border-radius:10px;width:96%;max-width:1180px;max-height:92vh;display:flex;flex-direction:column;color:#f8fafc;box-shadow:0 20px 50px rgba(0,0,0,0.7);">
      
      <!-- Cabeçalho -->
      <div style="display:flex;justify-content:space-between;align-items:center;padding:15px 22px;border-bottom:1px solid #1e293b;">
        <div>
          <strong style="color:#38bdf8;font-size:17px;">EMISSOR NF-e DE SAÍDA (MODELO 55) — LC 214/2025</strong>
          <div style="font-size:11px;color:#94a3b8;">Transferência entre Estabelecimentos (Art. 6º), Amostra Grátis (Art. 6º) e Doação (Art. 5º)</div>
        </div>
        <button onclick="window.retNfeSaida.fechar()" style="background:#1e293b;border:1px solid #475569;color:#f8fafc;padding:6px 12px;border-radius:6px;cursor:pointer;font-weight:bold;">✕ Fechar</button>
      </div>

      <!-- Corpo com Scroll -->
      <div style="padding:16px 22px;overflow-y:auto;flex:1;display:grid;gap:14px;">
        
        <!-- Bloco 1: Natureza da Operação e Frete -->
        <div style="display:grid;grid-template-columns:2fr 1fr 1fr;gap:12px;background:#1e293b;padding:12px;border-radius:8px;">
          <div>
            <label style="display:block;font-size:11px;color:#38bdf8;font-weight:bold;margin-bottom:4px;">Natureza da Operação (LC 214/2025)</label>
            <select id="ns-natureza" style="width:100%;padding:7px;background:#0f172a;border:1px solid #475569;border-radius:5px;color:#fff;font-size:12px;">
              <option value="TRANSF">TRANSF - Transferência entre Estabelecimentos (Art. 6º - Não Incidência)</option>
              <option value="AMOSTRA">AMOSTRA - Remessa de Amostra Grátis (Art. 6º - Não Incidência)</option>
              <option value="DOACAO_REL">DOACAO_REL - Doação Partes Relacionadas (Art. 5º - Tributada)</option>
            </select>
          </div>
          <div>
            <label style="display:block;font-size:11px;color:#94a3b8;margin-bottom:4px;">Modalidade Frete</label>
            <select id="ns-frete" style="width:100%;padding:7px;background:#0f172a;border:1px solid #475569;border-radius:5px;color:#fff;font-size:12px;">
              <option value="9">9 - Sem Ocorrência de Transporte</option>
              <option value="0">0 - Por conta do Emitente (CIF)</option>
              <option value="1">1 - Por conta do Destinatário (FOB)</option>
            </select>
          </div>
          <div>
            <label style="display:block;font-size:11px;color:#94a3b8;margin-bottom:4px;">Carregar Destinatário Salvo</label>
            <select id="ns-dest-salvo" onchange="window.retNfeSaida.preencherDest()" style="width:100%;padding:7px;background:#0f172a;border:1px solid #475569;border-radius:5px;color:#fff;font-size:12px;">
              <option value="">-- Novo Destinatário --</option>
            </select>
          </div>
        </div>

        <!-- Bloco 2: Dados do Destinatário (Obrigatório Mod. 55) -->
        <div style="background:#1e293b;padding:12px;border-radius:8px;">
          <strong style="font-size:12px;color:#38bdf8;display:block;margin-bottom:8px;">DESTINATÁRIO / FILIAL DE DESTINO</strong>
          <div style="display:grid;grid-template-columns:1.2fr 2.2fr 1fr 1fr;gap:8px;margin-bottom:8px;">
            <input id="ns-doc" type="text" placeholder="CNPJ ou CPF (somente números)" style="padding:7px;background:#0f172a;border:1px solid #475569;border-radius:5px;color:#fff;font-size:12px;">
            <input id="ns-nome" type="text" placeholder="Razão Social / Nome Completo" style="padding:7px;background:#0f172a;border:1px solid #475569;border-radius:5px;color:#fff;font-size:12px;">
            <input id="ns-ie" type="text" placeholder="Inscrição Estadual (IE)" style="padding:7px;background:#0f172a;border:1px solid #475569;border-radius:5px;color:#fff;font-size:12px;">
            <select id="ns-indiedest" style="padding:7px;background:#0f172a;border:1px solid #475569;border-radius:5px;color:#fff;font-size:12px;">
              <option value="1">1 - Contribuinte ICMS</option>
              <option value="2">2 - Contribuinte Isento</option>
              <option value="9" selected>9 - Não Contribuinte</option>
            </select>
          </div>
          <div style="display:grid;grid-template-columns:2fr 0.7fr 1.3fr 1fr 1.3fr 0.5fr 0.9fr;gap:8px;">
            <input id="ns-xlgr" type="text" placeholder="Logradouro (Rua/Av)" style="padding:7px;background:#0f172a;border:1px solid #475569;border-radius:5px;color:#fff;font-size:12px;">
            <input id="ns-nro" type="text" placeholder="Nº" style="padding:7px;background:#0f172a;border:1px solid #475569;border-radius:5px;color:#fff;font-size:12px;">
            <input id="ns-xbairro" type="text" placeholder="Bairro" style="padding:7px;background:#0f172a;border:1px solid #475569;border-radius:5px;color:#fff;font-size:12px;">
            <input id="ns-cmun" type="text" placeholder="Cód. IBGE Mun." value="4309308" style="padding:7px;background:#0f172a;border:1px solid #475569;border-radius:5px;color:#fff;font-size:12px;">
            <input id="ns-xmun" type="text" placeholder="Município" value="GUAIBA" style="padding:7px;background:#0f172a;border:1px solid #475569;border-radius:5px;color:#fff;font-size:12px;">
            <input id="ns-uf" type="text" maxlength="2" placeholder="UF" value="RS" style="padding:7px;background:#0f172a;border:1px solid #475569;border-radius:5px;color:#fff;font-size:12px;text-transform:uppercase;">
            <input id="ns-cep" type="text" placeholder="CEP" value="92500000" style="padding:7px;background:#0f172a;border:1px solid #475569;border-radius:5px;color:#fff;font-size:12px;">
          </div>
        </div>

        <!-- Bloco 3: Inclusão de Produtos -->
        <div style="background:#1e293b;padding:12px;border-radius:8px;">
          <div style="display:flex;gap:8px;align-items:center;margin-bottom:10px;">
            <input id="ns-item-cod" type="text" placeholder="Código ou EAN do Produto" style="flex:1;padding:7px;background:#0f172a;border:1px solid #475569;border-radius:5px;color:#fff;font-size:12px;">
            <input id="ns-item-qtd" type="number" step="0.01" value="1" placeholder="Qtd" style="width:90px;padding:7px;background:#0f172a;border:1px solid #475569;border-radius:5px;color:#fff;font-size:12px;text-align:right;">
            <input id="ns-item-vun" type="number" step="0.01" placeholder="Vl. Unit (opcional)" style="width:140px;padding:7px;background:#0f172a;border:1px solid #475569;border-radius:5px;color:#fff;font-size:12px;text-align:right;">
            <button onclick="window.retNfeSaida.addItem()" style="padding:7px 14px;background:#0284c7;color:#fff;border:none;border-radius:5px;font-weight:bold;font-size:12px;cursor:pointer;">+ Adicionar Item</button>
          </div>
          <table style="width:100%;border-collapse:collapse;font-size:12px;">
            <thead>
              <tr style="background:#090d16;color:#38bdf8;text-align:left;">
                <th style="padding:7px;">Código / EAN</th>
                <th style="padding:7px;text-align:right;">Quantidade</th>
                <th style="padding:7px;text-align:right;">Vl. Unitário</th>
                <th style="padding:7px;text-align:center;">Remover</th>
              </tr>
            </thead>
            <tbody id="ns-itens-tbody"></tbody>
          </table>
        </div>

        <!-- Observações e Botão Emitir -->
        <div style="display:flex;gap:12px;align-items:center;">
          <input id="ns-obs" type="text" placeholder="Informações Complementares (opcional)" style="flex:1;padding:9px;background:#1e293b;border:1px solid #475569;border-radius:6px;color:#fff;font-size:12px;">
          <button onclick="window.retNfeSaida.emitir()" style="padding:10px 22px;background:#059669;color:#fff;border:none;border-radius:6px;font-weight:bold;font-size:13px;cursor:pointer;">
            🚀 Gravar e Transmitir NF-e (Mod. 55)
          </button>
        </div>

      </div>
    </div>
  </div>`;
  document.body.insertAdjacentHTML("beforeend", html);
}
export async function carregarAuxiliaresNfeSaida() {
  itensNfeSaida = [];
  renderizarItensNfeSaida();

  try {
    const resp = await fetch(`${API_NFE_SAIDA}/auxiliares`);
    const dados = await resp.json();
    if (!resp.ok) return;

    cacheDestinatarios = dados.destinatarios || [];
    const selDest = document.getElementById("ns-dest-salvo");
    if (selDest) {
      selDest.innerHTML = `<option value="">-- Novo Destinatário --</option>` +
        cacheDestinatarios.map((d, idx) => `<option value="${idx}">${d.xnome} (${d.cnpj_cpf})</option>`).join("");
    }
  } catch (e) {
    console.warn("Falha ao carregar auxiliares NF-e 55:", e);
  }
}

export function preencherDestinatarioSalvo() {
  const idx = document.getElementById("ns-dest-salvo")?.value;
  if (idx === "" || idx === undefined) return;
  const d = cacheDestinatarios[Number(idx)];
  if (!d) return;

  document.getElementById("ns-doc").value = d.cnpj_cpf || "";
  document.getElementById("ns-nome").value = d.xnome || "";
  document.getElementById("ns-ie").value = d.ie || "";
  document.getElementById("ns-indiedest").value = d.indiedest || "9";
  document.getElementById("ns-xlgr").value = d.xlgr || "";
  document.getElementById("ns-nro").value = d.nro || "";
  document.getElementById("ns-xbairro").value = d.xbairro || "";
  document.getElementById("ns-cmun").value = d.cmun || "4309308";
  document.getElementById("ns-xmun").value = d.xmun || "";
  document.getElementById("ns-uf").value = d.uf || "RS";
  document.getElementById("ns-cep").value = d.cep || "";
}

export function adicionarItemNfeSaida() {
  const cod = (document.getElementById("ns-item-cod")?.value || "").trim();
  const qtd = parseFloat(document.getElementById("ns-item-qtd")?.value || "0");
  const vunRaw = document.getElementById("ns-item-vun")?.value;
  const vun = vunRaw ? parseFloat(vunRaw) : null;

  if (!cod || isNaN(qtd) || qtd <= 0) {
    alert("Informe o código/EAN e uma quantidade válida maior que zero.");
    return;
  }

  itensNfeSaida.push({ codigo: cod, quantidade: qtd, valor_unitario: vun });
  document.getElementById("ns-item-cod").value = "";
  document.getElementById("ns-item-qtd").value = "1";
  document.getElementById("ns-item-vun").value = "";
  document.getElementById("ns-item-cod").focus();
  renderizarItensNfeSaida();
}

export function removerItemNfeSaida(idx) {
  itensNfeSaida.splice(idx, 1);
  renderizarItensNfeSaida();
}

function renderizarItensNfeSaida() {
  const tbody = document.getElementById("ns-itens-tbody");
  if (!tbody) return;

  if (itensNfeSaida.length === 0) {
    tbody.innerHTML = `<tr><td colspan="4" style="padding:12px;text-align:center;color:#94a3b8;">Nenhum item adicionado à NF-e.</td></tr>`;
    return;
  }

  tbody.innerHTML = itensNfeSaida.map((it, idx) => `
    <tr style="border-bottom:1px solid #334155;">
      <td style="padding:6px;font-weight:bold;">${it.codigo}</td>
      <td style="padding:6px;text-align:right;">${Number(it.quantidade).toFixed(2)}</td>
      <td style="padding:6px;text-align:right;">${it.valor_unitario ? "R$ " + fmtBRL(it.valor_unitario) : "Cadastro"}</td>
      <td style="padding:6px;text-align:center;">
        <button onclick="window.retNfeSaida.remItem(${idx})" style="background:#7f1d1d;color:#fca5a5;border:none;border-radius:4px;padding:3px 8px;cursor:pointer;font-size:11px;">✕</button>
      </td>
    </tr>
  `).join("");
}

export async function transmitirNfeSaidaMod55() {
  if (itensNfeSaida.length === 0) {
    alert("Adicione pelo menos um item antes de emitir a NF-e.");
    return;
  }

  const payload = {
    natureza_codigo: document.getElementById("ns-natureza").value,
    modfrete: document.getElementById("ns-frete").value,
    observacoes: document.getElementById("ns-obs").value.trim() || null,
    destinatario: {
      cnpj_cpf: document.getElementById("ns-doc").value.trim(),
      xnome: document.getElementById("ns-nome").value.trim(),
      ie: document.getElementById("ns-ie").value.trim() || null,
      indiedest: document.getElementById("ns-indiedest").value,
      xlgr: document.getElementById("ns-xlgr").value.trim(),
      nro: document.getElementById("ns-nro").value.trim(),
      xbairro: document.getElementById("ns-xbairro").value.trim(),
      cmun: document.getElementById("ns-cmun").value.trim(),
      xmun: document.getElementById("ns-xmun").value.trim(),
      uf: document.getElementById("ns-uf").value.trim().toUpperCase(),
      cep: document.getElementById("ns-cep").value.trim()
    },
    itens: itensNfeSaida
  };

  if (!payload.destinatario.cnpj_cpf || !payload.destinatario.xnome || !payload.destinatario.xlgr) {
    alert("Preencha CNPJ/CPF, Nome/Razão Social e Endereço do destinatário.");
    return;
  }

  try {
    const resp = await fetch(`${API_NFE_SAIDA}/emitir`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload)
    });
    const res = await resp.json();
    if (!resp.ok) throw new Error(res.detail || "Falha na emissão da NF-e.");

    const statusEmissao = res.emissao?.status || "PROCESSADA";
    const motivo = res.emissao?.motivo ? `\nMotivo: ${res.emissao.motivo}` : "";
    alert(`NF-e Nº ${res.nnf} (Modelo 55) registrada!\nStatus: ${statusEmissao}${motivo}`);

    if (statusEmissao === "AUTORIZADA" || statusEmissao === "GRAVADA_PENDENTE_TRANSMISSAO") {
      fecharEmissorNfeSaida();
    }
  } catch (err) {
    alert("Erro ao emitir NF-e Modelo 55: " + err.message);
  }
}

window.retNfeSaida = {
  abrir: abrirEmissorNfeSaida,
  fechar: fecharEmissorNfeSaida,
  preencherDest: preencherDestinatarioSalvo,
  addItem: adicionarItemNfeSaida,
  remItem: removerItemNfeSaida,
  emitir: transmitirNfeSaidaMod55
};
