import os
import uuid
import tempfile
import urllib3
import requests
from lxml import etree
from pynfe.processamento.comunicacao import ComunicacaoSefaz
from backend.suporte.assinador_sefaz import carregar_certificado_pfx
from cryptography.hazmat.primitives.serialization import Encoding, PrivateFormat, NoEncryption

from datetime import datetime, timezone, timedelta
from signxml import XMLSigner, methods
from signxml.algorithms import SignatureMethod, DigestAlgorithm, CanonicalizationMethod

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

NS_NFE = "http://" + "www.portalfiscal.inf.br" + "/nfe"
NS_SOAP = "http://" + "www.w3.org" + "/2003/05/soap-envelope"
NS_XSI = "http://" + "www.w3.org" + "/2001/XMLSchema-instance"
NS_XSD = "http://" + "www.w3.org" + "/2001/XMLSchema"
NS_WSDL = "http://" + "www.portalfiscal.inf.br" + "/nfe/wsdl/NFeAutorizacao4"

# Endpoints oficiais NFeAutorizacao4 (RS e SVRS - atende SC, PR, etc.)
ENDPOINTS_SEFAZ = {
    # Rio Grande do Sul (cUF = 43) - NF-e (55)
    ("43", "55", "1"): "https://" + "nfe.sefazrs.rs.gov.br" + "/ws/NfeAutorizacao/NFeAutorizacao4.asmx",
    ("43", "55", "2"): "https://" + "nfe-homologacao.sefazrs.rs.gov.br" + "/ws/NfeAutorizacao/NFeAutorizacao4.asmx",

    # Rio Grande do Sul (cUF = 43) - NFC-e (65)
    ("43", "65", "1"): "https://" + "nfce.sefazrs.rs.gov.br" + "/ws/NfeAutorizacao/NFeAutorizacao4.asmx",
    ("43", "65", "2"): "https://" + "nfce-homologacao.sefazrs.rs.gov.br" + "/ws/NfeAutorizacao/NFeAutorizacao4.asmx",

    # Santa Catarina (cUF = 42 -> Utiliza SVRS) - NF-e (55) e NFC-e (65)
    ("42", "55", "1"): "https://" + "nfe.svrs.rs.gov.br" + "/ws/NfeAutorizacao/NFeAutorizacao4.asmx",
    ("42", "55", "2"): "https://" + "nfe-homologacao.svrs.rs.gov.br" + "/ws/NfeAutorizacao/NFeAutorizacao4.asmx",
    ("42", "65", "1"): "https://" + "nfce.svrs.rs.gov.br" + "/ws/NfeAutorizacao/NFeAutorizacao4.asmx",
    ("42", "65", "2"): "https://" + "nfce-homologacao.svrs.rs.gov.br" + "/ws/NfeAutorizacao/NFeAutorizacao4.asmx",
}
URLS_EVENTO_SEFAZ = {
    # Rio Grande do Sul (cUF = 43)
    ("43", "65", "1"): "https://" + "nfce.sefazrs.rs.gov.br" + "/ws/recepcaoevento/recepcaoevento4.asmx",
    ("43", "65", "2"): "https://" + "nfce-homologacao.sefazrs.rs.gov.br" + "/ws/recepcaoevento/recepcaoevento4.asmx",
    ("43", "55", "1"): "https://" + "nfe.sefazrs.rs.gov.br" + "/ws/recepcaoevento/recepcaoevento4.asmx",
    ("43", "55", "2"): "https://" + "nfe-homologacao.sefazrs.rs.gov.br" + "/ws/recepcaoevento/recepcaoevento4.asmx",

    # Santa Catarina (cUF = 42 -> SVRS)
    ("42", "65", "1"): "https://" + "nfce.svrs.rs.gov.br" + "/ws/recepcaoevento/recepcaoevento4.asmx",
    ("42", "65", "2"): "https://" + "nfce-homologacao.svrs.rs.gov.br" + "/ws/recepcaoevento/recepcaoevento4.asmx",
    ("42", "55", "1"): "https://" + "nfe.svrs.rs.gov.br" + "/ws/recepcaoevento/recepcaoevento4.asmx",
    ("42", "55", "2"): "https://" + "nfe-homologacao.svrs.rs.gov.br" + "/ws/recepcaoevento/recepcaoevento4.asmx",
}

