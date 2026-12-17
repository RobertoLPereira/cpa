import base64
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import gzip
import os
import tempfile
from typing import Optional
from cryptography.hazmat.primitives.serialization import Encoding, NoEncryption, PrivateFormat
from lxml import etree
import requests
from signxml import XMLSigner, methods
from signxml.algorithms import CanonicalizationMethod, DigestAlgorithm, SignatureMethod

from backend.models.model_unificado import Destinatario, Emitente
from backend.models.ordem_servico_models import Nfse, ParametroNfseMunicipio
from backend.suporte.assinador_sefaz import carregar_certificado_pfx

NS_NFSE_NAC = "http://" + "www.sped.fazenda.gov.br" + "/nfse"
NS_ABRASF = "http://" + "www.abrasf.org.br" + "/nfse.xsd"
NS_SOAP12 = "http://" + "www.w3.org" + "/2003/05/soap-envelope"

def _dhemi_iso() -> str:
    fuso = timezone(timedelta(hours=-3))
    return datetime.now(fuso).strftime("%Y-%m-%dT%H:%M:%S-03:00")

def _assinar_xml_a1(root_el: etree._Element, id_ref: str, caminho_pfx: str, senha_pfx: str) -> str:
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
    assinado = signer.sign(root_el, key=chave_pem, cert=cert_pem, reference_uri=f"#{id_ref}")
    etree.cleanup_namespaces(assinado)
    return etree.tostring(assinado, encoding="unicode")

