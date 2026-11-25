// ==========================================================================
// UI/DANFE-NFCE.JS - Impressão Térmica 80mm DANFE NFC-e (Normal & Contingência)
// ==========================================================================
import { formatarMoeda, NOMES_FORMA_PGTO } from "../state.js";

function formatarChave44(ch) {
  const dig = (ch || "").replace(/\D/g, "");
  return dig.replace(/(\d{4})(?=\d)/g, "$1 ").trim();
}

function formatarCnpjCpf(doc) {
  const d = (doc || "").replace(/\D/g, "");
  if (d.length === 14) return d.replace(/^(\d{2})(\d{3})(\d{3})(\d{4})(\d{2})$/, "$1.$2.$3/$4-$5");
  if (d.length === 11) return d.replace(/^(\d{3})(\d{3})(\d{3})(\d{2})$/, "$1.$2.$3-$4");
  return doc || "NÃO INFORMADO";
}

function extrairDadosXml(xmlStr) {
  if (!xmlStr) return {};
  try {
    const parser = new DOMParser();
    const doc = parser.parseFromString(xmlStr, "text/xml");
    const getTxt = (tag, root = doc) => root.getElementsByTagName(tag)[0]?.textContent || "";

    const emit = doc.getElementsByTagName("emit")[0];
    const ender = emit?.getElementsByTagName("enderEmit")[0];

    return {
      emitNome: getTxt("xNome", emit),
      emitFantasia: getTxt("xFant", emit),
      emitCnpj: getTxt("CNPJ", emit),
      emitIe: getTxt("IE", emit),
      emitFone: getTxt("fone", ender),
      emitEnd: ender
        ? `${getTxt("xLgr", ender)}, ${getTxt("nro", ender)} - ${getTxt("xBairro", ender)} - ${getTxt("xMun", ender)}/${getTxt("UF", ender)}`
        : "",
      qrCodeUrl: getTxt("qrCode"),
      urlChave: getTxt("urlChave"),
      infCpl: getTxt("infCpl"),
      tpAmb: getTxt("tpAmb"),
      tpEmis: getTxt("tpEmis"),
      dhCont: getTxt("dhCont"),
      xJust: getTxt("xJust"),
    };
  } catch {
    return {};
  }
}

