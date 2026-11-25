// ==========================================================================
// RETAGUARDA/DANFE-A4.JS - Impressão DANFE A4 (NF-e Mod. 55) com Code-128C
// ==========================================================================
const API_DANFE_A4 = "http://localhost:8000/api/v1/danfe-a4";

// Tabela oficial Code-128 (pares numéricos Code C para chave de 44 dígitos)
const CODE128_PATTERNS = [
  "212222","222122","222221","121223","121322","131222","122213","122312","132212","221213",
  "221312","231212","112232","122132","122231","113222","123122","123221","223211","221132",
  "221231","213212","223112","312131","311222","321122","321221","312212","322112","322211",
  "212123","212321","232121","111323","131123","131321","112313","132113","132311","211313",
  "231113","231311","112133","112331","132131","113123","113321","133121","313121","211331",
  "231131","213113","213311","213131","311123","311321","331121","312113","312311","332111",
  "314111","221411","431111","111224","111422","121124","121421","141122","141221","112214",
  "112412","122114","122411","142112","142211","241211","221114","413111","241112","134111",
  "111242","121142","121241","114212","124112","124211","411212","421112","421211","212141",
  "214121","412121","111143","111341","131141","114113","114311","411113","411311","113141",
  "114131","311141","411131","211412","211214","211232","2331112"
];

function gerarBarcodeSvgCode128C(chave44) {
  const dig = String(chave44 || "").replace(/\D/g, "");
  if (dig.length !== 44) return `<div style="font-size:10px;color:#64748b;">Chave pendente de geração</div>`;

  const START_C = 105;
  const codes = [START_C];

  let checksum = 105;
  for (let i = 0; i < 44; i += 2) {
    const val = parseInt(dig.substring(i, i + 2), 10);
    codes.push(val);
    checksum += val * ((i / 2) + 1);
  }
  codes.push(checksum % 103);
  codes.push(106); // Stop

  let x = 0;
  let rects = "";
  codes.forEach(c => {
    const pat = CODE128_PATTERNS[c];
    for (let j = 0; j < pat.length; j++) {
      const w = parseInt(pat[j], 10);
      if (j % 2 === 0) {
        rects += `<rect x="${x}" y="0" width="${w}" height="38" fill="#000"/>`;
      }
      x += w;
    }
  });

  return `<svg viewBox="0 0 ${x} 38" preserveAspectRatio="none" style="width:100%;height:36px;display:block;">${rects}</svg>`;
}