def montar_envelope_soap(xml_nfe_assinado):
    id_lote = str(uuid.uuid4().int)[:15]

    envi_nfe = etree.Element(f"{{{NS_NFE}}}enviNFe", versao="4.00", nsmap={None: NS_NFE})
    etree.SubElement(envi_nfe, f"{{{NS_NFE}}}idLote").text = id_lote
    etree.SubElement(envi_nfe, f"{{{NS_NFE}}}indSinc").text = "1"

    nfe_el = etree.fromstring(xml_nfe_assinado.encode("utf-8"))
    envi_nfe.append(nfe_el)
    etree.cleanup_namespaces(envi_nfe)

    corpo_envi = etree.tostring(envi_nfe, encoding="unicode")

    return (
        f'<?xml version="1.0" encoding="utf-8"?>'
        f'<soap12:Envelope xmlns:xsi="{NS_XSI}" xmlns:xsd="{NS_XSD}" xmlns:soap12="{NS_SOAP}">'
        f'<soap12:Body>'
        f'<nfeDadosMsg xmlns="{NS_WSDL}">'
        f'{corpo_envi}'
        f'</nfeDadosMsg>'
        f'</soap12:Body>'
        f'</soap12:Envelope>'
    )

def montar_nfe_proc(xml_nfe_assinado, prot_nfe_element):
    """
    Une a <NFe> assinada com o <protNFe> autorizado pela SEFAZ,
    gerando o XML final válido juridicamente (<nfeProc>).
    """
    nfe_proc = etree.Element(f"{{{NS_NFE}}}nfeProc", versao="4.00", nsmap={None: NS_NFE})
    nfe_el = etree.fromstring(xml_nfe_assinado.encode("utf-8"))
    nfe_proc.append(nfe_el)
    nfe_proc.append(prot_nfe_element)
    return etree.tostring(nfe_proc, encoding="unicode")

def transmitir_nfe_sefaz(xml_assinado, cuf, modelo, tpamb, caminho_pfx, senha_pfx):
    """
    Envia o lote síncrono (indSinc=1) para a SEFAZ usando Certificado A1.
    Compatível com Windows e cadeia ICP-Brasil.
    """
    url = ENDPOINTS_SEFAZ.get((str(cuf), str(modelo), str(tpamb)))
    if not url:
        raise ValueError(f"Endpoint não configurado para UF={cuf}, Mod={modelo}, Amb={tpamb}")

    envelope_soap = montar_envelope_soap(xml_assinado)

    private_key, certificate = carregar_certificado_pfx(caminho_pfx, senha_pfx)
    chave_pem = private_key.private_bytes(Encoding.PEM, PrivateFormat.PKCS8, NoEncryption())
    cert_pem = certificate.public_bytes(Encoding.PEM)

    headers = {
        "Content-Type": f'application/soap+xml; charset=utf-8; action="{NS_WSDL}/nfeAutorizacaoLote"'
    }

    cert_path = None
    key_path = None

    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=".pem") as f_cert:
            f_cert.write(cert_pem)
            cert_path = f_cert.name

        with tempfile.NamedTemporaryFile(delete=False, suffix=".pem") as f_key:
            f_key.write(chave_pem)
            key_path = f_key.name

        try:
            resp = requests.post(
                url,
                data=envelope_soap.encode("utf-8"),
                headers=headers,
                cert=(cert_path, key_path),
                verify=False,
                timeout=15
            )
            resp.raise_for_status()
        except requests.exceptions.RequestException as e:
            print(f"\n[ERRO REDE SEFAZ] URL: {url} | Detalhe: {e}\n")
            return {
                "sucesso": False,
                "erro_rede": True,
                "cstat": None,
                "xmotivo": f"Falha de comunicação com a SEFAZ: {str(e)}",
                "nprot": None,
                "dhrecbto": None,
                "xml_autorizado": None
            }
    finally:
        if cert_path and os.path.exists(cert_path):
            os.remove(cert_path)
        if key_path and os.path.exists(key_path):
            os.remove(key_path)

    # Faz o parse do XML de retorno da SEFAZ (<retEnviNFe>)
    root_resp = etree.fromstring(resp.content)
    ns = {"nfe": NS_NFE}

    cstat_lote = root_resp.findtext(".//nfe:retEnviNFe/nfe:cStat", namespaces=ns)
    xmotivo_lote = root_resp.findtext(".//nfe:retEnviNFe/nfe:xMotivo", namespaces=ns)

    prot_nfe = root_resp.find(".//nfe:protNFe", namespaces=ns)
    if prot_nfe is not None:
        inf_prot = prot_nfe.find("nfe:infProt", namespaces=ns)
        cstat = inf_prot.findtext("nfe:cStat", namespaces=ns)
        xmotivo = inf_prot.findtext("nfe:xMotivo", namespaces=ns)
        nprot = inf_prot.findtext("nfe:nProt", namespaces=ns)
        dhrecbto = inf_prot.findtext("nfe:dhRecbto", namespaces=ns)

        if cstat in ("100", "150"):
            xml_proc = montar_nfe_proc(xml_assinado, prot_nfe)
            return {
                "sucesso": True,
                "erro_rede": False,
                "cstat": cstat,
                "xmotivo": xmotivo,
                "nprot": nprot,
                "dhrecbto": dhrecbto,
                "xml_autorizado": xml_proc
            }
        else:
            return {
                "sucesso": False,
                "erro_rede": False,
                "cstat": cstat,
                "xmotivo": xmotivo,
                "nprot": None,
                "dhrecbto": dhrecbto,
                "xml_autorizado": None
            }

    return {
        "sucesso": False,
        "erro_rede": False,
        "cstat": cstat_lote,
        "xmotivo": xmotivo_lote,
        "nprot": None,
        "dhrecbto": None,
        "xml_autorizado": None
    }


