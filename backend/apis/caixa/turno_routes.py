from datetime import date, datetime
from decimal import Decimal
from typing import Optional
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlalchemy import text
from sqlmodel import Session, select

from backend.apis.mysql.orm.database_unificado import get_session
from backend.models.model_unificado import (
    AbrirCaixaInput,
    Caixa,
    CaixaAdminCreateInput,
    CaixaAdminUpdateInput,
    FecharCaixaCegoInput,
    MovCaixaPayload,
    Sangria,
    Suprimento,
)
from backend.apis.caixa.sync_service import sincronizar_contingencia_para_mysql

router = APIRouter()

@router.post("/suprimento")
def registrar_suprimento(payload: MovCaixaPayload, session: Session = Depends(get_session)):
    if payload.valor <= 0:
        raise HTTPException(status_code=400, detail="O valor do suprimento deve ser maior que zero.")
    novo = Suprimento(
        terminal_id=payload.terminal_id,
        operador=payload.operador,
        gerente_autorizador=payload.gerente_autorizador,
        valor=payload.valor,
    )
    session.add(novo)
    session.commit()
    session.refresh(novo)
    return {"mensagem": "Suprimento registrado com sucesso.", "id": novo.id}

@router.post("/sangria")
def registrar_sangria(payload: MovCaixaPayload, session: Session = Depends(get_session)):
    if payload.valor <= 0:
        raise HTTPException(status_code=400, detail="O valor da sangria deve ser maior que zero.")
    nova = Sangria(
        terminal_id=payload.terminal_id,
        operador=payload.operador,
        gerente_autorizador=payload.gerente_autorizador,
        valor=payload.valor,
    )
    session.add(nova)
    session.commit()
    session.refresh(nova)
    return {"mensagem": "Sangria registrada com sucesso.", "id": nova.id}

@router.get("/leitura-x")
def emitir_leitura_x(
    terminal_id: str = "CAIXA-01",
    serie: Optional[str] = None,
    session: Session = Depends(get_session),
):
    hoje_str = date.today().isoformat()

    sup_rows = session.exec(select(Suprimento).where(Suprimento.terminal_id == terminal_id)).all()
    total_suprimentos = sum(
        (Decimal(str(s.valor)) for s in sup_rows if s.data_suprimento.date().isoformat() == hoje_str),
        Decimal("0.00"),
    )

    san_rows = session.exec(select(Sangria).where(Sangria.terminal_id == terminal_id)).all()
    total_sangrias = sum(
        (Decimal(str(s.valor)) for s in san_rows if s.data_sangria.date().isoformat() == hoje_str),
        Decimal("0.00"),
    )

    sql_pgto = """
        SELECT p.tpag, COALESCE(SUM(p.vpag - COALESCE(p.vtroco, 0)), 0) AS total_liquido
        FROM nfe_pagamento p
        INNER JOIN nfe n ON n.id = p.nfe_id
        WHERE SUBSTR(n.dhemi, 1, 10) = :hoje
          AND (:serie IS NULL OR :serie = '' OR n.serie = :serie)
          AND UPPER(n.status_sefaz) NOT IN ('CANCELADA', 'REJEITADA', 'DENEGADA')
          AND COALESCE(n.cstat, '100') NOT IN ('101', '135', '151', '301', '302')
        GROUP BY p.tpag
    """
    pgto_rows = session.exec(text(sql_pgto), params={"hoje": hoje_str, "serie": serie}).all()
    vendas_por_forma = {str(r.tpag).zfill(2): float(r.total_liquido or 0) for r in pgto_rows}
    total_vendas = sum(vendas_por_forma.values())

    sql_qtd = """
        SELECT COUNT(*) AS qtd FROM nfe
        WHERE SUBSTR(dhemi, 1, 10) = :hoje
          AND (:serie IS NULL OR :serie = '' OR serie = :serie)
          AND UPPER(status_sefaz) NOT IN ('CANCELADA', 'REJEITADA', 'DENEGADA')
          AND COALESCE(cstat, '100') NOT IN ('101', '135', '151', '301', '302')
    """
    qtd_notas = session.exec(text(sql_qtd), params={"hoje": hoje_str, "serie": serie}).first()

    return {
        "data_movimento": hoje_str,
        "terminal_id": terminal_id,
        "qtd_notas_emitidas": int(qtd_notas.qtd if qtd_notas else 0),
        "total_suprimentos": float(total_suprimentos),
        "total_sangrias": float(total_sangrias),
        "vendas_por_forma": vendas_por_forma,
        "total_vendas": float(total_vendas),
        "saldo_gaveta_dinheiro": float(
            Decimal(str(vendas_por_forma.get("01", 0))) + total_suprimentos - total_sangrias
        ),
    }

