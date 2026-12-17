import uuid
import xml.etree.ElementTree as ET
from datetime import date, datetime, timezone, timedelta
from decimal import Decimal, ROUND_HALF_UP
from typing import List
from fastapi import APIRouter, Depends, File, Form, UploadFile
from sqlalchemy import text
from sqlmodel import Session

from backend.apis.mysql.orm.database_unificado import get_session
from backend.apis.caixa_service import classificar_ncm_lc214, obter_parametros_ano_reforma
from backend.service.precificacao.precificacao_service import (
    EntradaCompraInput,
    ParametrosSaidaInput,
    apurar_custo_liquido_entrada,
    auditar_nota_fornecedor,
    calcular_preco_reforma_tributaria,
    obter_regras_regime,
    obter_vigencia_data,
)

NS = {'nfe': "http://" + "www.portalfiscal.inf.br" + "/nfe"}
importa_nfe_router = APIRouter(prefix="/api/v1/retaguarda/importa-nfe", tags=["Retaguarda - Importação NF-e"])

def _get_text(element, path, default=None):
    if element is None:
        return default
    found = element.find(path, NS)
    return found.text.strip() if found is not None and found.text else default

def _agora_iso():
    fuso_br = timezone(timedelta(hours=-3))
    return datetime.now(fuso_br).strftime("%Y-%m-%dT%H:%M:%S%z")[:-2] + ":00"

def _definir_cfop_venda(cfop_compra: str, icms_cst: str) -> str:
    if cfop_compra in ("5401", "5403", "5405", "6401", "6403") or icms_cst in ("60", "500"):
        return "5405"
    return "5102"

def _obter_regime_emitente(session: Session) -> int:
    """Identifica o regime_tributario_id do emitente (1=SN, 2=Presumido, 3=Lucro Real)."""
    emit_row = session.exec(text("SELECT crt, regime_tributario_id FROM emitente LIMIT 1")).first()
    if emit_row:
        reg_id = getattr(emit_row, "regime_tributario_id", None)
        if reg_id:
            return int(reg_id)
        crt = str(getattr(emit_row, "crt", "1") or "1").strip()
        return 1 if crt in ("1", "2", "4") else 3
    return 3

def _calcular_sn_produto_novo(session: Session, dados_prod: dict) -> dict:
    emit_row = session.exec(text("SELECT cativsn FROM emitente LIMIT 1")).first()
    cativsn_padrao = str(getattr(emit_row, "cativsn", None) or "1").strip()

    p_red = Decimal(str(dados_prod.get("ibscbs_pred") or "0"))
    cst_atual = str(dados_prod.get("ibscbs_cst") or "000").zfill(3)

    if cst_atual in ("400", "410") or p_red >= Decimal("100"):
        return {"cativsn": cativsn_padrao, "ibs_psn": 0.0, "cbs_psn": 0.0}

    reg_ano = obter_parametros_ano_reforma(session)
    aliq_ibs_base = Decimal(str(reg_ano.p_ibs_uf_ref or "0")) + Decimal(str(reg_ano.p_ibs_mun_ref or "0"))
    aliq_cbs_base = Decimal(str(reg_ano.p_cbs_ref or "0"))
    fator = (Decimal("100.0000") - p_red) / Decimal("100.0000")

    ibs_sn = float((aliq_ibs_base * fator).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP))
    cbs_sn = float((aliq_cbs_base * fator).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP))
    return {"cativsn": cativsn_padrao, "ibs_psn": ibs_sn, "cbs_psn": cbs_sn}

