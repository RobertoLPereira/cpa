// ==========================================================================
// RETAGUARDA/NCM-SETORES.JS - Classificador Inteligente LC 214/2025 (v2.0)
// ==========================================================================

export const SUPERMARKET_SECTORS = [
  {
    setor: "Açougue e Peixaria",
    capitulos: ["02", "03"],
    exemplos: "Carnes bovinas, suínas, aves, peixes e crustáceos",
    cestaBasicaResumo: "Carnes bovina, suína, ovina, caprina e aves (exceto foie gras); Peixes comuns (exceto salmão, atum, bacalhau, hadoque, saithe e ovas).",
    alertaFiscal: "Itens de exceção (salmão, bacalhau, atum, foie gras) NÃO têm alíquota zero; enquadram-se na redução de 60% (Anexo VII).",
    anexo1Prefixes: ["0201", "0202", "0203", "0204", "02061000", "02062", "02063000", "02064", "02068000", "02069000", "0207", "020910", "02099000", "02101", "02102000", "0210991", "02109920", "02109990", "0302", "0303", "0304"],
    anexo1Excecoes: ["02074300", "02075300", "03021", "03023", "03025100", "03025200", "03025300", "03029", "03031", "03034", "03036300", "03036400", "03036500", "03039", "03044", "03045", "03047", "03048", "03049"],
    red60Prefixes: ["02", "03"],
  },
  {
    setor: "Laticínios, Ovos e Mel",
    capitulos: ["04"],
    exemplos: "Leite, queijos, iogurtes, manteiga, ovos e mel",
    cestaBasicaResumo: "Leite fluido/em pó, manteiga (0405.10.00) e queijos comuns têm alíquota zero (Anexo I). Ovos (0407) têm alíquota zero pelo Anexo XV. Mel natural (0409) tem redução de 60%.",
    anexo1Prefixes: ["04011010", "04011090", "04012010", "04012090", "04014010", "04015010", "04021010", "04021090", "04022110", "04022120", "04022910", "04022920", "04051000", "04061010", "04061090", "04062000", "04069010", "04069020", "04069030"],
    anexo1Excecoes: [],
    anexo15Prefixes: ["0407"],
    red60Prefixes: ["0403", "0404", "040520", "040590", "0406", "0409"],
  },
  {
    setor: "Hortifrúti (Legumes, Verduras e Frutas)",
    capitulos: ["07", "08"],
    exemplos: "Legumes, verduras, raízes, frutas frescas, feijões",
    cestaBasicaResumo: "Feijões (0713.33/35) no Anexo I. Demais hortícolas frescos (Cap. 07) e frutas frescas (Cap. 08) possuem alíquota zero pelo Anexo XV.",
    anexo1Prefixes: ["07133319", "07133329", "07133399", "07133590"],
    anexo1Excecoes: [],
    anexo15Prefixes: ["0701", "0702", "0703", "0704", "0705", "0706", "0707", "0708", "0709", "0710", "0714", "0801", "0802", "0803", "0804", "0805", "0806", "0807", "0808", "0809", "0810"],
    red60Prefixes: ["0711", "0712", "0713", "0811", "0813"],
  },
  {
    setor: "Cesta Básica (Arroz e Feijão)",
    capitulos: ["07", "10"],
    prefixos4: ["1006", "0713"],
    exemplos: "Arroz e Feijão",
    cestaBasicaResumo: "Arroz (1006.20, 1006.30, 1006.40.00) e Feijões (0713.33.19, 0713.33.29, 0713.33.99, 0713.35.90) — Alíquota Zero Anexo I.",
    anexo1Prefixes: ["07133319", "07133329", "07133399", "07133590", "100620", "100630", "10064000"],
    anexo1Excecoes: [],
    red60Prefixes: ["0713", "1006"],
  },
  {
    setor: "Mercearia Básica (Café, Farinhas e Grãos)",
    capitulos: ["09", "10", "11"],
    exemplos: "Café, mate, chá, milho, aveia, farinhas, amidos",
    cestaBasicaResumo: "Café (09.01), Mate (09.03), Farinha de trigo (1101.00.10), Farinha/grumos de milho, Aveia e Farinha de mandioca — Anexo I.",
    anexo1Prefixes: ["0901", "0903", "100620", "100630", "10064000", "11010010", "11022000", "11029000", "11031300", "11041200", "11041900", "11042200", "11042300", "11062000"],
    anexo1Excecoes: [],
    red60Prefixes: ["0902", "1101", "1102", "1103", "1104", "1105", "1106", "1108"],
  },
  {
    setor: "Óleos e Gorduras",
    capitulos: ["15"],
    exemplos: "Óleo de soja, azeite de oliva, margarina, óleo de babaçu",
    cestaBasicaResumo: "Margarina (1517.10.00) e Óleo de babaçu (1513.21.20) têm alíquota zero (Anexo I). Óleo de soja (1507), milho (1515) e azeite (1509) têm redução de 60% (Anexo VII).",
    anexo1Prefixes: ["15132120", "15171000"],
    anexo1Excecoes: [],
    red60Prefixes: ["1507", "1508", "1509", "1510", "1511", "1512", "1513", "1514", "1515", "1516", "1517"],
  },
  {
    setor: "Embutidos e Conservas",
    capitulos: ["16"],
    exemplos: "Salsicha, presunto, linguiça, atum/sardinha em lata",
    cestaBasicaResumo: "Nenhum item possui alíquota zero no Anexo I. Produtos cárneos e pescados processados para alimentação humana possuem redução de 60% (Anexo VII).",
    anexo1Prefixes: [],
    anexo1Excecoes: [],
    red60Prefixes: ["1601", "1602", "1604", "1605"],
  },
  {
    setor: "Doces, Massas, Padaria e Bebidas Lácteas/Sucos",
    capitulos: ["17", "18", "19", "20", "21"],
    exemplos: "Açúcar, chocolates, macarrão, biscoitos, pães, sucos naturais, café solúvel",
    cestaBasicaResumo: "Açúcar (1701.14/99), Fórmulas infantis, Pré-mistura pão francês (1901.20), Massas secas (1902.1), Tapioca (1903.00.00), Pão francês (1905.90.90) e Café solúvel (2101.1) — Anexo I.",
    anexo1Prefixes: ["17011400", "17019900", "19011010", "19011090", "19012010", "19012090", "19019090", "19021", "19030000", "19059090", "21011", "21069090"],
    anexo1Excecoes: [],
    red60Prefixes: ["1701", "1901", "1902", "1904", "1905", "2001", "2005", "2007", "2008", "2009"],
  },
  {
    setor: "Bebidas e Vinagres",
    capitulos: ["22"],
    exemplos: "Água, refrigerantes, sucos, cervejas, vinhos, destilados",
    cestaBasicaResumo: "Não consta no Anexo I.",
    alertaFiscal: "Atenção: Refrigerantes, cervejas e bebidas alcoólicas/açucaradas sujeitam-se à alíquota integral + Imposto Seletivo (IS).",
    anexo1Prefixes: [],
    anexo1Excecoes: [],
  },
  {
    setor: "Ração Animal (Pet)",
    capitulos: ["23"],
    exemplos: "Rações e petiscos para cães e gatos",
    cestaBasicaResumo: "Não aplicável (Anexo I restringe-se à alimentação humana).",
    alertaFiscal: "Tributação integral (não entra nas reduções da cesta básica humana).",
    anexo1Prefixes: [],
    anexo1Excecoes: [],
  },
  {
    setor: "Tabacos e Cigarros",
    capitulos: ["24"],
    exemplos: "Charutos, cigarrilhas e cigarros",
    cestaBasicaResumo: "Não aplicável (Regime Monofásico / Imposto Seletivo).",
    monofasico: true,
    anexo1Prefixes: [],
    anexo1Excecoes: [],
  },
  {
    setor: "Sal, Terras e Pedras",
    capitulos: ["25", "26"],
    exemplos: "Sal de cozinha, Britas, Cimento",
    cestaBasicaResumo: "Sal iodado para consumo humano (2501.00.20 e 2501.00.90) — Anexo I.",
    anexo1Prefixes: ["25010020", "25010090"],
    anexo1Excecoes: [],
  },
  {
    setor: "Combustíveis Minerais e GLP",
    capitulos: ["27"],
    exemplos: "Gás de cozinha (GLP), gasolina, diesel, lubrificantes",
    cestaBasicaResumo: "Não aplicável (Tributação Monofásica específica).",
    monofasico: true,
    anexo1Prefixes: [],
    anexo1Excecoes: [],
  },
  {
    setor: "Perfumaria e Higiene Pessoal",
    capitulos: ["33"],
    exemplos: "Shampoos, sabonetes, cremes dentais, desodorantes",
    cestaBasicaResumo: "Não consta no Anexo I. Dentifrícios/creme dental (3306) possuem redução de 60% (Anexo IV).",
    anexo1Prefixes: [],
    anexo1Excecoes: [],
    red60Prefixes: ["3306"],
  },
  {
    setor: "Limpeza e Lavanderia",
    capitulos: ["34", "38"],
    exemplos: "Sabão em pó, detergentes, água sanitária, desinfetantes",
    cestaBasicaResumo: "Não consta no Anexo I. Sabões de higiene pessoal (3401) e água sanitária (2828.90.11) possuem redução de 60% (Anexo IV).",
    anexo1Prefixes: [],
    anexo1Excecoes: [],
    red60Prefixes: ["3401", "28289011"],
  },
  {
    setor: "Descartáveis e Papéis",
    capitulos: ["39", "48"],
    exemplos: "Sacos de lixo, copos plásticos, papel higiênico, guardanapos",
    cestaBasicaResumo: "Papel higiênico (4818.10.00) possui redução de 60% (Anexo IV).",
    anexo1Prefixes: [],
    anexo1Excecoes: [],
    red60Prefixes: ["48181000"],
  },
  {
    setor: "Fraldas, Absorventes e Escovas Dentais",
    capitulos: ["96"],
    prefixos4: ["9619", "9603"],
    exemplos: "Fraldas descartáveis, absorventes higiênicos (9619) e escovas dentais (9603.21)",
    cestaBasicaResumo: "Fraldas e absorventes (9619) e escovas dentais (9603.21.00) possuem redução de 60% (Anexo IV).",
    anexo1Prefixes: [],
    anexo1Excecoes: [],
    red60Prefixes: ["9619", "96032100"],
  },
  {
    setor: "Bazar, Utilidades e Demais Capítulos",
    capitulos: ["12", "13", "14", "29", "32", "35", "37", "42", "44", "50", "51", "52", "53", "54", "55", "56", "57", "58", "59", "60", "61", "62", "63", "64", "65", "66", "67", "68", "69", "70", "71", "72", "73", "74", "75", "76", "80", "82", "83", "84", "85", "90", "91", "92", "93", "94", "95", "96", "97"],
    exemplos: "Utilidades domésticas, bazar, ferramentas, vestuário, móveis, brinquedos",
    cestaBasicaResumo: "Não aplicável (Tributação Integral).",
    anexo1Prefixes: [],
    anexo1Excecoes: [],
  },
];
export function analyzeNcm(ncmInput) {
  const digits = String(ncmInput || "").replace(/\D/g, "");
  if (digits.length < 2) return null;

  const chapter = digits.slice(0, 2);
  const pref4 = digits.slice(0, 4);

  // Ordena setores colocando quem tem match exato de 4 dígitos (prefixos4) primeiro
  const matchingSectors = SUPERMARKET_SECTORS
    .filter((s) => s.capitulos.includes(chapter) || (s.red60Prefixes || []).some((p) => digits.startsWith(p)))
    .sort((a, b) => {
      const aMatch4 = (a.prefixos4 || []).includes(pref4) ? 1 : 0;
      const bMatch4 = (b.prefixos4 || []).includes(pref4) ? 1 : 0;
      return bMatch4 - aMatch4;
    });

  const sector = matchingSectors[0] || null;
  let isAnexo1 = false;
  let isAnexo15 = false;
  let isRed60 = false;
  let caiuExcecaoAnexo1 = false;
  const isMonofasico = matchingSectors.some((s) => Boolean(s.monofasico));

  if (digits.length === 8) {
    for (const s of matchingSectors) {
      const matchAnexo1 = (s.anexo1Prefixes || []).some((p) => digits.startsWith(p));
      const excAnexo1 = (s.anexo1Excecoes || []).some((ex) => digits.startsWith(ex));
      if (matchAnexo1 && !excAnexo1) {
        isAnexo1 = true;
      } else if (matchAnexo1 && excAnexo1) {
        caiuExcecaoAnexo1 = true;
      }

      if ((s.anexo15Prefixes || []).some((p) => digits.startsWith(p))) {
        isAnexo15 = true;
      }
      if ((s.red60Prefixes || []).some((p) => digits.startsWith(p))) {
        isRed60 = true;
      }
    }
  }

  let sugestaoFiscal = {
    cst: "000",
    cClassTrib: "000001",
    pRedAliq: 0,
    indMonofasico: 0,
    enquadramento: "Tributação Integral (Alíquota Padrão)",
    corBadge: "#94a3b8"
  };

  if (isMonofasico) {
    sugestaoFiscal = {
      cst: "620",
      cClassTrib: "620001",
      pRedAliq: 0,
      indMonofasico: 1,
      enquadramento: "Tributação Monofásica (Revenda 0%)",
      corBadge: "#f472b6"
    };
  } else if (isAnexo1) {
    sugestaoFiscal = {
      cst: "200",
      cClassTrib: "200001",
      pRedAliq: 100,
      indMonofasico: 0,
      enquadramento: "Anexo I — Cesta Básica Nacional (Alíquota Zero • Red. 100%)",
      corBadge: "#4ade80"
    };
  } else if (isAnexo15) {
    sugestaoFiscal = {
      cst: "200",
      cClassTrib: "200003",
      pRedAliq: 100,
      indMonofasico: 0,
      enquadramento: "Anexo XV — Hortifrúti / Ovos (Alíquota Zero • Red. 100%)",
      corBadge: "#4ade80"
    };
  } else if (isRed60) {
    sugestaoFiscal = {
      cst: "200",
      cClassTrib: "200009",
      pRedAliq: 60,
      indMonofasico: 0,
      enquadramento: "Anexo VII / IV — Redução de 60% na Alíquota",
      corBadge: "#38bdf8"
    };
  }

  return {
    digits,
    chapter,
    sector,
    matchingSectors,
    isAnexo1,
    isAnexo15,
    isRed60,
    caiuExcecaoAnexo1,
    sugestaoFiscal
  };
}