@router.get("/turno/status/{numero_caixa}")
def obter_status_turno_caixa(numero_caixa: int, session: Session = Depends(get_session)):
    turno_aberto = session.exec(
        select(Caixa)
        .where(Caixa.numero_caixa == numero_caixa, Caixa.status == "ABERTO")
        .order_by(Caixa.id.desc())
    ).first()
    if not turno_aberto:
        return {"aberto": False, "turno": None}
    return {
        "aberto": True,
        "turno": {
            "id": turno_aberto.id,
            "numero_caixa": turno_aberto.numero_caixa,
            "usuario_id": turno_aberto.usuario_id,
            "data_abertura": turno_aberto.data_abertura.strftime("%d/%m/%Y %H:%M"),
            "valor_abertura": float(turno_aberto.valor_abertura or 0),
            "observacao": turno_aberto.observacao,
        },
    }

@router.post("/turno/abrir")
def abrir_turno_caixa(
    dados: AbrirCaixaInput,
    background_tasks: BackgroundTasks,
    session: Session = Depends(get_session),
):
    try:
        ja_aberto = session.exec(
            select(Caixa).where(Caixa.numero_caixa == dados.numero_caixa, Caixa.status == "ABERTO")
        ).first()
        if ja_aberto:
            raise HTTPException(
                status_code=400,
                detail=f"O Caixa {dados.numero_caixa:02d} já está ABERTO desde {ja_aberto.data_abertura.strftime('%d/%m/%Y %H:%M')}.",
            )

        novo_turno = Caixa(
            pdv_id=dados.pdv_id or dados.numero_caixa,
            numero_caixa=dados.numero_caixa,
            usuario_id=dados.usuario_id,
            data_abertura=datetime.now(),
            valor_abertura=dados.valor_abertura,
            valor_sangria=Decimal("0.00"),
            valor_suprimento=Decimal("0.00"),
            status="ABERTO",
            observacao=f"Abertura por {dados.operador_nome}".strip()[:255],
            sincronizado=0,
        )
        session.add(novo_turno)
        session.commit()
        session.refresh(novo_turno)
        background_tasks.add_task(sincronizar_contingencia_para_mysql)

        return {
            "mensagem": f"Caixa {dados.numero_caixa:02d} aberto com sucesso! Fundo de troco: R$ {float(dados.valor_abertura):.2f}",
            "turno_id": novo_turno.id,
            "status": "ABERTO",
        }
    except HTTPException:
        raise
    except Exception as e:
        session.rollback()
        raise HTTPException(status_code=500, detail=f"Erro ao abrir caixa no banco: {str(e)}")
