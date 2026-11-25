import random
from decimal import Decimal
from typing import Any, Dict, List, Optional
from sqlmodel import Session, select, or_
from sqlalchemy import text
from backend.models.model_unificado import (
    Emitente, Destinatario, Produto, NfeNumeracao,
    Nfe, NfeItem, NfeItemImposto, NfePagamento,
    ItemCarrinhoInput, FinalizarVendaInput, agora_iso
)
from datetime import datetime
from backend.models.model_unificado import CronogramaTransicaoIbsCbs

SEED_CRONOGRAMA_REFORMA = [
    # (ano, fase, p_ibs_uf, p_ibs_mun, p_cbs, red_icms, ext_pis_cofins, soma_vnf)
    (2026, "Ano Teste (0,1% IBS + 0,9% CBS Informativo)", "0.1000", "0.0000", "0.9000", "0.00", 0, 0),
    (2027, "Cobranca CBS Integral + Extincao PIS/COFINS",   "0.0500", "0.0500", "8.8000", "0.00", 1, 1),
    (2028, "Consolidacao CBS + IBS Teste 0,1%",            "0.0500", "0.0500", "8.8000", "0.00", 1, 1),
    (2029, "Transicao 10% IBS / Reducao 10% ICMS",         "1.7000", "0.2000", "8.8000", "10.00", 1, 1),
    (2030, "Transicao 20% IBS / Reducao 20% ICMS",         "3.4000", "0.4000", "8.8000", "20.00", 1, 1),
    (2031, "Transicao 30% IBS / Reducao 30% ICMS",         "5.1000", "0.6000", "8.8000", "30.00", 1, 1),
    (2032, "Transicao 40% IBS / Reducao 40% ICMS",         "6.8000", "0.8000", "8.8000", "40.00", 1, 1),
    (2033, "Vigencia Integral IBS/CBS - Extincao ICMS",    "17.0000", "2.0000", "8.8000", "100.00", 1, 1),
]

def obter_parametros_ano_reforma(session: Session, ano_ref: Optional[int] = None) -> CronogramaTransicaoIbsCbs:
    """Busca o escalonamento vigente para o ano; inicializa a tabela automaticamente se vazia."""
    ano = ano_ref or datetime.now().year
    CronogramaTransicaoIbsCbs.__table__.create(session.get_bind(), checkfirst=True)

    reg = session.get(CronogramaTransicaoIbsCbs, ano)
    if not reg:
        if not session.exec(select(CronogramaTransicaoIbsCbs)).first():
            for row in SEED_CRONOGRAMA_REFORMA:
                session.add(CronogramaTransicaoIbsCbs(
                    ano=row[0],
                    descricao_fase=row[1],
                    p_ibs_uf_ref=Decimal(row[2]),
                    p_ibs_mun_ref=Decimal(row[3]),
                    p_cbs_ref=Decimal(row[4]),
                    perc_reducao_icms=Decimal(row[5]),
                    extinguir_pis_cofins=row[6],
                    somar_ibscbs_vnf=row[7]
                ))
            session.commit()
        reg = session.get(CronogramaTransicaoIbsCbs, ano) or session.get(CronogramaTransicaoIbsCbs, 2033 if ano > 2033 else 2026)
    return reg

