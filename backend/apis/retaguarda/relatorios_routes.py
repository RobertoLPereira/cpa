from datetime import date, datetime
from decimal import Decimal
from typing import Optional
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import text
from sqlmodel import Session, select

from backend.apis.mysql.orm.database_unificado import get_session
from backend.models.model_unificado import Nfe, Sangria, Suprimento
from backend.apis.caixa.sync_service import sincronizar_contingencia_para_mysql

router = APIRouter()

class BaixarCadernetaContadorInput(BaseModel):
    data_inicio: str
    data_fim: str
    cliente_doc: Optional[str] = None
    numero_nfe_contador: Optional[str] = None

@router.get("/retaguarda/movimento-periodo")
def relatorio_movimento_periodo(
    data_inicio: str,
    data_fim: str,
    serie: Optional[str] = None,
    status_filtro: str = "VALIDAS",
    session: Session = Depends(get_session)
):
    where_base = """
        WHERE SUBSTR(n.dhemi, 1, 10) >= :data_inicio
          AND SUBSTR(n.dhemi, 1, 10) <= :data_fim
          AND (:serie IS NULL OR :serie = '' OR n.serie = :serie)
    """
    if status_filtro == "VALIDAS":
        where_base += " AND UPPER(n.status_sefaz) NOT IN ('CANCELADA', 'REJEITADA', 'DENEGADA') AND COALESCE(n.cstat, '100') NOT IN ('101', '135', '151', '301', '302')"
    elif status_filtro == "AUTORIZADAS":
        where_base += " AND (UPPER(n.status_sefaz) = 'AUTORIZADA' OR n.cstat = '100')"
    elif status_filtro == "CANCELADAS":
        where_base += " AND (UPPER(n.status_sefaz) = 'CANCELADA' OR n.cstat IN ('101', '135'))"

    sql_notas = f"""
        SELECT
            n.id, n.nnf, n.serie, n.modelo, n.dhemi,
            n.vprod, n.vdesc, n.vnf, n.vbcibscbs, n.vibs, n.vcbs,
            n.status_sefaz, n.cstat, n.nprot,
            COALESCE(d.xnome, 'CONSUMIDOR FINAL') AS cliente_nome,
            COALESCE(d.cnpj_cpf, '') AS cliente_doc
        FROM nfe n
        LEFT JOIN destinatario d ON d.id = n.destinatario_id
        {where_base}
        ORDER BY n.dhemi DESC, n.nnf DESC
    """
    rows_notas = session.exec(
        text(sql_notas),
        params={"data_inicio": data_inicio, "data_fim": data_fim, "serie": serie}
    ).all()

    sql_pgtos = f"""
        SELECT
            p.tpag,
            COALESCE(SUM(p.vpag - COALESCE(p.vtroco, 0)), 0) AS total_liquido,
            COUNT(DISTINCT n.id) AS qtd_docs
        FROM nfe_pagamento p
        INNER JOIN nfe n ON n.id = p.nfe_id
        {where_base}
        GROUP BY p.tpag
        ORDER BY p.tpag ASC
    """
    rows_pgtos = session.exec(
        text(sql_pgtos),
        params={"data_inicio": data_inicio, "data_fim": data_fim, "serie": serie}
    ).all()

    mapa_tpag = {
        "01": "Dinheiro", "02": "Cheque", "03": "Cartão de Crédito",
        "04": "Cartão de Débito", "05": "Caderneta / Fiado", "17": "PIX", "99": "Outros"
    }

    notas = []
    tot_bruto = tot_desc = tot_liquido = tot_ibs = tot_cbs = 0.0

    for r in rows_notas:
        v_prod = float(r.vprod or 0)
        v_desc = float(r.vdesc or 0)
        v_nf = float(r.vnf or 0)
        v_ibs = float(r.vibs or 0)
        v_cbs = float(r.vcbs or 0)

        tot_bruto += v_prod
        tot_desc += v_desc
        tot_liquido += v_nf
        tot_ibs += v_ibs
        tot_cbs += v_cbs

        notas.append({
            "id": r.id, "nnf": r.nnf, "serie": r.serie, "modelo": r.modelo,
            "dhemi": r.dhemi, "cliente_nome": r.cliente_nome, "cliente_doc": r.cliente_doc,
            "vprod": round(v_prod, 2), "vdesc": round(v_desc, 2), "vnf": round(v_nf, 2),
            "vibs": round(v_ibs, 2), "vcbs": round(v_cbs, 2),
            "status_sefaz": r.status_sefaz, "nprot": r.nprot or ""
        })

    por_pagamento = [
        {
            "tpag": str(p.tpag).zfill(2),
            "descricao": mapa_tpag.get(str(p.tpag).zfill(2), f"Modalidade {p.tpag}"),
            "qtd_docs": int(p.qtd_docs or 0),
            "total": round(float(p.total_liquido or 0), 2)
        }
        for p in rows_pgtos
    ]

    return {
        "periodo": {"inicio": data_inicio, "fim": data_fim},
        "resumo": {
            "qtd_documentos": len(notas),
            "total_bruto": round(tot_bruto, 2),
            "total_descontos": round(tot_desc, 2),
            "total_liquido": round(tot_liquido, 2),
            "total_ibs": round(tot_ibs, 2),
            "total_cbs": round(tot_cbs, 2)
        },
        "por_pagamento": por_pagamento,
        "notas": notas
    }