URLS_EVENTO_RS = {
    "1": "https://" + "nfce.sefazrs.rs.gov.br/ws/recepcaoevento/recepcaoevento4.asmx",
    "2": "https://" + "nfce-homologacao.sefazrs.rs.gov.br/ws/recepcaoevento/recepcaoevento4.asmx"
}
URLS_EVENTO_NFE_RS = {
    "1": "https://" + "nfe.sefazrs.rs.gov.br/ws/recepcaoevento/recepcaoevento4.asmx",
    "2": "https://" + "nfe-homologacao.sefazrs.rs.gov.br/ws/recepcaoevento/recepcaoevento4.asmx"
}

def cancelar_nota_sefaz(
    chnfe: str,
    nprot: str,
    justificativa: str,
    cnpj_emitente: str,
    modelo: str,
    tpamb: str,
    caminho_pfx: str,
    senha_pfx: str
) -> dict:
    """Assina e transmite o Evento de Cancelamento (tpEvento=110111) para a SEFAZ-RS."""
    ns_nfe = "http://" + "www.portalfiscal.inf.br" + "/nfe"
    ns_wsdl = "http://" + "www.portalfiscal.inf.br" + "/nfe/wsdl/NFeRecepcaoEvento4"
    ns_soap = "http://" + "www.w3.org" + "/2003/05/soap-envelope"

    just_limpa = (justificativa or "").strip()
    if len(just_limpa) < 15:
        return {"sucesso": False, "cstat": "0", "xmotivo": "Justificativa deve ter no mínimo 15 caracteres."}

    c_orgao = chnfe[:2]
    id_evento = f"ID110111{chnfe}01"
    fuso_br = timezone(timedelta(hours=-3))
    dh_evento = datetime.now(fuso_br).strftime("%Y-%m-%dT%H:%M:%S-03:00")

    evento = etree.Element(f"{{{ns_nfe}}}evento", versao="1.00", nsmap={None: ns_nfe})
    inf_ev = etree.SubElement(evento, f"{{{ns_nfe}}}infEvento", Id=id_evento)
    etree.SubElement(inf_ev, f"{{{ns_nfe}}}cOrgao").text = c_orgao
    etree.SubElement(inf_ev, f"{{{ns_nfe}}}tpAmb").text = str(tpamb)
    etree.SubElement(inf_ev, f"{{{ns_nfe}}}CNPJ").text = "".join(filter(str.isdigit, cnpj_emitente))
    etree.SubElement(inf_ev, f"{{{ns_nfe}}}chNFe").text = chnfe
    etree.SubElement(inf_ev, f"{{{ns_nfe}}}dhEvento").text = dh_evento
    etree.SubElement(inf_ev, f"{{{ns_nfe}}}tpEvento").text = "110111"
    etree.SubElement(inf_ev, f"{{{ns_nfe}}}nSeqEvento").text = "1"
    etree.SubElement(inf_ev, f"{{{ns_nfe}}}verEvento").text = "1.00"

    det_ev = etree.SubElement(inf_ev, f"{{{ns_nfe}}}detEvento", versao="1.00")
    etree.SubElement(det_ev, f"{{{ns_nfe}}}descEvento").text = "Cancelamento"
    etree.SubElement(det_ev, f"{{{ns_nfe}}}nProt").text = str(nprot).strip()
    etree.SubElement(det_ev, f"{{{ns_nfe}}}xJust").text = just_limpa[:255]

    private_key, certificate = carregar_certificado_pfx(caminho_pfx, senha_pfx)
    chave_pem = private_key.private_bytes(Encoding.PEM, PrivateFormat.PKCS8, NoEncryption())
    cert_pem = certificate.public_bytes(Encoding.PEM)

    XMLSigner.check_deprecated_methods = lambda self: None
    signer = XMLSigner(
        method=methods.enveloped,
        signature_algorithm=SignatureMethod.RSA_SHA1,
        digest_algorithm=DigestAlgorithm.SHA1,
        c14n_algorithm=CanonicalizationMethod.CANONICAL_XML_1_0,
    )
    evento_assinado = signer.sign(evento, key=chave_pem, cert=cert_pem, reference_uri=f"#{id_evento}")

    env_evento = etree.Element(f"{{{ns_nfe}}}envEvento", versao="1.00", nsmap={None: ns_nfe})
    etree.SubElement(env_evento, f"{{{ns_nfe}}}idLote").text = str(uuid.uuid4().int)[:15]
    env_evento.append(evento_assinado)
    etree.cleanup_namespaces(env_evento)

    corpo_xml = etree.tostring(env_evento, encoding="unicode")
    soap_xml = (
        f'<?xml version="1.0" encoding="utf-8"?>'
        f'<soap12:Envelope xmlns:soap12="{ns_soap}">'
        f'<soap12:Body><nfeDadosMsg xmlns="{ns_wsdl}">{corpo_xml}</nfeDadosMsg></soap12:Body>'
        f'</soap12:Envelope>'
    )

    import tempfile, os, requests

    #url_ws = (URLS_EVENTO_RS if str(modelo) == "65" else URLS_EVENTO_NFE_RS).get(str(tpamb))
    url_ws = URLS_EVENTO_SEFAZ.get((str(c_orgao), str(modelo), str(tpamb)))
    if not url_ws:
        return {"sucesso": False, "cstat": "999", "xmotivo": f"Endpoint de evento não configurado para UF={c_orgao}."}

    with tempfile.NamedTemporaryFile(delete=False, suffix=".pem") as f_cert, \
         tempfile.NamedTemporaryFile(delete=False, suffix=".key") as f_key:
        f_cert.write(cert_pem)
        f_key.write(chave_pem)
        path_cert, path_key = f_cert.name, f_key.name

    try:
        headers = {"Content-Type": "application/soap+xml; charset=utf-8"}
        r = requests.post(url_ws, data=soap_xml.encode("utf-8"), headers=headers, cert=(path_cert, path_key), timeout=20, verify=False)
        resp_xml = r.text
    finally:
        for p in (path_cert, path_key):
            if os.path.exists(p):
                os.remove(p)

    doc_resp = etree.fromstring(resp_xml.encode("utf-8"))
    inf_ret = doc_resp.find(f".//{{{ns_nfe}}}retEvento/{{{ns_nfe}}}infEvento")
    if inf_ret is None:
        inf_ret = doc_resp.find(f".//{{{ns_nfe}}}retEnvEvento")

    cstat = inf_ret.findtext(f"{{{ns_nfe}}}cStat") if inf_ret is not None else "999"
    xmotivo = inf_ret.findtext(f"{{{ns_nfe}}}xMotivo") if inf_ret is not None else "Retorno inesperado da SEFAZ"
    nprot_canc = inf_ret.findtext(f"{{{ns_nfe}}}nProt") if inf_ret is not None else ""

    return {
        "sucesso": cstat in ("135", "136", "155"),
        "cstat": cstat,
        "xmotivo": xmotivo,
        "nprot_cancelamento": nprot_canc,
        "xml_evento": resp_xml
    }

