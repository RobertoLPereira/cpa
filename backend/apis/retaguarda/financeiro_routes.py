from datetime import datetime
from decimal import Decimal
from typing import Optional
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import text
from sqlmodel import Session

from backend.apis.caixa.sync_service import sincronizar_contingencia_para_mysql
from backend.apis.mysql.orm.database_unificado import get_session,engine_mysql
from backend.models.model_unificado import RecebimentoCaderneta

router = APIRouter(prefix="/retaguarda/caderneta", tags=["Retaguarda - Contas a Receber"])


class RegistrarRecebimentoCadernetaInput(BaseModel):
    cliente_doc: str
    cliente_nome: str
    destinatario_id: Optional[str] = None
    forma_pagamento: str = "01"
    valor_recebido: Decimal
    operador: str = "OPERADOR"
    terminal_id: str = "RETAGUARDA"
    observacao: Optional[str] = None

@router.get("/caderneta-saldos")
def listar_saldos_caderneta(session: Session = Depends(get_session)):
    RecebimentoCaderneta.__table__.create(session.get_bind(), checkfirst=True)

    sql_compras = """
        SELECT
            d.id AS destinatario_id,
            d.cnpj_cpf AS cliente_doc,
            d.xnome AS cliente_nome,
            COALESCE(SUM(p.vpag - COALESCE(p.vtroco, 0)), 0) AS total_comprado,
            MAX(n.dhemi) AS ultima_compra
        FROM nfe n
        INNER JOIN destinatario d ON d.id = n.destinatario_id
        INNER JOIN nfe_pagamento p ON p.nfe_id = n.id
        WHERE p.tpag = '05'
          AND UPPER(n.status_sefaz) NOT IN ('CANCELADA', 'REJEITADA', 'DENEGADA')
        GROUP BY d.id, d.cnpj_cpf, d.xnome
        ORDER BY d.xnome ASC
    """
    compras = session.exec(text(sql_compras)).all()

    sql_pagos = """
        SELECT cliente_doc, COALESCE(SUM(valor_recebido), 0) AS total_pago
        FROM recebimento_caderneta
        GROUP BY cliente_doc
    """
    pagos_map = {r.cliente_doc: float(r.total_pago or 0) for r in session.exec(text(sql_pagos)).all()}

    resultado = []
    for c in compras:
        tot_comp = round(float(c.total_comprado or 0), 2)
        tot_pago = round(pagos_map.get(c.cliente_doc, 0.0), 2)
        saldo = round(max(0.0, tot_comp - tot_pago), 2)
        resultado.append({
            "destinatario_id": c.destinatario_id,
            "cliente_doc": c.cliente_doc,
            "cliente_nome": c.cliente_nome,
            "total_comprado": tot_comp,
            "total_pago": tot_pago,
            "saldo_devedor": saldo,
            "ultima_compra": c.ultima_compra or ""
        })

    return {"clientes": resultado}

@router.post("/caderneta-receber", status_code=201)
def registrar_recebimento_caderneta(
    dados: RegistrarRecebimentoCadernetaInput,
    background_tasks: BackgroundTasks,
    session: Session = Depends(get_session)
):
    RecebimentoCaderneta.__table__.create(session.get_bind(), checkfirst=True)

    if dados.valor_recebido <= Decimal("0.00"):
        raise HTTPException(status_code=400, detail="O valor recebido deve ser maior que zero.")

    doc_limpo = "".join(filter(str.isdigit, dados.cliente_doc))
    eh_mysql = session.get_bind() is engine_mysql

    novo_rec = RecebimentoCaderneta(
        destinatario_id=dados.destinatario_id,
        cliente_doc=doc_limpo,
        cliente_nome=dados.cliente_nome.strip().upper()[:120],
        data_recebimento=datetime.now(),
        forma_pagamento=str(dados.forma_pagamento).zfill(2),
        valor_recebido=dados.valor_recebido,
        operador=dados.operador[:60],
        terminal_id=dados.terminal_id[:30],
        observacao=(dados.observacao or "")[:255] or None,
        sincronizado=1 if eh_mysql else 0
    )
    session.add(novo_rec)
    session.commit()
    session.refresh(novo_rec)

    if not eh_mysql:
        background_tasks.add_task(sincronizar_contingencia_para_mysql)

    return {"mensagem": f"Recebimento de R$ {float(dados.valor_recebido):.2f} registrado com sucesso!", "recibo": novo_rec}


@router.get("/recebimentos-periodo")
def relatorio_recebimentos_periodo(
    data_inicio: str,
    data_fim: str,
    forma_pagamento: Optional[str] = None,
    session: Session = Depends(get_session)
):
    RecebimentoCaderneta.__table__.create(session.get_bind(), checkfirst=True)

    sql = """
        SELECT id, cliente_doc, cliente_nome, data_recebimento, forma_pagamento,
               valor_recebido, operador, terminal_id, observacao
        FROM recebimento_caderneta
        WHERE DATE(data_recebimento) >= :data_inicio
          AND DATE(data_recebimento) <= :data_fim
          AND (:forma IS NULL OR :forma = '' OR :forma = 'TODAS' OR forma_pagamento = :forma)
        ORDER BY data_recebimento DESC, id DESC
    """
    rows = session.exec(
        text(sql),
        params={"data_inicio": data_inicio, "data_fim": data_fim, "forma": forma_pagamento}
    ).all()

    mapa_fp = {"01": "Dinheiro", "02": "Cheque", "03": "Cartão Crédito", "04": "Cartão Débito", "17": "PIX", "99": "Outros"}
    lista = []
    tot_geral = 0.0
    por_forma = {}

    for r in rows:
        val = round(float(r.valor_recebido or 0), 2)
        fp_cod = str(r.forma_pagamento).zfill(2)
        fp_nome = mapa_fp.get(fp_cod, fp_cod)
        tot_geral = round(tot_geral + val, 2)
        por_forma[fp_nome] = round(por_forma.get(fp_nome, 0.0) + val, 2)

        dt_str = str(r.data_recebimento).replace("T", " ")[:19] if isinstance(r.data_recebimento, str) else r.data_recebimento.strftime("%d/%m/%Y %H:%M:%S")
        lista.append({
            "id": r.id,
            "cliente_doc": r.cliente_doc,
            "cliente_nome": r.cliente_nome,
            "data_recebimento": dt_str,
            "forma_codigo": fp_cod,
            "forma_descricao": fp_nome,
            "valor_recebido": val,
            "operador": r.operador,
            "terminal_id": r.terminal_id,
            "observacao": r.observacao or ""
        })

    return {
        "periodo": {"inicio": data_inicio, "fim": data_fim},
        "total_recebido": tot_geral,
        "qtd_recebimentos": len(lista),
        "por_forma": por_forma,
        "recebimentos": lista
    }