def montar_dps_nacional(
    nfse: Nfse,
    emitente: Emitente,
    dest: Optional[Destinatario],
    param_mun: Optional[ParametroNfseMunicipio],
    cliente_nome: str = "CONSUMIDOR FINAL",
    cliente_doc: Optional[str] = None,
    codigo_nbs: Optional[str] = None,
) -> tuple[str, str]:
    """Monta a DPS (Padrão Nacional ADN) suportando MEI (opSimpNac=2), ME/EPP (3) e Normal (1)."""
    cnpj_prest = "".join(filter(str.isdigit, emitente.cnpj)).zfill(14)
    cmun = (nfse.cmun_prestacao or emitente.cmun).zfill(7)
    serie_rps = (param_mun.serie_rps if param_mun else "1").zfill(5)
    num_rps = "".join(filter(str.isdigit, str(nfse.numero_nfse).split("-")[-1])).zfill(15)
    id_dps = f"DPS{cmun}2{cnpj_prest}{serie_rps}{num_rps}"
    eh_mei = str(emitente.crt) == "4"

    dps = etree.Element(f"{{{NS_NFSE_NAC}}}DPS", versao="1.00", nsmap={None: NS_NFSE_NAC})
    inf = etree.SubElement(dps, f"{{{NS_NFSE_NAC}}}infDPS", Id=id_dps)
    etree.SubElement(inf, f"{{{NS_NFSE_NAC}}}tpAmb").text = str(nfse.tpamb or "2")
    etree.SubElement(inf, f"{{{NS_NFSE_NAC}}}dhEmi").text = nfse.dhemi or _dhemi_iso()
    etree.SubElement(inf, f"{{{NS_NFSE_NAC}}}verAplic").text = "PDV_REFORMA_1.0"
    etree.SubElement(inf, f"{{{NS_NFSE_NAC}}}serie").text = str(int(serie_rps))
    etree.SubElement(inf, f"{{{NS_NFSE_NAC}}}nDPS").text = str(int(num_rps))
    etree.SubElement(inf, f"{{{NS_NFSE_NAC}}}dCompet").text = nfse.competencia[:10]
    etree.SubElement(inf, f"{{{NS_NFSE_NAC}}}tpEmit").text = "1"
    etree.SubElement(inf, f"{{{NS_NFSE_NAC}}}cLocEmi").text = cmun

    prest = etree.SubElement(inf, f"{{{NS_NFSE_NAC}}}prest")
    etree.SubElement(prest, f"{{{NS_NFSE_NAC}}}CNPJ").text = cnpj_prest
    if getattr(emitente, "im", None):
        etree.SubElement(prest, f"{{{NS_NFSE_NAC}}}IM").text = "".join(filter(str.isdigit, emitente.im))
    reg_trib = etree.SubElement(prest, f"{{{NS_NFSE_NAC}}}regTrib")
    op_sn = "2" if eh_mei else ("3" if str(emitente.crt) in ("1", "2") else "1")
    etree.SubElement(reg_trib, f"{{{NS_NFSE_NAC}}}opSimpNac").text = op_sn
    if op_sn == "3":
        etree.SubElement(reg_trib, f"{{{NS_NFSE_NAC}}}regApTribSN").text = str(getattr(emitente, "tpregim_ibscbs", "1") or "1")
    etree.SubElement(reg_trib, f"{{{NS_NFSE_NAC}}}regEspTrib").text = "0"

    doc_tom = "".join(filter(str.isdigit, (dest.cnpj_cpf if dest else cliente_doc) or ""))
    nome_tom = (dest.xnome if dest else cliente_nome) or "CONSUMIDOR FINAL"
    if doc_tom:
        toma = etree.SubElement(inf, f"{{{NS_NFSE_NAC}}}toma")
        tag_doc = "CNPJ" if len(doc_tom) == 14 else "CPF"
        etree.SubElement(toma, f"{{{NS_NFSE_NAC}}}{tag_doc}").text = doc_tom
        etree.SubElement(toma, f"{{{NS_NFSE_NAC}}}xNome").text = nome_tom[:115]

    serv = etree.SubElement(inf, f"{{{NS_NFSE_NAC}}}serv")
    loc = etree.SubElement(serv, f"{{{NS_NFSE_NAC}}}locPrest")
    etree.SubElement(loc, f"{{{NS_NFSE_NAC}}}cLocPrestacao").text = cmun
    c_serv = etree.SubElement(serv, f"{{{NS_NFSE_NAC}}}cServ")
    etree.SubElement(c_serv, f"{{{NS_NFSE_NAC}}}cTribNac").text = "".join(filter(str.isdigit, nfse.item_lc116)).ljust(6, "0")[:6]
    etree.SubElement(c_serv, f"{{{NS_NFSE_NAC}}}xDescServ").text = (nfse.discriminacao or "Prestacao de servicos")[:1000]
    nbs_limpo = "".join(filter(str.isdigit, codigo_nbs or ""))
    if nbs_limpo:
        etree.SubElement(c_serv, f"{{{NS_NFSE_NAC}}}cNBS").text = nbs_limpo[:9]

    valores = etree.SubElement(inf, f"{{{NS_NFSE_NAC}}}valores")
    v_serv_prest = etree.SubElement(valores, f"{{{NS_NFSE_NAC}}}vServPrest")
    etree.SubElement(v_serv_prest, f"{{{NS_NFSE_NAC}}}vServ").text = f"{Decimal(str(nfse.v_servicos)):.2f}"

    trib = etree.SubElement(valores, f"{{{NS_NFSE_NAC}}}trib")
    trib_mun = etree.SubElement(trib, f"{{{NS_NFSE_NAC}}}tribMun")
    etree.SubElement(trib_mun, f"{{{NS_NFSE_NAC}}}tribISSQN").text = "1"
    etree.SubElement(trib_mun, f"{{{NS_NFSE_NAC}}}tpRetISSQN").text = "2" if (not eh_mei and nfse.iss_retido == 1) else "1"
    if not eh_mei:
        etree.SubElement(trib_mun, f"{{{NS_NFSE_NAC}}}pAliq").text = f"{Decimal(str(nfse.aliq_iss)):.2f}"
        if Decimal(str(nfse.v_ibs or 0)) > 0 or Decimal(str(nfse.v_cbs or 0)) > 0:
            ibscbs = etree.SubElement(trib, f"{{{NS_NFSE_NAC}}}IBSCBS")
            etree.SubElement(ibscbs, f"{{{NS_NFSE_NAC}}}vBC").text = f"{Decimal(str(nfse.v_bc_ibscbs)):.2f}"
            etree.SubElement(ibscbs, f"{{{NS_NFSE_NAC}}}vIBS").text = f"{Decimal(str(nfse.v_ibs)):.2f}"
            etree.SubElement(ibscbs, f"{{{NS_NFSE_NAC}}}vCBS").text = f"{Decimal(str(nfse.v_cbs)):.2f}"

    return etree.tostring(dps, encoding="unicode"), id_dps