@router.post("/turno/fechar-cego")
def fechar_turno_caixa_cego(
    dados: FecharCaixaCegoInput,
    background_tasks: BackgroundTasks,
    session: Session = Depends(get_session),
):
    turno = session.exec(
        select(Caixa)
        .where(Caixa.numero_caixa == dados.numero_caixa, Caixa.status == "ABERTO")
        .order_by(Caixa.id.desc())
    ).first()
    if not turno:
        raise HTTPException(
            status_code=400,
            detail=f"Não existe turno ABERTO para o Caixa {dados.numero_caixa:02d}.",
        )

    dt_abertura = turno.data_abertura
    dt_fechamento = datetime.now()
    terminal_str = f"CAIXA-{dados.numero_caixa:02d}"

    sup_rows = session.exec(
        select(Suprimento).where(
            Suprimento.terminal_id == terminal_str,
            Suprimento.data_suprimento >= dt_abertura,
        )
    ).all()
    total_suprimentos = sum((Decimal(str(s.valor or 0)) for s in sup_rows), Decimal("0.00"))

    san_rows = session.exec(
        select(Sangria).where(
            Sangria.terminal_id == terminal_str,
            Sangria.data_sangria >= dt_abertura,
        )
    ).all()
    total_sangrias = sum((Decimal(str(s.valor or 0)) for s in san_rows), Decimal("0.00"))

    sql_vendas = """
        SELECT COALESCE(SUM(p.vpag - COALESCE(p.vtroco, 0)), 0) AS total_liquido
        FROM nfe_pagamento p
        INNER JOIN nfe n ON n.id = p.nfe_id
        WHERE n.dhemi >= :dt_abertura
          AND (:serie IS NULL OR :serie = '' OR n.serie = :serie)
          AND UPPER(n.status_sefaz) NOT IN ('CANCELADA', 'REJEITADA', 'DENEGADA')
          AND COALESCE(n.cstat, '100') NOT IN ('101', '135', '151', '301', '302')
    """
    venda_row = session.exec(
        text(sql_vendas),
        params={"dt_abertura": dt_abertura.isoformat(), "serie": dados.serie},
    ).first()
    total_vendas_sistema = Decimal(str(venda_row.total_liquido or "0.00"))

    total_informado = (
        dados.valor_dinheiro
        + dados.valor_fiado
        + dados.valor_maquininha
        + dados.valor_cheque
        + dados.valor_pix
        + dados.valor_outros
    ).quantize(Decimal("0.01"))

    valor_abertura = Decimal(str(turno.valor_abertura or 0))
    total_esperado = (
        valor_abertura + total_vendas_sistema + total_suprimentos - total_sangrias
    ).quantize(Decimal("0.01"))
    diferenca = (total_informado - total_esperado).quantize(Decimal("0.01"))

    detalhe_cego = (
        f"Fech.Cego({dados.operador_nome}) | Din:{dados.valor_dinheiro:.2f} "
        f"Fiado:{dados.valor_fiado:.2f} Maq:{dados.valor_maquininha:.2f} "
        f"Chq:{dados.valor_cheque:.2f} PIX:{dados.valor_pix:.2f} Out:{dados.valor_outros:.2f}"
    )
    if dados.observacao_extra:
        detalhe_cego += f" | Obs: {dados.observacao_extra}"

    turno.data_fechamento = dt_fechamento
    turno.valor_fechamento = total_informado
    turno.valor_suprimento = total_suprimentos
    turno.valor_sangria = total_sangrias
    turno.diferenca = diferenca
    turno.status = "FECHADO"
    turno.observacao = detalhe_cego[:255]
    turno.sincronizado = 0

    session.add(turno)
    session.commit()
    session.refresh(turno)
    background_tasks.add_task(sincronizar_contingencia_para_mysql)

    return {
        "mensagem": f"Caixa {dados.numero_caixa:02d} fechado com sucesso!",
        "turno_id": turno.id,
        "numero_caixa": dados.numero_caixa,
        "operador": dados.operador_nome,
        "data_abertura": dt_abertura.strftime("%d/%m/%Y %H:%M:%S"),
        "data_fechamento": dt_fechamento.strftime("%d/%m/%Y %H:%M:%S"),
        "valor_abertura": float(valor_abertura),
        "valor_suprimento": float(total_suprimentos),
        "valor_sangria": float(total_sangrias),
        "total_vendas_sistema": float(total_vendas_sistema),
        "total_informado": float(total_informado),
        "total_esperado": float(total_esperado),
        "diferenca": float(diferenca),
        "detalhe_cego": {
            "dinheiro": float(dados.valor_dinheiro),
            "fiado": float(dados.valor_fiado),
            "maquininha": float(dados.valor_maquininha),
            "cheque": float(dados.valor_cheque),
            "pix": float(dados.valor_pix),
            "outros": float(dados.valor_outros),
        },
    }

