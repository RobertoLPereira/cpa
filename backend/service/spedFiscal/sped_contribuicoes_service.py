import calendar
from collections import defaultdict
from decimal import Decimal, ROUND_HALF_UP
from typing import Dict, Optional
from sqlmodel import Session, select

from backend.models.model_unificado import (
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
)
from backend.service.spedFiscal.sped_formatador import ConstrutorSped, fmt_data, fmt_num, limpar_txt, so_digitos

class SpedContribuicoesService:
    def __init__(self, session: Session):
        self.session = session

    def gerar_efd_contribuicoes(self, ano: int, mes: int, inventario_cbs_id: Optional[str] = None) -> str:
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
                Nfe.status_sefaz == "AUTORIZADA",
            )
        ).all()

        sp = ConstrutorSped()

        # ================= BLOCO 0 =================
        sp.add("0000", "006", "0", "", "", dt_ini, dt_fim, limpar_txt(emit.xnome, 100), so_digitos(emit.cnpj, 14),
               emit.uf, so_digitos(emit.cmun, 7), "", "00", "0")
        sp.add("0001", "0")
        sp.add("0110", "1", "1", "1", "")  # Regime Não-Cumulativo (Lucro Real)
        sp.add("0140", "ESTAB-01", limpar_txt(emit.xnome, 100), so_digitos(emit.cnpj, 14), emit.uf, emit.ie, so_digitos(emit.cmun, 7), "", "")

        for fid in sorted({e.fornecedor_id for e in entradas if e.fornecedor_id}):
            f = self.session.get(Fornecedor, fid)
            if f:
                doc = so_digitos(f.cnpj_cpf)
                cnpj, cpf = (doc, "") if len(doc) == 14 else ("", doc)
                sp.add("0150", f"FORN-{f.id[:8]}", limpar_txt(f.xnome, 100), "01058", cnpj, cpf,
                       limpar_txt(f.ie, 14), so_digitos(f.cmun, 7), "", limpar_txt(f.xlgr, 60), limpar_txt(f.nro, 10), "", limpar_txt(f.xbairro, 60))

        prods_map: Dict[str, Produto] = {}
        for p in self.session.exec(select(Produto)).all():
            prods_map[p.id] = p

        for u in sorted({(p.ucom or "UN").upper() for p in prods_map.values()}):
            sp.add("0190", u, f"UNIDADE {u}")

        for p in prods_map.values():
            sp.add("0200", p.cprod, limpar_txt(p.xprod, 120), so_digitos(p.cean, 14), "", (p.ucom or "UN").upper(),
                   "00", so_digitos(p.ncm, 8), "", "", "")
        sp.encerrar_bloco("0")

        # ================= BLOCO C (CRÉDITOS ENTRADAS E RECEITAS SAÍDAS) =================
        sp.add("C001", "0" if (entradas or saidas) else "1")
        sp.add("C010", so_digitos(emit.cnpj, 14), "2")  # Escrituração individualizada por documento

        tot_cred_pis = Decimal("0.00")
        tot_cred_cof = Decimal("0.00")
        tot_deb_pis = Decimal("0.00")
        tot_deb_cof = Decimal("0.00")

        for ent in entradas:
            sp.add("C100", "0", "1", f"FORN-{ent.fornecedor_id[:8]}", "55", "00", ent.serie, ent.nnf, ent.chnfe,
                   fmt_data(ent.dhemi), fmt_data(ent.dhemi), fmt_num(ent.vnf), "1", fmt_num(ent.vdesc), "0,00",
                   fmt_num(ent.vprod), "9", fmt_num(ent.vfrete), fmt_num(ent.vseg), fmt_num(ent.voutro),
                   fmt_num(ent.vbc), fmt_num(ent.vicms), "0,00", "0,00", fmt_num(ent.vipi), fmt_num(ent.vpis), fmt_num(ent.vcofins), "0,00", "0,00")

            for idx, it in enumerate(self.session.exec(select(NfeEntradaItem).where(NfeEntradaItem.nfe_entrada_id == ent.id)).all(), start=1):
                p = prods_map.get(it.produto_id)
                cst_pis = (it.pis_cst or "50").zfill(2)
                cst_cof = (it.cofins_cst or "50").zfill(2)
                sp.add("C170", idx, p.cprod if p else it.cprod_forn, limpar_txt(it.xprod_forn, 60), fmt_num(it.qtd_estoque_entrada, 5),
                       (p.ucom if p else "UN").upper(), fmt_num(it.vprod), fmt_num(it.vdesc), "0", "000", it.cfop_entrada or "1102", "",
                       fmt_num(it.vbc_icms), fmt_num(it.picms), fmt_num(it.vicms), "0,00", "0,00", "0,00",
                       "0", "", "", "0,00", "0,00", "0,00", cst_pis, fmt_num(it.vbc_pis), fmt_num(it.ppis), "0,00", "0,00", fmt_num(it.vpis),
                       cst_cof, fmt_num(it.vbc_cofins), fmt_num(it.pcofins), "0,00", "0,00", fmt_num(it.vcofins), "")
                tot_cred_pis += Decimal(str(it.vpis or 0))
                tot_cred_cof += Decimal(str(it.vcofins or 0))

        # Consolidação diária das NFC-es (Mod. 65 - C180/C181/C185) e NF-es Mod. 55
        grupos_nfc = defaultdict(lambda: [Decimal("0"), Decimal("0"), Decimal("0"), Decimal("0"), Decimal("0")])
        for sai in saidas:
            for it in self.session.exec(select(NfeItem).where(NfeItem.nfe_id == sai.id)).all():
                p = prods_map.get(it.produto_id)
                imp = self.session.exec(select(NfeItemImposto).where(NfeItemImposto.nfe_item_id == it.id)).first()
                cst_pis = (imp.pis_cst if imp else "01").zfill(2)
                cst_cof = (imp.cofins_cst if imp else "01").zfill(2)
                chave = (p.cprod if p else it.cprod, p.ncm if p else "00000000", cst_pis, cst_cof,
                         fmt_num(imp.pis_ppis if imp else 0), fmt_num(imp.cofins_pcofins if imp else 0))
                grupos_nfc[chave][0] += Decimal(str(it.vprod or 0))
                grupos_nfc[chave][1] += Decimal(str(imp.pis_vbc if imp else 0))
                grupos_nfc[chave][2] += Decimal(str(imp.pis_vpis if imp else 0))
                grupos_nfc[chave][3] += Decimal(str(imp.cofins_vbc if imp else 0))
                grupos_nfc[chave][4] += Decimal(str(imp.cofins_vcofins if imp else 0))
                tot_deb_pis += Decimal(str(imp.pis_vpis if imp else 0))
                tot_deb_cof += Decimal(str(imp.cofins_vcofins if imp else 0))

        for (cprod, ncm, cst_pis, cst_cof, ppis, pcof), (vitem, vbcp, vpis, vbcc, vcof) in grupos_nfc.items():
            sp.add("C180", "65", dt_ini, dt_fim, cprod, so_digitos(ncm, 8), "", fmt_num(vitem))
            sp.add("C181", cst_pis, "5102", fmt_num(vitem), "0,00", fmt_num(vbcp), ppis, "", "", fmt_num(vpis), "")
            sp.add("C185", cst_cof, "5102", fmt_num(vitem), "0,00", fmt_num(vbcc), pcof, "", "", fmt_num(vcof), "")
        sp.encerrar_bloco("C")

        # ================= BLOCO F (REGISTRO F150 - ESTOQUE DE ABERTURA CBS) =================
        inv = self.session.get(InventarioFechamento, inventario_cbs_id) if inventario_cbs_id else None
        tot_parc_f150 = Decimal("0.00")
        if inv:
            sp.add("F001", "0")
            sp.add("F010", so_digitos(emit.cnpj, 14))
            itens_elig = self.session.exec(
                select(InventarioFechamentoItem).where(
                    InventarioFechamentoItem.inventario_id == inv.id,
                    InventarioFechamentoItem.elegivel_credito == 1,
                )
            ).all()
            for it in itens_elig:
                parc = (Decimal(str(it.valor_credito_cbs)) / Decimal("12")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
                tot_parc_f150 += parc
                # F150 (NT 013/2026): Nat_Bc_Cred='18', Vl_Tot_Est, Vl_Bc_Est, Vl_Bc_Men_Est, CST_PIS='50', Aliq='9,25', Vl_Cred, Cod_Tabela_F150 (Campo 13)
                sp.add("F150", "18", fmt_num(it.custo_total), fmt_num(it.custo_total), fmt_num(parc), "50",
                       fmt_num(it.aliquota_credito, 4), fmt_num(parc), "", "", f"{it.cprod} - {limpar_txt(it.xprod, 60)}", "", it.codigo_tabela_f150)
            sp.encerrar_bloco("F")
        else:
            sp.add("F001", "1")
            sp.encerrar_bloco("F")

        # ================= BLOCO M (APURAÇÃO PIS/COFINS) =================
        sp.add("M001", "0")
        if tot_cred_pis > 0:
            sp.add("M100", "101", "0", fmt_num(tot_cred_pis / Decimal("0.0165")), "1,6500", "", "", fmt_num(tot_cred_pis),
                   "0,00", "0,00", fmt_num(tot_cred_pis), "0", fmt_num(tot_cred_pis), "0,00")
        sp.add("M200", fmt_num(tot_deb_pis), fmt_num(tot_cred_pis), "0,00", fmt_num(max(Decimal("0"), tot_deb_pis - tot_cred_pis)),
               "0,00", "0,00", "0,00", fmt_num(max(Decimal("0"), tot_deb_pis - tot_cred_pis)), "0,00", "0,00", "0,00", "0,00")

        if (tot_cred_cof + tot_parc_f150) > 0:
            sp.add("M500", "101", "0", fmt_num((tot_cred_cof + tot_parc_f150) / Decimal("0.0760")), "7,6000", "", "",
                   fmt_num(tot_cred_cof + tot_parc_f150), "0,00", "0,00", fmt_num(tot_cred_cof + tot_parc_f150), "0",
                   fmt_num(tot_cred_cof + tot_parc_f150), "0,00")
        cred_total_cof = tot_cred_cof + tot_parc_f150
        sp.add("M600", fmt_num(tot_deb_cof), fmt_num(cred_total_cof), "0,00", fmt_num(max(Decimal("0"), tot_deb_cof - cred_total_cof)),
               "0,00", "0,00", "0,00", fmt_num(max(Decimal("0"), tot_deb_cof - cred_total_cof)), "0,00", "0,00", "0,00", "0,00")
        sp.encerrar_bloco("M")

        return sp.finalizar_com_bloco_9()