def montar_lote_rps_abrasf(
    nfse: Nfse,
    emitente: Emitente,
    dest: Optional[Destinatario],
    param_mun: Optional[ParametroNfseMunicipio],
    cliente_nome: str = "CONSUMIDOR FINAL",
    cliente_doc: Optional[str] = None,
) -> tuple[str, str]:
    cnpj_prest = "".join(filter(str.isdigit, emitente.cnpj)).zfill(14)
    im_prest = "".join(filter(str.isdigit, getattr(emitente, "im", None) or ""))
    serie_rps = param_mun.serie_rps if param_mun else "1"
    num_rps = "".join(filter(str.isdigit, str(nfse.numero_nfse).split("-")[-1])) or "1"
    id_rps = f"RPS_{serie_rps}_{num_rps}"

    env = etree.Element(f"{{{NS_ABRASF}}}EnviarLoteRpsSincronoEnvio", nsmap={None: NS_ABRASF})
    lote = etree.SubElement(env, f"{{{NS_ABRASF}}}LoteRps", Id=f"LOTE_{num_rps}", versao="2.04")
    etree.SubElement(lote, f"{{{NS_ABRASF}}}NumeroLote").text = num_rps
    cpf_cnpj = etree.SubElement(lote, f"{{{NS_ABRASF}}}CpfCnpj")
    etree.SubElement(cpf_cnpj, f"{{{NS_ABRASF}}}Cnpj").text = cnpj_prest
    if im_prest:
        etree.SubElement(lote, f"{{{NS_ABRASF}}}InscricaoMunicipal").text = im_prest
    etree.SubElement(lote, f"{{{NS_ABRASF}}}QuantidadeRps").text = "1"

    lista_rps = etree.SubElement(lote, f"{{{NS_ABRASF}}}ListaRps")
    rps = etree.SubElement(lista_rps, f"{{{NS_ABRASF}}}Rps")
    inf_rps = etree.SubElement(rps, f"{{{NS_ABRASF}}}InfDeclaracaoPrestacaoServico", Id=id_rps)

    rps_ident = etree.SubElement(inf_rps, f"{{{NS_ABRASF}}}Rps")
    id_bloco = etree.SubElement(rps_ident, f"{{{NS_ABRASF}}}IdentificacaoRps")
    etree.SubElement(id_bloco, f"{{{NS_ABRASF}}}Numero").text = num_rps
    etree.SubElement(id_bloco, f"{{{NS_ABRASF}}}Serie").text = serie_rps
    etree.SubElement(id_bloco, f"{{{NS_ABRASF}}}Tipo").text = "1"
    etree.SubElement(rps_ident, f"{{{NS_ABRASF}}}DataEmissao").text = nfse.competencia[:10]
    etree.SubElement(rps_ident, f"{{{NS_ABRASF}}}Status").text = "1"

    etree.SubElement(inf_rps, f"{{{NS_ABRASF}}}Competencia").text = nfse.competencia[:10]
    servico = etree.SubElement(inf_rps, f"{{{NS_ABRASF}}}Servico")
    valores = etree.SubElement(servico, f"{{{NS_ABRASF}}}Valores")
    etree.SubElement(valores, f"{{{NS_ABRASF}}}ValorServicos").text = f"{Decimal(str(nfse.v_servicos)):.2f}"
    etree.SubElement(valores, f"{{{NS_ABRASF}}}ValorDeducoes").text = f"{Decimal(str(nfse.v_deducoes)):.2f}"
    etree.SubElement(valores, f"{{{NS_ABRASF}}}IssRetido").text = "1" if nfse.iss_retido == 1 else "2"
    etree.SubElement(valores, f"{{{NS_ABRASF}}}ValorIss").text = f"{Decimal(str(nfse.v_iss)):.2f}"
    etree.SubElement(valores, f"{{{NS_ABRASF}}}Aliquota").text = f"{Decimal(str(nfse.aliq_iss)):.4f}"

    etree.SubElement(servico, f"{{{NS_ABRASF}}}ItemListaServico").text = nfse.item_lc116
    etree.SubElement(servico, f"{{{NS_ABRASF}}}CodigoCnae").text = "".join(filter(str.isdigit, nfse.cnae))
    etree.SubElement(servico, f"{{{NS_ABRASF}}}Discriminacao").text = (nfse.discriminacao or "Prestacao de servicos")[:2000]
    etree.SubElement(servico, f"{{{NS_ABRASF}}}CodigoMunicipio").text = (nfse.cmun_prestacao or emitente.cmun).zfill(7)

    prest = etree.SubElement(inf_rps, f"{{{NS_ABRASF}}}Prestador")
    p_doc = etree.SubElement(prest, f"{{{NS_ABRASF}}}CpfCnpj")
    etree.SubElement(p_doc, f"{{{NS_ABRASF}}}Cnpj").text = cnpj_prest
    if im_prest:
        etree.SubElement(prest, f"{{{NS_ABRASF}}}InscricaoMunicipal").text = im_prest

    doc_tom = "".join(filter(str.isdigit, (dest.cnpj_cpf if dest else cliente_doc) or ""))
    nome_tom = (dest.xnome if dest else cliente_nome) or "CONSUMIDOR FINAL"
    if doc_tom:
        toma = etree.SubElement(inf_rps, f"{{{NS_ABRASF}}}Tomador")
        id_tom = etree.SubElement(toma, f"{{{NS_ABRASF}}}IdentificacaoTomador")
        t_doc = etree.SubElement(id_tom, f"{{{NS_ABRASF}}}CpfCnpj")
        etree.SubElement(t_doc, f"{{{NS_ABRASF}}}{'Cnpj' if len(doc_tom) == 14 else 'Cpf'}").text = doc_tom
        etree.SubElement(toma, f"{{{NS_ABRASF}}}RazaoSocial").text = nome_tom[:115]

    etree.SubElement(inf_rps, f"{{{NS_ABRASF}}}OptanteSimplesNacional").text = "1" if str(emitente.crt) in ("1", "2", "4") else "2"
    return etree.tostring(env, encoding="unicode"), id_rps

