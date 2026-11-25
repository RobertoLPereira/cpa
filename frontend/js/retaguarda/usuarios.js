// ==========================================================================
// RETAGUARDA/USUARIOS.JS - CRUD Gerado Automaticamente
// ==========================================================================

function getEndpoint() {
  return typeof API_URL !== "undefined"
    ? `${API_URL}/retaguarda/usuarios`
    : "http://localhost:8000/api/v1/retaguarda/usuarios";
}

let timerBusca = null;
export async function duplicarUsuario(id) {
  try {
    const resp = await fetch(`${getEndpoint()}/${id}`);
    const reg = await resp.json();
    if (!resp.ok) throw new Error(reg.detail || "Erro ao carregar usuário base.");

    // Abre o formulário em modo NOVO (itemId = null -> fará POST ao salvar)
    await abrirFormUsuarios(null);

    const form = document.getElementById("form-ret-usuarios");
    if (!form) return;

    const camposCopiar = [
      "usua_cliente", "usua_grupo_geral", "usua_grupo_pdv",
      "lembrete", "dias_validade", "usua_obs", "situacao",
      "modelonfe", "nivel", "alterar_qtde"
    ];

    camposCopiar.forEach((campo) => {
      const el = form.querySelector(`[name="${campo}"]`);
      if (el && reg[campo] !== null && reg[campo] !== undefined) {
        el.value = reg[campo];
      }
    });

    // Limpa nome e senha para preencher os dados da nova pessoa
    const inpNome = form.querySelector('[name="usua_nome"]');
    const inpSenha = form.querySelector('[name="usua_senha"]');
    if (inpNome) {
      inpNome.value = "";
      inpNome.focus();
    }
    if (inpSenha) inpSenha.value = "";
  } catch (e) {
    alert("Falha ao duplicar perfil: " + e.message);
  }
}

export async function abrirListaUsuarios() {
  const container = document.getElementById("view-modulo-retaguarda");
  if (!container) return;

  container.innerHTML = `
    <div style="display:flex; justify-content:space-between; align-items:center; border-bottom:2px solid #cbd5e1; padding-bottom:10px; margin-bottom:12px;">
      <h3 style="color:var(--cor-secundaria); font-size:18px; margin:0;">CADASTRO DE USUARIOS</h3>
      <button onclick="window.retUsuarios.abrirForm(null)" class="btn-pdv" style="height:36px; padding:0 16px; color:#006600;">
        + NOVO REGISTRO
      </button>
    </div>

    <div style="display:flex; gap:8px; margin-bottom:10px;">
      <input id="ret-busca-usuarios" type="text" placeholder="Digite 3+ caracteres para pesquisar..."
             style="flex:1; height:32px; padding:0 10px; border:2px inset #808080; background:#ffff99; font-weight:bold;" />
      <button onclick="window.retUsuarios.buscar()" class="btn-pdv" style="height:32px; padding:0 14px;">Pesquisar</button>
    </div>

    <div style="border:2px inset #808080; max-height:calc(100vh - 245px); overflow-y:auto; background:#fff;">
      <table class="tabela-produtos">
        <thead>
          <tr>
            <th>Nome</th>
            <th>Empresa</th>
            <th>Grupo Geral</th>
            <th>PDV Grupo</th>
            <th>Senha</th>
            <th>Cadastrado em</th>
            <th style="width:110px; text-align:center;">Ações</th>
          </tr>
        </thead>
        <tbody id="ret-tbody-usuarios"></tbody>
      </table>
    </div>
  `;

  const inp = document.getElementById("ret-busca-usuarios");
  inp.addEventListener("input", (e) => {
    clearTimeout(timerBusca);
    const t = e.target.value.trim();
    if (t.length >= 3 || t.length === 0) {
      timerBusca = setTimeout(() => buscarUsuarios(), 250);
    }
  });

  await buscarUsuarios();
}

