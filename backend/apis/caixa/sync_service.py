from decimal import Decimal
from sqlmodel import Session, select

from backend.apis.mysql.orm.database_unificado import engine_mysql, engine_sqlite, mysql_online
from backend.models.ordem_servico_models import OrdemServico,OrdemServicoItem,ParametroNfseMunicipio
from backend.models.model_unificado import (
    Caixa,
    Destinatario,
    Emitente,
    Nfe,
    NfeItem,
    NfeItemImposto,
    NfeNumeracao,
    NfePagamento,
    ParDigital,
    Produto,
    RecebimentoCaderneta,
    Sangria,
    Suprimento,
    agora_iso,
)
from backend.service.sync_entradas_service import SyncEntradasService

def baixar_atualizacoes_do_mysql() -> int:
    """
    Baixa produtos novos ou alterados do MySQL Central para o SQLite local do caixa.
    Retorna a quantidade de produtos atualizados localmente.
    """
    if not mysql_online():
        return 0

    atualizados = 0
    with Session(engine_sqlite) as s_local, Session(engine_mysql) as s_central:
        # Descobre a data da última atualização de produto no SQLite local
        ultimo_local = s_local.exec(
            select(Produto.atualizado_em).order_by(Produto.atualizado_em.desc()).limit(1)
        ).first()

        stmt = select(Produto)
        if ultimo_local:
            stmt = stmt.where(Produto.atualizado_em > ultimo_local)

        novos_ou_alterados = s_central.exec(stmt.limit(500)).all()
        if not novos_ou_alterados:
            return 0

        for prod_my in novos_ou_alterados:
            prod_sq = s_local.get(Produto, prod_my.id) or s_local.exec(
                select(Produto).where(Produto.cprod == prod_my.cprod)
            ).first()

            dados = prod_my.model_dump(exclude={"id"})
            if prod_sq:
                for k, v in dados.items():
                    setattr(prod_sq, k, v)
                s_local.add(prod_sq)
            else:
                s_local.add(Produto(id=prod_my.id, **dados))
            atualizados += 1

        s_local.commit()

    if atualizados > 0:
        print(f"[SYNC-PULL] {atualizados} produto(s) atualizado(s) a partir do MySQL Central.")
    return atualizados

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
    """Sobe vendas/caixa/pardigital do SQLite para o MySQL e sincroniza entradas."""
    if not mysql_online():
        return

    RecebimentoCaderneta.__table__.create(engine_sqlite, checkfirst=True)
    RecebimentoCaderneta.__table__.create(engine_mysql, checkfirst=True)

    with Session(engine_sqlite) as s_local, Session(engine_mysql) as s_central:
        # 0. Sincroniza Emitente e ParDigital (Upload pendente e Download para caixas novos)
        for par_sq in s_local.exec(select(ParDigital).where(ParDigital.sincronizado == 0)).all():
            emit_sq = s_local.get(Emitente, par_sq.emitente_id)
            emit_my = None
            if emit_sq:
                with s_central.no_autoflush:
                    emit_my = s_central.get(Emitente, emit_sq.id) or s_central.exec(
                        select(Emitente).where(Emitente.cnpj == emit_sq.cnpj)
                    ).first()
                if not emit_my:
                    emit_my = Emitente(**emit_sq.model_dump())
                    s_central.add(emit_my)
                    s_central.flush()

            target_emit_id = emit_my.id if emit_my else par_sq.emitente_id
            with s_central.no_autoflush:
                par_my = s_central.exec(
                    select(ParDigital).where(ParDigital.emitente_id == target_emit_id)
                ).first()
            dados_par = par_sq.model_dump(exclude={"id", "emitente_id", "sincronizado"})

            if par_my:
                for k, v in dados_par.items():
                    setattr(par_my, k, v)
                par_my.sincronizado = 1
                s_central.add(par_my)
            else:
                s_central.add(ParDigital(emitente_id=target_emit_id, sincronizado=1, **dados_par))

            par_sq.sincronizado = 1
            s_local.add(par_sq)

        if not s_local.exec(select(ParDigital)).first():
            par_central = s_central.exec(select(ParDigital)).first()
            emit_local = s_local.exec(select(Emitente)).first()
            if par_central and emit_local:
                dados_down = par_central.model_dump(exclude={"id", "emitente_id", "sincronizado"})
                s_local.add(ParDigital(emitente_id=emit_local.id, sincronizado=1, **dados_down))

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
        # 2.1 Sincroniza maior numeração (ultimo_nnf) com o MySQL central
        for num_sq in s_local.exec(select(NfeNumeracao)).all():
            with s_central.no_autoflush:
                num_my = s_central.exec(
                    select(NfeNumeracao).where(
                        NfeNumeracao.emitente_id == num_sq.emitente_id,
                        NfeNumeracao.terminal_id == num_sq.terminal_id,
                        NfeNumeracao.modelo == num_sq.modelo,
                        NfeNumeracao.serie == num_sq.serie,
                        NfeNumeracao.tpamb == num_sq.tpamb,
                    )
                ).first()
            if not num_my:
                s_central.add(NfeNumeracao(**num_sq.model_dump()))
            else:
                maior_nnf = max(int(num_sq.ultimo_nnf or 0), int(num_my.ultimo_nnf or 0))
                if int(num_my.ultimo_nnf or 0) < maior_nnf:
                    num_my.ultimo_nnf = maior_nnf
                    num_my.atualizado_em = agora_iso()
                    s_central.add(num_my)
                if int(num_sq.ultimo_nnf or 0) < maior_nnf:
                    num_sq.ultimo_nnf = maior_nnf
                    num_sq.atualizado_em = agora_iso()
                    s_local.add(num_sq)

        # 3. Turnos de Caixa (sem colisão de ID inteiro entre terminais)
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

        # 3.1 Sangrias e Suprimentos pendentes (sem colisão de ID inteiro)
        for san in s_local.exec(select(Sangria).where(Sangria.sincronizado == 0).limit(50)).all():
            s_central.add(Sangria(**san.model_dump(exclude={"id", "sincronizado"}), sincronizado=1))
            san.sincronizado = 1
            s_local.add(san)

        for sup in s_local.exec(select(Suprimento).where(Suprimento.sincronizado == 0).limit(50)).all():
            s_central.add(Suprimento(**sup.model_dump(exclude={"id", "sincronizado"}), sincronizado=1))
            sup.sincronizado = 1
            s_local.add(sup)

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
