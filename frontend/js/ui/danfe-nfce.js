// ==========================================================================
// UI/DANFE-NFCE.JS - Impressão Térmica 80mm do DANFE NFC-e com QR Code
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
      emitCnpj: getTxt("CNPJ", emit),
      emitIe: getTxt("IE", emit),
      emitEnd: ender
        ? `${getTxt("xLgr", ender)}, ${getTxt("nro", ender)} - ${getTxt("xBairro", ender)} - ${getTxt("xMun", ender)}/${getTxt("UF", ender)}`
        : "",
      qrCodeUrl: getTxt("qrCode"),
      urlChave: getTxt("urlChave"),
      infCpl: getTxt("infCpl"),
      tpAmb: getTxt("tpAmb")
    };
  } catch {
    return {};
  }
}
export function imprimirDanfeNfce(detalhes) {
  const { nota, itens = [], pagamentos = [] } = detalhes;
  const xmlInfo = extrairDadosXml(nota.xml_completo);

  const emitNome = xmlInfo.emitNome || "EMITENTE NÃO IDENTIFICADO";
  const emitCnpj = formatarCnpjCpf(xmlInfo.emitCnpj);
  const emitIe = xmlInfo.emitIe || "";
  const emitEnd = xmlInfo.emitEnd || "";
  const qrUrl = nota.qrcode || xmlInfo.qrCodeUrl || "";
  const urlConsulta = xmlInfo.urlChave || "www.sefaz.rs.gov.br/nfce/consulta";
  const ehHomologacao = xmlInfo.tpAmb === "2" || String(nota.tpamb) === "2";

  const cdnQr = "https://" + "://cloudflare.com";

  const linhasItens = itens.map((it, i) => `
    <tr>
      <td colspan="4" style="padding-top:4px;"><b>${String(it.nitem || i + 1).padStart(3, "0")}</b> ${it.cprod} - ${it.xprod}</td>
    </tr>
    <tr style="border-bottom:1px dashed #ccc;">
      <td>${Number(it.qcom).toFixed(3)} ${it.ucom}</td>
      <td>x ${formatarMoeda(it.vuncom)}</td>
      <td colspan="2" style="text-align:right;"><b>${formatarMoeda(it.vprod)}</b></td>
    </tr>
  `).join("");

  const linhasPgtos = pagamentos.map(p => {
    const nome = NOMES_FORMA_PGTO[String(p.tpag).padStart(2, "0")] || p.tpag;
    return `
      <tr>
        <td>${nome}</td>
        <td style="text-align:right;">${formatarMoeda(p.vpag)}</td>
      </tr>
      ${Number(p.vtroco) > 0 ? `<tr><td>Troco</td><td style="text-align:right;">${formatarMoeda(p.vtroco)}</td></tr>` : ""}
    `;
  }).join("");

  const win = window.open("", "_blank", "width=390,height=720");
  if (!win) return alert("Permita pop-ups no navegador para imprimir o DANFE NFC-e.");

  win.document.write(`
    <!DOCTYPE html>
    <html>
    <head>
      <meta charset="utf-8">
      <title>DANFE NFC-e Nº ${nota.nnf}</title>
      <script src="${cdnQr}"></script>
      <style>
        @page { margin: 3mm; size: 80mm auto; }
        body { font-family: 'Courier New', monospace; font-size: 10.5px; color: #000; margin: 0; padding: 4px; width: 74mm; }
        .center { text-align: center; }
        .bold { font-weight: bold; }
        .sep { border-top: 1px dashed #000; margin: 6px 0; }
        table { width: 100%; border-collapse: collapse; font-size: 10px; }
      </style>
    </head>
    <body>
      <div class="center">
        <div class="bold" style="font-size:12px;">${emitNome}</div>
        <div>CNPJ: ${emitCnpj} ${emitIe ? `| IE: ${emitIe}` : ""}</div>
        <div style="font-size:9.5px;">${emitEnd}</div>
      </div>

      <div class="sep"></div>
      <div class="center bold">DANFE NFC-e - Documento Auxiliar<br>da Nota Fiscal de Consumidor Eletrônica</div>
      <div class="center" style="font-size:9.5px;">Não permite aproveitamento de crédito de ICMS</div>
      ${ehHomologacao ? `<div class="center bold" style="border:1px solid #000;padding:3px;margin:4px 0;">EMITIDA EM AMBIENTE DE HOMOLOGAÇÃO<br>SEM VALOR FISCAL</div>` : ""}

      <div class="sep"></div>
      <table>
        <thead>
          <tr style="border-bottom:1px solid #000;">
            <th style="text-align:left;">Qtde Un</th>
            <th style="text-align:left;">Vlr Unit</th>
            <th colspan="2" style="text-align:right;">Vlr Total</th>
          </tr>
        </thead>
        <tbody>${linhasItens}</tbody>
      </table>

      <div class="sep"></div>
      <table>
        <tr><td>Qtde. total de itens</td><td style="text-align:right;">${itens.length}</td></tr>
        <tr><td>Valor total R$</td><td style="text-align:right;">${formatarMoeda(nota.vprod || nota.vnf)}</td></tr>
        ${Number(nota.vdesc) > 0 ? `<tr><td>Desconto R$</td><td style="text-align:right;">-${formatarMoeda(nota.vdesc)}</td></tr>` : ""}
        <tr class="bold" style="font-size:12px;"><td>VALOR A PAGAR R$</td><td style="text-align:right;">${formatarMoeda(nota.vnf)}</td></tr>
      </table>

      <div class="sep"></div>
      <div class="bold">FORMA DE PAGAMENTO</div>
      <table>${linhasPgtos}</table>

      <div class="sep"></div>
      <div class="center bold">Consulte pela Chave de Acesso em</div>
      <div class="center" style="font-size:9.5px;">${urlConsulta}</div>
      <div class="center bold" style="font-size:9.5px;margin:4px 0;word-break:break-all;">
        ${formatarChave44(nota.chnfe)}
      </div>

      <div class="sep"></div>
      <div class="center">
        <div><b>CONSUMIDOR:</b> ${nota.cliente_doc ? `${formatarCnpjCpf(nota.cliente_doc)} - ${nota.cliente_nome}` : "CONSUMIDOR NÃO IDENTIFICADO"}</div>
        <div style="margin-top:4px;"><b>NFC-e nº ${String(nota.nnf).padStart(9, "0")}</b> | <b>Série ${String(nota.serie).padStart(3, "0")}</b></div>
        <div>Emissão: ${String(nota.dhemi || "").replace("T", " ").substring(0, 19)}</div>
        ${nota.nprot ? `<div class="bold" style="margin-top:3px;">Protocolo de Autorização: ${nota.nprot}</div>` : `<div class="bold">STATUS: ${nota.status_sefaz}</div>`}
      </div>

      <div id="qrcode-box" style="display:flex;justify-content:center;margin:8px 0;"></div>

      <div class="sep"></div>
      <div style="font-size:9px;">
        ${xmlInfo.infCpl || `Base IBS/CBS: R$ ${formatarMoeda(nota.vbcibscbs)} | IBS: R$ ${formatarMoeda(nota.vibs)} | CBS: R$ ${formatarMoeda(nota.vcbs)}`}
      </div>

      <script>
        window.onload = function() {
          var qr = ${JSON.stringify(qrUrl)};
          if (qr && typeof QRCode !== "undefined") {
            new QRCode(document.getElementById("qrcode-box"), { text: qr, width: 135, height: 135 });
          }
          setTimeout(function() { window.print(); }, 350);
        };
      </script>
    </body>
    </html>
  `);
  win.document.close();
}
