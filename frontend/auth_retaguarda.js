// Salve este arquivo como auth_retaguarda.js

let terminalAtivo = { codigo: "CAIXA-01", serie: "1",tpamb: "2" };
// ==========================================================================
// RESOLUÇÃO DINÂMICA DA ORIGEM DO SERVIDOR (WINDOWS / LINUX / REDE LOCAL)
// ==========================================================================
const API_BASE = (window.location.protocol.startsWith("http") && window.location.origin !== "null")
    ? window.location.origin
    : "http://localhost:8000";

const API_URL = `${API_BASE}/api/v1`;
window.API_BASE = API_BASE;
window.API_URL = API_URL;

// Interceptor automático: redireciona qualquer chamada legada 'http://localhost:8000' para o host real
const _fetchOriginal = window.fetch.bind(window);
window.fetch = function (input, init) {
    if (typeof input === "string" && input.startsWith("http://localhost:8000")) {
        input = input.replace("http://localhost:8000", API_BASE);
    } else if (input instanceof Request && input.url.startsWith("http://localhost:8000")) {
        input = new Request(input.url.replace("http://localhost:8000", API_BASE), input);
    }
    return _fetchOriginal(input, init);
};
window.controlarServidorPdv = async function (acao = "reiniciar") {
  const isReiniciar = acao === "reiniciar";
  const textoConfirm = isReiniciar
    ? "Deseja REINICIAR o servidor do PDV agora?\n(Use isso após alterar o .env ou parâmetros de rede)"
    : "Deseja ENCERRAR o servidor do PDV agora?\n(O sistema ficará offline até você abrir o PDV_CPA_Server.exe novamente)";

  if (!confirm(textoConfirm)) return;

  try {
    const resp = await fetch(`${window.API_URL}/sistema/controle-servidor`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ acao }),
    });
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.detail || "Falha ao enviar comando ao servidor.");

    if (isReiniciar) {
      alert(data.mensagem);
      // Aguarda 3.5 segundos para o novo processo subir e recarrega a interface
      setTimeout(() => {
        window.location.reload();
      }, 3500);
    } else {
      document.body.innerHTML = `
        <div style="display:flex; flex-direction:column; align-items:center; justify-content:center; height:100vh; background:#0f172a; color:#f8fafc; font-family:sans-serif; text-align:center; padding:20px;">
          <h2 style="color:#38bdf8; margin-bottom:8px;">Servidor PDV Encerrado</h2>
          <p style="color:#cbd5e1; max-width:420px;">O processo foi finalizado com segurança e o banco de dados local foi salvo.</p>
          <p style="color:#94a3b8; font-size:13px; margin-top:16px;">Para voltar a operar, abra novamente o <b>PDV_CPA_Server.exe</b>.</p>
        </div>
      `;
    }
  } catch (err) {
    alert("Erro ao controlar servidor: " + err.message);
  }
};

