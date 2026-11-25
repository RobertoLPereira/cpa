import os
import xml.etree.ElementTree as ET
from decimal import Decimal, ROUND_HALF_UP

NS_URI = "http://" + "www.portalfiscal.inf.br" + "/nfe"
NS = {'nfe': NS_URI}
ET.register_namespace('', NS_URI)


def d2(val: Decimal) -> str:
    return f"{val.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP):.2f}"


def d4(val: Decimal) -> str:
    return f"{val.quantize(Decimal('0.0001'), rounding=ROUND_HALF_UP):.4f}"


def calcular_dv_mod11(chave_43: str) -> str:
    peso = 2
    soma = 0
    for dig in reversed(chave_43):
        soma += int(dig) * peso
        peso = 2 if peso == 9 else peso + 1
    resto = soma % 11
    dv = 0 if resto in (0, 1) else (11 - resto)
    return str(dv)


def gerar_xml_simulado(caminho_origem, caminho_destino, novo_nnf, nova_data, fator_preco, frete_total, outro_total):
    tree = ET.parse(caminho_origem)
    root = tree.getroot()
    inf_nfe = root.find('.//nfe:infNFe', NS)
    ide = inf_nfe.find('nfe:ide', NS)

    # 1. Atualiza número, data e recalcula Chave de Acesso (44 dígitos)
    ide.find('nfe:nNF', NS).text = str(novo_nnf)
    ide.find('nfe:dhEmi', NS).text = nova_data
    if ide.find('nfe:dhSaiEnt', NS) is not None:
        ide.find('nfe:dhSaiEnt', NS).text = nova_data

    chave_antiga = inf_nfe.attrib['Id'].replace('NFe', '')
    nnf_pad = str(novo_nnf).zfill(9)
    aamm = nova_data[2:4] + nova_data[5:7]
    chave_43 = chave_antiga[:2] + aamm + chave_antiga[6:25] + nnf_pad + chave_antiga[34:43]
    novo_dv = calcular_dv_mod11(chave_43)
    nova_chave = chave_43 + novo_dv

    ide.find('nfe:cDV', NS).text = novo_dv
    inf_nfe.attrib['Id'] = f"NFe{nova_chave}"
    ch_prot = root.find('.//nfe:protNFe//nfe:chNFe', NS)
    if ch_prot is not None:
        ch_prot.text = nova_chave

    # 2. Recalcula itens e acumula totais da nota
    dets = inf_nfe.findall('nfe:det', NS)
    vprod_orig_total = sum(Decimal(d.find('nfe:prod/nfe:vProd', NS).text) for d in dets)

    tot_vprod = tot_vbc = tot_vicms = tot_vipi = Decimal('0.00')
    tot_vpis = tot_vcofins = tot_vbc_iva = tot_vibs = tot_vcbs = Decimal('0.00')

    for det in dets:
        prod = det.find('nfe:prod', NS)
        imp = det.find('nfe:imposto', NS)

        q_com = Decimal(prod.find('nfe:qCom', NS).text)
        v_un_novo = (Decimal(prod.find('nfe:vUnCom', NS).text) * fator_preco).quantize(Decimal('0.0001'))
        v_prod_novo = (q_com * v_un_novo).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)

        prop = (Decimal(prod.find('nfe:vProd', NS).text) / vprod_orig_total) if vprod_orig_total > 0 else Decimal('0')
        v_frete_item = (frete_total * prop).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
        v_outro_item = (outro_total * prop).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)

        prod.find('nfe:vUnCom', NS).text = f"{v_un_novo:.10f}"
        prod.find('nfe:vUnTrib', NS).text = f"{v_un_novo:.10f}"
        prod.find('nfe:vProd', NS).text = d2(v_prod_novo)

        for tag_extra, val_extra in [('vFrete', v_frete_item), ('vOutro', v_outro_item)]:
            if val_extra > 0:
                el = prod.find(f'nfe:{tag_extra}', NS)
                if el is None:
                    el = ET.SubElement(prod, f"{{{NS_URI}}}{tag_extra}")
                el.text = d2(val_extra)

        base_item = v_prod_novo + v_frete_item + v_outro_item

        # Recalcula ICMS
        icms_node = imp.find('.//nfe:ICMS/*', NS)
        p_icms = Decimal(icms_node.find('nfe:pICMS', NS).text)
        v_icms_op = (base_item * p_icms / Decimal('100')).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
        icms_node.find('nfe:vBC', NS).text = d2(base_item)
        if icms_node.find('nfe:vICMSOp', NS) is not None:
            p_dif = Decimal(icms_node.find('nfe:pDif', NS).text)
            v_dif = (v_icms_op * p_dif / Decimal('100')).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
            v_icms = v_icms_op - v_dif
            icms_node.find('nfe:vICMSOp', NS).text = d2(v_icms_op)
            icms_node.find('nfe:vICMSDif', NS).text = d2(v_dif)
            icms_node.find('nfe:vICMS', NS).text = d2(v_icms)
        else:
            v_icms = v_icms_op
            icms_node.find('nfe:vICMS', NS).text = d2(v_icms)

        # Recalcula IPI
        v_ipi = Decimal('0.00')
        ipi_trib = imp.find('.//nfe:IPI/nfe:IPITrib', NS)
        if ipi_trib is not None:
            p_ipi = Decimal(ipi_trib.find('nfe:pIPI', NS).text)
            v_ipi = (base_item * p_ipi / Decimal('100')).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
            ipi_trib.find('nfe:vBC', NS).text = d2(base_item)
            ipi_trib.find('nfe:vIPI', NS).text = d2(v_ipi)

        # Recalcula PIS / COFINS
        bc_pc = base_item - v_icms
        pis_node = imp.find('.//nfe:PIS/*', NS)
        cof_node = imp.find('.//nfe:COFINS/*', NS)
        v_pis = (bc_pc * Decimal(pis_node.find('nfe:pPIS', NS).text) / Decimal('100')).quantize(Decimal('0.01'))
        v_cof = (bc_pc * Decimal(cof_node.find('nfe:pCOFINS', NS).text) / Decimal('100')).quantize(Decimal('0.01'))
        pis_node.find('nfe:vBC', NS).text = d2(bc_pc)
        pis_node.find('nfe:vPIS', NS).text = d2(v_pis)
        cof_node.find('nfe:vBC', NS).text = d2(bc_pc)
        cof_node.find('nfe:vCOFINS', NS).text = d2(v_cof)

        # Recalcula IBS / CBS (Reforma Tributária)
        bc_iva = bc_pc - v_pis - v_cof
        g_iva = imp.find('nfe:IBSCBS/nfe:gIBSCBS', NS)
        v_ibs = (bc_iva * Decimal('0.001')).quantize(Decimal('0.01'))
        v_cbs = (bc_iva * Decimal('0.009')).quantize(Decimal('0.01'))
        g_iva.find('nfe:vBC', NS).text = d2(bc_iva)
        g_iva.find('nfe:gIBSUF/nfe:vIBSUF', NS).text = d2(v_ibs)
        g_iva.find('nfe:vIBS', NS).text = d2(v_ibs)
        g_iva.find('nfe:gCBS/nfe:vCBS', NS).text = d2(v_cbs)

        if det.find('nfe:vItem', NS) is not None:
            det.find('nfe:vItem', NS).text = d2(base_item + v_ipi)

        tot_vprod += v_prod_novo
        tot_vbc += base_item
        tot_vicms += v_icms
        tot_vipi += v_ipi
        tot_vpis += v_pis
        tot_vcofins += v_cof
        tot_vbc_iva += bc_iva
        tot_vibs += v_ibs
        tot_vcbs += v_cbs

    # 3. Atualiza Totais e Cobrança
    vnf_final = tot_vprod + frete_total + outro_total + tot_vipi
    icms_tot = inf_nfe.find('nfe:total/nfe:ICMSTot', NS)
    icms_tot.find('nfe:vBC', NS).text = d2(tot_vbc)
    icms_tot.find('nfe:vICMS', NS).text = d2(tot_vicms)
    icms_tot.find('nfe:vProd', NS).text = d2(tot_vprod)
    icms_tot.find('nfe:vFrete', NS).text = d2(frete_total)
    icms_tot.find('nfe:vOutro', NS).text = d2(outro_total)
    icms_tot.find('nfe:vIPI', NS).text = d2(tot_vipi)
    icms_tot.find('nfe:vPIS', NS).text = d2(tot_vpis)
    icms_tot.find('nfe:vCOFINS', NS).text = d2(tot_vcofins)
    icms_tot.find('nfe:vNF', NS).text = d2(vnf_final)

    iva_tot = inf_nfe.find('nfe:total/nfe:IBSCBSTot', NS)
    iva_tot.find('nfe:vBCIBSCBS', NS).text = d2(tot_vbc_iva)
    iva_tot.find('nfe:gIBS/nfe:gIBSUF/nfe:vIBSUF', NS).text = d2(tot_vibs)
    iva_tot.find('nfe:gIBS/nfe:vIBS', NS).text = d2(tot_vibs)
    iva_tot.find('nfe:gCBS/nfe:vCBS', NS).text = d2(tot_vcbs)

    if inf_nfe.find('nfe:total/nfe:vNFTot', NS) is not None:
        inf_nfe.find('nfe:total/nfe:vNFTot', NS).text = d2(vnf_final)

    tree.write(caminho_destino, encoding='utf-8', xml_declaration=True)
    print(f"[GERADO] {os.path.basename(caminho_destino)} | Novo Total NF: R$ {d2(vnf_final)}")


