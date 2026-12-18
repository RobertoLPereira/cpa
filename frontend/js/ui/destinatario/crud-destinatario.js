// ==========================================================================
// UI/CRUD-DESTINATARIO.JS - Cadastro de Clientes (Consumidores / Empresas)
// ==========================================================================

const getApiDestinatarios = () =>
  `${window.API_URL || `${window.location.origin}/api/v1`}/retaguarda/destinatarios`;

function formatarDocCliente(doc) {
  const n = String(doc || "").replace(/\D/g, "");
  if (n.length === 11) return n.replace(/(\d{3})(\d{3})(\d{3})(\d{2})/, "$1.$2.$3-$4");
  if (n.length === 14) return n.replace(/(\d{2})(\d{3})(\d{3})(\d{4})(\d{2})/, "$1.$2.$3/$4-$5");
  return n;
}

class CrudDestinatarioUI {
  constructor() {
    this.lista = [];
    this.editandoId = null;
    this.aoSalvarCallback = null;
    this.injetarHtml();
  }

  injetarHtml() {
    if (document.getElementById("modal-crud-destinatario")) return;

    const html = `
      <div id="modal-crud-destinatario" class="modal-overlay hidden">
        <div class="modal-janela" style="width: 880px; height: 540px;">
          
          <div class="modal-titulo-bar">
            <span>👥 CADASTRO DE CLIENTES (CONSUMIDORES & EMPRESAS)</span>
            <button type="button" class="btn-pdv" onclick="window.crudDestinatario.fechar()">[ESC] FECHAR</button>
          </div>

          <!-- TELA 1: LISTA DE CLIENTES -->
          <div id="dest-view-lista" style="display:flex; flex-direction:column; flex:1; overflow:hidden;">
            <div class="modal-busca-box">
              <label for="dest-input-busca">LOCALIZAR CLIENTE:</label>
              <input type="text" id="dest-input-busca" placeholder="NOME DO CLIENTE, RAZÃO SOCIAL, CPF, CNPJ OU CIDADE..."
                     class="campo-qtde"
                     style="flex:1; height:32px; padding:0 8px; font-size:14px; font-weight:bold; text-transform:uppercase; border:2px inset #808080;"
                     oninput="window.crudDestinatario.buscar(this.value)" />
              <button type="button" class="btn-pdv" style="height:32px; padding:0 14px;" onclick="window.crudDestinatario.abrirFormulario()">
                + NOVO CLIENTE
              </button>
            </div>

            <div class="modal-tabela-container">
              <table class="tabela-produtos">
                <thead>
                  <tr>
                    <th style="width:145px;">CPF / CNPJ</th>
                    <th>CLIENTE / RAZÃO SOCIAL</th>
                    <th style="width:165px;">CIDADE / UF</th>
                    <th style="width:115px;">TELEFONE</th>
                    <th style="width:145px; text-align:center;">AÇÕES</th>
                  </tr>
                </thead>
                <tbody id="dest-tbody-lista"></tbody>
              </table>
            </div>

            <div class="modal-rodape">
              <span id="dest-lbl-contador">0 clientes cadastrados</span>
              <span>DICA: Dê duplo clique na linha para editar os dados do cliente</span>
            </div>
          </div>

          <!-- TELA 2: FICHA DO CLIENTE -->
          <form id="dest-view-form" class="hidden" onsubmit="window.crudDestinatario.salvar(event)"
                style="display:flex; flex-direction:column; flex:1; justify-content:space-between; overflow-y:auto; padding:4px;">
            
            <div class="bevel-panel" style="padding:10px; display:flex; flex-direction:column; gap:8px;">
              <div style="font-size:12px; font-weight:bold; color:var(--cor-secundaria); border-bottom:1px solid #999; padding-bottom:3px;">
                1. DADOS DO CLIENTE
              </div>

              <div style="display:grid; grid-template-columns: 170px 1fr 170px; gap:8px;">
                <div>
                  <label style="font-size:11px; font-weight:bold; color:var(--cor-primaria);">CPF / CNPJ DO CLIENTE *</label>
                  <input type="text" id="dest-cnpj_cpf" maxlength="18" required class="campo-qtde"
                         style="width:100%; height:28px; padding:0 6px; font-weight:bold; border:2px inset #808080;" />
                </div>
                <div>
                  <label style="font-size:11px; font-weight:bold; color:var(--cor-primaria);">NOME COMPLETO / RAZÃO SOCIAL *</label>
                  <input type="text" id="dest-xnome" maxlength="60" required class="campo-amarelo"
                         style="width:100%; height:28px; padding:0 6px; font-weight:bold; text-transform:uppercase; border:2px inset #808080;" />
                </div>
                <div>
                  <label style="font-size:11px; font-weight:bold; color:var(--cor-primaria);">TELEFONE / WHATSAPP</label>
                  <input type="text" id="dest-fone" maxlength="14"
                         style="width:100%; height:28px; padding:0 6px; font-weight:bold; border:2px inset #808080; background:#fff; color:var(--cor-primaria);" />
                </div>
              </div>

              <div style="display:grid; grid-template-columns: 245px 180px 1fr; gap:8px;">
                <div>
                  <label style="font-size:11px; font-weight:bold; color:var(--cor-primaria);">PERFIL TRIBUTÁRIO (ICMS) *</label>
                  <select id="dest-indiedest" onchange="window.crudDestinatario.aoMudarIndIe(this.value)"
                          style="width:100%; height:28px; padding:0 4px; font-weight:bold; border:2px inset #808080; background:#fff; color:var(--cor-primaria);">
                    <option value="9">9 - Consumidor Final (Não Contribuinte)</option>
                    <option value="1">1 - Empresa Contribuinte ICMS</option>
                    <option value="2">2 - Contribuinte Isento de IE</option>
                  </select>
                </div>
                <div>
                  <label style="font-size:11px; font-weight:bold; color:var(--cor-primaria);">INSCRIÇÃO ESTADUAL (IE)</label>
                  <input type="text" id="dest-ie" maxlength="14" disabled
                         style="width:100%; height:28px; padding:0 6px; font-weight:bold; border:2px inset #808080; background:#e5e5e5; color:var(--cor-primaria);" />
                </div>
                <div style="display:flex; align-items:flex-end; font-size:11px; color:#444; padding-bottom:4px;">
                  * Para pessoa física ou venda balcão, mantenha "9 - Consumidor Final".
                </div>
              </div>

              <div style="font-size:12px; font-weight:bold; color:var(--cor-secundaria); border-bottom:1px solid #999; padding-bottom:3px; margin-top:4px;">
                2. ENDEREÇO DE ENTREGA / FATURAMENTO
              </div>

              <div style="display:grid; grid-template-columns: 130px 1fr 95px; gap:8px;">
                <div>
                  <label style="font-size:11px; font-weight:bold; color:var(--cor-primaria);">CEP (Busca Auto)</label>
                  <input type="text" id="dest-cep" maxlength="9" onblur="window.crudDestinatario.consultarCep(this.value)"
                         style="width:100%; height:28px; padding:0 6px; font-weight:bold; border:2px inset #808080; background:#fff; color:var(--cor-primaria);" />
                </div>
                <div>
                  <label style="font-size:11px; font-weight:bold; color:var(--cor-primaria);">ENDEREÇO (RUA / AVENIDA)</label>
                  <input type="text" id="dest-xlgr" maxlength="60"
                         style="width:100%; height:28px; padding:0 6px; font-weight:bold; text-transform:uppercase; border:2px inset #808080; background:#fff; color:var(--cor-primaria);" />
                </div>
                <div>
                  <label style="font-size:11px; font-weight:bold; color:var(--cor-primaria);">NÚMERO</label>
                  <input type="text" id="dest-nro" maxlength="60"
                         style="width:100%; height:28px; padding:0 6px; font-weight:bold; text-transform:uppercase; border:2px inset #808080; background:#fff; color:var(--cor-primaria);" />
                </div>
              </div>

              <div style="display:grid; grid-template-columns: 1fr 1fr 110px 60px; gap:8px;">
                <div>
                  <label style="font-size:11px; font-weight:bold; color:var(--cor-primaria);">BAIRRO</label>
                  <input type="text" id="dest-xbairro" maxlength="60"
                         style="width:100%; height:28px; padding:0 6px; font-weight:bold; text-transform:uppercase; border:2px inset #808080; background:#fff; color:var(--cor-primaria);" />
                </div>
                <div>
                  <label style="font-size:11px; font-weight:bold; color:var(--cor-primaria);">CIDADE</label>
                  <input type="text" id="dest-xmun" maxlength="60"
                         style="width:100%; height:28px; padding:0 6px; font-weight:bold; text-transform:uppercase; border:2px inset #808080; background:#fff; color:var(--cor-primaria);" />
                </div>
                <div>
                  <label style="font-size:11px; font-weight:bold; color:var(--cor-primaria);">CÓD. IBGE</label>
                  <input type="text" id="dest-cmun" maxlength="7"
                         style="width:100%; height:28px; padding:0 6px; font-weight:bold; border:2px inset #808080; background:#fff; color:var(--cor-primaria);" />
                </div>
                <div>
                  <label style="font-size:11px; font-weight:bold; color:var(--cor-primaria);">UF</label>
                  <input type="text" id="dest-uf" maxlength="2"
                         style="width:100%; height:28px; padding:0 6px; font-weight:bold; text-transform:uppercase; text-align:center; border:2px inset #808080; background:#fff; color:var(--cor-primaria);" />
                </div>
              </div>

                            <div style="display:grid; grid-template-columns: 110px 220px 1fr; gap:8px;">
                <div>
                  <label style="font-size:11px; font-weight:bold; color:var(--cor-primaria);">CÓD. PAÍS</label>
                  <input type="text" id="dest-cpais" maxlength="4" value="1058"
                         style="width:100%; height:28px; padding:0 6px; font-weight:bold; border:2px inset #808080; background:#fff; color:var(--cor-primaria);" />
                </div>
                <div>
                  <label style="font-size:11px; font-weight:bold; color:var(--cor-primaria);">PAÍS</label>
                  <input type="text" id="dest-xpais" maxlength="60" value="Brasil"
                         style="width:100%; height:28px; padding:0 6px; font-weight:bold; border:2px inset #808080; background:#fff; color:var(--cor-primaria);" />
                </div>
                <div id="dest-msg-erro" style="color:#cc0000; font-size:12px; font-weight:bold; display:flex; align-items:flex-end; padding-bottom:4px;"></div>
              </div>
            </div>

            <div style="display:flex; justify-content:space-between; align-items:center; margin-top:8px;">
              <button type="button" class="btn-pdv" style="height:34px; padding:0 16px;" onclick="window.crudDestinatario.voltarLista()">
                ← VOLTAR À LISTA
              </button>
              <button type="submit" class="btn-pdv" style="height:34px; padding:0 22px; font-size:13px;">
                💾 SALVAR CLIENTE
              </button>
            </div>
          </form>

        </div>
      </div>
    `;

    document.body.insertAdjacentHTML("beforeend", html);
  }