document.addEventListener("DOMContentLoaded", async () => {
    injetarTelaLogin();
    injetarDrawerRetaguarda();

    const infoEl = document.getElementById("login-loja-info");
    const sel = document.getElementById("login-terminal");

    try {
        const res = await fetch(`${API_URL}/auth/config-login`);
        if (res.ok) {
            const cfg = await res.json();

            // Preenche a lista de terminais vindos do .env (TOTAL_CAIXAS_LOJA)
            sel.innerHTML = cfg.terminais.map(t =>
                `<option value="${t.codigo}" data-serie="${t.serie}" data-tpamb="${t.tpamb || "2"}">${t.label}</option>`
            ).join("");

            if (cfg.emitente) {
                infoEl.innerText = `${cfg.emitente.razao} • CNPJ: ${cfg.emitente.cnpj}`;
                infoEl.style.color = "#94a3b8";
                if (typeof atualizarTextoLojaNoDOM === "function") {
                    atualizarTextoLojaNoDOM(cfg.emitente.razao, cfg.emitente.cnpj);
                }
            } else {
                infoEl.innerText = "Sistema não inicializado • Acesso restrito ao Administrador/Suporte";
                infoEl.style.color = "#fbbf24";
                // Seleciona RETAGUARDA automaticamente quando o banco ainda está vazio
                sel.value = "RETAGUARDA";
            }
        } else {
            const err = await res.json();
            infoEl.innerText = err.detail || "Erro ao carregar configurações da loja.";
            infoEl.style.color = "#f43f5e";
        }
    } catch {
        infoEl.innerText = "Servidor offline • Modo Contingência Local";
        infoEl.style.color = "#fbbf24";
        sel.innerHTML = `<option value="CAIXA-01" data-serie="1">Caixa 01 (Contingência)</option>
        <option value="Suporte" data-serie="1">Suporte</option>
        <option value="Gerente" data-serie="1">Gerente</option>
        <option value="Admin" data-serie="1">Admin</option>`;
    }
    /* O catch acima deve ficar conforme abaixo depois dos testes. 
   } catch {
        infoEl.innerText = "Servidor offline • Modo Contingência Local";
        infoEl.style.color = "#fbbf24";
        sel.innerHTML = `<option value="CAIXA-01" data-serie="1">Caixa 01 (Offline)</option>`;
    }
    */
    const inpUser = document.getElementById("login-usuario");
    const inpGrupo = document.getElementById("login-grupo");
    const inpSenha = document.getElementById("login-senha");

    inpUser.addEventListener("keydown", e => { if (e.key === "Enter") inpGrupo.focus(); });
    inpGrupo.addEventListener("keydown", e => { if (e.key === "Enter") inpSenha.focus(); });
    inpSenha.addEventListener("keydown", e => { if (e.key === "Enter") validarLoginOperador(); });
    inpUser.focus();
});

