from datetime import datetime, timedelta, timezone
from lxml import etree
from sqlmodel import Session, text

from backend.suporte.assinador_sefaz import assinar_xml_nfe, gerar_qrcode_nfce
from backend.suporte.gerador_xml import gerar_xml_nfe
from backend.suporte.transmissor_sefaz import transmitir_nfe_sefaz

NS_NFE = "http://" + "www.portalfiscal.inf.br" + "/nfe"


def agora_iso():
    fuso_br = timezone(timedelta(hours=-3))
    return datetime.now(fuso_br).strftime("%Y-%m-%dT%H:%M:%S%z")[:-2] + ":00"


def anexar_qrcode_no_xml(xml_str, url_qrcode, url_chave):
    root = etree.fromstring(xml_str.encode("utf-8"))

    supl_antigo = root.find(f"{{{NS_NFE}}}infNFeSupl")
    if supl_antigo is not None:
        root.remove(supl_antigo)

    supl = etree.Element(f"{{{NS_NFE}}}infNFeSupl")
    el_qr = etree.SubElement(supl, f"{{{NS_NFE}}}qrCode")
    el_qr.text = etree.CDATA(url_qrcode)

    el_url = etree.SubElement(supl, f"{{{NS_NFE}}}urlChave")
    el_url.text = url_chave

    sigs = root.xpath("*[local-name()='Signature']")
    if sigs:
        primeira_sig = sigs.pop(0)
        primeira_sig.addprevious(supl)
    else:
        root.append(supl)

    return etree.tostring(root, encoding="unicode")


def _buscar_credenciais_pardigital(session: Session, emit: dict, tpamb: str, modelo: str) -> dict:
    """
    Busca idtoken, CSC (Homologação ou Produção) e senha_keystore na tabela 'pardigital'.
    Usa os campos legados de 'emitente' apenas como fallback caso 'pardigital' não exista.
    """
    row_par = session.exec(
        text("SELECT * FROM pardigital WHERE emitente_id = :eid LIMIT 1"),
        params={"eid": emit["id"]},
    ).first()

    is_producao = str(tpamb).strip() == "1"

    if row_par:
        par = dict(row_par._mapping)
        idtoken = str(par.get("idtoken") or "").strip()
        csc = str((par.get("csc_prod") if is_producao else par.get("csc")) or "").strip()
        senha_keystore = str(par.get("senha_keystore") or "").strip()
    else:
        idtoken = str(emit.get("csc_id") or "").strip()
        csc = str(emit.get("csc_token") or "").strip() if not is_producao else ""
        senha_keystore = ""

    if str(modelo) == "65" and (not idtoken or not csc):
        amb_nome = "Produção (tpAmb=1)" if is_producao else "Homologação (tpAmb=2)"
        raise ValueError(
            f"ID Token ou CSC de {amb_nome} não configurados na tabela 'pardigital' para NFC-e."
        )

    return {
        "idtoken": idtoken,
        "csc": csc,
        "csc_prod": csc,
        "senha_keystore": senha_keystore,
    }