 async abrir(opcoes = {}) {
    this.aoSalvarCallback = typeof opcoes.aoSalvar === "function" ? opcoes.aoSalvar : null;
    document.getElementById("modal-crud-destinatario").classList.remove("hidden");
    this.voltarLista();
    await this.buscar(opcoes.termoInicial || "");

    if (opcoes.novoDireto) {
      this.abrirFormulario(null);
      const docLimpo = String(opcoes.termoInicial || "").replace(/\D/g, "");
      if (docLimpo.length === 11 || docLimpo.length === 14) {
        document.getElementById("dest-cnpj_cpf").value = docLimpo;
        setTimeout(() => document.getElementById("dest-xnome")?.focus(), 60);
      } else if (opcoes.termoInicial) {
        document.getElementById("dest-xnome").value = String(opcoes.termoInicial).toUpperCase();
      }
      return;
    }

    setTimeout(() => document.getElementById("dest-input-busca")?.focus(), 50);
  }

  fechar() {
    document.getElementById("modal-crud-destinatario").classList.add("hidden");
  }

  voltarLista() {
    document.getElementById("dest-view-form").classList.add("hidden");
    document.getElementById("dest-view-lista").classList.remove("hidden");
    document.getElementById("dest-msg-erro").textContent = "";
  }

  aoMudarIndIe(valor) {
    const inputIe = document.getElementById("dest-ie");
    if (valor === "1") {
      inputIe.disabled = false;
      inputIe.style.background = "#ffffff";
      inputIe.focus();
    } else {
      inputIe.disabled = true;
      inputIe.value = "";
      inputIe.style.background = "#e5e5e5";
    }
  }