URLS_STATUS_SEFAZ = {
    # Rio Grande do Sul (cUF = 43) - NFC-e (65)
    ("43", "1"): "https://" + "nfce.sefazrs.rs.gov.br/ws/NfeStatusServico/NfeStatusServico4.asmx",
    ("43", "2"): "https://" + "nfce-homologacao.sefazrs.rs.gov.br/ws/NfeStatusServico/NfeStatusServico4.asmx",
    # Santa Catarina (cUF = 42 -> SVRS) - NFC-e (65)
    ("42", "1"): "https://" + "nfce.svrs.rs.gov.br/ws/NfeStatusServico/NfeStatusServico4.asmx",
    ("42", "2"): "https://" + "nfce-homologacao.svrs.rs.gov.br/ws/NfeStatusServico/NfeStatusServico4.asmx",
}

def consultar_status_servico_sefaz(cuf: str, tpamb: str, caminho_pfx: str, senha_pfx: str) -> dict:
    """Envia <consStatServ versao="4.00"> para a SEFAZ Autorizadora (RS/SVRS) usando Certificado A1."""
    ns_wsdl_status = "http://" + "www.portalfiscal.inf.br/nfe/wsdl/NFeStatusServico4"
    url = URLS_STATUS_SEFAZ.get((str(cuf), str(tpamb)))
    if not url:
        return {"cstat": "999", "xmotivo": f"Endpoint de status não configurado para UF={cuf}"}

    xml_consulta = (
        f'<consStatServ xmlns="{NS_NFE}" versao="4.00">'
        f'<tpAmb>{tpamb}</tpAmb>'
        f'<cUF>{cuf}</cUF>'
        f'<xServ>STATUS</xServ>'
        f'</consStatServ>'
    )
    envelope = (
        f'<?xml version="1.0" encoding="utf-8"?>'
        f'<soap12:Envelope xmlns:xsi="{NS_XSI}" xmlns:xsd="{NS_XSD}" xmlns:soap12="{NS_SOAP}">'
        f'<soap12:Body><nfeDadosMsg xmlns="{ns_wsdl_status}">'
        f'{xml_consulta}'
        f'</nfeDadosMsg></soap12:Body></soap12:Envelope>'
    )

    private_key, certificate = carregar_certificado_pfx(caminho_pfx, senha_pfx)
    chave_pem = private_key.private_bytes(Encoding.PEM, PrivateFormat.PKCS8, NoEncryption())
    cert_pem = certificate.public_bytes(Encoding.PEM)

    with tempfile.NamedTemporaryFile(delete=False, suffix=".pem") as f_cert, \
         tempfile.NamedTemporaryFile(delete=False, suffix=".pem") as f_key:
        f_cert.write(cert_pem)
        f_key.write(chave_pem)
        cert_path, key_path = f_cert.name, f_key.name

    try:
        resp = requests.post(
            url,
            data=envelope.encode("utf-8"),
            headers={"Content-Type": f'application/soap+xml; charset=utf-8; action="{ns_wsdl_status}/nfeStatusServicoNF"'},
            cert=(cert_path, key_path),
            verify=False,
            timeout=5,
        )
        resp.raise_for_status()
    finally:
        for p in (cert_path, key_path):
            if os.path.exists(p):
                os.remove(p)

    root = etree.fromstring(resp.content)
    cstat = root.xpath("string(//*[local-name()='cStat'])")
    xmotivo = root.xpath("string(//*[local-name()='xMotivo'])")
    return {"cstat": cstat, "xmotivo": xmotivo}