function montarBlocoViaDanfe(detalhes, xmlInfo, numeroVia = 1, emContingencia = false, qrImgDataUri = "") {
  const { nota, itens = [], pagamentos = [] } = detalhes;
  const emitNome = xmlInfo.emitNome || "EMITENTE NÃO IDENTIFICADO";
  const emitFantasia = xmlInfo.emitFantasia || emitNome;
  const emitCnpj = formatarCnpjCpf(xmlInfo.emitCnpj);
  const emitIe = xmlInfo.emitIe || "";
  const emitEnd = xmlInfo.emitEnd || "";
  const urlConsulta = xmlInfo.urlChave || "www.sefaz.rs.gov.br/nfce/consulta";
  const ehHomologacao = xmlInfo.tpAmb === "2" || String(nota.tpamb) === "2";

  const linhasItens = itens.map((it, i) => {
    const num = String(it.nitem || i + 1).padStart(3, "0");
    const rawCod = (it.cean && it.cean !== "SEM GTIN") ? it.cean : (it.cprod || "");
    const cod = String(rawCod).padStart(13, "0").slice(-13);
    const desc = (it.xprod || "").substring(0, 18);
    const qtd = Number(it.qcom).toFixed(it.ucom === "KG" ? 3 : 0);
    const un = it.ucom || "UN";
    const vUn = formatarMoeda(it.vuncom);
    const vTot = formatarMoeda(it.vprod);

    return `
      <tr>
        <td style="vertical-align:top;">${num}</td>
        <td style="vertical-align:top;">${cod}</td>
        <td style="vertical-align:top;">${desc} ${qtd}${un}x${vUn}</td>
        <td style="text-align:right; vertical-align:top; font-weight:bold;">${vTot}</td>
      </tr>
    `;
  }).join("");

  let totalTroco = 0;
  const linhasPgtos = pagamentos.map((p) => {
    const nome = NOMES_FORMA_PGTO[String(p.tpag).padStart(2, "0")] || p.tpag;
    totalTroco += Number(p.vtroco || 0);
    return `
      <tr>
        <td>${nome}</td>
        <td style="text-align:right;">R$ ${formatarMoeda(p.vpag)}</td>
      </tr>
    `;
  }).join("");

  const avisoContingenciaHtml = emContingencia
    ? `<div class="center bold" style="border:1.5px solid #000;padding:4px;margin:5px 0;font-size:10.5px;">
         EMITIDA EM CONTINGÊNCIA<br>
         <span style="font-size:9px;font-weight:normal;">Pendente de autorização</span>
       </div>`
    : "";

  const viaLabel = numeroVia === 1 ? "Via Consumidor" : "Via Estabelecimento";

  const baseIbsCbs = Number(nota.vbcibscbs ?? nota.vprod ?? 0);
  const valIbs = Number(nota.vibs ?? 0);
  const valCbs = Number(nota.vcbs ?? 0);
  const valIbpt = Number(nota.vtottrib ?? 0);
  const imgQrHtml = qrImgDataUri
    ? `<img src="${qrImgDataUri}" style="width:120px;height:120px;display:block;" alt="QR Code NFC-e" />`
    : `<div style="width:120px;height:120px;border:1px dashed #000;display:flex;align-items:center;justify-content:center;font-size:8px;text-align:center;">QR Code<br>Indisponível</div>`;

  return `
    <div class="via-danfe">
      <div class="center">
        <div class="bold" style="font-size:15px; letter-spacing:0.5px;">${emitFantasia}</div>
        <div style="font-size:9px;">${emitNome} CNPJ: ${emitCnpj} ${emitIe ? `| IE: ${emitIe}` : ""}</div>
        <div style="font-size:9px;">${emitEnd}</div>
      </div>

      <div class="sep"></div>
      <div class="center bold" style="font-size:10px;">
        Documento Auxiliar da Nota Fiscal de Consumidor Eletrônica
      </div>
      ${ehHomologacao ? `<div class="center bold" style="border:1px solid #000;padding:3px;margin:4px 0;">EMITIDA EM AMBIENTE DE HOMOLOGAÇÃO<br>SEM VALOR FISCAL</div>` : ""}
      ${avisoContingenciaHtml}

      <div class="sep"></div>
      <table>
        <thead>
          <tr style="border-bottom:1px dashed #000;">
            <th style="text-align:left; width:24px;">ITEM</th>
            <th style="text-align:left; width:78px;">COD.</th>
            <th style="text-align:left;">DESC. QTD. UN. VL.UNIT</th>
            <th style="text-align:right; width:46px;">VL.ITEM</th>
          </tr>
        </thead>
        <tbody>${linhasItens}</tbody>
      </table>

      <div class="sep"></div>
      <table>
        <tr><td>QTD. TOTAL DE ITENS</td><td style="text-align:right;">${itens.length}</td></tr>
        <tr><td>VALOR TOTAL</td><td style="text-align:right;">R$ ${formatarMoeda(nota.vprod || nota.vnf)}</td></tr>
        ${Number(nota.vdesc) > 0 ? `<tr><td>DESCONTO</td><td style="text-align:right;">- R$ ${formatarMoeda(nota.vdesc)}</td></tr>` : ""}
        <tr class="bold"><td>VALOR A PAGAR</td><td style="text-align:right;">R$ ${formatarMoeda(nota.vnf)}</td></tr>
        ${linhasPgtos}
        ${totalTroco > 0 ? `<tr class="bold" style="font-size:12px;"><td style="padding-top:3px;">TROCO</td><td style="text-align:right;padding-top:3px;">R$ ${formatarMoeda(totalTroco)}</td></tr>` : ""}
      </table>

      <div class="sep"></div>
      <div class="center bold">Consulta pela chave de acesso em</div>
      <div class="center" style="font-size:9px;">${urlConsulta}</div>
      <div class="center bold" style="font-size:9.5px;margin:3px 0;word-break:break-all;">
        ${formatarChave44(nota.chnfe)}
      </div>

      <div style="display:flex; align-items:flex-start; justify-content:space-between; gap:8px; margin-top:6px;">
        <div style="width:120px; flex-shrink:0;">${imgQrHtml}</div>
        <div style="flex:1; text-align:center; font-size:9.5px;">
          <div class="bold">${nota.cliente_doc ? `CONSUMIDOR: ${formatarCnpjCpf(nota.cliente_doc)}` : "CONSUMIDOR NÃO IDENTIFICADO"}</div>
          ${nota.cliente_nome && nota.cliente_doc ? `<div>${nota.cliente_nome}</div>` : ""}
          <div style="margin-top:4px;">
            NFC-e ${String(nota.nnf).padStart(9, "0")} Série ${String(nota.serie).padStart(3, "0")}<br>
            ${String(nota.dhemi || "").replace("T", " ").substring(0, 19)}<br>
            <b>${viaLabel}</b>
          </div>
          ${!emContingencia && nota.nprot ? `<div class="bold" style="margin-top:3px;font-size:8.5px;">Protocolo: ${nota.nprot}</div>` : avisoContingenciaHtml}
          <div style="margin-top:4px;font-size:8.5px;">
            Tributos Incid. Lei Federal<br>12.741/12 - R$ ${formatarMoeda(valIbpt)}
          </div>
        </div>
      </div>

      <div class="sep"></div>
      <div style="font-size:8.5px;">
        <div class="bold">TRIBUTOS REFORMA 2026 (LC 214/2025 - INFORMATIVO)</div>
        <div>Base IBS/CBS: R$ ${formatarMoeda(baseIbsCbs)} | IBS: R$ ${formatarMoeda(valIbs)} | CBS: R$ ${formatarMoeda(valCbs)}</div>
        ${xmlInfo.infCpl ? `<div style="margin-top:2px;">${xmlInfo.infCpl}</div>` : ""}
      </div>

      <div class="sep"></div>
      <div style="font-size:8.5px; display:flex; justify-content:space-between;">
        <span>${String(nota.dhemi || "").substring(0, 10)} PDV:${String(nota.serie).padStart(3, "0")}</span>
        <span>OPER: ${nota.operador_nome || "CAIXA"}</span>
      </div>
    </div>
  `;
}

