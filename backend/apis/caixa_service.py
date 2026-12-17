import random
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Dict, List, Optional
from sqlalchemy import text
from sqlmodel import Session, or_, select

from backend.apis.mysql.orm.database_unificado import engine_mysql, mysql_online
from backend.config.config import settings
from backend.models.model_unificado import (
    ClassificacaoTributariaSvrs,
    CronogramaTransicaoIbsCbs,
    Destinatario,
    Emitente,
    FinalizarVendaInput,
    ItemCarrinhoInput,
    NaturezaOperacao,
    Nfe,
    NfeItem,
    NfeItemImposto,
    NfeNumeracao,
    NfePagamento,
    Produto,
    agora_iso,
)
from backend.suporte.validador_malha_sefaz import garantir_tabela_svrs

SEED_CRONOGRAMA_REFORMA = [
    (2026, "Ano Teste (0,1% IBS + 0,9% CBS Informativo)", "0.1000", "0.0000", "0.9000", "0.00", 0, 0),
    (2027, "Cobranca CBS Integral + Extincao PIS/COFINS",   "0.0500", "0.0500", "9.5000", "0.00", 1, 1),
    (2028, "Consolidacao CBS + IBS Teste 0,1%",            "0.0500", "0.0500", "9.5000", "0.00", 1, 1),
    (2029, "Transicao 10% IBS / Reducao 10% ICMS",         "1.7000", "0.2000", "9.5000", "10.00", 1, 1),
    (2030, "Transicao 20% IBS / Reducao 20% ICMS",         "3.4000", "0.4000", "9.5000", "20.00", 1, 1),
    (2031, "Transicao 30% IBS / Reducao 30% ICMS",         "5.1000", "0.6000", "9.5000", "30.00", 1, 1),
    (2032, "Transicao 40% IBS / Reducao 40% ICMS",         "6.8000", "0.8000", "9.5000", "40.00", 1, 1),
    (2033, "Vigencia Integral IBS/CBS - Extincao ICMS",    "17.0000", "2.0000", "9.5000", "100.00", 1, 1),
]


def obter_parametros_ano_reforma(session: Session, ano_ref: Optional[int] = None) -> CronogramaTransicaoIbsCbs:
    ano = ano_ref or datetime.now().year
    CronogramaTransicaoIbsCbs.__table__.create(session.get_bind(), checkfirst=True)

    reg = session.get(CronogramaTransicaoIbsCbs, ano)
    if not reg:
        if not session.exec(select(CronogramaTransicaoIbsCbs)).first():
            for row in SEED_CRONOGRAMA_REFORMA:
                session.add(CronogramaTransicaoIbsCbs(
                    ano=row[0], descricao_fase=row[1],
                    p_ibs_uf_ref=Decimal(row[2]), p_ibs_mun_ref=Decimal(row[3]),
                    p_cbs_ref=Decimal(row[4]), perc_reducao_icms=Decimal(row[5]),
                    extinguir_pis_cofins=row[6], somar_ibscbs_vnf=row[7]
                ))
            session.commit()
        reg = session.get(CronogramaTransicaoIbsCbs, ano) or session.get(CronogramaTransicaoIbsCbs, 2033 if ano > 2033 else 2026)
    return reg


def _obter_natureza(session: Session, codigo: str) -> Optional[NaturezaOperacao]:
    try:
        return session.exec(select(NaturezaOperacao).where(NaturezaOperacao.codigo == codigo)).first()
    except Exception:
        return None