def _salvar_produto(session: Session, dados_prod: dict, qtd_somar: float, agora: str):
    row = session.exec(
        text("SELECT id, estoque_atual FROM produto WHERE cprod = :cprod OR (cean IS NOT NULL AND cean != 'SEM GTIN' AND cean = :cean)"),
        params={"cprod": dados_prod["cprod"], "cean": dados_prod["cean"]}
    ).first()

    if row:
        prod_id = row.id
        novo_estoque = float(row.estoque_atual or 0) + qtd_somar
        session.exec(
            text("""
                UPDATE produto SET
                    xprod = :xprod, ncm = :ncm, cest = :cest, cfop_padrao = :cfop_venda,
                    ucom = :unidade, vuncom = :preco_venda, utrib = :unidade, vuntrib = :preco_venda,
                    fator_conversao = :fator_conversao, estoque_atual = :estoque,
                    ibscbs_cst = :ibscbs_cst, ibscbs_cclasstrib = :ibscbs_cclasstrib,
                    ibscbs_pred = :ibscbs_pred, atualizado_em = :agora
                WHERE id = :id
            """),
            params={**dados_prod, "estoque": novo_estoque, "agora": agora, "id": prod_id}
        )
        return "ATUALIZADO"
    else:
        dados_sn = _calcular_sn_produto_novo(session, dados_prod)
        session.exec(
            text("""
                INSERT INTO produto (
                    id, cprod, cean, xprod, ncm, cest, cbenef, cfop_padrao,
                    ucom, vuncom, ceantrib, utrib, vuntrib,
                    fator_conversao, estoque_atual,
                    icms_orig, icms_cst, icms_picms,
                    pis_cst, pis_ppis, cofins_cst, cofins_pcofins,
                    ibscbs_cst, ibscbs_cclasstrib, ibscbs_pred, ibs_pibsuf, cbs_pcbs,
                    cativsn, ibs_psn, cbs_psn,
                    atualizado_em, ind_monofasico
                ) VALUES (
                    :id, :cprod, :cean, :xprod, :ncm, :cest, :cbenef, :cfop_venda,
                    :unidade, :preco_venda, :cean, :unidade, :preco_venda,
                    :fator_conversao, :estoque,
                    :icms_orig, :icms_cst, :icms_picms,
                    :pis_cst, :pis_ppis, :cofins_cst, :cofins_pcofins,
                    :ibscbs_cst, :ibscbs_cclasstrib, :ibscbs_pred, :ibs_pibsuf, :cbs_pcbs,
                    :cativsn, :ibs_psn, :cbs_psn,
                    :agora, 0
                )
            """),
            params={**dados_prod, **dados_sn, "id": str(uuid.uuid4()), "estoque": qtd_somar, "agora": agora}
        )
        return "NOVO"