export async function imprimirDanfeNfce(detalhes) {
  const { nota } = detalhes;
  const xmlInfo = extrairDadosXml(nota.xml_completo);
  const qrUrl = nota.qrcode || xmlInfo.qrCodeUrl || "";

  const tpEmis = String(xmlInfo.tpEmis || nota.tpemis || "1");
  const emContingencia = tpEmis === "9" || nota.status_sefaz === "CONTINGENCIA" || (nota.status_sefaz !== "AUTORIZADA" && !nota.nprot);

  let qrImgDataUri = detalhes.qrcode_img || "";
  if (!qrImgDataUri && qrUrl) {
    try {
      const r = await fetch(`http://localhost:8000/api/v1/caixa/nfce/qrcode-base64?url=${encodeURIComponent(qrUrl)}`);
      if (r.ok) {
        const d = await r.json();
        qrImgDataUri = d.img || "";
      }
    } catch {}
  }

  const htmlVia1 = montarBlocoViaDanfe(detalhes, xmlInfo, 1, emContingencia, qrImgDataUri);
  const htmlVia2 = emContingencia
    ? `<div style="border-top:2px dashed #000;margin:14px 0;padding-top:8px;"></div>${montarBlocoViaDanfe(detalhes, xmlInfo, 2, true, qrImgDataUri)}`
    : "";

  const win = window.open("", "_blank", "width=400,height=760");
  if (!win) return alert("Permita pop-ups no navegador para imprimir o DANFE NFC-e.");

  win.document.write(`
    <!DOCTYPE html>
    <html>
    <head>
      <meta charset="utf-8">
      <title>DANFE NFC-e Nº ${nota.nnf}</title>
      <style>
        @page { margin: 2mm; size: 80mm auto; }
        body { font-family: 'Courier New', monospace; font-size: 10px; color: #000; margin: 0; padding: 4px; width: 75mm; line-height: 1.25; }
        .center { text-align: center; }
        .bold { font-weight: bold; }
        .sep { border-top: 1px dashed #000; margin: 5px 0; }
        table { width: 100%; border-collapse: collapse; font-size: 9.5px; }
      </style>
    </head>
    <body>
      ${htmlVia1}
      ${htmlVia2}
      <script>
        window.onload = function() {
          setTimeout(function() { window.print(); }, 250);
        };
      </script>
    </body>
    </html>
  `);
  win.document.close();
}
