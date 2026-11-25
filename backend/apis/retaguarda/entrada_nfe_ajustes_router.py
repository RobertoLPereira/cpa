from decimal import Decimal, ROUND_HALF_UP
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel
from sqlmodel import Session, select

from backend.apis.mysql.orm.config import settings
from backend.apis.mysql.orm.database_unificado import get_session
from backend.models.model_unificado import Fornecedor, NfeEntrada, NfeEntradaDuplicata, NfeEntradaItem, Produto, ProdutoFornecedor, agora_iso
from backend.service.sync_entradas_service import SyncEntradasService

router = APIRouter(prefix="/retaguarda/estoque/entradas-nfe", tags=["Retaguarda - Ajustes e XML NF-e"])


class AtualizarFatorInput(BaseModel):
    fator_conversao: Decimal
    recalcular_entrada_id: Optional[str] = None

def derivar_gtin13_de_gtin14(gtin14: Optional[str]) -> Optional[str]:
    if not gtin14 or len(gtin14) != 14 or not gtin14.isdigit():
        return None
    base12 = gtin14[1:13]
    soma = sum(int(d) * (3 if i % 2 else 1) for i, d in enumerate(base12))
    dv = (10 - (soma % 10)) % 10
    return f"{base12}{dv}"

@router.get("/{entrada_id}/xml")
def baixar_xml_original(entrada_id: str, session: Session = Depends(get_session)):
    """Faz o download do arquivo .xml original íntegro gravado no banco."""
    entrada = session.get(NfeEntrada, entrada_id)
    if not entrada or not entrada.xml_completo:
        raise HTTPException(status_code=404, detail="XML da nota de entrada não encontrado.")

    nome_arquivo = f"{entrada.chnfe}-nfe.xml"
    return Response(
        content=entrada.xml_completo.encode("utf-8"),
        media_type="application/xml",
        headers={"Content-Disposition": f'attachment; filename="{nome_arquivo}"'},
    )


@router.get("/de-para/listar")
def listar_produto_fornecedor(
    fornecedor_id: Optional[str] = None,
    limit: int = 100,
    session: Session = Depends(get_session),
):
    """Lista os vínculos De/Para (Fornecedor x Produto Interno) e seus fatores de conversão."""
    stmt = (
        select(ProdutoFornecedor, Fornecedor.xnome, Produto.xprod, Produto.cean)
        .join(Fornecedor, ProdutoFornecedor.fornecedor_id == Fornecedor.id)
        .join(Produto, ProdutoFornecedor.produto_id == Produto.id)
        .order_by(ProdutoFornecedor.atualizado_em.desc())
        .limit(limit)
    )
    if fornecedor_id:
        stmt = stmt.where(ProdutoFornecedor.fornecedor_id == fornecedor_id)

    rows = session.exec(stmt).all()
    return [
        {
            "id": pf.id,
            "fornecedor_id": pf.fornecedor_id,
            "fornecedor_nome": forn_nome,
            "cprod_fornecedor": pf.cprod_fornecedor,
            "cean_fornecedor": pf.cean_fornecedor,
            "ucom_fornecedor": pf.ucom_fornecedor,
            "produto_id": pf.produto_id,
            "produto_nome": prod_nome,
            "produto_cean": prod_cean,
            "fator_conversao": float(pf.fator_conversao),
            "ultimo_custo_unit": float(pf.ultimo_custo_unit),
        }
        for pf, forn_nome, prod_nome, prod_cean in rows
    ]