function injetarTelaLogin() {
    const htmlLogin = `
    <div id="overlay-login-cpa" style="position:fixed;inset:0;background:rgba(2,6,23,0.97);display:flex;align-items:center;justify-content:center;z-index:9999;font-family:sans-serif;">
        <div style="background:#0f172a;border:1px solid #334155;padding:32px;border-radius:12px;width:400px;color:#f8fafc;box-shadow:0 20px 40px rgba(0,0,0,0.6);">
            <h2 style="margin:0;text-align:center;color:#38bdf8;font-size:20px;font-weight:bold;">Acesso ao Sistema PDV</h2>
            <p id="login-loja-info" style="text-align:center;color:#94a3b8;font-size:11px;margin:6px 0 18px 0;">Carregando loja...</p>
            
            <div id="login-msg-erro" style="display:none;background:#450a0a;border:1px solid #e11d48;color:#fecdd3;padding:10px;border-radius:6px;font-size:12px;margin-bottom:14px;font-weight:bold;"></div>

            <label style="display:block;font-size:12px;color:#cbd5e1;margin-bottom:4px;">Terminal / Caixa</label>
            <select id="login-terminal" style="width:100%;padding:9px;margin-bottom:12px;border-radius:6px;background:#1e293b;border:1px solid #475569;color:#fff;font-size:13px;"></select>

            <label style="display:block;font-size:12px;color:#cbd5e1;margin-bottom:4px;">Nome do Usuário</label>
            <input id="login-usuario" type="text" autocomplete="off" style="width:100%;padding:9px;margin-bottom:12px;border-radius:6px;background:#1e293b;border:1px solid #475569;color:#fff;font-size:13px;box-sizing:border-box;">

            <label style="display:block;font-size:12px;color:#cbd5e1;margin-bottom:4px;">Grupo</label>
            <input id="login-grupo" type="text" autocomplete="off" style="width:100%;padding:9px;margin-bottom:12px;border-radius:6px;background:#1e293b;border:1px solid #475569;color:#fff;font-size:13px;box-sizing:border-box;">

            <label style="display:block;font-size:12px;color:#cbd5e1;margin-bottom:4px;">Senha</label>
            <input id="login-senha" type="password" style="width:100%;padding:9px;margin-bottom:18px;border-radius:6px;background:#1e293b;border:1px solid #475569;color:#fff;font-size:13px;box-sizing:border-box;">

            <button onclick="validarLoginOperador()" style="width:100%;padding:11px;background:#0284c7;color:#fff;border:none;border-radius:6px;font-weight:bold;font-size:14px;cursor:pointer;">
                EFETUAR LOGIN (ENTER)
            </button>
            <button type="button" onclick="abrirAjudaNoLogin()"
                style="width:100%;margin-top:10px;padding:8px;background:#1e293b;color:#38bdf8;border:1px solid #334155;border-radius:6px;font-size:12px;font-weight:bold;cursor:pointer;">
                ❓ Manual e Atalhos do Sistema (Ajuda)
            </button>
        </div>
    </div>`;
    document.body.insertAdjacentHTML("beforeend", htmlLogin);
}
function abrirAjudaNoLogin() {
    if (!window.ajudaSistema || typeof window.ajudaSistema.abrir !== "function") {
        alert("Módulo de Ajuda (ui/ajuda-sistema.js) não foi carregado. Verifique o console (F12).");
        return;
    }
    window.ajudaSistema.abrir("atalhos");
    // Garante que o modal de ajuda fique acima do overlay de login (z-index: 9999)
    const modalAjuda = document.getElementById("modal-ajuda-sistema") || document.querySelector("[id*='ajuda']");
    if (modalAjuda) modalAjuda.style.zIndex = "10050";
}
function injetarDrawerRetaguarda() {
    if (document.getElementById("drawer-retaguarda")) return;
    const htmlDrawer = `
    <button id="btn-abrir-retaguarda" onclick="toggleDrawerRetaguarda()" style="display:none;position:fixed;bottom:14px;left:14px;z-index:9000;background:#0284c7;color:#fff;border:none;padding:8px 14px;border-radius:6px;font-weight:bold;font-size:12px;cursor:pointer;box-shadow:0 4px 12px rgba(0,0,0,0.4);">
        ☰ Menu Retaguarda
    </button>
    <div id="drawer-retaguarda" style="display:none;position:fixed;top:0;left:0;bottom:0;width:260px;background:#090d16;border-right:1px solid #1e293b;color:#f1f5f9;z-index:9500;padding:16px;overflow-y:auto;font-family:sans-serif;box-shadow:6px 0 20px rgba(0,0,0,0.6);">
        <div style="display:flex;justify-content:space-between;align-items:center;border-bottom:1px solid #1e293b;padding-bottom:10px;margin-bottom:12px;">
            <strong style="color:#38bdf8;font-size:15px;">Menu Retaguarda</strong>
            <button onclick="toggleDrawerRetaguarda()" style="background:none;border:none;color:#94a3b8;font-size:16px;cursor:pointer;">✕</button>
        </div>
        <div id="drawer-menu-dinamico" style="font-size:12px;line-height:1.8;"></div>
    </div>`;
    document.body.insertAdjacentHTML("beforeend", htmlDrawer);
}


function toggleDrawerRetaguarda() {
    let d = document.getElementById("drawer-retaguarda");
    if (!d) {
        injetarDrawerRetaguarda();
        d = document.getElementById("drawer-retaguarda");
    }
    const estaOculto = d.style.display === "none";
    d.style.display = estaOculto ? "block" : "none";
    document.body.style.paddingLeft = estaOculto ? "268px" : "8px";
    if (estaOculto && typeof window.renderizarMenuRetaguardaPorPerfil === "function") {
        window.renderizarMenuRetaguardaPorPerfil(window.operadorAtivo);
    }
}