@router.get("/retaguarda/posicao-caixas")
def listar_posicao_caixas(
    data_filtro: Optional[str] = None,
    status_filtro: str = "TODOS",
    session: Session = Depends(get_session)
):
    data_ref = data_filtro or date.today().isoformat()

    sql = """
        SELECT
            c.id, c.pdv_id, c.numero_caixa, c.usuario_id,
            COALESCE(u.usua_nome, 'OPERADOR') AS operador_nome,
            c.data_abertura, c.data_fechamento,
            c.valor_abertura, c.valor_fechamento,
            c.valor_sangria, c.valor_suprimento,
            c.diferenca, c.status, c.observacao
        FROM caixa c
        LEFT JOIN usuarios u ON u.id_usuario = c.usuario_id
        WHERE DATE(c.data_abertura) = :data_ref
    """
    if status_filtro in ("ABERTO", "FECHADO"):
        sql += " AND UPPER(c.status) = :status_filtro"
    sql += " ORDER BY c.status ASC, c.numero_caixa ASC, c.id DESC"

    rows = session.exec(text(sql), params={"data_ref": data_ref, "status_filtro": status_filtro}).all()

    lista = []
    tot_abertura = tot_vendas_geral = tot_suprimentos = tot_sangrias = tot_diferenca = Decimal("0.00")

    for r in rows:
        terminal_str = f"CAIXA-{int(r.numero_caixa):02d}"
        dt_ab = r.data_abertura if isinstance(r.data_abertura, datetime) else datetime.fromisoformat(str(r.data_abertura))
        dt_fech = None
        if r.data_fechamento:
            dt_fech = r.data_fechamento if isinstance(r.data_fechamento, datetime) else datetime.fromisoformat(str(r.data_fechamento))

        if str(r.status).upper() == "ABERTO":
            sup_rows = session.exec(select(Suprimento).where(Suprimento.terminal_id == terminal_str, Suprimento.data_suprimento >= dt_ab)).all()
            v_sup = sum((Decimal(str(s.valor or 0)) for s in sup_rows), Decimal("0.00"))
            san_rows = session.exec(select(Sangria).where(Sangria.terminal_id == terminal_str, Sangria.data_sangria >= dt_ab)).all()
            v_san = sum((Decimal(str(s.valor or 0)) for s in san_rows), Decimal("0.00"))
        else:
            v_sup = Decimal(str(r.valor_suprimento or 0))
            v_san = Decimal(str(r.valor_sangria or 0))

        sql_v = """
            SELECT COALESCE(SUM(p.vpag - COALESCE(p.vtroco, 0)), 0) AS total_v
            FROM nfe_pagamento p
            INNER JOIN nfe n ON n.id = p.nfe_id
            WHERE n.dhemi >= :dt_ab
              AND (:dt_fech IS NULL OR n.dhemi <= :dt_fech)
              AND UPPER(n.status_sefaz) NOT IN ('CANCELADA', 'REJEITADA', 'DENEGADA')
              AND COALESCE(n.cstat, '100') NOT IN ('101', '135', '151', '301', '302')
        """
        v_row = session.exec(text(sql_v), params={"dt_ab": dt_ab.isoformat(), "dt_fech": dt_fech.isoformat() if dt_fech else None}).first()
        v_vendas = Decimal(str(v_row.total_v or "0.00"))

        v_ab = Decimal(str(r.valor_abertura or 0))
        v_esperado = (v_ab + v_vendas + v_sup - v_san).quantize(Decimal("0.01"))
        v_fech = Decimal(str(r.valor_fechamento)) if r.valor_fechamento is not None else None
        v_dif = Decimal(str(r.diferenca)) if r.diferenca is not None else None

        tot_abertura += v_ab
        tot_vendas_geral += v_vendas
        tot_suprimentos += v_sup
        tot_sangrias += v_san
        if v_dif is not None:
            tot_diferenca += v_dif

        lista.append({
            "id": r.id, "numero_caixa": int(r.numero_caixa), "operador": r.operador_nome,
            "data_abertura": dt_ab.strftime("%d/%m/%Y %H:%M"),
            "data_fechamento": dt_fech.strftime("%d/%m/%Y %H:%M") if dt_fech else "-",
            "valor_abertura": float(v_ab), "valor_vendas": float(v_vendas),
            "valor_suprimento": float(v_sup), "valor_sangria": float(v_san),
            "valor_esperado": float(v_esperado),
            "valor_fechamento": float(v_fech) if v_fech is not None else None,
            "diferenca": float(v_dif) if v_dif is not None else None,
            "status": str(r.status).upper(), "observacao": r.observacao or ""
        })

    return {
        "data_consulta": data_ref,
        "resumo": {
            "total_abertura": float(tot_abertura), "total_vendas": float(tot_vendas_geral),
            "total_suprimentos": float(tot_suprimentos), "total_sangrias": float(tot_sangrias),
            "total_diferenca": float(tot_diferenca)
        },
        "caixas": lista
    }