@router.patch("/de-para/{pf_id}/fator")
def atualizar_fator_conversao(
    pf_id: str,
    payload: AtualizarFatorInput,
    session: Session = Depends(get_session),
):
    if payload.fator_conversao <= 0:
        raise HTTPException(status_code=400, detail="O fator de conversão deve ser maior que zero.")

    pf = session.get(ProdutoFornecedor, pf_id)
    if not pf:
        raise HTTPException(status_code=404, detail="Vínculo produto-fornecedor não encontrado.")

    novo_fator = payload.fator_conversao.quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)
    pf.fator_conversao = novo_fator
    pf.sincronizado = 0
    pf.atualizado_em = agora_iso()

    prod_un = session.get(Produto, pf.produto_id)
    prod_cx = session.exec(select(Produto).where(Produto.produto_unitario_id == pf.produto_id)).first()

    ajuste_estoque = Decimal("0.0000")
    item_nota = None

    if payload.recalcular_entrada_id:
        entrada = session.get(NfeEntrada, payload.recalcular_entrada_id)
        if not entrada or entrada.status_entrada == "CANCELADA":
            raise HTTPException(status_code=400, detail="Nota inválida ou já cancelada.")

        item_nota = session.exec(
            select(NfeEntradaItem).where(
                NfeEntradaItem.nfe_entrada_id == entrada.id,
                NfeEntradaItem.cprod_forn == pf.cprod_fornecedor,
            )
        ).first()

        if item_nota:
            entrada.sincronizado = 0
            qtd_anterior = item_nota.qtd_estoque_entrada
            qtd_nova = (item_nota.qcom * novo_fator).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)
            ajuste_estoque = qtd_nova - qtd_anterior

            custo_total = item_nota.vprod + item_nota.vfrete + item_nota.vseg + item_nota.voutro + item_nota.ipi_vipi + item_nota.icms_vicmsst - item_nota.vdesc
            novo_custo_unit = (custo_total / qtd_nova).quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP) if qtd_nova > 0 else Decimal("0")

            item_nota.fator_conversao = novo_fator
            item_nota.qtd_estoque_entrada = qtd_nova
            item_nota.custo_unitario_efetivo = novo_custo_unit
            pf.ultimo_custo_unit = novo_custo_unit

            if prod_un:
                # Separa GTIN-14 da caixa e deriva o GTIN-13 válido para a unidade
                gtin_caixa = pf.cean_fornecedor or (prod_un.cean if prod_un.cean and len(prod_un.cean) == 14 else None)
                if gtin_caixa and not pf.cean_fornecedor:
                    pf.cean_fornecedor = gtin_caixa

                if not prod_un.cean or len(prod_un.cean) == 14:
                    ean_derivado = derivar_gtin13_de_gtin14(gtin_caixa)
                    prod_un.cean = ean_derivado
                    prod_un.ceantrib = ean_derivado

                margem = settings.MARGEM_LUCRO_PADRAO
                novo_preco_un = (novo_custo_unit * margem).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

                prod_un.ucom = "UN"
                prod_un.utrib = "UN"
                prod_un.fator_conversao = Decimal("1.0000")
                prod_un.estoque_atual = (prod_un.estoque_atual or Decimal("0")) + ajuste_estoque
                prod_un.preco_custo = novo_custo_unit
                prod_un.custo_medio = novo_custo_unit
                prod_un.vuncom = novo_preco_un
                prod_un.vuntrib = novo_preco_un
                prod_un.atualizado_em = agora_iso()

            entrada.sincronizado = 0

    if prod_un and pf.ucom_fornecedor in ("CX", "FD", "CD", "DP", "PCT", "SC", "FC"):
        emb = pf.ucom_fornecedor
        qtd_lbl = int(novo_fator) if novo_fator == int(novo_fator) else novo_fator
        sufixo = f" ({emb} {qtd_lbl})"
        nome_cx = f"{prod_un.xprod[:120 - len(sufixo)]}{sufixo}"
        custo_cx = (prod_un.preco_custo * novo_fator).quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP)
        preco_cx = (prod_un.vuncom * novo_fator).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

        if prod_cx:
            prod_cx.cean = pf.cean_fornecedor
            prod_cx.xprod = nome_cx
            prod_cx.fator_conversao = novo_fator
            prod_cx.preco_custo = custo_cx
            prod_cx.custo_medio = custo_cx
            prod_cx.vuncom = preco_cx
            prod_cx.vuntrib = preco_cx
            prod_cx.atualizado_em = agora_iso()
        else:
            session.add(
                Produto(
                    cprod=f"{prod_un.cprod}-{emb}",
                    cean=pf.cean_fornecedor,
                    xprod=nome_cx,
                    ncm=prod_un.ncm,
                    cest=prod_un.cest,
                    cbenef=prod_un.cbenef,
                    cfop_padrao=prod_un.cfop_padrao,
                    ucom=emb,
                    vuncom=preco_cx,
                    ceantrib=prod_un.ceantrib,
                    utrib="UN",
                    vuntrib=prod_un.vuncom,
                    produto_unitario_id=prod_un.id,
                    fator_conversao=novo_fator,
                    estoque_atual=Decimal("0"),
                    preco_custo=custo_cx,
                    custo_medio=custo_cx,
                    icms_orig=prod_un.icms_orig,
                    icms_cst=prod_un.icms_cst,
                    icms_picms=prod_un.icms_picms,
                    pis_cst=prod_un.pis_cst,
                    pis_ppis=prod_un.pis_ppis,
                    cofins_cst=prod_un.cofins_cst,
                    cofins_pcofins=prod_un.cofins_pcofins,
                    ibscbs_cst=prod_un.ibscbs_cst,
                    ibscbs_cclasstrib=prod_un.ibscbs_cclasstrib,
                    ibs_pibsuf=prod_un.ibs_pibsuf,
                    cbs_pcbs=prod_un.cbs_pcbs,
                )
            )

    session.commit()
    SyncEntradasService.disparar_sync_entradas(forcar=False)
    return {
        "mensagem": "Fator de conversão atualizado e par Caixa/Unidade sincronizado.",
        "fator_conversao": float(novo_fator),
        "ajuste_estoque_aplicado": float(ajuste_estoque),
    }

