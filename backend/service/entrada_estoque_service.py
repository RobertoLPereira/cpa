import re
from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Dict, Optional
from sqlmodel import Session, select
from backend.config.config import settings
from backend.models.model_unificado import Emitente, Produto, agora_iso
from backend.models.model_unificado import (
    Fornecedor,
    NfeEntrada,
    NfeEntradaDuplicata,
    NfeEntradaItem,
    ProdutoFornecedor,
)

CNPJ_NOSSA_LOJA = settings.CNPJ_NOSSA_LOJA
UNIDADES_AGRUPADAS = ("CX", "FD", "CD", "DP", "PCT", "SC", "FC")

class EntradaEstoqueService:
    def __init__(self, session: Session, margem_lucro: Optional[Decimal] = None, usuario: str = "RETAGUARDA"):
        self.session = session
        self.margem_lucro = margem_lucro if margem_lucro is not None else settings.MARGEM_LUCRO_PADRAO
        self.usuario = usuario

    def _obter_cnpj_loja(self) -> str:
        cnpj_env = "".join(filter(str.isdigit, settings.CNPJ_NOSSA_LOJA or ""))
        if cnpj_env:
            return cnpj_env
        loja = self.session.exec(select(Emitente)).first()
        if loja and loja.cnpj:
            return loja.cnpj
        raise ValueError("CNPJ_NOSSA_LOJA não configurado no .env e Emitente não cadastrado.")

    @staticmethod
    def extrair_fator_descricao(xprod: str) -> Optional[Decimal]:
        """
        Detecta padrões comerciais de embalagem na descrição (ex: '12X500GR', '20X500G', 'C/12', 'CX 24')
        quando o fornecedor emite qCom == qTrib no XML.
        """
        if not xprod:
            return None
        texto = xprod.upper()
        # Padrões como 12X500GR, 20X500G, 40X130G, 12X1L, 6X2L, C/12, C/ 24, CX 12, FD 6
        padroes = [
            r'\b(\d{1,3})\s*[Xx]\s*\d+(?:[.,]\d+)?\s*(?:G|GR|GRS|KG|ML|L|LT|UN|UND)\b',
            r'\b(?:C/|COM\s+|CX\s*|FD\s*|DP\s*|PCT\s*)(\d{1,3})\b',
        ]
        for padrao in padroes:
            m = re.search(padrao, texto)
            if m:
                qtd = int(m.group(1))
                if 2 <= qtd <= 500:
                    return Decimal(str(qtd)).quantize(Decimal("0.0001"))
        return None

    @staticmethod
    def derivar_gtin13_de_gtin14(gtin14: Optional[str]) -> Optional[str]:
        """Converte GTIN-14 (DUN-14) no GTIN-13 unitário recalculando o dígito verificador Módulo 10."""
        if not gtin14 or len(gtin14) != 14 or not gtin14.isdigit():
            return None
        base12 = gtin14[1:13]
        soma = sum(int(d) * (3 if i % 2 else 1) for i, d in enumerate(base12))
        dv = (10 - (soma % 10)) % 10
        return f"{base12}{dv}"

    @staticmethod
    def _definir_cfop_venda(cfop_compra: str, icms_cst: str) -> str:
        if cfop_compra in ("5401", "5403", "5405", "6401", "6403") or icms_cst in ("60", "500"):
            return "5405"
        return "5102"

    def importar_nota(self, dados_xml: Dict[str, Any]) -> NfeEntrada:
        chnfe = dados_xml["chnfe"]
        dest = dados_xml["destinatario"]

        cnpj_loja = self._obter_cnpj_loja()
        if dest["cnpj_cpf"] != cnpj_loja:
            raise ValueError(f"Nota destinada a outro CNPJ ({dest['cnpj_cpf']}).")

        existente = self.session.exec(select(NfeEntrada).where(NfeEntrada.chnfe == chnfe)).first()
        if existente:
            raise ValueError(f"NF-e {chnfe} já foi importada anteriormente.")

        self._garantir_emitente_loja(dest)
        fornecedor = self._obter_ou_criar_fornecedor(dados_xml["emitente"])

        cab = dados_xml["cabecalho"]
        tot = dados_xml["totais"]
        trp = dados_xml["transporte"]

        entrada = NfeEntrada(
            fornecedor_id=fornecedor.id,
            cnpj_destinatario=dest["cnpj_cpf"],
            ie_destinatario=dest["ie"],
            chnfe=chnfe,
            **cab,
            **tot,
            **trp,
            status_entrada="LANCADA",
            usuario_lancamento=self.usuario,
            xml_completo=dados_xml["xml_completo"],
        )
        self.session.add(entrada)
        self.session.flush()

        for dup in dados_xml["duplicatas"]:
            self.session.add(
                NfeEntradaDuplicata(
                    nfe_entrada_id=entrada.id,
                    ndup=dup["ndup"],
                    dvenc=dup["dvenc"] or entrada.dhemi[:10],
                    vdup=dup["vdup"],
                )
            )

        for item in dados_xml["itens"]:
            self._processar_item(entrada.id, fornecedor.id, item)

        self.session.commit()
        self.session.refresh(entrada)
        return entrada

    def _garantir_emitente_loja(self, dest: Dict[str, Any]) -> None:
        loja = self.session.exec(select(Emitente).where(Emitente.cnpj == dest["cnpj_cpf"])).first()
        if not loja:
            self.session.add(
                Emitente(
                    cnpj=dest["cnpj_cpf"],
                    xnome=dest["xnome"],
                    xfant=dest["xfant"],
                    xlgr=dest["xlgr"],
                    nro=dest["nro"],
                    xbairro=dest["xbairro"],
                    cmun=dest["cmun"] or "0000000",
                    xmun=dest["xmun"],
                    uf=dest["uf"] or "SC",
                    cep=dest["cep"] or "00000000",
                    fone=dest["fone"],
                    ie=dest["ie"] or "",
                    crt="1",
                )
            )

    def _obter_ou_criar_fornecedor(self, emit: Dict[str, Any]) -> Fornecedor:
        forn = self.session.exec(select(Fornecedor).where(Fornecedor.cnpj_cpf == emit["cnpj_cpf"])).first()
        if not forn:
            forn = Fornecedor(**emit)
            self.session.add(forn)
            self.session.flush()
        return forn

    def _processar_item(self, entrada_id: str, fornecedor_id: str, item: Dict[str, Any]) -> None:
        pf = self.session.exec(
            select(ProdutoFornecedor).where(
                ProdutoFornecedor.fornecedor_id == fornecedor_id,
                ProdutoFornecedor.cprod_fornecedor == item["cprod"],
            )
        ).first()

        if pf and pf.fator_conversao > 0:
            fator = pf.fator_conversao
        else:
            fator = (item["qtrib"] / item["qcom"]).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP) if item["qcom"] > 0 else Decimal("1.0000")
            if fator == Decimal("1.0000") and item["ucom"] in UNIDADES_AGRUPADAS:
                fator_desc = self.extrair_fator_descricao(item["xprod"])
                if fator_desc:
                    fator = fator_desc
                    
        qtd_un = (item["qcom"] * fator).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)
        custo_total = item["vprod"] + item["vfrete"] + item["vseg"] + item["voutro"] + item["ipi_vipi"] + item["icms_vicmsst"] - item["vdesc"]
        custo_unit = (custo_total / qtd_un).quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP) if qtd_un > 0 else Decimal("0")

        ucom, ean_cx, ean_un = item["ucom"], item["cean"], item["ceantrib"]
        # Se o fornecedor repetiu o GTIN-14 no cEANTrib ou não enviou GTIN-13 unitário, deriva automaticamente
        if ean_un and len(ean_un) == 14:
            if not ean_cx:
                ean_cx = ean_un
            ean_un = None

        if ucom in UNIDADES_AGRUPADAS and not ean_un and ean_cx and len(ean_cx) == 14:
            ean_un = self.derivar_gtin13_de_gtin14(ean_cx)

        # REGRA DUPLA: Sempre que vier em embalagem agrupada (CX, FD, DP, etc.), cria Unidade + Caixa/Fardo
        if ucom in UNIDADES_AGRUPADAS:
            un_final = item["utrib"] if item["utrib"] not in UNIDADES_AGRUPADAS else "UN"
            ean_unit_final = ean_un if (ean_un and ean_un != ean_cx) else None

            prod_un, cm_ant, cm_novo = self._upsert_produto(
                item, item["cprod"], ean_unit_final, item["xprod"], un_final, qtd_un, custo_unit, Decimal("1.0000"), None
            )

            custo_cx = (custo_total / item["qcom"]).quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP) if item["qcom"] > 0 else Decimal("0")
            qtd_label = int(fator) if fator == int(fator) else fator
            sufixo = f" ({ucom} {qtd_label})"
            nome_cx = f"{item['xprod'][:120 - len(sufixo)]}{sufixo}"
            self._upsert_produto(
                item, f"{item['cprod']}-{ucom}", ean_cx, nome_cx, ucom, Decimal("0"), custo_cx, fator, prod_un.id)
        else:
            ean_final = ean_cx or ean_un
            prod_un, cm_ant, cm_novo = self._upsert_produto(
                item, item["cprod"], ean_final, item["xprod"], ucom, qtd_un, custo_unit, fator, None)

        if pf:
            pf.produto_id = prod_un.id
            pf.cean_fornecedor = ean_cx or ean_un
            pf.ucom_fornecedor = ucom
            pf.fator_conversao = fator
            pf.ultimo_custo_unit = custo_unit
            pf.atualizado_em = agora_iso()
        else:
            self.session.add(
                ProdutoFornecedor(
                    fornecedor_id=fornecedor_id,
                    produto_id=prod_un.id,
                    cprod_fornecedor=item["cprod"],
                    cean_fornecedor=ean_cx or ean_un,
                    ucom_fornecedor=ucom,
                    fator_conversao=fator,
                    ultimo_custo_unit=custo_unit,
                )
            )

        self.session.add(
            NfeEntradaItem(
                nfe_entrada_id=entrada_id,
                produto_id=prod_un.id,
                nitem=item["nitem"],
                cprod_forn=item["cprod"],
                xprod_forn=item["xprod"],
                ncm=item["ncm"],
                cest=item["cest"],
                cfop_nota=item["cfop"],
                cean=ean_cx,
                ceantrib=ean_un,
                ucom=ucom,
                qcom=item["qcom"],
                vuncom=item["vuncom"],
                vprod=item["vprod"],
                utrib=item["utrib"],
                qtrib=item["qtrib"],
                vuntrib=item["vuntrib"],
                vfrete=item["vfrete"],
                vseg=item["vseg"],
                vdesc=item["vdesc"],
                voutro=item["voutro"],
                fator_conversao=fator,
                qtd_estoque_entrada=qtd_un,
                custo_unitario_efetivo=custo_unit,
                custo_medio_anterior=cm_ant,
                custo_medio_novo=cm_novo,
                **{k: v for k, v in item.items() if k.startswith(("icms_", "ipi_", "pis_", "cofins_", "ibscbs_", "ibs_", "cbs_"))},
            )
        )

    def _upsert_produto(
        self,
        item: Dict[str, Any],
        cprod: str,
        cean: Optional[str],
        xprod: str,
        unidade: str,
        qtd_add: Decimal,
        custo_unit: Decimal,
        fator: Decimal,
        produto_unitario_id: Optional[str],
    ):
        if cean:
            stmt = select(Produto).where((Produto.cprod == cprod) | (Produto.cean == cean))
        else:
            stmt = select(Produto).where(Produto.cprod == cprod)
        prod = self.session.exec(stmt).first()

        prod = self.session.exec(stmt).first()

        if prod:
            cm_ant = prod.custo_medio or custo_unit
            est_ant = prod.estoque_atual or Decimal("0")
            novo_est = est_ant + qtd_add
            cm_novo = (((est_ant * cm_ant) + (qtd_add * custo_unit)) / novo_est).quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP) if (qtd_add > 0 and novo_est > 0) else custo_unit

            prod.estoque_atual = novo_est
            prod.preco_custo = custo_unit
            prod.custo_medio = cm_novo
            prod.fator_conversao = fator
            if produto_unitario_id:
                prod.produto_unitario_id = produto_unitario_id
            prod.atualizado_em = agora_iso()
            return prod, cm_ant, cm_novo

        preco_venda = (custo_unit * self.margem_lucro).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        novo_prod = Produto(
            cprod=cprod,
            cean=cean,
            xprod=xprod,
            ncm=item["ncm"],
            cest=item["cest"],
            cbenef=item["cbenef"],
            cfop_padrao=self._definir_cfop_venda(item["cfop"], item["icms_cst"]),
            ucom=unidade,
            vuncom=preco_venda,
            ceantrib=cean,
            utrib=unidade,
            vuntrib=preco_venda,
            produto_unitario_id=produto_unitario_id,
            fator_conversao=fator,
            estoque_atual=qtd_add,
            preco_custo=custo_unit,
            custo_medio=custo_unit,
            icms_orig=item["icms_orig"],
            icms_cst=item["icms_cst"],
            icms_picms=item["icms_picms"],
            pis_cst=item["pis_cst"],
            pis_ppis=item["pis_ppis"],
            cofins_cst=item["cofins_cst"],
            cofins_pcofins=item["cofins_pcofins"],
            ibscbs_cst=item["ibscbs_cst"],
            ibscbs_cclasstrib=item["ibscbs_cclasstrib"],
            ibs_pibsuf=item["ibs_pibsuf"],
            cbs_pcbs=item["cbs_pcbs"],
            )
        self.session.add(novo_prod)
        self.session.flush()
        return novo_prod, Decimal("0.000000"), custo_unit