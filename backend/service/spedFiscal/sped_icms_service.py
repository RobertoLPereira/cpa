import calendar
from collections import defaultdict
from decimal import Decimal
from typing import Dict
from sqlmodel import Session, select

from backend.models.model_unificado import (
    Destinatario,
    Emitente,
    Fornecedor,
    InventarioFechamento,
    InventarioFechamentoItem,
    Nfe,
    NfeEntrada,
    NfeEntradaItem,
    NfeItem,
    NfeItemImposto,
    Produto,
    ResponsavelTecnico,
)
from backend.service.spedFiscal.sped_formatador import ConstrutorSped, fmt_data, fmt_num, limpar_txt, so_digitos

class SpedIcmsService:
    def __init__(self, session: Session):
        self.session = session

    def gerar_efd_icms(self, ano: int, mes: int, perfil: str = "B", incluir_inventario_id: str | None = None) -> str:
        emit = self.session.exec(select(Emitente)).first()
        if not emit:
            raise ValueError("Emitente não cadastrado.")

        ult_dia = calendar.monthrange(ano, mes)[1]
        dt_ini_iso = f"{ano:04d}-{mes:02d}-01"
        dt_fim_iso = f"{ano:04d}-{mes:02d}-{ult_dia:02d}"
        dt_ini = f"01{mes:02d}{ano:04d}"
        dt_fim = f"{ult_dia:02d}{mes:02d}{ano:04d}"

        entradas = self.session.exec(
            select(NfeEntrada).where(
                NfeEntrada.dhemi >= dt_ini_iso,
                NfeEntrada.dhemi <= f"{dt_fim_iso}T23:59:59",
                NfeEntrada.status_entrada != "CANCELADA",
            )
        ).all()

        saidas = self.session.exec(
            select(Nfe).where(
                Nfe.dhemi >= dt_ini_iso,
                Nfe.dhemi <= f"{dt_fim_iso}T23:59:59",
                Nfe.status_sefaz.in_(["AUTORIZADA", "CANCELADA"]),
            )
        ).all()

        sp = ConstrutorSped()

        # ================= BLOCO 0 =================
        sp.add("0000", "020", "0", dt_ini, dt_fim, limpar_txt(emit.xnome, 100), so_digitos(emit.cnpj, 14), "",
               emit.uf, emit.ie, so_digitos(emit.cmun, 7), "", "", perfil, "1")
        sp.add("0001", "0")
        sp.add("0005", limpar_txt(emit.xfant or emit.xnome, 60), so_digitos(emit.cep, 8), limpar_txt(emit.xlgr, 60),
               limpar_txt(emit.nro, 10), "", limpar_txt(emit.xbairro, 60), so_digitos(emit.fone, 11), "", "")

        resp_tec = self.session.exec(select(ResponsavelTecnico)).first()
        if resp_tec:
            sp.add("0100", limpar_txt(resp_tec.xcontato, 100), "", "", "", "", "", "", "", "", "", limpar_txt(resp_tec.email, 60), "")

        # Participantes (Fornecedores das entradas + Destinatários das NF-es Mod. 55)
        forns_ids = {e.fornecedor_id for e in entradas if e.fornecedor_id}
        for fid in sorted(forns_ids):
            f = self.session.get(Fornecedor, fid)
            if f:
                doc = so_digitos(f.cnpj_cpf)
                cnpj, cpf = (doc, "") if len(doc) == 14 else ("", doc)
                sp.add("0150", f"FORN-{f.id[:8]}", limpar_txt(f.xnome, 100), "01058", cnpj, cpf,
                       limpar_txt(f.ie, 14), so_digitos(f.cmun, 7), "", limpar_txt(f.xlgr, 60), limpar_txt(f.nro, 10), "", limpar_txt(f.xbairro, 60))

        dests_ids = {s.destinatario_id for s in saidas if s.destinatario_id}
        for did in sorted(dests_ids):
            d = self.session.get(Destinatario, did)
            if d:
                doc = so_digitos(d.cnpj_cpf)
                cnpj, cpf = (doc, "") if len(doc) == 14 else ("", doc)
                sp.add("0150", f"CLI-{d.id[:8]}", limpar_txt(d.xnome, 100), "01058", cnpj, cpf,
                       limpar_txt(d.ie, 14), so_digitos(d.cmun, 7), "", limpar_txt(d.xlgr, 60), limpar_txt(d.nro, 10), "", limpar_txt(d.xbairro, 60))

        # Unidades e Produtos movimentados no período
        prods_ids = set()
        for e in entradas:
            for it in self.session.exec(select(NfeEntradaItem).where(NfeEntradaItem.nfe_entrada_id == e.id)).all():
                if it.produto_id:
                    prods_ids.add(it.produto_id)
        for s in saidas:
            for it in self.session.exec(select(NfeItem).where(NfeItem.nfe_id == s.id)).all():
                if it.produto_id:
                    prods_ids.add(it.produto_id)

        inv = self.session.get(InventarioFechamento, incluir_inventario_id) if incluir_inventario_id else None
        itens_inv = (
            self.session.exec(select(InventarioFechamentoItem).where(InventarioFechamentoItem.inventario_id == inv.id)).all()
            if inv else []
        )
        for it in itens_inv:
            if it.produto_id:
                prods_ids.add(it.produto_id)

        prods_map: Dict[str, Produto] = {}
        unidades = set()
        for pid in sorted(prods_ids):
            p = self.session.get(Produto, pid)
            if p:
                prods_map[p.id] = p
                unidades.add((p.ucom or "UN").upper())

        for u in sorted(unidades):
            sp.add("0190", u, f"UNIDADE {u}")

        for p in prods_map.values():
            sp.add("0200", p.cprod, limpar_txt(p.xprod, 120), so_digitos(p.cean, 14), "", (p.ucom or "UN").upper(),
                   "00", so_digitos(p.ncm, 8), "", "", "", fmt_num(p.icms_picms, 2), so_digitos(p.cest, 7))
        sp.encerrar_bloco("0")

        # ================= BLOCO C (ENTRADAS E SAÍDAS) =================
        sp.add("C001", "0" if (entradas or saidas) else "1")
        tot_deb_icms = Decimal("0.00")
        tot_cred_icms = Decimal("0.00")

        for ent in entradas:
            itens_ent = self.session.exec(select(NfeEntradaItem).where(NfeEntradaItem.nfe_entrada_id == ent.id)).all()
            sp.add("C100", "0", "1", f"FORN-{ent.fornecedor_id[:8]}", "55", "00", ent.serie, ent.nnf, ent.chnfe,
                   fmt_data(ent.dhemi), fmt_data(ent.dhemi), fmt_num(ent.vnf), "1", fmt_num(ent.vdesc), "0,00",
                   fmt_num(ent.vprod), "9", fmt_num(ent.vfrete), fmt_num(ent.vseg), fmt_num(ent.voutro),
                   fmt_num(ent.vbc), fmt_num(ent.vicms), "0,00", "0,00", fmt_num(ent.vipi), fmt_num(ent.vpis), fmt_num(ent.vcofins), "0,00", "0,00")

            analitico = defaultdict(lambda: [Decimal("0"), Decimal("0"), Decimal("0")])
            for idx, it in enumerate(itens_ent, start=1):
                p = prods_map.get(it.produto_id)
                cod_item = p.cprod if p else it.cprod_forn
                cst = f"{p.icms_orig if p else '0'}{(it.icms_cst or '00').zfill(2)}"
                cfop = it.cfop_entrada or "1102"
                sp.add("C170", idx, cod_item, limpar_txt(it.xprod_forn, 60), fmt_num(it.qtd_estoque_entrada, 5),
                       (p.ucom if p else "UN").upper(), fmt_num(it.vprod), fmt_num(it.vdesc), "0", cst, cfop, "",
                       fmt_num(it.vbc_icms), fmt_num(it.picms), fmt_num(it.vicms), "0,00", "0,00", "0,00",
                       "0", "", "", "0,00", "0,00", "0,00", it.pis_cst or "01", fmt_num(it.vbc_pis), fmt_num(it.ppis), "0,00", "0,00", fmt_num(it.vpis),
                       it.cofins_cst or "01", fmt_num(it.vbc_cofins), fmt_num(it.pcofins), "0,00", "0,00", fmt_num(it.vcofins), "")
                chave_c190 = (cst, cfop, fmt_num(it.picms))
                analitico[chave_c190][0] += Decimal(str(it.vprod or 0))
                analitico[chave_c190][1] += Decimal(str(it.vbc_icms or 0))
                analitico[chave_c190][2] += Decimal(str(it.vicms or 0))
                tot_cred_icms += Decimal(str(it.vicms or 0))

            for (cst, cfop, aliq), (vl_opr, vl_bc, vl_icms) in analitico.items():
                sp.add("C190", cst, cfop, aliq, fmt_num(vl_opr), fmt_num(vl_bc), fmt_num(vl_icms), "0,00", "0,00", "0,00", "0,00", "")

        for sai in saidas:
            cancelada = str(sai.status_sefaz).upper() == "CANCELADA"
            cod_sit = "02" if cancelada else "00"
            cod_part = f"CLI-{sai.destinatario_id[:8]}" if (sai.modelo == "55" and sai.destinatario_id) else ""
            if cancelada:
                sp.add("C100", "1", "0", "", sai.modelo, cod_sit, sai.serie, sai.nnf, sai.chnfe or "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "")
                continue

            sp.add("C100", "1", "0", cod_part, sai.modelo, cod_sit, sai.serie, sai.nnf, sai.chnfe or "",
                   fmt_data(sai.dhemi), fmt_data(sai.dhemi), fmt_num(sai.vnf), "0", fmt_num(sai.vdesc), "0,00",
                   fmt_num(sai.vprod), "9", "0,00", "0,00", "0,00", fmt_num(sai.vbc), fmt_num(sai.vicms), "0,00", "0,00", "0,00", fmt_num(sai.vpis), fmt_num(sai.vcofins), "0,00", "0,00")

            itens_sai = self.session.exec(select(NfeItem).where(NfeItem.nfe_id == sai.id)).all()
            analitico = defaultdict(lambda: [Decimal("0"), Decimal("0"), Decimal("0")])
            for it in itens_sai:
                imp = self.session.exec(select(NfeItemImposto).where(NfeItemImposto.nfe_item_id == it.id)).first()
                cst = f"{imp.icms_orig if imp else '0'}{(imp.icms_cst if imp else '00').zfill(2)}"
                aliq = fmt_num(imp.icms_picms if imp else 0)
                chave_c190 = (cst, it.cfop, aliq)
                analitico[chave_c190][0] += Decimal(str(it.vprod or 0))
                analitico[chave_c190][1] += Decimal(str(imp.icms_vbc if imp else 0))
                analitico[chave_c190][2] += Decimal(str(imp.icms_vicms if imp else 0))
                tot_deb_icms += Decimal(str(imp.icms_vicms if imp else 0))

            for (cst, cfop, aliq), (vl_opr, vl_bc, vl_icms) in analitico.items():
                sp.add("C190", cst, cfop, aliq, fmt_num(vl_opr), fmt_num(vl_bc), fmt_num(vl_icms), "0,00", "0,00", "0,00", "0,00", "")

        sp.encerrar_bloco("C")

        # ================= BLOCO E (APURAÇÃO ICMS) =================
        sp.add("E001", "0")
        sp.add("E100", dt_ini, dt_fim)
        saldo_rec = max(Decimal("0.00"), tot_deb_icms - tot_cred_icms)
        saldo_cred = max(Decimal("0.00"), tot_cred_icms - tot_deb_icms)
        sp.add("E110", fmt_num(tot_deb_icms), "0,00", "0,00", "0,00", fmt_num(tot_cred_icms), "0,00", "0,00", "0,00",
               "0,00", fmt_num(saldo_rec), "0,00", fmt_num(saldo_rec), fmt_num(saldo_cred), "0,00")
        sp.encerrar_bloco("E")

        # ================= BLOCO H (INVENTÁRIO FÍSICO OPCIONAL) =================
        
        if inv:
            sp.add("H001", "0")
            sp.add("H005", fmt_data(inv.data_inventario), fmt_num(inv.valor_estoque_total), "01")
            for it in itens_inv:
                sp.add("H010", it.cprod, (it.ucom or "UN").upper(), fmt_num(it.qtd_contada, 3), fmt_num(it.custo_unitario, 6), fmt_num(it.custo_total), "0", "", "", "", fmt_num(it.custo_total))
            sp.encerrar_bloco("H")
        else:
            sp.add("H001", "1")
            sp.encerrar_bloco("H")

        return sp.finalizar_com_bloco_9()