# CRUD Administrativo da Tabela Caixa
@router.get("/crud")
def listar_caixas_crud(
    data_inicio: Optional[str] = None,
    data_fim: Optional[str] = None,
    numero_caixa: Optional[int] = None,
    status_filtro: Optional[str] = None,
    session: Session = Depends(get_session),
):
    stmt = select(Caixa)
    if numero_caixa:
        stmt = stmt.where(Caixa.numero_caixa == numero_caixa)
    if status_filtro and status_filtro in ("ABERTO", "FECHADO"):
        stmt = stmt.where(Caixa.status == status_filtro)
    if data_inicio:
        stmt = stmt.where(Caixa.data_abertura >= datetime.fromisoformat(f"{data_inicio}T00:00:00"))
    if data_fim:
        stmt = stmt.where(Caixa.data_abertura <= datetime.fromisoformat(f"{data_fim}T23:59:59"))

    registros = session.exec(stmt.order_by(Caixa.id.desc()).limit(200)).all()
    return {"total": len(registros), "caixas": registros}

@router.post("/crud", status_code=201)
def criar_caixa_crud(dados: CaixaAdminCreateInput, session: Session = Depends(get_session)):
    novo = Caixa(
        pdv_id=dados.pdv_id,
        numero_caixa=dados.numero_caixa,
        usuario_id=dados.usuario_id,
        data_abertura=dados.data_abertura or datetime.now(),
        data_fechamento=dados.data_fechamento,
        valor_abertura=dados.valor_abertura,
        valor_fechamento=dados.valor_fechamento,
        valor_sangria=dados.valor_sangria,
        valor_suprimento=dados.valor_suprimento,
        diferenca=dados.diferenca,
        status=(dados.status or "ABERTO").upper(),
        observacao=(dados.observacao or "")[:255] or None,
        sincronizado=0,
    )
    session.add(novo)
    session.commit()
    session.refresh(novo)
    return {"mensagem": "Registro de caixa criado com sucesso!", "caixa": novo}

@router.put("/crud/{caixa_id}")
def atualizar_caixa_crud(caixa_id: int, dados: CaixaAdminUpdateInput, session: Session = Depends(get_session)):
    reg = session.get(Caixa, caixa_id)
    if not reg:
        raise HTTPException(status_code=404, detail="Registro de caixa não encontrado.")

    for campo, valor in dados.model_dump(exclude_unset=True).items():
        if campo == "status" and valor:
            valor = valor.upper()
        setattr(reg, campo, valor)

    reg.sincronizado = 0
    session.add(reg)
    session.commit()
    session.refresh(reg)
    return {"mensagem": f"Registro de caixa #{caixa_id} atualizado com sucesso!", "caixa": reg}

@router.delete("/crud/{caixa_id}")
def excluir_caixa_crud(caixa_id: int, session: Session = Depends(get_session)):
    reg = session.get(Caixa, caixa_id)
    if not reg:
        raise HTTPException(status_code=404, detail="Registro de caixa não encontrado.")
    if str(reg.status).upper() == "ABERTO":
        raise HTTPException(
            status_code=400,
            detail="Não é permitido excluir um caixa com status ABERTO. Feche o turno primeiro.",
        )

    session.delete(reg)
    session.commit()
    return {"mensagem": f"Registro de caixa #{caixa_id} excluído com sucesso!"}