if __name__ == "__main__":
    pasta_saida = r"D:\cpa\xml_teste_malha"
    os.makedirs(pasta_saida, exist_ok=True)

    # Cenário 1: Cacau Foods (+12% no preço unitário + R$ 180,00 de frete)
    xml_cacau = r"C:\Users\teste\Downloads\CPA_RADAR_03540677000100_PRODUCAO\03540677000100\2026\09\35260910285622000329550030000666601408603398.xml"
    gerar_xml_simulado(
        xml_cacau, os.path.join(pasta_saida, "SIMULADO_CACAU_REAJUSTE.xml"),
        novo_nnf=9966660, nova_data="2026-12-08T10:00:00-03:00",
        fator_preco=Decimal("1.12"), frete_total=Decimal("180.00"), outro_total=Decimal("0.00")
    )

    # Cenário 2: Du Digo Descartáveis (Preço congelado, mas + R$ 650,00 de despesas acessórias)
    xml_dudigo = r"C:\Users\teste\Downloads\CPA_RADAR_03540677000100_PRODUCAO\03540677000100\2026\09\43260905529038000170550010000269551087504302.xml"
    gerar_xml_simulado(
        xml_dudigo, os.path.join(pasta_saida, "SIMULADO_DUDIGO_FRETE_OCULTO.xml"),
        novo_nnf=9926955, nova_data="2026-12-08T11:30:00-03:00",
        fator_preco=Decimal("1.00"), frete_total=Decimal("0.00"), outro_total=Decimal("650.00")
    )