export async function buscarUsuarios() {
  const termo = document.getElementById("ret-busca-usuarios")?.value || "";
  const tbody = document.getElementById("ret-tbody-usuarios");
  if (!tbody) return;

  try {
    const resp = await fetch(`${getEndpoint()}?q=${encodeURIComponent(termo)}`);
    const data = await resp.json();
    const lista = data.registros || [];

    if (lista.length === 0) {
      tbody.innerHTML = `<tr><td colspan="7" style="text-align:center; padding:20px;">Nenhum registro encontrado.</td></tr>`;
      return;
    }

    tbody.innerHTML = lista.map((r) => `
      <tr>
        <td>${r.usua_nome ?? ''}</td>
          <td>${r.usua_cliente ?? ''}</td>
          <td>${r.usua_grupo_geral ?? ''}</td>
          <td>${r.usua_grupo_pdv ?? ''}</td>
          <td>${r.usua_senha ?? ''}</td>
          <td>${r.data_cadastro ?? ''}</td>
        <td style="text-align:center;white-space:nowrap;">
          <button onclick="window.retUsuarios.abrirForm('${r.id_usuario}')" class="btn-pdv" style="padding:2px 6px;">Editar</button>
          <button onclick="window.retUsuarios.duplicar(${r.id_usuario})" class="btn-pdv" style="padding:2px 6px; color:#0284c7;" title="Criar novo usuário copiando este perfil">📋 Duplicar</button>
          <button onclick="window.retUsuarios.excluir('${r.id_usuario}')" class="btn-pdv" style="padding:2px 6px; color:#cc0000;">X</button>
        </td>
      </tr>
    `).join("");
  } catch (e) {
    tbody.innerHTML = `<tr><td colspan="7" style="text-align:center; color:#cc0000;">${e.message}</td></tr>`;
  }
}

