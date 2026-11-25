from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Dict, List, Optional
from sqlmodel import Session, select

from backend.models.model_unificado import (
    Emitente,
    InventarioFechamento,
    InventarioFechamentoItem,
    Produto,
    agora_iso,
)
from backend.service.inventario_cbs_helper import (
    buscar_lastro_nfe,
    classificar_item_cbs,
    gerar_csv_memoria_cbs,
)

class InventarioCbsService:
    def __init__(self, session: Session, usuario: str = "RETAGUARDA"):
        self.session = session
        self.usuario = usuario

    def listar(self, limit: int = 50) -> List[Dict[str, Any]]:
        rows = self.session.exec(
            select(InventarioFechamento).order_by(InventarioFechamento.data_inventario.desc()).limit(limit)
        ).all()
        return [r.model_dump() for r in rows]

    def obter_detalhe(self, inv_id: str) -> Dict[str, Any]:
        inv = self.session.get(InventarioFechamento, inv_id)
        if not inv:
            raise ValueError("Inventário não encontrado.")
        itens = self.session.exec(
            select(InventarioFechamentoItem)
            .where(InventarioFechamentoItem.inventario_id == inv_id)
            .order_by(InventarioFechamentoItem.xprod.asc())
        ).all()
        return {"inventario": inv.model_dump(), "itens": [i.model_dump() for i in itens]}

    def gerar_inventario(self, data_inv: str = "2026-12-31", descricao: str = "Inventário Estoque Abertura CBS", hipotese: str = "1", responsavel: str = "") -> Dict[str, Any]:
        emit = self.session.exec(select(Emitente)).first()
        if not emit:
            raise ValueError("Emitente não cadastrado.")

        prods = self.session.exec(
            select(Produto).where(Produto.produto_unitario_id == None, Produto.estoque_atual > 0)
        ).all()
        if not prods:
            raise ValueError("Nenhum produto unitário com estoque positivo encontrado.")

        inv = InventarioFechamento(
            emitente_id=emit.id,
            data_inventario=data_inv,
            descricao=descricao[:120],
            hipotese_legal=hipotese,
            responsavel_contagem=responsavel[:80] or self.usuario,
        )
        self.session.add(inv)
        self.session.flush()

        tot_estoque = tot_base = tot_credito = Decimal("0.00")

        for p in prods:
            qtd = Decimal(str(p.estoque_atual or 0)).quantize(Decimal("0.0001"))
            custo_un = Decimal(str(p.custo_medio or p.preco_custo or 0)).quantize(Decimal("0.000001"))
            custo_tot = (qtd * custo_un).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

            chaves_nf, pis_cst = buscar_lastro_nfe(self.session, p, qtd)
            elegivel, motivo, cod_f150, aliq = classificar_item_cbs(p, hipotese, pis_cst, bool(chaves_nf))
            cred_item = (custo_tot * (aliq / Decimal("100"))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP) if elegivel else Decimal("0.00")

            tot_estoque += custo_tot
            if elegivel:
                tot_base += custo_tot
                tot_credito += cred_item

            self.session.add(InventarioFechamentoItem(
                inventario_id=inv.id,
                produto_id=p.id,
                cprod=p.cprod,
                xprod=p.xprod,
                ncm=p.ncm,
                ucom=p.ucom,
                icms_orig=p.icms_orig or "0",
                pis_cst_aquisicao=pis_cst,
                qtd_sistema=qtd,
                qtd_contada=qtd,
                custo_unitario=custo_un,
                custo_total=custo_tot,
                elegivel_credito=elegivel,
                motivo_exclusao=motivo,
                codigo_tabela_f150=cod_f150,
                aliquota_credito=aliq,
                valor_credito_cbs=cred_item,
                chaves_nfe_lastro=chaves_nf or None,
            ))

        inv.valor_estoque_total = tot_estoque
        inv.valor_base_elegivel = tot_base
        inv.valor_credito_cbs = tot_credito
        inv.parcela_mensal_12x = (tot_credito / Decimal("12")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        self.session.commit()
        return {"mensagem": f"Prévia gerada com {len(prods)} itens.", "inventario": inv.model_dump()}

    def atualizar_item(self, item_id: str, qtd_contada: Decimal, elegivel: int, motivo: Optional[str], credito_manual: Optional[Decimal] = None) -> Dict[str, Any]:
        item = self.session.get(InventarioFechamentoItem, item_id)
        if not item:
            raise ValueError("Item não encontrado.")
        inv = self.session.get(InventarioFechamento, item.inventario_id)
        if not inv or inv.status == "FECHADO_DEFINITIVO":
            raise ValueError("Inventário já fechado definitivamente; alterações bloqueadas.")

        item.qtd_contada = qtd_contada.quantize(Decimal("0.0001"))
        item.custo_total = (item.qtd_contada * item.custo_unitario).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        item.elegivel_credito = 1 if elegivel == 1 else 0
        item.motivo_exclusao = None if item.elegivel_credito == 1 else (motivo or "Excluído manualmente")

        if item.elegivel_credito == 0:
            item.valor_credito_cbs = Decimal("0.00")
        elif credito_manual is not None:
            item.valor_credito_cbs = credito_manual.quantize(Decimal("0.01"))
        else:
            item.valor_credito_cbs = (item.custo_total * (item.aliquota_credito / Decimal("100"))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

        self.session.flush()
        todos = self.session.exec(select(InventarioFechamentoItem).where(InventarioFechamentoItem.inventario_id == inv.id)).all()
        inv.valor_estoque_total = sum(i.custo_total for i in todos)
        inv.valor_base_elegivel = sum(i.custo_total for i in todos if i.elegivel_credito == 1)
        inv.valor_credito_cbs = sum(i.valor_credito_cbs for i in todos)
        inv.parcela_mensal_12x = (inv.valor_credito_cbs / Decimal("12")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        self.session.commit()
        return {"mensagem": "Item recalculado com sucesso.", "inventario": inv.model_dump()}

    def fechar_definitivo(self, inv_id: str) -> Dict[str, Any]:
        inv = self.session.get(InventarioFechamento, inv_id)
        if not inv:
            raise ValueError("Inventário não encontrado.")
        inv.status = "FECHADO_DEFINITIVO"
        inv.fechado_em = agora_iso()
        self.session.commit()
        return {"mensagem": "Inventário congelado definitivamente (Dossiê 5 anos - Decreto 13.194/2026)."}

    def exportar_csv_memoria(self, inv_id: str) -> str:
        det = self.obter_detalhe(inv_id)
        return gerar_csv_memoria_cbs(det["itens"])

    def excluir_previa(self, inv_id: str) -> Dict[str, Any]:
        inv = self.session.get(InventarioFechamento, inv_id)
        if not inv:
            raise ValueError("Inventário não encontrado.")
        if inv.status == "FECHADO_DEFINITIVO":
            raise ValueError("Inventário congelado definitivamente não pode ser excluído (guarda legal de 5 anos).")

        itens = self.session.exec(
            select(InventarioFechamentoItem).where(InventarioFechamentoItem.inventario_id == inv_id)
        ).all()
        for it in itens:
            self.session.delete(it)
        self.session.flush()

        self.session.delete(inv)
        self.session.commit()
        return {"mensagem": "Prévia de inventário excluída com sucesso."}