def simular_item_cupom(
    session: Session,
    item_in: ItemCarrinhoInput,
    natureza_codigo: str = "VENDA"
) -> Dict[str, Any]:
    cod = item_in.codigo.strip()
    cod_com_zeros = cod.zfill(18) if cod.isdigit() else cod
    produto = session.exec(
        select(Produto).where(
            or_(Produto.cean == cod, Produto.cprod == cod, Produto.cprod == cod_com_zeros)
        )
    ).first()

    if not produto:
        return {
            "status": "REJEITADO",
            "id_produto": cod,
            "nome_produto": "NAO CADASTRADO",
            "motivo": f"Codigo {cod} nao localizado no cadastro."
        }

    eh_bonif = bool(getattr(item_in, "eh_bonificacao", False))
    nat_op = _obter_natureza(session, "BONIF_VENDA" if eh_bonif else natureza_codigo)

    preco_cad = Decimal(str(produto.vuncom or "0"))
    preco_cx = Decimal(str(item_in.preco_contingencia or "0"))
    qtd = Decimal(str(item_in.quantidade or "1"))

    if preco_cad <= Decimal("0.00") and preco_cx <= Decimal("0.00"):
        return {
            "status": "BLOQUEADO",
            "id_produto": produto.cprod,
            "nome_produto": produto.xprod,
            "motivo": f"Produto '{produto.xprod}' esta com PRECO ZERADO."
        }

    forcou_preco = False
    if preco_cad <= Decimal("0.00") and preco_cx > Decimal("0.00"):
        preco_final = preco_cx
        forcou_preco = True
    else:
        preco_final = preco_cx if preco_cx > Decimal("0.00") else preco_cad

    preco_manual_flag = bool(getattr(item_in, "preco_incluido_manualmente", False) or forcou_preco)
    v_prod = (qtd * preco_final).quantize(Decimal("1.00"))
    v_desc_item = v_prod if eh_bonif else Decimal("0.00")
    v_liquido_item = v_prod - v_desc_item

    reg_ano = obter_parametros_ano_reforma(session)
    emitente = session.exec(select(Emitente)).first()
    crt_loja = str(emitente.crt) if emitente else "1"

    if crt_loja == "3":
        p_icms_base = Decimal(str(produto.icms_picms or "0"))
        fator_icms = (Decimal("100.00") - Decimal(str(reg_ano.perc_reducao_icms or "0"))) / Decimal("100.00")
        p_icms = max(Decimal("0.0000"), (p_icms_base * fator_icms).quantize(Decimal("0.0001")))
        p_pis = Decimal("0.0000") if int(reg_ano.extinguir_pis_cofins or 0) == 1 else Decimal(str(produto.pis_ppis or "0"))
        p_cofins = Decimal("0.0000") if int(reg_ano.extinguir_pis_cofins or 0) == 1 else Decimal(str(produto.cofins_pcofins or "0"))
    else:
        p_icms = p_pis = p_cofins = Decimal("0.0000")

    v_icms = (v_prod * (p_icms / Decimal("100.00"))).quantize(Decimal("1.00"))
    v_pis = (v_prod * (p_pis / Decimal("100.00"))).quantize(Decimal("1.00"))
    v_cofins = (v_prod * (p_cofins / Decimal("100.00"))).quantize(Decimal("1.00"))
    nao_tributar_iva = eh_bonif or (nat_op is not None and int(nat_op.tributar_ibscbs) == 0)
    usar_vbc_mercado = (nat_op is not None and int(nat_op.usar_valor_mercado_vbc) == 1 and preco_cad > Decimal("0.00"))

    if nao_tributar_iva:
        v_bc_ibscbs = Decimal("0.00")
        cst_ibscbs = str(nat_op.ibscbs_cst if nat_op else "410").zfill(3)
        cclasstrib = str(nat_op.ibscbs_cclasstrib if nat_op else "410001").zfill(6)
        p_red = p_ibs_uf = p_ibs_mun = p_cbs = Decimal("0.0000")
        p_ibs_uf_efet = p_ibs_mun_efet = p_cbs_efet = Decimal("0.0000")
        regime = "Bonificacao Art. 5 (0%)" if eh_bonif else f"Nao Incidencia ({natureza_codigo})"
    else:
        base_calc_iva = (qtd * preco_cad).quantize(Decimal("1.00")) if usar_vbc_mercado else v_prod
        v_bc_ibscbs = max(Decimal("0.00"), (base_calc_iva - v_icms - v_pis - v_cofins).quantize(Decimal("1.00")))

        enq = classificar_ncm_lc214(session, produto.ncm)
        p_red_cad = Decimal(str(getattr(produto, "ibscbs_pred", None) or "0"))
        p_red = p_red_cad if p_red_cad > Decimal("0") else enq["pred"]

        if p_red > Decimal("0"):
            cst_ibscbs = "200"
            cclasstrib = str(produto.ibscbs_cclasstrib) if (produto.ibscbs_cclasstrib and produto.ibscbs_cclasstrib != "000001") else enq["cclasstrib"]
        else:
            cst_ibscbs = str(produto.ibscbs_cst or enq["cst"]).zfill(3)
            cclasstrib = str(produto.ibscbs_cclasstrib or enq["cclasstrib"]).zfill(6)

        cclasstrib = cclasstrib.zfill(6)
        garantir_tabela_svrs(session)
        reg_svrs = session.get(ClassificacaoTributariaSvrs, cclasstrib)
        if reg_svrs and str(reg_svrs.usado_nfe).strip().lower() == "sim":
            cst_ibscbs = reg_svrs.cst
            p_red = Decimal(str(reg_svrs.red_ibs))
        else:
            cst_ibscbs = "000"
            cclasstrib = "000001"
            p_red = Decimal("0.00")

        if produto.ind_monofasico == 1:
            p_ibs_uf = p_ibs_mun = p_cbs = p_red = Decimal("0.0000")
            p_ibs_uf_efet = p_ibs_mun_efet = p_cbs_efet = Decimal("0.0000")
            regime = "Monofasico (0%)"
        else:
            p_ibs_uf = Decimal(str(reg_ano.p_ibs_uf_ref))
            p_ibs_mun = Decimal(str(reg_ano.p_ibs_mun_ref))
            p_cbs = Decimal(str(reg_ano.p_cbs_ref))
            fator_efetivo = (Decimal("100.0000") - p_red) / Decimal("100.0000")
            p_ibs_uf_efet = (p_ibs_uf * fator_efetivo).quantize(Decimal("0.0001"))
            p_ibs_mun_efet = (p_ibs_mun * fator_efetivo).quantize(Decimal("0.0001"))
            p_cbs_efet = (p_cbs * fator_efetivo).quantize(Decimal("0.0001"))
            regime = "Base Mercado Art. 5" if usar_vbc_mercado else (f"{enq['anexo']} (Red. {p_red:.0f}% • {reg_ano.ano})" if p_red > 0 else f"Integral ({reg_ano.ano})")

    v_ibs_uf = (v_bc_ibscbs * (p_ibs_uf_efet / Decimal("100.00"))).quantize(Decimal("1.00"))
    v_ibs_mun = (v_bc_ibscbs * (p_ibs_mun_efet / Decimal("100.00"))).quantize(Decimal("1.00"))
    v_ibs = v_ibs_uf + v_ibs_mun
    v_cbs = (v_bc_ibscbs * (p_cbs_efet / Decimal("100.00"))).quantize(Decimal("1.00"))

    tp_regim_ibscbs = str(getattr(emitente, "tpregim_ibscbs", None) or "1").strip()
    cativsn_item = str(getattr(produto, "cativsn", None) or getattr(emitente, "cativsn", None) or "1").strip()
    p_ibs_sn = Decimal(str(getattr(produto, "ibs_psn", None) or "0.0000"))
    p_cbs_sn = Decimal(str(getattr(produto, "cbs_psn", None) or "0.0000"))
    v_ibs_sn = (v_bc_ibscbs * p_ibs_sn / Decimal("100.00")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    v_cbs_sn = (v_bc_ibscbs * p_cbs_sn / Decimal("100.00")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    p_fed = Decimal(str(produto.ibpt_fed or "0"))
    p_est = Decimal(str(produto.ibpt_est or "0"))
    v_fed = (v_liquido_item * (p_fed / Decimal("100.00"))).quantize(Decimal("1.00"))
    v_est = (v_liquido_item * (p_est / Decimal("100.00"))).quantize(Decimal("1.00"))
    cfop_final = nat_op.cfop_padrao if (nat_op and (natureza_codigo != "VENDA" or eh_bonif)) else produto.cfop_padrao

    return {
        "status": "APROVADO",
        "produto_uuid": produto.id,
        "id_produto": produto.cprod,
        "cean": produto.cean,
        "nome_produto": f"(BONIF) {produto.xprod}" if eh_bonif else produto.xprod,
        "ncm": produto.ncm,
        "cest": produto.cest,
        "cbenef": produto.cbenef,
        "cfop": cfop_final,
        "uCom": produto.ucom,
        "qCom": qtd,
        "vUnCom": preco_final.quantize(Decimal("1.00")),
        "vProd": v_prod,
        "vDesc": v_desc_item,
        "vLiquido": v_liquido_item,
        "eh_bonificacao": eh_bonif,
        "regime": regime,
        "forcou_contingencia": forcou_preco,
        "preco_incluido_manualmente": preco_manual_flag,
        "somar_ibscbs_vnf": int(reg_ano.somar_ibscbs_vnf or 0),
        "icms": {"orig": produto.icms_orig, "cst": produto.icms_cst, "vbc": v_prod if v_icms > 0 else Decimal("0.00"), "picms": p_icms, "vicms": v_icms},
        "pis": {"cst": produto.pis_cst, "vbc": v_prod if v_pis > 0 else Decimal("0.00"), "ppis": p_pis, "vpis": v_pis},
        "cofins": {"cst": produto.cofins_cst, "vbc": v_prod if v_cofins > 0 else Decimal("0.00"), "pcofins": p_cofins, "vcofins": v_cofins},
        "IBSCBS": {
            "CST": cst_ibscbs, "cClassTrib": cclasstrib, "pRedAliq": p_red, "vBC": v_bc_ibscbs,
            "pIBS": p_ibs_uf + p_ibs_mun, "pIBSUF": p_ibs_uf, "vIBSUF": v_ibs_uf,
            "pIBSMun": p_ibs_mun, "vIBSMun": v_ibs_mun, "vIBS": v_ibs, "pCBS": p_cbs, "vCBS": v_cbs,
            "tpRegimIBSCBS": tp_regim_ibscbs, "cAtivSN": cativsn_item,
            "pIBSSN": p_ibs_sn, "vIBSSN": v_ibs_sn, "pCBSSN": p_cbs_sn, "vCBSSN": v_cbs_sn,
        },
        "ibpt": {"vFed": v_fed, "vEst": v_est}
    }
def gravar_venda_fiscal(session: Session, dados: FinalizarVendaInput, itens_calc: List[Dict[str, Any]]) -> str:
    emitente = session.exec(select(Emitente)).first()
    if not emitente:
        raise ValueError("Emitente (loja) nao cadastrado no banco.")

    nat_cod = getattr(dados, "natureza_codigo", "VENDA") or "VENDA"
    mapa_natop = {
        "VENDA": "VENDA DE MERCADORIA",
        "VENDA_FUNC": "VENDA DE MERCADORIA A FUNCIONARIO",
    }
    natop_texto = mapa_natop.get(nat_cod, "VENDA DE MERCADORIA")

    dest_id = None
    if dados.cpf_cnpj_destinatario:
        doc = "".join(filter(str.isdigit, dados.cpf_cnpj_destinatario))
        if doc:
            dest = session.exec(select(Destinatario).where(Destinatario.cnpj_cpf == doc)).first()
            if not dest:
                dest = Destinatario(
                    cnpj_cpf=doc,
                    xnome=(dados.nome_destinatario or "CONSUMIDOR").upper()[:60],
                    indiedest="9",
                    sincronizado=0
                )
                session.add(dest)
                session.flush()
            dest_id = dest.id

    tpamb_req = str(getattr(dados, "tpamb", "") or "").strip()
    serie_req = str(getattr(dados, "serie", "") or "").strip()

    stmt_num = select(NfeNumeracao).where(
        NfeNumeracao.emitente_id == emitente.id,
        NfeNumeracao.terminal_id == dados.terminal_id,
        NfeNumeracao.modelo == dados.modelo,
    )
    if serie_req:
        stmt_num = stmt_num.where(NfeNumeracao.serie == serie_req)
    if tpamb_req in ("1", "2"):
        stmt_num = stmt_num.where(NfeNumeracao.tpamb == tpamb_req)

    num_ctrl = session.exec(stmt_num).first()

    if not num_ctrl:
        stmt_fallback = select(NfeNumeracao).where(
            NfeNumeracao.emitente_id == emitente.id,
            NfeNumeracao.modelo == dados.modelo,
            NfeNumeracao.serie == (serie_req or dados.serie),
        )
        if tpamb_req in ("1", "2"):
            stmt_fallback = stmt_fallback.where(NfeNumeracao.tpamb == tpamb_req)
        num_ctrl = session.exec(stmt_fallback).first()

    if not num_ctrl:
        num_ctrl = NfeNumeracao(
            emitente_id=emitente.id,
            terminal_id=dados.terminal_id,
            modelo=dados.modelo,
            serie=serie_req or dados.serie,
            tpamb=tpamb_req if tpamb_req in ("1", "2") else "2",
            ultimo_nnf=0,
        )
        session.add(num_ctrl)
        session.flush()

    if settings.DB_MODE in ("hybrid", "mysql") and engine_mysql and mysql_online():
        try:
            with Session(engine_mysql) as s_my:
                num_my = s_my.exec(
                    select(NfeNumeracao).where(
                        NfeNumeracao.emitente_id == emitente.id,
                        NfeNumeracao.terminal_id == dados.terminal_id,
                        NfeNumeracao.modelo == dados.modelo,
                        NfeNumeracao.serie == num_ctrl.serie,
                        NfeNumeracao.tpamb == num_ctrl.tpamb,
                    )
                ).first()
                if num_my and int(num_my.ultimo_nnf or 0) > int(num_ctrl.ultimo_nnf or 0):
                    num_ctrl.ultimo_nnf = int(num_my.ultimo_nnf)
        except Exception:
            pass

    serie_ativa = num_ctrl.serie
    num_ctrl.ultimo_nnf += 1
    num_ctrl.atualizado_em = agora_iso()
    session.add(num_ctrl)

    v_prod_tot = sum(i["vProd"] for i in itens_calc)
    v_desc_tot = sum(i.get("vDesc", Decimal("0.00")) for i in itens_calc)
    v_liquido_tot = v_prod_tot - v_desc_tot

    v_bc_icms_tot = sum(i["icms"]["vbc"] for i in itens_calc)
    v_icms_tot = sum(i["icms"]["vicms"] for i in itens_calc)
    v_pis_tot = sum(i["pis"]["vpis"] for i in itens_calc)
    v_cofins_tot = sum(i["cofins"]["vcofins"] for i in itens_calc)

    v_bc_ibscbs_tot = sum(i["IBSCBS"]["vBC"] for i in itens_calc)
    v_ibs_uf_tot = sum(i["IBSCBS"]["vIBSUF"] for i in itens_calc)
    v_ibs_mun_tot = sum(i["IBSCBS"]["vIBSMun"] for i in itens_calc)
    v_ibs_tot = sum(i["IBSCBS"]["vIBS"] for i in itens_calc)
    v_cbs_tot = sum(i["IBSCBS"]["vCBS"] for i in itens_calc)
    v_ibpt_tot = sum(i["ibpt"]["vFed"] + i["ibpt"]["vEst"] for i in itens_calc)

    soma_tributos_novos = any(i.get("somar_ibscbs_vnf") == 1 for i in itens_calc)
    vnf_final = (v_liquido_tot + v_ibs_tot + v_cbs_tot) if soma_tributos_novos else v_liquido_tot

    cuf_map = {"RS": "43", "SC": "42", "PR": "41", "SP": "35", "MG": "31"}
    cuf = cuf_map.get(emitente.uf.upper(), "42")
    cnf = str(random.randint(10000000, 99999999))

    teve_preco_manual = any(i.get("preco_incluido_manualmente") for i in itens_calc)
    obs_manual = " | Preco unitario incluido manualmente no PDV" if teve_preco_manual else ""

    nova_nfe = Nfe(
        emitente_id=emitente.id, destinatario_id=dest_id, status_sefaz="PENDENTE", sincronizado=0,
        cuf=cuf, cnf=cnf, natop=natop_texto, modelo=dados.modelo, serie=serie_ativa,
        nnf=num_ctrl.ultimo_nnf, cmunfg=emitente.cmun, tpimp="4" if dados.modelo == "65" else "1",
        tpamb=num_ctrl.tpamb, vbc=v_bc_icms_tot, vicms=v_icms_tot, vprod=v_prod_tot,
        vdesc=v_desc_tot, vpis=v_pis_tot, vcofins=v_cofins_tot, vnf=vnf_final,
        vbcibscbs=v_bc_ibscbs_tot, vibsuf=v_ibs_uf_tot, vibsmun=v_ibs_mun_tot,
        vibs=v_ibs_tot, vcbs=v_cbs_tot,
        infcpl=f"Val Aprox Tributos R$ {v_ibpt_tot:.2f} Fonte IBPT | LC 214/2025 Base IBS/CBS R$ {v_bc_ibscbs_tot:.2f}{obs_manual}"
    )
    session.add(nova_nfe)
    session.flush()
    for idx, item in enumerate(itens_calc, start=1):
        v_desc_it = item.get("vDesc", Decimal("0.00"))
        ibscbs_it = item.get("IBSCBS", {})
        nfe_item = NfeItem(
            nfe_id=nova_nfe.id, produto_id=item["produto_uuid"], nitem=idx,
            cprod=item["id_produto"], cean=item["cean"], xprod=item["nome_produto"],
            ncm=item["ncm"], cest=item["cest"], cfop=item["cfop"], ucom=item["uCom"],
            qcom=item["qCom"], vuncom=item["vUnCom"], vprod=item["vProd"],
            vdesc=v_desc_it, ceantrib=item["cean"], utrib=item["uCom"], qtrib=item["qCom"],
            vuntrib=item["vUnCom"], vitem=item["vProd"] - v_desc_it,
            tpregim_ibscbs=ibscbs_it.get("tpRegimIBSCBS"),
            cativsn=ibscbs_it.get("cAtivSN"),
            ibs_psn=ibscbs_it.get("pIBSSN", Decimal("0.0000")),
            ibs_vibssn=ibscbs_it.get("vIBSSN", Decimal("0.00")),
            cbs_psn=ibscbs_it.get("pCBSSN", Decimal("0.0000")),
            cbs_vcbssn=ibscbs_it.get("vCBSSN", Decimal("0.00")),
        )
        session.add(nfe_item)
        session.flush()

        imp = NfeItemImposto(
            nfe_item_id=nfe_item.id, icms_orig=item["icms"]["orig"], icms_cst=item["icms"]["cst"],
            icms_vbc=item["icms"]["vbc"], icms_picms=item["icms"]["picms"], icms_vicms=item["icms"]["vicms"],
            pis_cst=item["pis"]["cst"], pis_vbc=item["pis"]["vbc"], pis_ppis=item["pis"]["ppis"], pis_vpis=item["pis"]["vpis"],
            cofins_cst=item["cofins"]["cst"], cofins_vbc=item["cofins"]["vbc"], cofins_pcofins=item["cofins"]["pcofins"], cofins_vcofins=item["cofins"]["vcofins"],
            ibscbs_cst=item["IBSCBS"]["CST"], ibscbs_cclasstrib=item["IBSCBS"]["cClassTrib"],
            ibscbs_pred=item["IBSCBS"]["pRedAliq"], ibscbs_vbc=item["IBSCBS"]["vBC"],
            ibs_pibsuf=item["IBSCBS"]["pIBSUF"], ibs_vibsuf=item["IBSCBS"]["vIBSUF"],
            ibs_pibsmun=item["IBSCBS"]["pIBSMun"], ibs_vibsmun=item["IBSCBS"]["vIBSMun"],
            ibs_vibs=item["IBSCBS"]["vIBS"], cbs_pcbs=item["IBSCBS"]["pCBS"], cbs_vcbs=item["IBSCBS"]["vCBS"]
        )
        session.add(imp)

        prod_db = session.get(Produto, item["produto_uuid"])
        if prod_db:
            fator = Decimal(str(prod_db.fator_conversao or "1"))
            qtd_baixar = item["qCom"] * fator

            if getattr(prod_db, "produto_unitario_id", None):
                prod_estoque = session.get(Produto, prod_db.produto_unitario_id) or prod_db
            else:
                cprod_base = prod_db.cprod
                for suf in ("-CX", "-FD", "-CD", "-DP", "-PCT", "-SC", "-FC"):
                    if cprod_base.endswith(suf):
                        cprod_base = cprod_base[: -len(suf)]
                        break
                prod_estoque = session.exec(select(Produto).where(Produto.cprod == cprod_base)).first() or prod_db

            prod_estoque.estoque_atual = Decimal(str(prod_estoque.estoque_atual or "0")) - qtd_baixar
            prod_estoque.atualizado_em = agora_iso()
            session.add(prod_estoque)

    for pag in dados.pagamentos:
        session.add(NfePagamento(
            nfe_id=nova_nfe.id, tpag=pag.tpag, vpag=pag.vpag,
            vtroco=pag.vtroco, tband=pag.tband, caut=pag.caut
        ))

    session.commit()
    return nova_nfe.id

def preencher_tributacao_sn_produto(session: Session, prod: Produto, emitente: Optional[Emitente] = None) -> None:
    """Preenche automaticamente cativsn, ibs_psn e cbs_psn de um produto novo conforme NCM e ano atual."""
    emit = emitente or session.exec(select(Emitente)).first()
    reg_ano = obter_parametros_ano_reforma(session)
    enq = classificar_ncm_lc214(session, prod.ncm)

    p_red = Decimal(str(prod.ibscbs_pred or enq["pred"] or "0"))
    cst_atual = str(prod.ibscbs_cst or enq["cst"] or "000").zfill(3)

    if not getattr(prod, "cativsn", None):
        prod.cativsn = str(getattr(emit, "cativsn", None) or "1").strip()

    if int(prod.ind_monofasico or 0) == 1 or cst_atual in ("400", "410") or p_red >= Decimal("100"):
        prod.ibs_psn = Decimal("0.0000")
        prod.cbs_psn = Decimal("0.0000")
    else:
        aliq_ibs_base = Decimal(str(reg_ano.p_ibs_uf_ref or "0")) + Decimal(str(reg_ano.p_ibs_mun_ref or "0"))
        aliq_cbs_base = Decimal(str(reg_ano.p_cbs_ref or "0"))
        fator = (Decimal("100.0000") - p_red) / Decimal("100.0000")
        prod.ibs_psn = (aliq_ibs_base * fator).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)
        prod.cbs_psn = (aliq_cbs_base * fator).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)

def classificar_ncm_lc214(session: Session, ncm: str) -> Dict[str, Any]:
    ncm_limpo = "".join(filter(str.isdigit, str(ncm or "")))
    if len(ncm_limpo) >= 4:
        regras = session.exec(
            text("SELECT ncm_prefixo, anexo_lc214, ibscbs_cst, cclasstrib, perc_reducao FROM regras_ibscbs_ncm")
        ).all()
        regras_ordenadas = sorted(regras, key=lambda r: len(str(r.ncm_prefixo)), reverse=True)
        for r in regras_ordenadas:
            if ncm_limpo.startswith(str(r.ncm_prefixo).strip()):
                return {
                    "anexo": r.anexo_lc214,
                    "cst": str(r.ibscbs_cst).zfill(3),
                    "cclasstrib": str(r.cclasstrib).zfill(6),
                    "pred": Decimal(str(r.perc_reducao))
                }
    return {"anexo": "REGRA_GERAL", "cst": "000", "cclasstrib": "000001", "pred": Decimal("0.0000")}
