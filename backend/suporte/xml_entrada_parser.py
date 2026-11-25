import xml.etree.ElementTree as ET
from decimal import Decimal
from typing import Any, Dict, List, Optional

NS = {'nfe': "http://www.portalfiscal.inf.br/nfe"}


class NfeXmlParser:
    @staticmethod
    def _txt(el: Optional[ET.Element], path: str, default: Optional[str] = None) -> Optional[str]:
        if el is None:
            return default
        node = el.find(path, NS)
        return node.text.strip() if node is not None and node.text else default

    @staticmethod
    def _dec(el: Optional[ET.Element], path: str, default: str = "0") -> Decimal:
        val = NfeXmlParser._txt(el, path, default)
        try:
            return Decimal(val)
        except Exception:
            return Decimal(default)

    @classmethod
    def parse(cls, xml_str: str) -> Dict[str, Any]:
        root = ET.fromstring(xml_str)
        inf_nfe = root.find('.//nfe:infNFe', NS)
        if inf_nfe is None:
            raise ValueError("Arquivo XML inválido: tag <infNFe> não encontrada.")

        ide = inf_nfe.find('nfe:ide', NS)
        emit = inf_nfe.find('nfe:emit', NS)
        dest = inf_nfe.find('nfe:dest', NS)
        icms_tot = inf_nfe.find('.//nfe:total/nfe:ICMSTot', NS)
        ibscbs_tot = inf_nfe.find('.//nfe:total/nfe:IBSCBSTot', NS)
        inf_prot = root.find('.//nfe:protNFe/nfe:infProt', NS)

        return {
            "chnfe": inf_nfe.attrib.get('Id', '').replace('NFe', ''),
            "xml_completo": xml_str,
            "cabecalho": {
                "modelo": cls._txt(ide, 'nfe:mod', '55'),
                "serie": cls._txt(ide, 'nfe:serie', '1'),
                "nnf": int(cls._txt(ide, 'nfe:nNF', '0')),
                "natop": (cls._txt(ide, 'nfe:natOp') or '')[:60],
                "dhemi": cls._txt(ide, 'nfe:dhEmi'),
                "dhsaient": cls._txt(ide, 'nfe:dhSaiEnt'),
                "nprot": cls._txt(inf_prot, 'nfe:nProt'),
                "dhrecbto": cls._txt(inf_prot, 'nfe:dhRecbto'),
            },
            "emitente": cls._extrair_ator(emit, 'nfe:enderEmit'),
            "destinatario": cls._extrair_ator(dest, 'nfe:enderDest'),
            "totais": {
                "vbc": cls._dec(icms_tot, 'nfe:vBC'),
                "vicms": cls._dec(icms_tot, 'nfe:vICMS'),
                "vbcst": cls._dec(icms_tot, 'nfe:vBCST'),
                "vst": cls._dec(icms_tot, 'nfe:vST'),
                "vprod": cls._dec(icms_tot, 'nfe:vProd'),
                "vfrete": cls._dec(icms_tot, 'nfe:vFrete'),
                "vseg": cls._dec(icms_tot, 'nfe:vSeg'),
                "vdesc": cls._dec(icms_tot, 'nfe:vDesc'),
                "vipi": cls._dec(icms_tot, 'nfe:vIPI'),
                "vpis": cls._dec(icms_tot, 'nfe:vPIS'),
                "vcofins": cls._dec(icms_tot, 'nfe:vCOFINS'),
                "voutro": cls._dec(icms_tot, 'nfe:vOutro'),
                "vnf": cls._dec(icms_tot, 'nfe:vNF'),
                "vbcibscbs": cls._dec(ibscbs_tot, 'nfe:vBCIBSCBS'),
                "vibs": cls._dec(ibscbs_tot, './/nfe:vIBS'),
                "vcbs": cls._dec(ibscbs_tot, './/nfe:vCBS'),
            },
            "transporte": cls._extrair_transporte(inf_nfe.find('nfe:transp', NS)),
            "duplicatas": cls._extrair_duplicatas(inf_nfe),
            "itens": [cls._extrair_item(det) for det in inf_nfe.findall('nfe:det', NS)],
        }

    @classmethod
    def _extrair_ator(cls, node: Optional[ET.Element], end_tag: str) -> Dict[str, Any]:
        end = node.find(end_tag, NS) if node is not None else None
        return {
            "cnpj_cpf": cls._txt(node, 'nfe:CNPJ') or cls._txt(node, 'nfe:CPF'),
            "xnome": (cls._txt(node, 'nfe:xNome') or '')[:60],
            "xfant": (cls._txt(node, 'nfe:xFant') or cls._txt(node, 'nfe:xNome') or '')[:60],
            "ie": cls._txt(node, 'nfe:IE'),
            "crt": cls._txt(node, 'nfe:CRT'),
            "xlgr": (cls._txt(end, 'nfe:xLgr') or '')[:60],
            "nro": (cls._txt(end, 'nfe:nro') or 'S/N')[:60],
            "xbairro": (cls._txt(end, 'nfe:xBairro') or '')[:60],
            "cmun": cls._txt(end, 'nfe:cMun'),
            "xmun": (cls._txt(end, 'nfe:xMun') or '')[:60],
            "uf": cls._txt(end, 'nfe:UF'),
            "cep": cls._txt(end, 'nfe:CEP'),
            "fone": cls._txt(end, 'nfe:fone'),
        }

    @classmethod
    def _extrair_transporte(cls, transp: Optional[ET.Element]) -> Dict[str, Any]:
        ta = transp.find('nfe:transporta', NS) if transp is not None else None
        veic = transp.find('nfe:veicTransp', NS) if transp is not None else None
        vol = transp.find('nfe:vol', NS) if transp is not None else None
        qvol = cls._txt(vol, 'nfe:qVol')
        return {
            "modfrete": cls._txt(transp, 'nfe:modFrete', '9'),
            "transp_cnpj_cpf": cls._txt(ta, 'nfe:CNPJ') or cls._txt(ta, 'nfe:CPF'),
            "transp_xnome": (cls._txt(ta, 'nfe:xNome') or '')[:60] or None,
            "transp_placa": cls._txt(veic, 'nfe:placa'),
            "vol_qvol": int(qvol) if qvol else None,
            "vol_esp": cls._txt(vol, 'nfe:esp'),
            "vol_pesol": cls._dec(vol, 'nfe:pesoL') if cls._txt(vol, 'nfe:pesoL') else None,
            "vol_pesob": cls._dec(vol, 'nfe:pesoB') if cls._txt(vol, 'nfe:pesoB') else None,
        }

    @classmethod
    def _extrair_duplicatas(cls, inf_nfe: ET.Element) -> List[Dict[str, Any]]:
        return [
            {
                "ndup": cls._txt(d, 'nfe:nDup', '001'),
                "dvenc": cls._txt(d, 'nfe:dVenc'),
                "vdup": cls._dec(d, 'nfe:vDup'),
            }
            for d in inf_nfe.findall('.//nfe:cobr/nfe:dup', NS)
        ]

    @classmethod
    def _extrair_item(cls, det: ET.Element) -> Dict[str, Any]:
        prod = det.find('nfe:prod', NS)
        imp = det.find('nfe:imposto', NS)
        icms = imp.find('.//nfe:ICMS/*', NS)
        ipi = imp.find('.//nfe:IPI/*', NS)
        pis = imp.find('.//nfe:PIS/*', NS)
        cofins = imp.find('.//nfe:COFINS/*', NS)
        ibscbs = imp.find('nfe:IBSCBS', NS)

        cean = cls._txt(prod, 'nfe:cEAN')
        ceantrib = cls._txt(prod, 'nfe:cEANTrib')
        ucom = (cls._txt(prod, 'nfe:uCom') or 'UN').upper()
        utrib = (cls._txt(prod, 'nfe:uTrib') or ucom).upper()
        qcom = cls._dec(prod, 'nfe:qCom', '1')
        qtrib = cls._dec(prod, 'nfe:qTrib', str(qcom))

        return {
            "nitem": int(det.attrib.get('nItem', 1)),
            "cprod": cls._txt(prod, 'nfe:cProd'),
            "xprod": (cls._txt(prod, 'nfe:xProd') or '')[:120],
            "ncm": cls._txt(prod, 'nfe:NCM', '00000000'),
            "cest": cls._txt(prod, 'nfe:CEST'),
            "cbenef": cls._txt(prod, 'nfe:cBenef'),
            "cfop": cls._txt(prod, 'nfe:CFOP'),
            "cean": cean if cean and cean != 'SEM GTIN' else None,
            "ceantrib": ceantrib if ceantrib and ceantrib != 'SEM GTIN' else None,
            "ucom": ucom, "qcom": qcom, "vuncom": cls._dec(prod, 'nfe:vUnCom'),
            "vprod": cls._dec(prod, 'nfe:vProd'),
            "utrib": utrib, "qtrib": qtrib, "vuntrib": cls._dec(prod, 'nfe:vUnTrib'),
            "vfrete": cls._dec(prod, 'nfe:vFrete'), "vseg": cls._dec(prod, 'nfe:vSeg'),
            "vdesc": cls._dec(prod, 'nfe:vDesc'), "voutro": cls._dec(prod, 'nfe:vOutro'),
            "icms_orig": cls._txt(icms, 'nfe:orig', '0'),
            "icms_cst": cls._txt(icms, 'nfe:CST') or cls._txt(icms, 'nfe:CSOSN') or '102',
            "icms_vbc": cls._dec(icms, 'nfe:vBC'), "icms_picms": cls._dec(icms, 'nfe:pICMS'),
            "icms_vicms": cls._dec(icms, 'nfe:vICMS'), "icms_vbcst": cls._dec(icms, 'nfe:vBCST'),
            "icms_vicmsst": cls._dec(icms, 'nfe:vICMSST'),
            "icms_vbcstret": cls._dec(icms, 'nfe:vBCSTRet'),
            "icms_vicmsstret": cls._dec(icms, 'nfe:vICMSSTRet'),
            "ipi_cst": cls._txt(ipi, 'nfe:CST'), "ipi_vbc": cls._dec(ipi, 'nfe:vBC'),
            "ipi_pipi": cls._dec(ipi, 'nfe:pIPI'), "ipi_vipi": cls._dec(ipi, 'nfe:vIPI'),
            "pis_cst": cls._txt(pis, 'nfe:CST', '01'), "pis_vbc": cls._dec(pis, 'nfe:vBC'),
            "pis_ppis": cls._dec(pis, 'nfe:pPIS'), "pis_vpis": cls._dec(pis, 'nfe:vPIS'),
            "cofins_cst": cls._txt(cofins, 'nfe:CST', '01'), "cofins_vbc": cls._dec(cofins, 'nfe:vBC'),
            "cofins_pcofins": cls._dec(cofins, 'nfe:pCOFINS'), "cofins_vcofins": cls._dec(cofins, 'nfe:vCOFINS'),
            "ibscbs_cst": cls._txt(ibscbs, 'nfe:CST', '000'),
            "ibscbs_cclasstrib": cls._txt(ibscbs, 'nfe:cClassTrib', '000001'),
            "ibscbs_vbc": cls._dec(ibscbs, './/nfe:vBC'),
            "ibs_pibsuf": cls._dec(ibscbs, './/nfe:pIBSUF'), "ibs_vibs": cls._dec(ibscbs, './/nfe:vIBS'),
            "cbs_pcbs": cls._dec(ibscbs, './/nfe:pCBS'), "cbs_vcbs": cls._dec(ibscbs, './/nfe:vCBS'),
        }