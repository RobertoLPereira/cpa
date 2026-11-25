// ==========================================================================
// UI/VALIDADORES.JS - Validação Global de Datas, Documentos e Campos
// ==========================================================================

export function validarDataBr(obj, { compara = "", outroCampo = null, sinal = "", mensagem = "" } = {}) {
  let valor = (obj.value || "").trim();
  if (!valor) return true;

  // Auto-formata se digitou apenas 8 números (ex: 12122027 -> 12/12/2027)
  if (/^\d{8}$/.test(valor)) {
    valor = `${valor.slice(0, 2)}/${valor.slice(2, 4)}/${valor.slice(4, 8)}`;
    obj.value = valor;
  }

  const m = /^(\d{2})\/(\d{2})\/(\d{4})$/.exec(valor);
  if (!m) {
    alert("Formato de data inválido! Use DD/MM/AAAA.");
    obj.value = "";
    obj.focus();
    return false;
  }

  const dia = parseInt(m[1], 10);
  const mes = parseInt(m[2], 10);
  const ano = parseInt(m[3], 10);

  if (ano < 1900 || mes < 1 || mes > 12 || dia < 1 || dia > 31) {
    alert("A data informada é inválida.");
    obj.value = "";
    obj.focus();
    return false;
  }

  // Checagem real de dias no mês e ano bissexto via objeto Date nativo
  const dtObj = new Date(ano, mes - 1, dia);
  if (dtObj.getFullYear() !== ano || dtObj.getMonth() !== mes - 1 || dtObj.getDate() !== dia) {
    alert(`O dia ${String(dia).padStart(2, "0")} é inválido para o mês ${String(mes).padStart(2, "0")}/${ano}.`);
    obj.value = "";
    obj.focus();
    return false;
  }

  const hoje = new Date();
  hoje.setHours(0, 0, 0, 0);

  if (compara === "Atual" && dtObj > hoje) {
    alert("A data informada é posterior à data atual.");
    obj.value = "";
    obj.focus();
    return false;
  }

  if (compara === "Anterior" && dtObj < hoje) {
    alert("A data informada é anterior à data atual.");
    obj.value = "";
    obj.focus();
    return false;
  }

  // Comparação segura entre dois campos de data (sem eval)
  if (sinal && outroCampo?.value) {
    const m2 = /^(\d{2})\/(\d{2})\/(\d{4})$/.exec(outroCampo.value.trim());
    if (m2) {
      const dtOutro = new Date(parseInt(m2[3], 10), parseInt(m2[2], 10) - 1, parseInt(m2[1], 10));
      const falhou =
        (sinal === ">" && dtObj > dtOutro) ||
        (sinal === "<" && dtObj < dtOutro) ||
        (sinal === ">=" && dtObj >= dtOutro) ||
        (sinal === "<=" && dtObj <= dtOutro) ||
        (sinal === "==" && dtObj.getTime() === dtOutro.getTime());

      if (falhou) {
        alert(`${mensagem} (${outroCampo.value})`);
        obj.value = "";
        obj.focus();
        return false;
      }
    }
  }

  return true;
}

/** Converte DD/MM/AAAA -> AAAA-MM-DD antes de enviar JSON para APIs Python */
export function dataBrParaIso(dataBr) {
  const m = /^(\d{2})\/(\d{2})\/(\d{4})$/.exec((dataBr || "").trim());
  return m ? `${m[3]}-${m[2]}-${m[1]}` : (dataBr || "").trim();
}

/** Converte AAAA-MM-DD (ou ISO completo) -> DD/MM/AAAA para exibir na tela */
export function isoParaDataBr(iso) {
  if (!iso) return "";
  const parteData = String(iso).slice(0, 10);
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(parteData);
  return m ? `${m[3]}/${m[2]}/${m[1]}` : parteData;
}

window.Validadores = {
  validarData: validarDataBr,
  dataBrParaIso,
  isoParaDataBr,
};