def transmitir_nfse_oficial(
    nfse: Nfse,
    emitente: Emitente,
    dest: Optional[Destinatario],
    param_mun: Optional[ParametroNfseMunicipio],
    caminho_pfx: str,
    senha_pfx: str,
    cliente_nome: str = "CONSUMIDOR FINAL",
    cliente_doc: Optional[str] = None,
    codigo_nbs: Optional[str] = None,
) -> dict:
    provedor = (param_mun.provedor_nfse if param_mun else "NACIONAL").strip().upper()
    tpamb = str(nfse.tpamb or "2")

    if provedor == "NACIONAL":
        xml_bruto, id_ref = montar_dps_nacional(nfse, emitente, dest, param_mun, cliente_nome, cliente_doc, codigo_nbs)
        url_base = (
            (param_mun.url_producao if tpamb == "1" else param_mun.url_homologacao)
            if param_mun else None
        ) or (
            ("https://" + "sefin.nfse.gov.br" + "/sefinnacional/nfse")
            if tpamb == "1" else ("https://" + "sefin.producaorestrita.nfse.gov.br" + "/SefinNacional/nfse")
        )
    else:
        xml_bruto, id_ref = montar_lote_rps_abrasf(nfse, emitente, dest, param_mun, cliente_nome, cliente_doc)
        url_base = (param_mun.url_producao if tpamb == "1" else param_mun.url_homologacao) if param_mun else None

    if os.path.exists(caminho_pfx):
        root_el = etree.fromstring(xml_bruto.encode("utf-8"))
        xml_assinado = _assinar_xml_a1(root_el, id_ref, caminho_pfx, senha_pfx)
    else:
        xml_assinado = xml_bruto

    if not url_base or not os.path.exists(caminho_pfx):
        return {
            "sucesso": True,
            "modo": "CONTINGENCIA_LOCAL",
            "provedor": provedor,
            "motivo": "XML NFS-e gerado localmente (configure URL do provedor e certificado A1 para transmissão online).",
            "xml_nfse": xml_assinado,
        }

    private_key, certificate = carregar_certificado_pfx(caminho_pfx, senha_pfx)
    chave_pem = private_key.private_bytes(Encoding.PEM, PrivateFormat.PKCS8, NoEncryption())
    cert_pem = certificate.public_bytes(Encoding.PEM)

    with tempfile.NamedTemporaryFile(delete=False, suffix=".pem") as f_cert, \
         tempfile.NamedTemporaryFile(delete=False, suffix=".pem") as f_key:
        f_cert.write(cert_pem)
        f_key.write(chave_pem)
        cert_path, key_path = f_cert.name, f_key.name

    try:
        if provedor == "NACIONAL":
            dps_gz_b64 = base64.b64encode(gzip.compress(xml_assinado.encode("utf-8"))).decode("ascii")
            resp = requests.post(
                url_base,
                json={"dpsXmlGZipB64": dps_gz_b64},
                headers={"Content-Type": "application/json", "Accept": "application/json"},
                cert=(cert_path, key_path),
                verify=False,
                timeout=15,
            )
            dados = resp.json() if resp.content else {}
            if resp.status_code in (200, 201) and dados.get("nfseXmlGZipB64"):
                xml_ret = gzip.decompress(base64.b64decode(dados["nfseXmlGZipB64"])).decode("utf-8")
                return {
                    "sucesso": True,
                    "modo": "ONLINE_ADN",
                    "provedor": provedor,
                    "chave_acesso": dados.get("chaveAcesso"),
                    "motivo": "NFS-e autorizada pelo Ambiente de Dados Nacional (ADN).",
                    "xml_nfse": xml_ret,
                }
            erros = dados.get("erros") or [{"Descricao": resp.text[:300]}]
            return {
                "sucesso": False,
                "modo": "ERRO_SEFIN",
                "provedor": provedor,
                "motivo": f"Rejeição ADN ({resp.status_code}): {erros[0].get('Descricao', 'Erro na SEFIN')}",
                "xml_nfse": xml_assinado,
            }
        else:
            soap_env = (
                f'<?xml version="1.0" encoding="utf-8"?>'
                f'<soap12:Envelope xmlns:soap12="{NS_SOAP12}">'
                f'<soap12:Body><RecepcionarLoteRpsSincrono xmlns="{NS_ABRASF}">{xml_assinado}</RecepcionarLoteRpsSincrono></soap12:Body>'
                f'</soap12:Envelope>'
            )
            resp = requests.post(
                url_base,
                data=soap_env.encode("utf-8"),
                headers={"Content-Type": "application/soap+xml; charset=utf-8"},
                cert=(cert_path, key_path),
                verify=False,
                timeout=15,
            )
            root_ret = etree.fromstring(resp.content)
            num_nfse_ret = root_ret.xpath("string(//*[local-name()='Numero'])")
            cod_verif_ret = root_ret.xpath("string(//*[local-name()='CodigoVerificacao'])")
            msg_erro = root_ret.xpath("string(//*[local-name()='MensagemRetorno']/*[local-name()='Mensagem'])")
            if num_nfse_ret:
                return {
                    "sucesso": True,
                    "modo": "ONLINE_ABRASF",
                    "provedor": provedor,
                    "numero_nfse": num_nfse_ret,
                    "codigo_verificacao": cod_verif_ret,
                    "motivo": "NFS-e autorizada via Webservice Municipal ABRASF.",
                    "xml_nfse": resp.text,
                }
            return {
                "sucesso": False,
                "modo": "ERRO_ABRASF",
                "provedor": provedor,
                "motivo": msg_erro or f"Retorno HTTP {resp.status_code} da Prefeitura.",
                "xml_nfse": xml_assinado,
            }
    except Exception as exc:
        return {
            "sucesso": False,
            "modo": "ERRO_REDE",
            "provedor": provedor,
            "motivo": f"Falha de comunicação com Webservice NFS-e: {exc}",
            "xml_nfse": xml_assinado,
        }
    finally:
        for p in (cert_path, key_path):
            if os.path.exists(p):
                os.remove(p)