export async function abrirFormUsuarios(itemId = null) {
  let reg = {};
  if (itemId) {
    const resp = await fetch(`${getEndpoint()}/${itemId}`);
    if (resp.ok) reg = await resp.json();
  }

  const container = document.getElementById("view-modulo-retaguarda");
  const estiloInput = "width:100%; height:30px; padding:0 6px; border:1px inset #808080; font-weight:bold;";
  const estiloLabel = "display:block; font-size:11px; font-weight:bold; color:var(--cor-primaria); margin-bottom:2px;";

  container.innerHTML = `
    <div style="display:flex; justify-content:space-between; align-items:center; border-bottom:2px solid #cbd5e1; padding-bottom:8px; margin-bottom:12px;">
      <h3 style="color:var(--cor-secundaria); margin:0;">${itemId ? "EDITAR" : "NOVO"} - USUARIOS</h3>
      <button onclick="window.retUsuarios.abrirLista()" class="btn-pdv" style="height:32px; padding:0 14px;">← Voltar</button>
    </div>

    <form id="form-ret-usuarios" class="bevel-panel" style="padding:14px;">
      <div style="display:grid; grid-template-columns:repeat(3, 1fr); gap:12px;">
        <div><label style="${estiloLabel}">Nome</label><input name="usua_nome" type="text" value="${reg.usua_nome ?? ''}"  style="${estiloInput} " /></div>
        <div><label style="${estiloLabel}">Empresa</label><input name="usua_cliente" type="number" step="1" value="${reg.usua_cliente ?? 0}"  style="${estiloInput}  text-align:right;" /></div>
        <div><label style="${estiloLabel}">Grupo geral</label><input name="usua_grupo_geral" type="text" value="${reg.usua_grupo_geral ?? ''}"  style="${estiloInput} " /></div>
        <div><label style="${estiloLabel}">PDV Grupo</label><input name="usua_grupo_pdv" type="text" value="${reg.usua_grupo_pdv ?? ''}"  style="${estiloInput} " /></div>
        <!--div><label style="${estiloLabel}">Senha</label><input name="usua_senha" type="text" value="**********"  style="${estiloInput} " /></div-->
        <div><label style="${estiloLabel}">Senha</label><input name="usua_senha" type="text" value="${reg.usua_senha ?? ''}"  style="${estiloInput} " /></div>
        <div>
          <label style="${estiloLabel}">Cadastrado em</label>
          <input id="usua-data-cadastro" name="data_cadastro" type="text" readonly
                 value="${window.Validadores ? window.Validadores.isoParaDataBr(reg.data_cadastro) : (reg.data_cadastro ?? '')}"
                 style="${estiloInput} background:#e2e8f0; color:#475569;" />
        </div>
        <div>
          <label style="${estiloLabel}">Ult. Gravação</label>
          <input id="usua-ult-gravacao" name="ult_gravacao" type="text" readonly
                 value="${window.Validadores ? window.Validadores.isoParaDataBr(reg.ult_gravacao) : (reg.ult_gravacao ?? '')}"
                 style="${estiloInput} background:#e2e8f0; color:#475569;" />
        </div>
        <div><label style="${estiloLabel}">Lembrete</label><input name="lembrete" type="text" value="${reg.lembrete ?? ''}"  style="${estiloInput} " /></div>
        <div><label style="${estiloLabel}">Validade em dias</label><input name="dias_validade" type="number" step="1" value="${reg.dias_validade ?? 0}"  style="${estiloInput}  text-align:right;" /></div>
        <div>
          <label style="${estiloLabel}">Validade Senha(DD/MM/AAAA)</label>
          <input id="usua-validade-senha" name="validade_senha" type="text" maxlength="10" placeholder="DD/MM/AAAA"
                 value="${window.Validadores ? window.Validadores.isoParaDataBr(reg.validade_senha) : (reg.validade_senha ?? '')}"
                 onblur="window.Validadores && window.Validadores.validarData(this, { compara: 'Anterior', outroCampo: document.getElementById('usua-ult-gravacao') || document.getElementById('usua-data-cadastro'), sinal: '<', mensagem: 'A validade da senha não pode ser anterior à data de cadastro/alteração!' })"
                 style="${estiloInput}" />
        </div>
        <div><label style="${estiloLabel}">Foto</label><input name="usua_foto" type="text" value="${reg.usua_foto ?? ''}"  style="${estiloInput} " /></div>
        <div><label style="${estiloLabel}">Observação</label><input name="usua_obs" type="text" value="${reg.usua_obs ?? ''}"  style="${estiloInput} " /></div>
        <div><label style="${estiloLabel}">Situação</label><input name="situacao" type="text" value="${reg.situacao ?? ''}"  style="${estiloInput} " /></div>
        <div><label style="${estiloLabel}">Configuração</label><input name="usua_config1" type="text" value="${reg.usua_config1 ?? ''}"  style="${estiloInput} " /></div>
        <div><label style="${estiloLabel}">Modelo da NFe</label><input name="modelonfe" type="text" value="${reg.modelonfe ?? ''}"  style="${estiloInput} " /></div>
        <div><label style="${estiloLabel}">Nível</label><input name="nivel" type="text" value="${reg.nivel ?? ''}"  style="${estiloInput} " /></div>
        <div><label style="${estiloLabel}">Alt. Quantidade</label><input name="alterar_qtde" type="text" value="${reg.alterar_qtde ?? ''}"  style="${estiloInput} " /></div>
      </div>
      <div style="margin-top:16px; display:flex; justify-content:flex-end; gap:10px; border-top:1px solid #cbd5e1; padding-top:12px;">
        <button type="button" onclick="window.retUsuarios.abrirLista()" class="btn-pdv" style="height:36px; width:110px; color:#cc0000;">Cancelar</button>
        <button type="submit" class="btn-pdv" style="height:36px; width:150px; color:#006600;">SALVAR</button>
      </div>
    </form>
  `;

    document.getElementById("form-ret-usuarios").addEventListener("submit", async (e) => {
    e.preventDefault();
    const inpValidade = document.getElementById("usua-validade-senha");
    const inpRef = document.getElementById("usua-ult-gravacao")?.value
      ? document.getElementById("usua-ult-gravacao")
      : document.getElementById("usua-data-cadastro");

    if (inpValidade && window.Validadores) {
      const ok = window.Validadores.validarData(inpValidade, {
        compara: "Anterior",
        outroCampo: inpRef,
        sinal: "<",
        mensagem: "A validade da senha não pode ser anterior à data de cadastro/alteração!"
      });
      if (!ok) return;
    }

    const payload = Object.fromEntries(new FormData(e.target).entries());
    if (window.Validadores && payload.validade_senha) {
      payload.validade_senha = window.Validadores.dataBrParaIso(payload.validade_senha);
    }

    const url = itemId ? `${getEndpoint()}/${itemId}` : getEndpoint();
    const method = itemId ? "PUT" : "POST";

    const resp = await fetch(url, {
      method,
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload)
    });
    const res = await resp.json();
    if (!resp.ok) return alert("Erro: " + (res.detail || "Falha ao salvar."));

    alert(res.mensagem);
    await abrirListaUsuarios();
  });
}

export async function excluirUsuarios(itemId) {
  if (!confirm("Confirma a exclusão deste registro?")) return;
  const resp = await fetch(`${getEndpoint()}/${itemId}`, { method: "DELETE" });
  const res = await resp.json();
  if (!resp.ok) return alert("Erro: " + (res.detail || "Falha ao excluir."));
  alert(res.mensagem);
  await buscarUsuarios();
}

window.retUsuarios = {
  abrirLista: abrirListaUsuarios,
  buscar: buscarUsuarios,
  abrirForm: abrirFormUsuarios,
  excluir: excluirUsuarios,
  duplicar: duplicarUsuario
};