function fmtBRL(v) {
  return Number(v || 0).toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

function fmtChave(ch) {
  return String(ch || "").replace(/(\d{4})(?=\d)/g, "$1 ");
}

function fmtDoc(doc) {
  const d = String(doc || "").replace(/\D/g, "");
  if (d.length === 14) return d.replace(/^(\d{2})(\d{3})(\d{3})(\d{4})(\d{2})$/, "$1.$2.$3/$4-$5");
  if (d.length === 11) return d.replace(/^(\d{3})(\d{3})(\d{3})(\d{2})$/, "$1.$2.$3-$4");
  return d || "-";
}
export async function imprimirDanfeA4(nfeId) {
  try {
    const resp = await fetch(`${API_DANFE_A4}/${nfeId}`);
    const dados = await resp.json();
    if (!resp.ok) throw new Error(dados.detail || "Erro ao carregar dados do DANFE.");

    const { nfe, emitente: em, destinatario: dest, itens, duplicatas } = dados;
    const isHomolog = String(nfe.tpamb) === "2";
    const nnfPad = String(nfe.nnf || "").padStart(9, "0").replace(/(\d{3})(\d{3})(\d{3})/, "$1.$2.$3");
    const seriePad = String(nfe.serie || "1").padStart(3, "0");
    const barcodeSvg = gerarBarcodeSvgCode128C(nfe.chnfe);

    const linhasItens = (itens || []).map(i => `
      <tr>
        <td>${i.cprod || "-"}</td>
        <td>${i.xprod || "-"}</td>
        <td class="c">${i.ncm || "-"}</td>
        <td class="c">${i.icms_orig || "0"}${i.icms_cst || "102"}</td>
        <td class="c">${i.cfop || "-"}</td>
        <td class="c">${i.ucom || "-"}</td>
        <td class="r">${Number(i.qcom || 0).toFixed(2)}</td>
        <td class="r">${fmtBRL(i.vuncom)}</td>
        <td class="r">${fmtBRL(i.vprod)}</td>
        <td class="r">${fmtBRL(i.vdesc)}</td>
        <td class="c">${i.ibscbs_cst || "000"}/${i.ibscbs_cclasstrib || "000001"}</td>
        <td class="r">${fmtBRL(Number(i.ibs_vibs || 0) + Number(i.cbs_vcbs || 0))}</td>
      </tr>
    `).join("");

    const dupsHtml = (duplicatas || []).length > 0
      ? duplicatas.map(d => `<span style="display:inline-block;border:1px solid #000;padding:2px 6px;margin-right:4px;font-size:9px;">Parc ${d.ndup} | Venc: ${d.dvenc} | R$ ${fmtBRL(d.vdup)}</span>`).join("")
      : `<span style="font-size:9px;color:#333;">Sem duplicatas / Operação sem cobrança financeira (tPag 90)</span>`;

    const htmlDanfe = `
    <html>
    <head>
      <title>DANFE NF-e ${nnfPad}</title>
      <style>
        @page { size: A4 portrait; margin: 8mm; }
        body { font-family: Arial, Helvetica, sans-serif; font-size: 10px; color: #000; margin: 0; }
        .box { border: 1px solid #000; margin-bottom: 4px; }
        .row { display: flex; }
        .col { border-right: 1px solid #000; padding: 3px 5px; box-sizing: border-box; }
        .col:last-child { border-right: none; }
        .lbl { font-size: 7px; text-transform: uppercase; font-weight: bold; color: #222; display: block; margin-bottom: 2px; }
        .val { font-size: 10px; font-weight: bold; }
        .sec-title { background: #e2e8f0; font-size: 8px; font-weight: bold; padding: 2px 5px; border-bottom: 1px solid #000; text-transform: uppercase; }
        table.itens { width: 100%; border-collapse: collapse; font-size: 8.5px; }
        table.itens th { border: 1px solid #000; background: #e2e8f0; padding: 3px; font-size: 7.5px; }
        table.itens td { border-left: 1px solid #000; border-right: 1px solid #000; border-bottom: 1px solid #ccc; padding: 3px; }
        .r { text-align: right; } .c { text-align: center; }
        .watermark { position: fixed; top: 42%; left: 12%; font-size: 42px; color: rgba(220, 38, 38, 0.16); transform: rotate(-28deg); font-weight: bold; pointer-events: none; z-index: 999; }
      </style>
    </head>
    <body onload="window.print();">
      ${isHomolog ? `<div class="watermark">SEM VALOR FISCAL - HOMOLOGAÇÃO</div>` : ""}

      <!-- CANHOTO -->
      <div class="box row" style="border-style:dashed;">
        <div class="col" style="flex:1;">
          <span class="lbl">RECEBEMOS DE ${em.xnome || "EMITENTE"} OS PRODUTOS CONSTANTES DA NOTA FISCAL INDICADA AO LADO</span>
          <div class="row" style="margin-top:8px;border-top:1px solid #000;padding-top:3px;">
            <div style="width:30%;border-right:1px solid #000;"><span class="lbl">DATA DE RECEBIMENTO</span></div>
            <div style="flex:1;padding-left:5px;"><span class="lbl">IDENTIFICAÇÃO E ASSINATURA DO RECEBEDOR</span></div>
          </div>
        </div>
        <div class="col c" style="width:140px;">
          <strong style="font-size:12px;">NF-e</strong><br>
          <strong>Nº ${nnfPad}</strong><br>
          <span>Série ${seriePad}</span>
        </div>
      </div>

      <!-- CABEÇALHO PRINCIPAL -->
      <div class="box row">
        <div class="col" style="width:42%;">
          <strong style="font-size:12px;">${em.xnome || ""}</strong><br>
          <span style="font-size:9px;">${em.xlgr || ""}, ${em.nro || ""} - ${em.xbairro || ""}<br>${em.xmun || ""} - ${em.uf || ""} • CEP: ${em.cep || ""} • Fone: ${em.fone || ""}</span>
        </div>
        <div class="col c" style="width:18%;">
          <strong style="font-size:14px;">DANFE</strong><br>
          <span style="font-size:7.5px;">Documento Auxiliar da Nota Fiscal Eletrônica</span><br>
          <div style="border:1px solid #000;margin:3px auto;width:85%;padding:2px;font-size:9px;"><strong>1 - SAÍDA</strong></div>
          <strong>Nº ${nnfPad}</strong><br><span>Série ${seriePad}</span>
        </div>
        <div class="col" style="width:40%;">
          ${barcodeSvg}
          <span class="lbl" style="margin-top:4px;">CHAVE DE ACESSO</span>
          <div class="c" style="font-size:9px;font-weight:bold;letter-spacing:0.5px;">${fmtChave(nfe.chnfe)}</div>
          <div class="c" style="font-size:7.5px;margin-top:3px;">Consulta de autenticidade no portal nacional da NF-e</div>
        </div>
      </div>

      <div class="box row">
        <div class="col" style="width:60%;"><span class="lbl">NATUREZA DA OPERAÇÃO</span><span class="val">${nfe.natop || "-"}</span></div>
        <div class="col" style="width:40%;"><span class="lbl">PROTOCOLO DE AUTORIZAÇÃO DE USO</span><span class="val">${nfe.nprot ? `${nfe.nprot} - ${nfe.dhrecbto || ""}` : "PENDENTE DE AUTORIZAÇÃO"}</span></div>
      </div>

      <div class="box row">
        <div class="col" style="width:34%;"><span class="lbl">INSCRIÇÃO ESTADUAL</span><span class="val">${em.ie || "-"}</span></div>
        <div class="col" style="width:33%;"><span class="lbl">INSCRIÇÃO ESTADUAL SUBST. TRIB.</span><span class="val">-</span></div>
        <div class="col" style="width:33%;"><span class="lbl">CNPJ</span><span class="val">${fmtDoc(em.cnpj)}</span></div>
      </div>

      <!-- DESTINATÁRIO -->
      <div class="box">
        <div class="sec-title">DESTINATÁRIO / REMETENTE</div>
        <div class="row" style="border-bottom:1px solid #000;">
          <div class="col" style="width:55%;"><span class="lbl">NOME / RAZÃO SOCIAL</span><span class="val">${dest.xnome || "-"}</span></div>
          <div class="col" style="width:25%;"><span class="lbl">CNPJ / CPF</span><span class="val">${fmtDoc(dest.cnpj_cpf)}</span></div>
          <div class="col" style="width:20%;"><span class="lbl">DATA DA EMISSÃO</span><span class="val">${(nfe.dhemi || "").substring(0, 10)}</span></div>
        </div>
        <div class="row">
          <div class="col" style="width:42%;"><span class="lbl">ENDEREÇO</span><span class="val">${dest.xlgr || ""}, ${dest.nro || ""} - ${dest.xbairro || ""}</span></div>
          <div class="col" style="width:28%;"><span class="lbl">MUNICÍPIO</span><span class="val">${dest.xmun || "-"}</span></div>
          <div class="col" style="width:8%;"><span class="lbl">UF</span><span class="val">${dest.uf || "-"}</span></div>
          <div class="col" style="width:22%;"><span class="lbl">INSCRIÇÃO ESTADUAL</span><span class="val">${dest.ie || "ISENTO"}</span></div>
        </div>
      </div>

      <!-- FATURA / DUPLICATAS -->
      <div class="box">
        <div class="sec-title">FATURA / DUPLICATAS</div>
        <div style="padding:4px 6px;">${dupsHtml}</div>
      </div>

      <!-- CÁLCULO DO IMPOSTO (ICMS + REFORMA TRIBUTÁRIA IBS/CBS) -->
      <div class="box">
        <div class="sec-title">CÁLCULO DO IMPOSTO & REFORMA TRIBUTÁRIA (LC 214/2025)</div>
        <div class="row" style="border-bottom:1px solid #000;">
          <div class="col r" style="width:16.6%;"><span class="lbl">BASE CÁLC. ICMS</span><span class="val">${fmtBRL(nfe.vbc)}</span></div>
          <div class="col r" style="width:16.6%;"><span class="lbl">VALOR DO ICMS</span><span class="val">${fmtBRL(nfe.vicms)}</span></div>
          <div class="col r" style="width:16.6%;"><span class="lbl">BASE IBS / CBS</span><span class="val">${fmtBRL(nfe.vbcibscbs)}</span></div>
          <div class="col r" style="width:16.6%;"><span class="lbl">VALOR IBS</span><span class="val">${fmtBRL(nfe.vibs)}</span></div>
          <div class="col r" style="width:16.6%;"><span class="lbl">VALOR CBS</span><span class="val">${fmtBRL(nfe.vcbs)}</span></div>
          <div class="col r" style="width:17%;"><span class="lbl">V. TOTAL PRODUTOS</span><span class="val">${fmtBRL(nfe.vprod)}</span></div>
        </div>
        <div class="row">
          <div class="col r" style="width:20%;"><span class="lbl">VALOR DO FRETE</span><span class="val">${fmtBRL(nfe.vfrete)}</span></div>
          <div class="col r" style="width:20%;"><span class="lbl">DESCONTO</span><span class="val">${fmtBRL(nfe.vdesc)}</span></div>
          <div class="col r" style="width:20%;"><span class="lbl">OUTRAS DESPESAS</span><span class="val">${fmtBRL(nfe.voutro)}</span></div>
          <div class="col r" style="width:20%;"><span class="lbl">VALOR DO IPI</span><span class="val">${fmtBRL(nfe.vipi)}</span></div>
          <div class="col r" style="width:20%;background:#f1f5f9;"><span class="lbl">VALOR TOTAL DA NOTA</span><span class="val" style="font-size:11px;">R$ ${fmtBRL(nfe.vnf)}</span></div>
        </div>
      </div>

      <!-- DADOS DOS PRODUTOS -->
      <div class="box">
        <div class="sec-title">DADOS DOS PRODUTOS / SERVIÇOS</div>
        <table class="itens">
          <thead>
            <tr>
              <th>CÓD.</th><th>DESCRIÇÃO DO PRODUTO</th><th>NCM</th><th>CST</th><th>CFOP</th><th>UN</th>
              <th>QTD</th><th>V. UNIT</th><th>V. TOTAL</th><th>V. DESC</th><th>CST/cClass</th><th>IBS+CBS</th>
            </tr>
          </thead>
          <tbody>${linhasItens}</tbody>
        </table>
      </div>

      <div class="box">
        <div class="sec-title">DADOS ADICIONAIS / INFORMAÇÕES COMPLEMENTARES</div>
        <div style="padding:5px;min-height:36px;font-size:9px;">${nfe.infcpl || ""}</div>
      </div>

    </body>
    </html>
    `;
        const win = window.open("", "_blank", "width=850,height=950");
        if (!win) return alert("Habilite os pop-ups do navegador para visualizar o DANFE A4.");
        win.document.write(htmlDanfe);
        win.document.close();
    } catch (err) {
      alert("Erro ao gerar DANFE A4: " + err.message);
    }
}
window.retDanfeA4 = {
    imprimir: imprimirDanfeA4
};