@router.get("/retaguarda/caderneta-contador")
def relatorio_caderneta_contador(
    data_inicio: str,
    data_fim: str,
    cliente_doc: Optional[str] = None,
    session: Session = Depends(get_session)
):
    sql = """
        SELECT
            d.id AS cliente_id, d.cnpj_cpf AS cliente_doc, d.xnome AS cliente_nome,
            d.xlgr, d.nro, d.xbairro, d.cmun, d.xmun, d.uf, d.cep, d.indiedest, d.ie,
            i.cprod, i.cean, i.xprod, i.ncm, i.cest, i.cfop, i.ucom,
            SUM(i.qcom) AS qtd_total, AVG(i.vuncom) AS valor_unit_medio, SUM(i.vprod) AS valor_total_item,
            imp.icms_orig, imp.icms_cst, SUM(imp.icms_vbc) AS icms_vbc, imp.icms_picms, SUM(imp.icms_vicms) AS icms_vicms,
            imp.pis_cst, SUM(imp.pis_vbc) AS pis_vbc, imp.pis_ppis, SUM(imp.pis_vpis) AS pis_vpis,
            imp.cofins_cst, SUM(imp.cofins_vbc) AS cofins_vbc, imp.cofins_pcofins, SUM(imp.cofins_vcofins) AS cofins_vcofins,
            imp.ibscbs_cst, imp.ibscbs_cclasstrib, imp.ibscbs_pred,
            SUM(imp.ibscbs_vbc) AS ibscbs_vbc, SUM(imp.ibs_vibsuf) AS ibs_vibsuf,
            SUM(imp.ibs_vibsmun) AS ibs_vibsmun, SUM(imp.ibs_vibs) AS ibs_vibs, SUM(imp.cbs_vcbs) AS cbs_vcbs
        FROM nfe n
        INNER JOIN destinatario d ON d.id = n.destinatario_id
        INNER JOIN nfe_item i ON i.nfe_id = n.id
        LEFT JOIN nfe_item_imposto imp ON imp.nfe_item_id = i.id
        WHERE UPPER(n.status_sefaz) = 'CADERNETA'
          AND SUBSTR(n.dhemi, 1, 10) >= :data_inicio
          AND SUBSTR(n.dhemi, 1, 10) <= :data_fim
          AND (:cliente_doc IS NULL OR :cliente_doc = '' OR d.cnpj_cpf = :cliente_doc)
        GROUP BY
            d.id, d.cnpj_cpf, d.xnome, d.xlgr, d.nro, d.xbairro, d.cmun, d.xmun, d.uf, d.cep, d.indiedest, d.ie,
            i.cprod, i.cean, i.xprod, i.ncm, i.cest, i.cfop, i.ucom,
            imp.icms_orig, imp.icms_cst, imp.icms_picms, imp.pis_cst, imp.pis_ppis,
            imp.cofins_cst, imp.cofins_pcofins, imp.ibscbs_cst, imp.ibscbs_cclasstrib, imp.ibscbs_pred
        ORDER BY d.xnome ASC, i.xprod ASC
    """
    rows = session.exec(text(sql), params={"data_inicio": data_inicio, "data_fim": data_fim, "cliente_doc": cliente_doc}).all()

    clientes_map = {}
    for r in rows:
        doc = r.cliente_doc
        if doc not in clientes_map:
            clientes_map[doc] = {
                "cliente_doc": doc,
                "cliente_nome": r.cliente_nome,
                "endereco": f"{r.xlgr or ''}, {r.nro or ''} - {r.xbairro or ''} - {r.xmun or ''}/{r.uf or ''}".strip(" ,-/"),
                "total_cliente": 0.0, "total_ibs": 0.0, "total_cbs": 0.0, "itens": []
            }
        v_item = float(r.valor_total_item or 0)
        v_ibs = float(r.ibs_vibs or 0)
        v_cbs = float(r.cbs_vcbs or 0)

        clientes_map[doc]["total_cliente"] = round(clientes_map[doc]["total_cliente"] + v_item, 2)
        clientes_map[doc]["total_ibs"] = round(clientes_map[doc]["total_ibs"] + v_ibs, 2)
        clientes_map[doc]["total_cbs"] = round(clientes_map[doc]["total_cbs"] + v_cbs, 2)

        clientes_map[doc]["itens"].append({
            "cprod": r.cprod, "cean": r.cean or "", "xprod": r.xprod,
            "ncm": r.ncm, "cest": r.cest or "", "cfop": r.cfop, "ucom": r.ucom,
            "qtd_total": float(r.qtd_total or 0),
            "valor_unit_medio": round(float(r.valor_unit_medio or 0), 4),
            "valor_total": round(v_item, 2),
            "icms_cst": r.icms_cst, "icms_valor": round(float(r.icms_vicms or 0), 2),
            "pis_valor": round(float(r.pis_vpis or 0), 2),
            "cofins_valor": round(float(r.cofins_vcofins or 0), 2),
            "ibscbs_cst": r.ibscbs_cst, "ibscbs_cclasstrib": r.ibscbs_cclasstrib,
            "ibscbs_vbc": round(float(r.ibscbs_vbc or 0), 2),
            "vibs": round(v_ibs, 2), "vcbs": round(v_cbs, 2)
        })

    return {
        "periodo": {"inicio": data_inicio, "fim": data_fim},
        "total_clientes": len(clientes_map),
        "total_geral": round(sum(c["total_cliente"] for c in clientes_map.values()), 2),
        "clientes": list(clientes_map.values())
    }