  async buscar(termo = "") {
    try {
      const base = getApiDestinatarios();
      const url = termo ? `${base}?q=${encodeURIComponent(termo)}` : base;
      const resp = await fetch(url);
      this.lista = await resp.json();
      this.renderizarTabela();
    } catch (err) {
      console.error("Erro ao listar clientes:", err);
    }
  }

  renderizarTabela() {
    const tbody = document.getElementById("dest-tbody-lista");
    const lblContador = document.getElementById("dest-lbl-contador");
    lblContador.textContent = `${this.lista.length} cliente(s) encontrado(s)`;

    if (!this.lista.length) {
      tbody.innerHTML = `<tr><td colspan="5" style="text-align:center; padding:16px; color:#666;">Nenhum cliente encontrado.</td></tr>`;
      return;
    }

    tbody.innerHTML = this.lista
      .map((d) => {
        const cidadeUf = d.xmun ? `${d.xmun}${d.uf ? "/" + d.uf : ""}` : "-";
        return `
          <tr ondblclick="window.crudDestinatario.abrirFormulario('${d.id}')" style="cursor:pointer;">
            <td>${formatarDocCliente(d.cnpj_cpf)}</td>
            <td>${d.xnome}</td>
            <td>${cidadeUf}</td>
            <td>${d.fone || "-"}</td>
            <td style="text-align:center;">
              <button type="button" class="btn-pdv" onclick="window.crudDestinatario.abrirFormulario('${d.id}')">Editar</button>
              <button type="button" class="btn-pdv" style="color:#cc0000;" onclick="window.crudDestinatario.excluir('${d.id}', '${d.xnome.replace(/'/g, "")}')">Excluir</button>
            </td>
          </tr>
        `;
      })
      .join("");
  }

