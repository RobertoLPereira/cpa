# teste_assinatura.py (rode na raiz D:\cpa com: python teste_assinatura.py)
from lxml import etree
from signxml import XMLVerifier, SignatureConfiguration
from signxml.algorithms import SignatureMethod, DigestAlgorithm
from cryptography.hazmat.primitives.serialization import Encoding
from backend.suporte.assinador_sefaz import assinar_xml_nfe, carregar_certificado_pfx

PFX = r"D:\cpa\backend\certificado.pfx"
SENHA = "1234"  # coloque a mesma senha do .env

xml_teste = (
    '<NFe xmlns="http://' + 'www.portalfiscal.inf.br' + '/nfe">'
    '<infNFe versao="4.00" Id="NFe43261103540677000100650010000000391637638845">'
    '<ide><cUF>43</cUF></ide>'
    '</infNFe></NFe>'
)

xml_assinado = assinar_xml_nfe(xml_teste, PFX, SENHA)

_, cert = carregar_certificado_pfx(PFX, SENHA)
cert_pem = cert.public_bytes(Encoding.PEM)

config = SignatureConfiguration(
    signature_methods={SignatureMethod.RSA_SHA1},
    digest_algorithms={DigestAlgorithm.SHA1},
)

XMLVerifier().verify(
    xml_assinado.encode("utf-8"),
    x509_cert=cert_pem,
    expect_config=config,
    id_attribute="Id",
)
print(xml_assinado)
print("SUCESSO: Assinatura XML-DSig 100% valida matematicamente!")