@router.post("/retaguarda/caderneta-contador/baixar")
def marcar_caderneta_como_faturada(
    dados: BaixarCadernetaContadorInput,
    background_tasks: BackgroundTasks,
    session: Session = Depends(get_session)
):
    sql_busca = """
        SELECT n.id FROM nfe n
        INNER JOIN destinatario d ON d.id = n.destinatario_id
        WHERE UPPER(n.status_sefaz) = 'CADERNETA'
          AND SUBSTR(n.dhemi, 1, 10) >= :data_inicio
          AND SUBSTR(n.dhemi, 1, 10) <= :data_fim
          AND (:cliente_doc IS NULL OR :cliente_doc = '' OR d.cnpj_cpf = :cliente_doc)
    """
    rows = session.exec(text(sql_busca), params={"data_inicio": dados.data_inicio, "data_fim": dados.data_fim, "cliente_doc": dados.cliente_doc}).all()

    if not rows:
        raise HTTPException(status_code=400, detail="Nenhum registro pendente na caderneta encontrado para baixar.")

    obs_nfe = f"Faturado pelo contador (NF-e {dados.numero_nfe_contador})" if dados.numero_nfe_contador else "Faturado mensalmente pelo contador"
    ids_baixados = [r.id for r in rows]

    for nid in ids_baixados:
        nota = session.get(Nfe, nid)
        if nota:
            nota.status_sefaz = "CADERNETA_FATURADA"
            nota.xmotivo = obs_nfe[:255]
            nota.sincronizado = 0
            session.add(nota)

    session.commit()
    background_tasks.add_task(sincronizar_contingencia_para_mysql)

    return {"mensagem": f"{len(ids_baixados)} venda(s) da caderneta marcada(s) como FATURADA!", "total_baixado": len(ids_baixados)}