  abrirFormulario(id = null) {
    this.editandoId = id;
    document.getElementById("dest-view-lista").classList.add("hidden");
    document.getElementById("dest-view-form").classList.remove("hidden");
    document.getElementById("dest-msg-erro").textContent = "";

    const registro = id ? this.lista.find((item) => item.id === id) : null;

    document.getElementById("dest-cnpj_cpf").value = registro ? registro.cnpj_cpf : "";
    document.getElementById("dest-xnome").value = registro ? registro.xnome : "";
    document.getElementById("dest-fone").value = registro?.fone || "";
    document.getElementById("dest-indiedest").value = registro?.indiedest || "9";
    this.aoMudarIndIe(registro?.indiedest || "9");
    document.getElementById("dest-ie").value = registro?.ie || "";
    document.getElementById("dest-cep").value = registro?.cep || "";
    document.getElementById("dest-xlgr").value = registro?.xlgr || "";
    document.getElementById("dest-nro").value = registro?.nro || "";
    document.getElementById("dest-xbairro").value = registro?.xbairro || "";
    document.getElementById("dest-xmun").value = registro?.xmun || "";
    document.getElementById("dest-cmun").value = registro?.cmun || "";
    document.getElementById("dest-uf").value = registro?.uf || "";
    document.getElementById("dest-cpais").value = registro?.cpais || "1058";
    document.getElementById("dest-xpais").value = registro?.xpais || "Brasil";

    setTimeout(() => document.getElementById("dest-cnpj_cpf")?.focus(), 50);
  }