async function validarLoginOperador() {
    const inpUser = document.getElementById("login-usuario");
    const inpGrupo = document.getElementById("login-grupo");
    const inpSenha = document.getElementById("login-senha");
    const selTerm = document.getElementById("login-terminal");
    const boxErro = document.getElementById("login-msg-erro");

    [inpUser, inpGrupo, inpSenha].forEach(el => el.style.borderColor = "#475569");
    boxErro.style.display = "none";

    try {
        const resp = await fetch(`${API_URL}/auth/login`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                usua_nome: inpUser.value,
                grupo: inpGrupo.value,
                usua_senha: inpSenha.value
            })
        });
        const data = await resp.json();

        if (!resp.ok) {
            const det = data.detail || {};
            boxErro.innerText = det.mensagem || "Falha na validação do login.";
            boxErro.style.display = "block";
            const campos = { usua_nome: inpUser, grupo: inpGrupo, usua_senha: inpSenha };
            if (campos[det.campo]) {
                campos[det.campo].style.borderColor = "#e11d48";
                campos[det.campo].focus();
            }
            return;
        }

        operadorAtivo = data.operador;
        const opt = selTerm.options[selTerm.selectedIndex];
        const tpambEscolhido = opt ? (opt.getAttribute("data-tpamb") || "2") : "2";
        const isProducao = tpambEscolhido === "1";

        terminalAtivo = {
            codigo: selTerm.value || "CAIXA-01",
            serie: opt ? (opt.getAttribute("data-serie") || "1") : "1",
            tpamb: tpambEscolhido, // "1" = Produção | "2" = Homologação
        };
        window.terminalAtivo = terminalAtivo;
        sessionStorage.setItem("pdv_terminal_ativo", JSON.stringify(terminalAtivo));

        document.getElementById("overlay-login-cpa").style.display = "none";

        const ehGrupoCaixa = (operadorAtivo.grupo_geral || "").trim().toUpperCase() === "CAIXA";
        const contPdv = document.getElementById("container-pdv");
        const contRet = document.getElementById("container-retaguarda");
        const drawer = document.getElementById("drawer-retaguarda");        
        const btnRet = document.getElementById("btn-abrir-retaguarda");

        if (ehGrupoCaixa) {
            if (contPdv) contPdv.classList.remove("hidden");
            if (contRet) contRet.classList.add("hidden");
            if (drawer) drawer.style.display = "none";
            if (btnRet) btnRet.style.display = "none";
            document.body.style.paddingLeft = "8px";

            const elOp = document.getElementById("header-operador-badge");
            const elCx = document.getElementById("header-terminal-badge");
            if (elOp) elOp.innerText = `Operador: ${operadorAtivo.usua_nome}`;
            if (elCx) elCx.innerText = `Caixa: ${terminalAtivo.codigo} (Série ${terminalAtivo.serie})`;

            // Atualiza dinamicamente o texto fixo "HOMOLOGAÇÃO" no cabeçalho do PDV
            const elAmb = document.getElementById("header-ambiente-badge") 
                || Array.from(contPdv.querySelectorAll("div, span, strong, b, p"))
                        .find(el => el.children.length === 0 && ["HOMOLOGAÇÃO", "PRODUÇÃO"].includes(el.textContent.trim().toUpperCase()));

            if (elAmb) {
                elAmb.innerText = isProducao ? "PRODUÇÃO" : "HOMOLOGAÇÃO";
                elAmb.style.color = isProducao ? "#15803d" : "#dc2626";
            }
            // Consulta o status real da SEFAZ (107 ou Offline) para o ambiente escolhido            
            atualizarStatusSefazTela(tpambEscolhido)

            const scanner = document.getElementById("input-scanner");
            if (scanner) scanner.focus();
        } else {
            if (contPdv) contPdv.classList.add("hidden");
            if (contRet) contRet.classList.remove("hidden");
            if (drawer) drawer.style.display = "block";
            if (btnRet) btnRet.style.display = "none";
                document.body.style.paddingLeft = "268px";
            if (typeof window.renderizarMenuRetaguardaPorPerfil === "function") {
                    window.renderizarMenuRetaguardaPorPerfil(operadorAtivo);
                }
            if ((operadorAtivo.grupo_geral || "").trim().toUpperCase() === "SUPORTE" && window.retImplantacao) {
                window.retImplantacao.abrir();
            }
            
            window.operadorAtivo = operadorAtivo;
            const perfilExibicao = operadorAtivo.grupo_geral || operadorAtivo.grupo_informado || "SUPORTE";
            const elRetInfo = document.getElementById("retaguarda-operador-info");
            if (elRetInfo) {
                elRetInfo.innerText = `Usuário: ${operadorAtivo.usua_nome} | Perfil: ${perfilExibicao} | Terminal: ${terminalAtivo.codigo}`;
            }
        }
    } catch {
        boxErro.innerText = "Erro de conexão com o backend Python.";
        boxErro.style.display = "block";
    }
}
async function atualizarStatusSefazTela(tpamb) {
    const contPdv = document.getElementById("container-pdv");
    const elStatus = document.getElementById("lbl-status-sefaz")
        || (contPdv && Array.from(contPdv.querySelectorAll("div, span, strong, b, p"))
            .find(el => el.children.length === 0 && el.textContent.includes("Serviço em Operação")));

    if (!elStatus) return;

    elStatus.innerText = "Consultando SEFAZ...";
    elStatus.style.color = "#b45309";

    try {
        const resp = await fetch(`${API_URL}/caixa/status-sefaz?tpamb=${encodeURIComponent(tpamb || "2")}`);
        const data = await resp.json();

        if (resp.ok && data.online) {
            elStatus.innerText = `${data.cstat} - ${data.xmotivo}`;
            elStatus.style.color = "#15803d"; // Verde (107 - Serviço em Operação)
        } else {
            elStatus.innerText = `${data.cstat || "OFF"} - ${data.xmotivo || "Contingência Local"}`;
            elStatus.style.color = "#dc2626"; // Vermelho (Fora do ar / Contingência)
        }
    } catch {
        elStatus.innerText = "OFFLINE - Contingência Local";
        elStatus.style.color = "#dc2626";
    }
}

