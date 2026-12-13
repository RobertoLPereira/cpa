import base64
import hashlib
from lxml import etree
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding
from cryptography.hazmat.primitives.serialization import NoEncryption, PrivateFormat, PrivateFormat, pkcs12, Encoding
from signxml import XMLSigner, XMLVerifier, SignatureConfiguration, methods
from signxml.algorithms import SignatureMethod, DigestAlgorithm, CanonicalizationMethod
NS_NFE = "http://" + "www.portalfiscal.inf.br" + "/nfe"
NS_DSIG = "http://" + "www.w3.org" + "/2000/09/xmldsig#"

URI_C14N = "http://" + "www.w3.org" + "/TR/2001/REC-xml-c14n-20010315"
URI_RSA_SHA1 = "http://" + "www.w3.org" + "/2000/09/xmldsig#rsa-sha1"
URI_ENVELOPED = "http://" + "www.w3.org" + "/2000/09/xmldsig#enveloped-signature"
URI_SHA1 = "http://" + "www.w3.org" + "/2000/09/xmldsig#sha1"

URLS_QRCODE = {
    "43": {
        "1": "https://" + "www.sefaz.rs.gov.br" + "/NFCE/NFCE-COM.aspx",
        "2": "https://" + "www.sefaz.rs.gov.br" + "/NFCE/NFCE-COM.aspx",
        "consulta_1": "www.sefaz.rs.gov.br/nfce/consulta",
        "consulta_2": "www.sefaz.rs.gov.br/nfce/consulta",
    },
    "42": {
        "1": "https://" + "sat.sef.sc.gov.br" + "/nfce/consulta",
        "2": "https://" + "hom.sat.sef.sc.gov.br" + "/nfce/consulta",
        "consulta_1": "sat.sef.sc.gov.br/nfce/consulta",
        "consulta_2": "hom.sat.sef.sc.gov.br/nfce/consulta",
    }
}

def carregar_certificado_pfx(caminho_pfx, senha_pfx):
    with open(caminho_pfx, "rb") as f:
        pfx_data = f.read()
    private_key, certificate, _ = pkcs12.load_key_and_certificates(
        pfx_data, senha_pfx.encode("utf-8")
    )
    return private_key, certificate

def _normalizar_ns(el):
    if not el.tag.startswith("{"):
        el.tag = f"{{{NS_NFE}}}{el.tag}"
    for filho in el:
        _normalizar_ns(filho)

def assinar_xml_nfe(xml_str, caminho_pfx, senha_pfx):
    """
    Assina <infNFe> utilizando signxml 4.x (padrão W3C XML-DSig com prefixo ds:)
    e valida matematicamente a assinatura via XMLVerifier antes de retornar.
    """
    ns_nfe = "http://" + "www.portalfiscal.inf.br" + "/nfe"

    private_key, certificate = carregar_certificado_pfx(caminho_pfx, senha_pfx)
    chave_pem = private_key.private_bytes(Encoding.PEM, PrivateFormat.PKCS8, NoEncryption())
    cert_pem = certificate.public_bytes(Encoding.PEM)

    parser = etree.XMLParser(remove_blank_text=True)
    doc = etree.fromstring(xml_str.encode("utf-8"), parser)

    def _fix_ns(el):
        if not el.tag.startswith("{"):
            el.tag = f"{{{ns_nfe}}}{el.tag}"
        for filho in el:
            _fix_ns(filho)

    _fix_ns(doc)

    nfe_limpa = etree.Element(f"{{{ns_nfe}}}NFe", nsmap={None: ns_nfe})
    for filho in doc:
        nfe_limpa.append(filho)

    bloco_nfe = nfe_limpa.find(f"{{{ns_nfe}}}infNFe")
    id_uri = bloco_nfe.attrib["Id"]

    # Desativa a trava de SHA-1 do signxml 4.x (exigência do MOC SEFAZ 4.00)
    XMLSigner.check_deprecated_methods = lambda self: None

    signer = XMLSigner(
        method=methods.enveloped,
        signature_algorithm=SignatureMethod.RSA_SHA1,
        digest_algorithm=DigestAlgorithm.SHA1,
        c14n_algorithm=CanonicalizationMethod.CANONICAL_XML_1_0,
    )

    # Assina <infNFe> sem passar signature_config no .sign()
    nfe_assinada = signer.sign(
        nfe_limpa,
        key=chave_pem,
        cert=cert_pem,
        reference_uri=f"#{id_uri}",
    )

    # Validação matemática local (garante DigestValue + SignatureValue antes da SEFAZ)
    config_verificacao = SignatureConfiguration(
        signature_methods={SignatureMethod.RSA_SHA1},
        digest_algorithms={DigestAlgorithm.SHA1},
    )
    XMLVerifier().verify(
        nfe_assinada,
        x509_cert=cert_pem,
        expect_config=config_verificacao,
        id_attribute="Id",
    )

    return etree.tostring(nfe_assinada, encoding="unicode")

def gerar_qrcode_nfce(nfe, emit, xml_assinado_str, pardigital=None):
    uf = str(nfe["cuf"])
    tpamb = str(nfe["tpamb"]).strip()
    tpemis = str(nfe["tpemis"]).strip()
    chnfe = nfe["chnfe"].strip()

    # Prioriza a tabela pardigital separando Produção (tpAmb=1) e Homologação (tpAmb=2)
    if pardigital:
        raw_id_csc = str(pardigital.get("idtoken") or "").strip()
        csc_token = str(
            (pardigital.get("csc_prod") if tpamb == "1" else pardigital.get("csc")) or ""
        ).strip()
    else:
        raw_id_csc = str(emit.get("csc_id") or "").strip()
        csc_token = str(emit.get("csc_token") or "").strip() if tpamb == "2" else ""

    if not raw_id_csc or not csc_token:
        amb_label = "Produção (tpAmb=1)" if tpamb == "1" else "Homologação (tpAmb=2)"
        raise ValueError(f"ID Token ou CSC de {amb_label} não configurado nos Parâmetros Digitais.")

    id_csc = str(int(raw_id_csc))

    if tpemis == "1":
        parametros = f"{chnfe}|2|{tpamb}|{id_csc}"
    else:
        dia_emissao = str(nfe["dhemi"])[8:10]
        vnf = f"{float(nfe['vnf']):.2f}"

        root = etree.fromstring(xml_assinado_str.encode("utf-8"))
        digest_nodes = root.xpath("//*[local-name()='DigestValue']")
        if not digest_nodes or not digest_nodes[0].text:
            raise ValueError("DigestValue não encontrado no XML assinado.")

        # Remove qualquer quebra de linha interna e converte para HEX MAIÚSCULO exigido pela SEFAZ
        dig_val_b64 = "".join(digest_nodes[0].text.split())
        dig_val_hex = dig_val_b64.encode("utf-8").hex().upper()

        parametros = f"{chnfe}|2|{tpamb}|{dia_emissao}|{vnf}|{dig_val_hex}|{id_csc}"

    hash_qrcode = hashlib.sha1((parametros + csc_token).encode("utf-8")).hexdigest().upper()

    urls_uf = URLS_QRCODE.get(uf, URLS_QRCODE["43"])
    url_base = urls_uf[tpamb]
    url_chave = urls_uf[f"consulta_{tpamb}"]

    url_qrcode_completa = f"{url_base}?p={parametros}|{hash_qrcode}"
    return url_qrcode_completa, url_chave