  async consultarCep(cepDigitado) {
    const cep = String(cepDigitado || "").replace(/\D/g, "");
    if (cep.length !== 8) return;

    try {
      const resp = await fetch(`https://viacep.com.br{cep}/json/`);
      const dados = await resp.json();
      if (dados.erro) return;

      if (dados.logradouro) document.getElementById("dest-xlgr").value = dados.logradouro.toUpperCase();
      if (dados.bairro) document.getElementById("dest-xbairro").value = dados.bairro.toUpperCase();
      if (dados.localidade) document.getElementById("dest-xmun").value = dados.localidade.toUpperCase();
      if (dados.ibge) document.getElementById("dest-cmun").value = dados.ibge;
      if (dados.uf) document.getElementById("dest-uf").value = dados.uf.toUpperCase();
      document.getElementById("dest-nro")?.focus();
    } catch (_) {
      // Falha silenciosa se estiver offline
    }
  }

  async salvar(event) {
    event.preventDefault();
    const msgErro = document.getElementById("dest-msg-erro");
    msgErro.textContent = "";

    const payload = {
      cnpj_cpf: document.getElementById("dest-cnpj_cpf").value,
      xnome: document.getElementById("dest-xnome").value,
      fone: document.getElementById("dest-fone").value || null,
      indiedest: document.getElementById("dest-indiedest").value,
      ie: document.getElementById("dest-ie").value || null,
      cep: document.getElementById("dest-cep").value || null,
      xlgr: document.getElementById("dest-xlgr").value || null,
      nro: document.getElementById("dest-nro").value || null,
      xbairro: document.getElementById("dest-xbairro").value || null,
      xmun: document.getElementById("dest-xmun").value || null,
      cmun: document.getElementById("dest-cmun").value || null,
      uf: document.getElementById("dest-uf").value || null,
      cpais: document.getElementById("dest-cpais").value || "1058",
      xpais: document.getElementById("dest-xpais").value || "Brasil",
    };

    try {
      const base = getApiDestinatarios();
      const url = this.editandoId ? `${base}/${this.editandoId}` : base;
      const method = this.editandoId ? "PUT" : "POST";

      const resp = await fetch(url, {
        method,
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });

      const data = await resp.json();
      if (!resp.ok) {
        msgErro.textContent = data.detail || "Erro ao salvar cliente.";
        return;
      }

      if (this.aoSalvarCallback) {
        const cb = this.aoSalvarCallback;
        this.aoSalvarCallback = null;
        this.fechar();
        cb(data);
        return;
      }

      this.voltarLista();
      await this.buscar(document.getElementById("dest-input-busca").value);
    } catch (err) {
      msgErro.textContent = "Falha de comunicação com o servidor.";
    }
  }

  async excluir(id, nome) {
    if (!confirm(`Deseja realmente excluir o cliente "${nome}"?`)) return;
    try {
      const resp = await fetch(`${getApiDestinatarios()}/${id}`, { method: "DELETE" });
      if (resp.ok) {
        await this.buscar(document.getElementById("dest-input-busca").value);
      }
    } catch (err) {
      alert("Erro ao excluir cliente.");
    }
  }
}

window.crudDestinatario = new CrudDestinatarioUI();