function fazerLogoff() {
    // 1. Impede sair acidentalmente se houver venda em andamento no Caixa
    if (typeof carrinhoLocal !== "undefined" && carrinhoLocal.length > 0) {
        if (!confirm("Há itens abertos no carrinho. Deseja realmente sair?")) return;
    }

    // 2. Limpa a tela do PDV se a função existir no script principal
    if (typeof limparExibicaoTelas === "function") {
        limparExibicaoTelas();
    }

    // 3. Reseta o operador ativo
    operadorAtivo = null;

    // 4. Fecha o drawer da retaguarda, oculta o botão flutuante e remove o recuo da tela
    const drawer = document.getElementById("drawer-retaguarda");
    const btnRet = document.getElementById("btn-abrir-retaguarda");
    if (drawer) drawer.style.display = "none";
    if (btnRet) btnRet.style.display = "none";
    document.body.style.paddingLeft = "0px";

    // 5. Limpa o campo de senha e reabre o overlay de login
    const inpSenha = document.getElementById("login-senha");
    const boxErro = document.getElementById("login-msg-erro");
    const overlay = document.getElementById("overlay-login-cpa");

    if (inpSenha) inpSenha.value = "";
    if (boxErro) boxErro.style.display = "none";
    if (overlay) {
        overlay.style.display = "flex";
        const inpUser = document.getElementById("login-usuario");
        if (inpUser) inpUser.focus();
    }
}

// Garante que o atalho F10 funcione independentemente do perfil logado (Caixa ou Retaguarda)
window.addEventListener("keydown", function (e) {
    if (e.key === "F10" && operadorAtivo) {
        e.preventDefault();
        fazerLogoff();
    }
}, true);