def _processar_conteudo_xml(
    xml_bytes: bytes,
    session: Session,
    margem_percentual: float,
    despesas_percentual: float = 15.0,
) -> dict:
    root = ET.fromstring(xml_bytes)
    inf_nfe = root.find(".//nfe:infNFe", NS)
    if inf_nfe is None:
        return {"status": "IGNORADO", "motivo": "Arquivo não é uma NF-e válida"}

    chnfe = inf_nfe.attrib.get("Id", "").replace("NFe", "")
    ide = inf_nfe.find("nfe:ide", NS)
    emit = inf_nfe.find("nfe:emit", NS)
    dest = inf_nfe.find("nfe:dest", NS)
    icms_tot = inf_nfe.find(".//nfe:total/nfe:ICMSTot", NS)

    nnf = _get_text(ide, "nfe:nNF", "0")
    fornecedor = _get_text(emit, "nfe:xNome", "FORNECEDOR")
    vnf = float(_get_text(icms_tot, "nfe:vNF", "0"))
    cnpj_dest = _get_text(dest, "nfe:CNPJ") or _get_text(dest, "nfe:CPF")

    loja = session.exec(text("SELECT id, cnpj FROM emitente LIMIT 1")).first()
    if loja and cnpj_dest != loja.cnpj:
        return {"status": "IGNORADO", "nnf": nnf, "fornecedor": fornecedor, "motivo": f"CNPJ Destinatário ({cnpj_dest}) difere da loja"}

    ja_existe = session.exec(text("SELECT id FROM nfe WHERE chnfe = :ch"), params={"ch": chnfe}).first()
    if ja_existe:
        return {"status": "JA_IMPORTADA", "nnf": nnf, "fornecedor": fornecedor, "vnf": vnf, "motivo": "Nota já importada anteriormente"}

    # Carrega contexto dinâmico da Reforma Tributária para a data de emissão da nota
    dhemi_str = _get_text(ide, "nfe:dhEmi", _agora_iso())
    try:
        data_ref = date.fromisoformat(dhemi_str[:10])
    except ValueError:
        data_ref = date.today()

    regime_id = _obter_regime_emitente(session)
    vigencia = obter_vigencia_data(session, data_ref)
    regras_regime = obter_regras_regime(session, regime_id)

    emitente_id = loja.id if loja else str(uuid.uuid4())
    agora = _agora_iso()
    itens_novos = 0
    itens_atualizados = 0
    alertas_auditoria = []

    for det in inf_nfe.findall("nfe:det", NS):
        prod = det.find("nfe:prod", NS)
        imposto = det.find("nfe:imposto", NS)

        cprod_forn = _get_text(prod, "nfe:cProd")
        xprod = _get_text(prod, "nfe:xProd", "")
        ncm = _get_text(prod, "nfe:NCM", "")
        cest = _get_text(prod, "nfe:CEST")
        cbenef = _get_text(prod, "nfe:cBenef")
        cfop_compra = _get_text(prod, "nfe:CFOP", "")

        u_com = _get_text(prod, "nfe:uCom", "UN").upper()
        u_trib = _get_text(prod, "nfe:uTrib", "UN").upper()
        c_ean = _get_text(prod, "nfe:cEAN")
        c_ean_trib = _get_text(prod, "nfe:cEANTrib")

        ean_cx = c_ean if c_ean and c_ean != "SEM GTIN" else None
        ean_un = c_ean_trib if c_ean_trib and c_ean_trib != "SEM GTIN" else None

        q_com = float(_get_text(prod, "nfe:qCom", "1"))
        q_trib = float(_get_text(prod, "nfe:qTrib", "1"))
        v_prod_total = Decimal(_get_text(prod, "nfe:vProd", "0"))

        icms_node = imposto.find(".//nfe:ICMS/*", NS)
        icms_orig = _get_text(icms_node, "nfe:orig", "0")
        icms_cst = _get_text(icms_node, "nfe:CST") or _get_text(icms_node, "nfe:CSOSN") or "102"
        icms_picms = float(_get_text(icms_node, "nfe:pICMS", "0"))

        pis_node = imposto.find(".//nfe:PIS/*", NS)
        pis_cst = _get_text(pis_node, "nfe:CST", "01")
        pis_ppis = float(_get_text(pis_node, "nfe:pPIS", "0"))

        cofins_node = imposto.find(".//nfe:COFINS/*", NS)
        cofins_cst = _get_text(cofins_node, "nfe:CST", "01")
        cofins_pcofins = float(_get_text(cofins_node, "nfe:pCOFINS", "0"))

        enq_ncm = classificar_ncm_lc214(session, ncm)
        ibscbs_node = imposto.find("nfe:IBSCBS", NS)

        if ibscbs_node is not None and _get_text(ibscbs_node, "nfe:CST") not in (None, "000"):
            ibscbs_cst = _get_text(ibscbs_node, "nfe:CST")
            ibscbs_cclasstrib = _get_text(ibscbs_node, "nfe:cClassTrib", enq_ncm["cclasstrib"])
            ibscbs_pred = float(_get_text(ibscbs_node, ".//nfe:pRedAliq", str(enq_ncm["pred"])))
        else:
            ibscbs_cst = enq_ncm["cst"]
            ibscbs_cclasstrib = enq_ncm["cclasstrib"]
            ibscbs_pred = float(enq_ncm["pred"])

        ibs_pibsuf = float(_get_text(ibscbs_node, ".//nfe:pIBSUF", "0.1000")) or 0.1000
        cbs_pcbs = float(_get_text(ibscbs_node, ".//nfe:pCBS", "0.9000")) or 0.9000

        # 1. Monta entrada fiscal do item e audita cobrança do fornecedor
        entrada_item = EntradaCompraInput(
            valor_produto=v_prod_total,
            frete=Decimal(_get_text(prod, "nfe:vFrete", "0")) + Decimal(_get_text(prod, "nfe:vOutro", "0")),
            desconto=Decimal(_get_text(prod, "nfe:vDesc", "0")),
            valor_ipi=Decimal(_get_text(imposto, ".//nfe:vIPI", "0")),
            valor_icms_st=Decimal(_get_text(imposto, ".//nfe:vICMSST", "0")),
            valor_icms=Decimal(_get_text(icms_node, "nfe:vICMS", "0")),
            valor_pis=Decimal(_get_text(pis_node, "nfe:vPIS", "0")),
            valor_cofins=Decimal(_get_text(cofins_node, "nfe:vCOFINS", "0")),
            valor_ibs=Decimal(_get_text(ibscbs_node, ".//nfe:vIBS", "0")),
            valor_cbs=Decimal(_get_text(ibscbs_node, ".//nfe:vCBS", "0")),
            icms_st_retido_ou_substituido=icms_cst in ("10", "30", "60", "70", "201", "202", "500"),
        )

        auditoria = auditar_nota_fornecedor(entrada_item, vigencia)
        if auditoria["status"] == "SOBREPRECO_DETECTADO":
            alertas_auditoria.append(f"Item {cprod_forn}: {auditoria['mensagem']}")

        # 2. Apura custo líquido real do lote e forma o preço de venda pela Reforma Tributária
        apuracao = apurar_custo_liquido_entrada(entrada_item, regras_regime, vigencia)
        params_saida = ParametrosSaidaInput(
            modelo_df="65",
            regime_tributario_id=regime_id,
            data_simulacao=data_ref,
            despesas_operacionais_pct=Decimal(str(despesas_percentual)),
            margem_lucro_pct=Decimal(str(margem_percentual)),
            aliq_icms_saida_pct=Decimal(str(icms_picms or 17.0)),
            aliq_pis_saida_pct=Decimal(str(pis_ppis or 1.65)),
            aliq_cofins_saida_pct=Decimal(str(cofins_pcofins or 7.60)),
            pred_aliq_ibscbs_pct=Decimal(str(ibscbs_pred)),
        )
        calc_venda = calcular_preco_reforma_tributaria(
            apuracao["custo_liquido_real"], params_saida, regras_regime, vigencia, apuracao["possui_icms_st"]
        )
        preco_lote_total = float(calc_venda["preco_final_nota"])

        cfop_venda = _definir_cfop_venda(cfop_compra, icms_cst)
        base_trib = {
            "ncm": ncm, "cest": cest, "cbenef": cbenef, "cfop_venda": cfop_venda,
            "icms_orig": icms_orig, "icms_cst": icms_cst, "icms_picms": icms_picms,
            "pis_cst": pis_cst, "pis_ppis": pis_ppis,
            "cofins_cst": cofins_cst, "cofins_pcofins": cofins_pcofins,
            "ibscbs_cst": ibscbs_cst, "ibscbs_cclasstrib": ibscbs_cclasstrib,
            "ibscbs_pred": ibscbs_pred,
            "ibs_pibsuf": ibs_pibsuf, "cbs_pcbs": cbs_pcbs,
        }

        fator_conv = round(q_trib / q_com, 4) if q_com > 0 else 1.0
        qtd_total_un = q_com * fator_conv

        if u_com in ("CX", "CD") and ean_cx and ean_un and ean_cx != ean_un:
            preco_un = round(preco_lote_total / qtd_total_un, 2) if qtd_total_un > 0 else 0.0
            st1 = _salvar_produto(session, {
                **base_trib, "cprod": cprod_forn, "cean": ean_un,
                "xprod": xprod[:120].upper(), "unidade": u_trib if u_trib not in ("CX", "CD") else "UN",
                "preco_venda": preco_un, "fator_conversao": 1.0,
            }, qtd_total_un, agora)

            preco_cx = round(preco_lote_total / q_com, 2) if q_com > 0 else 0.0
            st2 = _salvar_produto(session, {
                **base_trib, "cprod": f"{cprod_forn}-{u_com}", "cean": ean_cx,
                "xprod": f"{xprod[:110].upper()} ({u_com})", "unidade": u_com,
                "preco_venda": preco_cx, "fator_conversao": fator_conv,
            }, 0.0, agora)

            itens_novos += (1 if st1 == "NOVO" else 0) + (1 if st2 == "NOVO" else 0)
            itens_atualizados += (1 if st1 == "ATUALIZADO" else 0) + (1 if st2 == "ATUALIZADO" else 0)
        else:
            ean_final = ean_un if (u_com in ("CX", "CD") and ean_un) else (ean_cx or ean_un or "SEM GTIN")
            unidade_final = u_trib if (u_com in ("CX", "CD") and u_trib) else u_com
            preco_unit = round(preco_lote_total / qtd_total_un, 2) if qtd_total_un > 0 else 0.0
            st = _salvar_produto(session, {
                **base_trib, "cprod": cprod_forn, "cean": ean_final,
                "xprod": xprod[:120].upper(), "unidade": unidade_final,
                "preco_venda": preco_unit, "fator_conversao": fator_conv,
            }, qtd_total_un, agora)
            itens_novos += 1 if st == "NOVO" else 0
            itens_atualizados += 1 if st == "ATUALIZADO" else 0

    session.exec(
        text("""
            INSERT INTO nfe (
                id, emitente_id, status_sefaz, sincronizado, chnfe, cuf, cnf, natop,
                modelo, serie, nnf, dhemi, tpnf, iddest, cmunfg, tpimp, tpemis, cdv, tpamb,
                vprod, vnf, modfrete
            ) VALUES (
                :id, :emitente_id, 'AUTORIZADA', 1, :chnfe, :cuf, :cnf, :natop,
                :modelo, :serie, :nnf, :dhemi, '0', :iddest, :cmunfg, :tpimp, :tpemis, :cdv, :tpamb,
                :vprod, :vnf, '0'
            )
        """),
        params={
            "id": str(uuid.uuid4()), "emitente_id": emitente_id, "chnfe": chnfe,
            "cuf": _get_text(ide, "nfe:cUF", "42"), "cnf": _get_text(ide, "nfe:cNF", "00000000"),
            "natop": _get_text(ide, "nfe:natOp", "COMPRA")[:60], "modelo": _get_text(ide, "nfe:mod", "55"),
            "serie": _get_text(ide, "nfe:serie", "1"), "nnf": int(nnf),
            "dhemi": dhemi_str, "iddest": _get_text(ide, "nfe:idDest", "1"),
            "cmunfg": _get_text(ide, "nfe:cMunFG", "4205407"), "tpimp": _get_text(ide, "nfe:tpImp", "1"),
            "tpemis": _get_text(ide, "nfe:tpEmis", "1"), "cdv": _get_text(ide, "nfe:cDV", "0"),
            "tpamb": _get_text(ide, "nfe:tpAmb", "1"),
            "vprod": float(_get_text(icms_tot, "nfe:vProd", "0")), "vnf": vnf,
        }
    )

    return {
        "status": "IMPORTADA",
        "nnf": nnf,
        "fornecedor": fornecedor,
        "vnf": vnf,
        "motivo": f"{itens_novos} novo(s), {itens_atualizados} atualizado(s)",
        "alertas_auditoria_rt": alertas_auditoria,
    }


@importa_nfe_router.post("/upload")
async def importar_xmls_compra(
    arquivos: List[UploadFile] = File(...),
    margem_percentual: float = Form(20.0),
    despesas_percentual: float = Form(15.0),
    session: Session = Depends(get_session),
):
    resultados = []
    resumo = {"IMPORTADA": 0, "JA_IMPORTADA": 0, "IGNORADO": 0, "ERRO": 0}

    for arq in arquivos:
        if not arq.filename.lower().endswith(".xml"):
            continue
        try:
            conteudo = await arq.read()
            info = _processar_conteudo_xml(conteudo, session, margem_percentual, despesas_percentual)
            session.commit()
            info["arquivo"] = arq.filename
            resultados.append(info)
            resumo[info["status"]] = resumo.get(info["status"], 0) + 1
        except Exception as e:
            session.rollback()
            resumo["ERRO"] += 1
            resultados.append({"arquivo": arq.filename, "status": "ERRO", "motivo": str(e)})

    return {"resumo": resumo, "resultados": resultados}
