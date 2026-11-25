from decimal import Decimal
from sqlmodel import Session, select

from backend.apis.mysql.orm.database_unificado import engine_mysql, engine_sqlite, mysql_online
from backend.service.sync_entradas_service import SyncEntradasService
from backend.models.model_unificado import (
    Caixa,
    Destinatario,
    Nfe,
    NfeItem,
    NfeItemImposto,
    NfePagamento,
    Produto,
    RecebimentoCaderneta,
    agora_iso,
)

def _obter_produto_estoque(session: Session, prod: Produto) -> Produto:
    if prod.produto_unitario_id:
        return session.get(Produto, prod.produto_unitario_id) or prod
    cprod_base = prod.cprod
    for suf in ("-CX", "-FD", "-CD", "-DP", "-PCT", "-SC", "-FC"):
        if cprod_base.endswith(suf):
            cprod_base = cprod_base[: -len(suf)]
            break
    return session.exec(select(Produto).where(Produto.cprod == cprod_base)).first() or prod

def sincronizar_contingencia_para_mysql():
    """Sobe vendas/caixa do SQLite para o MySQL e sincroniza entradas respeitando SYNC_ENTRADAS_AUTO."""
    if not mysql_online():
        return

    RecebimentoCaderneta.__table__.create(engine_sqlite, checkfirst=True)
    RecebimentoCaderneta.__table__.create(engine_mysql, checkfirst=True)

    with Session(engine_sqlite) as s_local, Session(engine_mysql) as s_central:
        # 1. Novos destinatários cadastrados no PDV
        for d in s_local.exec(select(Destinatario).where(Destinatario.sincronizado == 0)).all():
            with s_central.no_autoflush:
                existe = s_central.exec(select(Destinatario).where(Destinatario.cnpj_cpf == d.cnpj_cpf)).first()
            if not existe:
                s_central.add(Destinatario(**d.model_dump(exclude={"sincronizado"}), sincronizado=1))
            d.sincronizado = 1
            s_local.add(d)
        s_central.commit()
        s_local.commit()

        # 2. Notas Fiscais de Saída pendentes (PDV)
        for nota in s_local.exec(select(Nfe).where(Nfe.sincronizado == 0).limit(20)).all():
            with s_central.no_autoflush:
                nota_central = s_central.get(Nfe, nota.id) or (
                    s_central.exec(select(Nfe).where(Nfe.chnfe == nota.chnfe)).first() if nota.chnfe else None
                )

            if not nota_central:
                s_central.add(Nfe(**nota.model_dump(exclude={"sincronizado"}), sincronizado=1))
                for it in s_local.exec(select(NfeItem).where(NfeItem.nfe_id == nota.id)).all():
                    s_central.add(NfeItem(**it.model_dump()))
                    imp = s_local.exec(select(NfeItemImposto).where(NfeItemImposto.nfe_item_id == it.id)).first()
                    if imp:
                        s_central.add(NfeItemImposto(**imp.model_dump()))

                    if str(nota.status_sefaz).upper() != "CANCELADA":
                        prod_central = s_central.get(Produto, it.produto_id)
                        if prod_central:
                            qtd_baixar = Decimal(str(it.qcom)) * Decimal(str(prod_central.fator_conversao or "1"))
                            prod_est = _obter_produto_estoque(s_central, prod_central)
                            prod_est.estoque_atual = Decimal(str(prod_est.estoque_atual or "0")) - qtd_baixar
                            prod_est.atualizado_em = agora_iso()
                            s_central.add(prod_est)

                for pg in s_local.exec(select(NfePagamento).where(NfePagamento.nfe_id == nota.id)).all():
                    s_central.add(NfePagamento(**pg.model_dump()))
            else:
                era_cancelada = str(nota_central.status_sefaz or "").upper() == "CANCELADA"
                agora_cancelada = str(nota.status_sefaz or "").upper() == "CANCELADA"
                if agora_cancelada and not era_cancelada:
                    for it in s_local.exec(select(NfeItem).where(NfeItem.nfe_id == nota.id)).all():
                        prod_central = s_central.get(Produto, it.produto_id)
                        if prod_central:
                            qtd_est = Decimal(str(it.qcom)) * Decimal(str(prod_central.fator_conversao or "1"))
                            prod_est = _obter_produto_estoque(s_central, prod_central)
                            prod_est.estoque_atual = Decimal(str(prod_est.estoque_atual or "0")) + qtd_est
                            prod_est.atualizado_em = agora_iso()
                            s_central.add(prod_est)

                nota_central.status_sefaz = nota.status_sefaz
                nota_central.cstat = nota.cstat
                nota_central.xmotivo = nota.xmotivo
                nota_central.nprot = nota.nprot
                nota_central.dhrecbto = nota.dhrecbto
                nota_central.chnfe = nota.chnfe
                nota_central.qrcode = nota.qrcode
                nota_central.xml_completo = nota.xml_completo
                nota_central.sincronizado = 1
                s_central.add(nota_central)

            nota.sincronizado = 1
            s_local.add(nota)

        # 3. Turnos de Caixa
        for cx in s_local.exec(select(Caixa).where(Caixa.sincronizado == 0).limit(30)).all():
            with s_central.no_autoflush:
                cx_central = s_central.exec(
                    select(Caixa).where(Caixa.numero_caixa == cx.numero_caixa, Caixa.data_abertura == cx.data_abertura)
                ).first()
            dados_cx = cx.model_dump(exclude={"id", "sincronizado"})
            if not cx_central:
                s_central.add(Caixa(**dados_cx, sincronizado=1))
            else:
                for campo, valor in dados_cx.items():
                    setattr(cx_central, campo, valor)
                cx_central.sincronizado = 1
                s_central.add(cx_central)
            cx.sincronizado = 1
            s_local.add(cx)

        # 4. Recebimentos da Caderneta
        for rec in s_local.exec(select(RecebimentoCaderneta).where(RecebimentoCaderneta.sincronizado == 0).limit(50)).all():
            with s_central.no_autoflush:
                rec_central = s_central.exec(
                    select(RecebimentoCaderneta).where(
                        RecebimentoCaderneta.cliente_doc == rec.cliente_doc,
                        RecebimentoCaderneta.data_recebimento == rec.data_recebimento,
                        RecebimentoCaderneta.valor_recebido == rec.valor_recebido,
                    )
                ).first()
            if not rec_central:
                s_central.add(RecebimentoCaderneta(**rec.model_dump(exclude={"id", "sincronizado"}), sincronizado=1))
            rec.sincronizado = 1
            s_local.add(rec)

        s_central.commit()
        s_local.commit()

    # 5. Sincroniza Entradas de NF-e, Fornecedores e Produtos (respeitando SYNC_ENTRADAS_AUTO)
    SyncEntradasService.disparar_sync_entradas(forcar=False)
