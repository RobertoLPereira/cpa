// ==========================================================================
// RETAGUARDA/NCM-SETORES.JS - Motor Semântico Unificado via JSON (v4.0)
// ==========================================================================
const URL_BASE_FISCAL_JSON = "/data/base_fiscal_ncm.json";
const API_FISCAL_BASE = "http://localhost:8000/api/v1/retaguarda/fiscal";
//const STOPWORDS = new Set(["de", "da", "do", "das", "dos", "para", "com", "sem", "em", "ou", "tipo", "outros", "outras"]);
const STOPWORDS = new Set(["outros", "outras"]);

let BASE_FISCAL_CACHE = null;
let promessaCarga = null;

export async function carregarBaseFiscalJson(forcarReload = false) {
  if (BASE_FISCAL_CACHE && !forcarReload) return BASE_FISCAL_CACHE;
  if (promessaCarga && !forcarReload) return promessaCarga;

  promessaCarga = fetch(`${URL_BASE_FISCAL_JSON}?v=${forcarReload ? Date.now() : "1"}`)
    .then((r) => (r.ok ? r.json() : null))
    .then((data) => {
      if (data && data.ncms) BASE_FISCAL_CACHE = data;
      promessaCarga = null;
      return BASE_FISCAL_CACHE;
    })
    .catch(() => {
      promessaCarga = null;
      return null;
    });

  return promessaCarga;
}

carregarBaseFiscalJson();

export function normalizarTextoSemAcento(txt) {
  return String(txt || "")
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase()
    .replace(/[^a-z0-9\s]/g, " ")
    .replace(/\s+/g, " ")
    .trim();
}

function expandirDescricaoComSinonimos(texto) {
  const norm = normalizarTextoSemAcento(texto);
  const sinonimos = BASE_FISCAL_CACHE?.sinonimos || {};
  const extras = [];
  for (const [chave, lista] of Object.entries(sinonimos)) {
    if (norm.includes(chave) || lista.some((s) => norm.includes(s))) {
      extras.push(chave, ...lista);
    }
  }
  return `${norm} ${extras.join(" ")}`.trim();
}

function extrairTokensRelevantes(texto) {
  return new Set(
    expandirDescricaoComSinonimos(texto)
      .split(" ")
      .filter((t) => t.length >= 3 && !STOPWORDS.has(t))
  );
}
export function analyzeNcm(ncmInput, descricaoProduto = "") {
  const digits = String(ncmInput || "").replace(/\D/g, "");
  if (digits.length !== 8 || !BASE_FISCAL_CACHE?.ncms?.[digits]) return null;

  const item = BASE_FISCAL_CACHE.ncms[digits];
  const lc214 = { ...item.lc214 };
  let exAplicado = "";
  let ibptFed = item.ibpt.fed;
  let ibptEst = item.ibpt.est;
  let alertaCondicional = "";
  let resumoLegal = lc214.exigencia_legal || `Enquadramento ${lc214.anexo} (LC 214/2025).`;

  if (lc214.tipo_regra === "CONDICIONAL_EX") {
    const tokensProd = extrairTokensRelevantes(descricaoProduto);
    const tokensLei = extrairTokensRelevantes(lc214.exigencia_legal || "");
    const tokensBrutos = new Set(
      normalizarTextoSemAcento(descricaoProduto)
        .split(" ")
        .filter((t) => t.length >= 3 && !STOPWORDS.has(t))
    );

    const ignorar = new Set(["congelado", "assado", "fresco", "unidade", "pacote", "kg", "un"]);
    const termosEstranhos = [...tokensBrutos].filter((t) => !tokensLei.has(t) && !ignorar.has(t));
    const intersecLei = [...tokensProd].filter((t) => tokensLei.has(t));
    const atendeLei = intersecLei.length >= 2 && termosEstranhos.length === 0;

    let melhorEx = null;
    for (const [exCod, exInfo] of Object.entries(item.ex_tipi || {})) {
      const tokensEx = extrairTokensRelevantes(exInfo.desc);
      const intersecEx = [...tokensProd].filter((t) => tokensEx.has(t));
      if (intersecEx.length >= 2 && exInfo.pRedAliq > 0) {
        melhorEx = [exCod, exInfo];
        break;
      }
    }

    if (melhorEx && atendeLei) {
      const [exCod, exInfo] = melhorEx;
      exAplicado = exCod;
      ibptFed = exInfo.ibpt_fed;
      ibptEst = exInfo.ibpt_est;
      Object.assign(lc214, { anexo: exInfo.anexo, cst: exInfo.cst, cClassTrib: exInfo.cClassTrib, pRedAliq: exInfo.pRedAliq });
      resumoLegal = `✅ Atende à condição legal (Ex ${exCod}): ${exInfo.desc}.`;
    } else if (atendeLei) {
      Object.assign(lc214, { anexo: "Anexo I - Cesta Básica (Condição Atendida)", cst: "200", cClassTrib: "200001", pRedAliq: 100 });
      resumoLegal = `✅ Enquadrado na exigência legal: ${lc214.exigencia_legal}.`;
    } else {
      alertaCondicional = `⚠️ NCM ${digits} exige "${lc214.exigencia_legal}" para alíquota zero. Como "${descricaoProduto || "item"}" diverge da descrição legal, aplica-se ${lc214.anexo} (CST ${lc214.cst}).`;
    }
  }

  // Acrescenta critérios das NESH e Pareceres OMA no painel técnico do Cadastro
  const extrasJuridicos = [];
  if (item.nesh) extrasJuridicos.push(`📘 <b>NESH:</b> ${item.nesh}`);
  if (item.oma) extrasJuridicos.push(`🌐 <b>Parecer OMA:</b> ${item.oma}`);
  const resumoCompleto = extrasJuridicos.length > 0
    ? `${resumoLegal}<div style="margin-top:6px;padding-top:6px;border-top:1px dashed #334155;font-size:11px;color:#cbd5e1;">${extrasJuridicos.join("<br>")}</div>`
    : resumoLegal;

  const corBadge = lc214.indMonofasico ? "#f472b6" : lc214.pRedAliq === 100 ? "#4ade80" : lc214.pRedAliq === 60 ? "#38bdf8" : "#94a3b8";

  return {
    digits,
    ex: exAplicado,
    descricaoCurta: item.d_curta,
    descricaoReversa: item.d_rev,
    aliqIpi: item.ipi,
    ibptFed,
    ibptEst,
    alertaCondicional,
    sector: { setor: lc214.setor, cestaBasicaResumo: resumoCompleto, alertaFiscal: alertaCondicional },
    sugestaoFiscal: {
      cst: lc214.cst,
      cClassTrib: lc214.cClassTrib,
      pRedAliq: lc214.pRedAliq,
      indMonofasico: lc214.indMonofasico || 0,
      enquadramento: `${lc214.anexo} (Red. ${lc214.pRedAliq}%)`,
      corBadge,
    },
  };
}