def simular_item_cupom(session: Session, item_in: ItemCarrinhoInput) -> Dict[str, Any]:
    """
    Consulta o produto pelo EAN (cean) ou Código Interno (cprod).
    Calcula ICMS, PIS, COFINS, a Nova Base IBS/CBS (2026 - LC 214/2025)
    e aplica os percentuais de redução dos Anexos da LC 214/2025.
    """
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

    # Busca parâmetros do ano vigente (2026 a 2033)
    reg_ano = obter_parametros_ano_reforma(session)

    # 1. Tributos "por dentro" ajustados pelo cronograma de transição
    emitente = session.exec(select(Emitente)).first()
    crt_loja = str(emitente.crt) if emitente else "1"

    if crt_loja == "3":
        p_icms_base = Decimal(str(produto.icms_picms or "0"))
        fator_icms = (Decimal("100.00") - Decimal(str(reg_ano.perc_reducao_icms or "0"))) / Decimal("100.00")
        p_icms = max(Decimal("0.0000"), (p_icms_base * fator_icms).quantize(Decimal("0.0001")))

        if int(reg_ano.extinguir_pis_cofins or 0) == 1:
            p_pis = Decimal("0.0000")
            p_cofins = Decimal("0.0000")
        else:
            p_pis = Decimal(str(produto.pis_ppis or "0"))
            p_cofins = Decimal(str(produto.cofins_pcofins or "0"))
    else:
        p_icms = Decimal("0.0000")
        p_pis = Decimal("0.0000")
        p_cofins = Decimal("0.0000")

    v_icms = (v_prod * (p_icms / Decimal("100.00"))).quantize(Decimal("1.00"))
    v_pis = (v_prod * (p_pis / Decimal("100.00"))).quantize(Decimal("1.00"))
    v_cofins = (v_prod * (p_cofins / Decimal("100.00"))).quantize(Decimal("1.00"))

    # 2. NOVA BASE IBS/CBS (Regra 2026): vProd - ICMS - PIS - COFINS
    v_bc_ibscbs = max(Decimal("0.00"), (v_prod - v_icms - v_pis - v_cofins).quantize(Decimal("1.00")))

    # 3. Enquadramento nos Anexos da LC 214/2025
    enq = classificar_ncm_lc214(session, produto.ncm)
    p_red_cad = Decimal(str(getattr(produto, "ibscbs_pred", None) or "0"))
    p_red = p_red_cad if p_red_cad > Decimal("0") else enq["pred"]

    if p_red > Decimal("0"):
        cst_ibscbs = "200"
        cclasstrib = str(produto.ibscbs_cclasstrib) if (produto.ibscbs_cclasstrib and produto.ibscbs_cclasstrib != "000001") else enq["cclasstrib"]
    else:
        cst_ibscbs = str(produto.ibscbs_cst or enq["cst"]).zfill(3)
        cclasstrib = str(produto.ibscbs_cclasstrib or enq["cclasstrib"]).zfill(6)

    if produto.ind_monofasico == 1:
        p_ibs_uf = p_ibs_mun = p_cbs = p_red = Decimal("0.0000")
        p_ibs_uf_efet = p_ibs_mun_efet = p_cbs_efet = Decimal("0.0000")
        regime = "Monofasico (0%)"
    else:
        # Usa alíquota de referência do ano vigente (ou override específico do produto se != padrão 2026)
        p_ibs_uf = Decimal(str(reg_ano.p_ibs_uf_ref))
        p_ibs_mun = Decimal(str(reg_ano.p_ibs_mun_ref))
        p_cbs = Decimal(str(reg_ano.p_cbs_ref))

        fator_efetivo = (Decimal("100.0000") - p_red) / Decimal("100.0000")
        p_ibs_uf_efet = (p_ibs_uf * fator_efetivo).quantize(Decimal("0.0001"))
        p_ibs_mun_efet = (p_ibs_mun * fator_efetivo).quantize(Decimal("0.0001"))
        p_cbs_efet = (p_cbs * fator_efetivo).quantize(Decimal("0.0001"))
        regime = f"{enq['anexo']} (Red. {p_red:.0f}% • {reg_ano.ano})" if p_red > 0 else f"Integral ({reg_ano.ano})"

    v_ibs_uf = (v_bc_ibscbs * (p_ibs_uf_efet / Decimal("100.00"))).quantize(Decimal("1.00"))
    v_ibs_mun = (v_bc_ibscbs * (p_ibs_mun_efet / Decimal("100.00"))).quantize(Decimal("1.00"))
    v_ibs = v_ibs_uf + v_ibs_mun
    v_cbs = (v_bc_ibscbs * (p_cbs_efet / Decimal("100.00"))).quantize(Decimal("1.00"))

    # 4. Cálculo IBPT aproximado
    p_fed = Decimal(str(produto.ibpt_fed or "0"))
    p_est = Decimal(str(produto.ibpt_est or "0"))
    v_fed = (v_prod * (p_fed / Decimal("100.00"))).quantize(Decimal("1.00"))
    v_est = (v_prod * (p_est / Decimal("100.00"))).quantize(Decimal("1.00"))

    return {
        "status": "APROVADO",
        "produto_uuid": produto.id,
        "id_produto": produto.cprod,
        "cean": produto.cean,
        "nome_produto": produto.xprod,
        "ncm": produto.ncm,
        "cest": produto.cest,
        "cfop": produto.cfop_padrao,
        "uCom": produto.ucom,
        "qCom": qtd,
        "vUnCom": preco_final.quantize(Decimal("1.00")),
        "vProd": v_prod,
        "regime": regime,
        "forcou_contingencia": forcou_preco,
        "preco_incluido_manualmente": preco_manual_flag,
        "somar_ibscbs_vnf": int(reg_ano.somar_ibscbs_vnf or 0),
        "icms": {
            "orig": produto.icms_orig,
            "cst": produto.icms_cst,
            "vbc": v_prod if v_icms > 0 else Decimal("0.00"),
            "picms": p_icms,
            "vicms": v_icms
        },
        "pis": {
            "cst": produto.pis_cst,
            "vbc": v_prod if v_pis > 0 else Decimal("0.00"),
            "ppis": p_pis,
            "vpis": v_pis
        },
        "cofins": {
            "cst": produto.cofins_cst,
            "vbc": v_prod if v_cofins > 0 else Decimal("0.00"),
            "pcofins": p_cofins,
            "vcofins": v_cofins
        },
        "IBSCBS": {
            "CST": cst_ibscbs,
            "cClassTrib": cclasstrib,
            "pRedAliq": p_red,
            "vBC": v_bc_ibscbs,
            "pIBS": p_ibs_uf + p_ibs_mun,
            "pIBSUF": p_ibs_uf,
            "vIBSUF": v_ibs_uf,
            "pIBSMun": p_ibs_mun,
            "vIBSMun": v_ibs_mun,
            "vIBS": v_ibs,
            "pCBS": p_cbs,
            "vCBS": v_cbs
        },
        "ibpt": {"vFed": v_fed, "vEst": v_est}
    }