@router.delete("/{entrada_id}")
def excluir_entrada_nfe(
    entrada_id: str,
    limpar_produtos: bool = True,
    session: Session = Depends(get_session),
):
    """Desfaz completamente a importação da NF-e para permitir reimportação limpa."""
    entrada = session.get(NfeEntrada, entrada_id)
    if not entrada:
        raise HTTPException(status_code=404, detail="Nota de entrada não encontrada.")

    itens = session.exec(
        select(NfeEntradaItem).where(NfeEntradaItem.nfe_entrada_id == entrada_id)
    ).all()

    produtos_ids = set()
    for item in itens:
        if item.produto_id:
            produtos_ids.add(item.produto_id)
            if entrada.status_entrada != "CANCELADA":
                prod = session.get(Produto, item.produto_id)
                if prod:
                    prod.estoque_atual = (prod.estoque_atual or Decimal("0")) - item.qtd_estoque_entrada
                    prod.atualizado_em = agora_iso()

        # Remove o vínculo De/Para desse fornecedor + código para limpar o fator aprendido errado
        pf = session.exec(
            select(ProdutoFornecedor).where(
                ProdutoFornecedor.fornecedor_id == entrada.fornecedor_id,
                ProdutoFornecedor.cprod_fornecedor == item.cprod_forn,
            )
        ).first()
        if pf:
            session.delete(pf)

        session.delete(item)

    dups = session.exec(
        select(NfeEntradaDuplicata).where(NfeEntradaDuplicata.nfe_entrada_id == entrada_id)
    ).all()
    for d in dups:
        session.delete(d)
    # Força a exclusão dos filhos (itens, duplicatas e De/Para) no MySQL antes de apagar a nota pai
    session.flush()

    session.delete(entrada)
    session.flush()

    # Opcional: remove produtos criados na importação que não tenham outras notas ou vendas
    if limpar_produtos:
        for pid in produtos_ids:
            outra_entrada = session.exec(
                select(NfeEntradaItem).where(NfeEntradaItem.produto_id == pid)
            ).first()
            if not outra_entrada:
                try:
                    with session.begin_nested():
                        for p_cx in session.exec(select(Produto).where(Produto.produto_unitario_id == pid)).all():
                            session.delete(p_cx)
                        p_un = session.get(Produto, pid)
                        if p_un:
                            session.delete(p_un)
                        session.flush()
                except Exception:
                    pass  # Se já houve venda no PDV, preserva o cadastro do produto

    session.commit()
    return {"mensagem": f"Importação da NF-e {entrada.nnf} desfeita completamente. Já pode reimportar o XML."}

@router.post("/sincronizar-agora")
def sincronizar_entradas_manualmente():
    return {"mensagem": "Sincronização concluída.", "detalhes": SyncEntradasService.disparar_sync_entradas(forcar=True)}