export function sugerirNcmPorDescricao(descricaoInput, limite = 12) {
  const termo = normalizarTextoSemAcento(descricaoInput);
  if (termo.length < 2 || !BASE_FISCAL_CACHE?.ncms) return [];

  const palavrasDigitadas = termo.split(" ").filter((t) => t.length >= 2 && !STOPWORDS.has(t));
  const tokensExpandidos = [...extrairTokensRelevantes(termo)];
  const hits = [];

  for (const [ncm, item] of Object.entries(BASE_FISCAL_CACHE.ncms)) {
    // Prioriza a descrição oficial TIPI + sinônimos expandidos (sem depender da NESH gigante)
    const descOficialNorm = normalizarTextoSemAcento(`${item.d_rev || ""} ${item.d_curta || ""}`);
    const descComSinonimos = expandirDescricaoComSinonimos(descOficialNorm);

    let score = descOficialNorm.includes(termo) ? 100 : 0;
    let qtdPalavrasExatas = 0;

    for (const p of palavrasDigitadas) {
      if (descOficialNorm.includes(p)) {
        qtdPalavrasExatas++;
        score += 40;
      } else if (descComSinonimos.includes(p)) {
        qtdPalavrasExatas++;
        score += 30; // Encontrou via sinônimo de mercadinho (ex: "bergamota" -> "tangerina")
      }
    }

    // Bônus alto quando o NCM contém TODAS as palavras digitadas
    if (palavrasDigitadas.length > 1 && qtdPalavrasExatas === palavrasDigitadas.length) {
      score += 120;
    }

    for (const tk of tokensExpandidos) {
      if (descComSinonimos.includes(tk)) score += 10;
    }

    if (score > 0) hits.push({ score, res: analyzeNcm(ncm, descricaoInput) });
  }

  return hits.sort((a, b) => b.score - a.score).slice(0, limite).map((h) => h.res);
}

export async function recompilarBaseFiscalJsonNoServidor() {
  const resp = await fetch(`${API_FISCAL_BASE}/compilar-json`, { method: "POST" });
  const data = await resp.json();
  if (!resp.ok) throw new Error(data.detail || "Falha ao compilar JSON.");
  await carregarBaseFiscalJson(true);
  return data;
}