from backend.config.config import settings
def emitir_nota(nfe_id: str, caminho_pfx: str, senha_pfx: str, session: Session):
    forcar_cont = bool(getattr(settings, "FORCAR_CONTINGENCIA", False))
    # 1. Gera XML base e calcula Chave de Acesso
    xml_base = gerar_xml_nfe(nfe_id, session=session, salvar_arquivo=False)

    nfe = dict(session.exec(text("SELECT * FROM nfe WHERE id = :id"), params={"id": nfe_id}).first()._mapping)
    emit = dict(session.exec(text("SELECT * FROM emitente WHERE id = :id"), params={"id": nfe["emitente_id"]}).first()._mapping)

    # Busca credenciais digitais da tabela 'pardigital' respeitando o tpAmb da nota (1=Prod, 2=Homolog)
    pardigital = _buscar_credenciais_pardigital(
        session=session,
        emit=emit,
        tpamb=str(nfe["tpamb"]),
        modelo=str(nfe["modelo"]),
    )
    senha_efetiva = (senha_pfx or pardigital["senha_keystore"] or "").strip()

    # 2. Se for NFC-e Online (tpEmis == '1'), injeta <infNFeSupl> ANTES de assinar
    if str(nfe["modelo"]) == "65" and str(nfe["tpemis"]) == "1" and not forcar_cont:
        url_qr, url_chave = gerar_qrcode_nfce(nfe, emit, xml_base, pardigital=pardigital)
        xml_base = anexar_qrcode_no_xml(xml_base, url_qr, url_chave)
        session.exec(
            text("UPDATE nfe SET qrcode = :qr, urlchave = :url WHERE id = :id"),
            params={"qr": url_qr, "url": url_chave, "id": nfe_id},
        )
        session.commit()

    # 3. Assina digitalmente por último
    if forcar_cont and str(nfe["modelo"]) == "65":
        res = {"sucesso": False, "erro_rede": True}
    else:
        xml_assinado = assinar_xml_nfe(xml_base, caminho_pfx, senha_efetiva)
        # 4. Transmite para a SEFAZ
        res = transmitir_nfe_sefaz(
            xml_assinado, nfe["cuf"], nfe["modelo"], nfe["tpamb"], caminho_pfx, senha_efetiva
        )

    # Cenário A: Autorizada (cStat 100)
    if res["sucesso"]:
        session.exec(
            text("""
                UPDATE nfe SET
                    status_sefaz = 'AUTORIZADA',
                    cstat = :cstat, xmotivo = :xmotivo, nprot = :nprot, dhrecbto = :dhrecbto,
                    xml_completo = :xml, sincronizado = 0
                WHERE id = :id
            """),
            params={
                "cstat": res["cstat"],
                "xmotivo": res["xmotivo"],
                "nprot": res["nprot"],
                "dhrecbto": res["dhrecbto"],
                "xml": res["xml_autorizado"],
                "id": nfe_id,
            },
        )
        session.commit()
        return {"status": "AUTORIZADA", "nprot": res["nprot"], "xml": res["xml_autorizado"]}

    # Cenário B: Sem Internet -> Contingência Offline (Apenas Mod 65)
    if res["erro_rede"] and str(nfe["modelo"]) == "65":
        dh_cont = agora_iso()
        just = "Falha de comunicacao com a SEFAZ no momento da venda no PDV"
        session.exec(
            text("""
                UPDATE nfe SET tpemis = '9', dhcont = :dh, xjust = :just, chnfe = NULL, cdv = '0' WHERE id = :id
            """),
            params={"dh": dh_cont, "just": just, "id": nfe_id},
        )
        session.commit()

        xml_cont = gerar_xml_nfe(nfe_id, session=session, salvar_arquivo=False)
        nfe_cont = dict(session.exec(text("SELECT * FROM nfe WHERE id = :id"), params={"id": nfe_id}).first()._mapping)
        xml_ass_cont = assinar_xml_nfe(xml_cont, caminho_pfx, senha_efetiva)
        url_qr, url_chave = gerar_qrcode_nfce(nfe_cont, emit, xml_ass_cont, pardigital=pardigital)

        inf_supl_str = (
            f"<infNFeSupl>"
            f"<qrCode><![CDATA[{url_qr}]]></qrCode>"
            f"<urlChave>{url_chave}</urlChave>"
            f"</infNFeSupl>"
        )
        # Usa anexar_qrcode_no_xml (lxml) em vez de .replace("<Signature") porque o signxml usa prefixo <ds:Signature>
        xml_final_cont = anexar_qrcode_no_xml(xml_ass_cont, url_qr, url_chave)

        session.exec(
            text("""
                UPDATE nfe SET status_sefaz = 'CONTINGENCIA', qrcode = :qr, urlchave = :url, xml_completo = :xml, sincronizado = 0 WHERE id = :id
            """),
            params={"qr": url_qr, "url": url_chave, "xml": xml_final_cont, "id": nfe_id},
        )
        session.commit()
        return {"status": "CONTINGENCIA", "chnfe": nfe_cont["chnfe"], "xml": xml_final_cont}

    # Cenário C: Rejeição Fiscal
    session.exec(
        text("""
            UPDATE nfe SET status_sefaz = 'REJEITADA', cstat = :cstat, xmotivo = :xmotivo, sincronizado = 0 WHERE id = :id
        """),
        params={"cstat": res["cstat"], "xmotivo": res["xmotivo"], "id": nfe_id},
    )
    session.commit()
    return {"status": "REJEITADA", "cstat": res["cstat"], "motivo": res["xmotivo"]}
