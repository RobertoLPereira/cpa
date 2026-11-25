from decimal import Decimal
from sqlmodel import Session, select
from backend.apis.mysql.orm.database_unificado import mysql_online, engine_sqlite, engine_mysql
from backend.models.model_unificado import (
    Destinatario,
    Nfe,
    NfeItem,
    NfeItemImposto,
    NfePagamento,
    Produto,
    Caixa,
    RecebimentoCaderneta,
    agora_iso,
)

def sincronizar_contingencia_para_mysql():
    """Sobe vendas, clientes, turnos de caixa e recebimentos da caderneta do SQLite para o MySQL."""
    if not mysql_online():
        return

    RecebimentoCaderneta.__table__.create(engine_sqlite, checkfirst=True)
    RecebimentoCaderneta.__table__.create(engine_mysql, checkfirst=True)

    with Session(engine_sqlite) as s_local, Session(engine_mysql) as s_central:
        # 1. Sincroniza novos destinatários cadastrados no PDV
        dests = s_local.exec(select(Destinatario).where(Destinatario.sincronizado == 0)).all()
        for d in dests:
            with s_central.no_autoflush:
                existe = s_central.exec(select(Destinatario).where(Destinatario.cnpj_cpf == d.cnpj_cpf)).first()
            if not existe:
                s_central.add(Destinatario(**d.model_dump(exclude={"sincronizado"}), sincronizado=1))
            d.sincronizado = 1
            s_local.add(d)
        s_central.commit()
        s_local.commit()

        # 2. Sincroniza Notas Fiscais pendentes (sincronizado == 0)
        notas = s_local.exec(select(Nfe).where(Nfe.sincronizado == 0).limit(20)).all()
        for nota in notas:
            with s_central.no_autoflush:
                nota_central = s_central.get(Nfe, nota.id)
                if not nota_central and nota.chnfe:
                    nota_central = s_central.exec(select(Nfe).where(Nfe.chnfe == nota.chnfe)).first()

            if not nota_central:
                s_central.add(Nfe(**nota.model_dump(exclude={"sincronizado"}), sincronizado=1))

                itens = s_local.exec(select(NfeItem).where(NfeItem.nfe_id == nota.id)).all()
                for it in itens:
                    s_central.add(NfeItem(**it.model_dump()))
                    imp = s_local.exec(select(NfeItemImposto).where(NfeItemImposto.nfe_item_id == it.id)).first()
                    if imp:
                        s_central.add(NfeItemImposto(**imp.model_dump()))

                    # Decrementa estoque no MySQL central apenas se a nota não nasceu já cancelada
                    if str(nota.status_sefaz).upper() != "CANCELADA":
                        prod_central = s_central.get(Produto, it.produto_id)
                        if prod_central:
                            fator = Decimal(str(prod_central.fator_conversao or "1"))
                            qtd_baixar = Decimal(str(it.qcom)) * fator
                            cprod_base = prod_central.cprod.replace("-CX", "").replace("-CD", "")
                            prod_estoque = s_central.exec(select(Produto).where(Produto.cprod == cprod_base)).first() or prod_central
                            prod_estoque.estoque_atual = Decimal(str(prod_estoque.estoque_atual or "0")) - qtd_baixar
                            prod_estoque.atualizado_em = agora_iso()
                            s_central.add(prod_estoque)

                pags = s_local.exec(select(NfePagamento).where(NfePagamento.nfe_id == nota.id)).all()
                for pg in pags:
                    s_central.add(NfePagamento(**pg.model_dump()))
            else:
                # Estorna estoque no MySQL central se a nota mudou para CANCELADA agora
                era_cancelada = str(nota_central.status_sefaz or "").upper() == "CANCELADA"
                agora_cancelada = str(nota.status_sefaz or "").upper() == "CANCELADA"

                if agora_cancelada and not era_cancelada:
                    itens_est = s_local.exec(select(NfeItem).where(NfeItem.nfe_id == nota.id)).all()
                    for it in itens_est:
                        prod_central = s_central.get(Produto, it.produto_id)
                        if prod_central:
                            fator = Decimal(str(prod_central.fator_conversao or "1"))
                            qtd_estornar = Decimal(str(it.qcom)) * fator
                            cprod_base = prod_central.cprod.replace("-CX", "").replace("-CD", "")
                            prod_estoque = s_central.exec(select(Produto).where(Produto.cprod == cprod_base)).first() or prod_central
                            prod_estoque.estoque_atual = Decimal(str(prod_estoque.estoque_atual or "0")) + qtd_estornar
                            prod_estoque.atualizado_em = agora_iso()
                            s_central.add(prod_estoque)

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

        # 3. Sincroniza Turnos de Caixa (Aberturas e Fechamentos pendentes)
        caixas_pendentes = s_local.exec(select(Caixa).where(Caixa.sincronizado == 0).limit(30)).all()
        for cx in caixas_pendentes:
            with s_central.no_autoflush:
                cx_central = s_central.exec(
                    select(Caixa).where(
                        Caixa.numero_caixa == cx.numero_caixa,
                        Caixa.data_abertura == cx.data_abertura
                    )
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

        # 4. Sincroniza Recebimentos da Caderneta (Quitações/Baixas pendentes)
        rec_pendentes = s_local.exec(
            select(RecebimentoCaderneta).where(RecebimentoCaderneta.sincronizado == 0).limit(50)
        ).all()
        for rec in rec_pendentes:
            with s_central.no_autoflush:
                rec_central = s_central.exec(
                    select(RecebimentoCaderneta).where(
                        RecebimentoCaderneta.cliente_doc == rec.cliente_doc,
                        RecebimentoCaderneta.data_recebimento == rec.data_recebimento,
                        RecebimentoCaderneta.valor_recebido == rec.valor_recebido,
                    )
                ).first()

            if not rec_central:
                dados_rec = rec.model_dump(exclude={"id", "sincronizado"})
                s_central.add(RecebimentoCaderneta(**dados_rec, sincronizado=1))

            rec.sincronizado = 1
            s_local.add(rec)

        s_central.commit()
        s_local.commit()