def gravar_venda_fiscal(session: Session, dados: FinalizarVendaInput, itens_calc: List[Dict[str, Any]]) -> str:
    """
    Grava nfe, nfe_item, nfe_item_imposto, nfe_pagamento,
    incrementa nfe_numeracao e baixa o estoque em uma única transação.
    """
    emitente = session.exec(select(Emitente)).first()
    if not emitente:
        raise ValueError("Emitente (loja) nao cadastrado no banco.")

    # 1. Trata Destinatário (F4 - CPF/CNPJ na nota)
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

    # 2. Reserva próximo número da série na tabela nfe_numeracao
    num_ctrl = session.exec(
        select(NfeNumeracao).where(
            NfeNumeracao.emitente_id == emitente.id,
            NfeNumeracao.modelo == dados.modelo,
            NfeNumeracao.serie == dados.serie
        )
    ).first()

    if not num_ctrl:
        num_ctrl = NfeNumeracao(
            emitente_id=emitente.id,
            terminal_id=dados.terminal_id,
            modelo=dados.modelo,
            serie=dados.serie,
            tpamb="2",
            ultimo_nnf=0
        )
        session.add(num_ctrl)
        session.flush()

    num_ctrl.ultimo_nnf += 1
    num_ctrl.atualizado_em = agora_iso()
    session.add(num_ctrl)

    # 3. Calcula Totais Consolidados (Regra 2026: vBCIBSCBS usa a base deduzida; vNF NÃO soma IBS/CBS)
    v_prod_tot = sum(i["vProd"] for i in itens_calc)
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

    # Regra de transição: 2026 (informativo) vs 2027+ (soma IBS e CBS ao total da nota)
    soma_tributos_novos = any(i.get("somar_ibscbs_vnf") == 1 for i in itens_calc)
    vnf_final = (v_prod_tot + v_ibs_tot + v_cbs_tot) if soma_tributos_novos else v_prod_tot

    cuf_map = {"RS": "43", "SC": "42", "PR": "41", "SP": "35", "MG": "31"}
    cuf = cuf_map.get(emitente.uf.upper(), "42")
    cnf = str(random.randint(10000000, 99999999))

    teve_preco_manual = any(i.get("preco_incluido_manualmente") for i in itens_calc)
    obs_manual = " | Preco unitario incluido manualmente no PDV" if teve_preco_manual else ""

    nova_nfe = Nfe(
        emitente_id=emitente.id,
        destinatario_id=dest_id,
        status_sefaz="PENDENTE",
        sincronizado=0,
        cuf=cuf,
        cnf=cnf,
        natop="VENDA DE MERCADORIA",
        modelo=dados.modelo,
        serie=dados.serie,
        nnf=num_ctrl.ultimo_nnf,
        cmunfg=emitente.cmun,
        tpimp="4" if dados.modelo == "65" else "1",
        tpamb=num_ctrl.tpamb,
        vbc=v_bc_icms_tot,
        vicms=v_icms_tot,
        vprod=v_prod_tot,
        vpis=v_pis_tot,
        vcofins=v_cofins_tot,
        vnf=vnf_final,
        vbcibscbs=v_bc_ibscbs_tot,
        vibsuf=v_ibs_uf_tot,
        vibsmun=v_ibs_mun_tot,
        vibs=v_ibs_tot,
        vcbs=v_cbs_tot,
        infcpl=f"Val Aprox Tributos R$ {v_ibpt_tot:.2f} Fonte IBPT | LC 214/2025 Base IBS/CBS R$ {v_bc_ibscbs_tot:.2f}{obs_manual}"
    )
    session.add(nova_nfe)
    session.flush()

    # 4. Grava Itens, Impostos e Baixa Estoque
    for idx, item in enumerate(itens_calc, start=1):
        nfe_item = NfeItem(
            nfe_id=nova_nfe.id,
            produto_id=item["produto_uuid"],
            nitem=idx,
            cprod=item["id_produto"],
            cean=item["cean"],
            xprod=item["nome_produto"],
            ncm=item["ncm"],
            cest=item["cest"],
            cfop=item["cfop"],
            ucom=item["uCom"],
            qcom=item["qCom"],
            vuncom=item["vUnCom"],
            vprod=item["vProd"],
            ceantrib=item["cean"],
            utrib=item["uCom"],
            qtrib=item["qCom"],
            vuntrib=item["vUnCom"],
            vitem=item["vProd"]
        )
        session.add(nfe_item)
        session.flush()

        imp = NfeItemImposto(
            nfe_item_id=nfe_item.id,
            icms_orig=item["icms"]["orig"],
            icms_cst=item["icms"]["cst"],
            icms_vbc=item["icms"]["vbc"],
            icms_picms=item["icms"]["picms"],
            icms_vicms=item["icms"]["vicms"],
            pis_cst=item["pis"]["cst"],
            pis_vbc=item["pis"]["vbc"],
            pis_ppis=item["pis"]["ppis"],
            pis_vpis=item["pis"]["vpis"],
            cofins_cst=item["cofins"]["cst"],
            cofins_vbc=item["cofins"]["vbc"],
            cofins_pcofins=item["cofins"]["pcofins"],
            cofins_vcofins=item["cofins"]["vcofins"],
            ibscbs_cst=item["IBSCBS"]["CST"],
            ibscbs_cclasstrib=item["IBSCBS"]["cClassTrib"],
            ibscbs_pred=item["IBSCBS"]["pRedAliq"],
            ibscbs_vbc=item["IBSCBS"]["vBC"],
            ibs_pibsuf=item["IBSCBS"]["pIBSUF"],
            ibs_vibsuf=item["IBSCBS"]["vIBSUF"],
            ibs_pibsmun=item["IBSCBS"]["pIBSMun"],
            ibs_vibsmun=item["IBSCBS"]["vIBSMun"],
            ibs_vibs=item["IBSCBS"]["vIBS"],
            cbs_pcbs=item["IBSCBS"]["pCBS"],
            cbs_vcbs=item["IBSCBS"]["vCBS"]
        )
        session.add(imp)

        # Baixa o estoque na tabela mestre
        prod_db = session.get(Produto, item["produto_uuid"])
        if prod_db:
            fator = Decimal(str(prod_db.fator_conversao or "1"))
            qtd_baixar = item["qCom"] * fator
            cprod_base = prod_db.cprod.replace("-CX", "").replace("-CD", "")
            prod_estoque = session.exec(select(Produto).where(Produto.cprod == cprod_base)).first() or prod_db
            prod_estoque.estoque_atual = Decimal(str(prod_estoque.estoque_atual or "0")) - qtd_baixar
            prod_estoque.atualizado_em = agora_iso()
            session.add(prod_estoque)

    # 5. Grava Pagamentos
    for pag in dados.pagamentos:
        session.add(NfePagamento(
            nfe_id=nova_nfe.id,
            tpag=pag.tpag,
            vpag=pag.vpag,
            vtroco=pag.vtroco,
            tband=pag.tband,
            caut=pag.caut
        ))

    session.commit()
    return nova_nfe.id

def classificar_ncm_lc214(session: Session, ncm: str) -> Dict[str, Any]:
    """Busca o enquadramento mais específico (8 -> 4 dígitos) compatível com MySQL e SQLite."""
    ncm_limpo = "".join(filter(str.isdigit, str(ncm or "")))
    if len(ncm_limpo) >= 4:
        regras = session.exec(
            text("SELECT ncm_prefixo, anexo_lc214, ibscbs_cst, cclasstrib, perc_reducao FROM regras_ibscbs_ncm")
        ).all()
        # Ordena do prefixo mais específico (maior comprimento) para o mais genérico
        regras_ordenadas = sorted(regras, key=lambda r: len(str(r.ncm_prefixo)), reverse=True)
        for r in regras_ordenadas:
            if ncm_limpo.startswith(str(r.ncm_prefixo).strip()):
                return {
                    "anexo": r.anexo_lc214,
                    "cst": str(r.ibscbs_cst).zfill(3),
                    "cclasstrib": str(r.cclasstrib).zfill(6),
                    "pred": Decimal(str(r.perc_reducao))
                }
    return {
        "anexo": "REGRA_GERAL",
        "cst": "000",
        "cclasstrib": "000001",
        "pred": Decimal("0.0000")
    }
