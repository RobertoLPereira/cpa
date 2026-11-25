from decimal import Decimal
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlmodel import Session

from backend.apis.caixa_service import gravar_venda_fiscal, simular_item_cupom
from backend.apis.mysql.orm.database_unificado import (
    engine_mysql,
    engine_sqlite,
    get_session,
    mysql_online,
)
from backend.models.model_unificado import (
    CarrinhoInput,
    FinalizarVendaInput,
    Produto,
    agora_iso,
)
from backend.apis.caixa.sync_service import sincronizar_contingencia_para_mysql

router = APIRouter()

def atualizar_preco_produto_background(produto_uuid: str, novo_preco: Decimal):
    if novo_preco <= Decimal("0.00"):
        return
    for eng in (engine_sqlite, engine_mysql):
        try:
            if eng is engine_mysql and not mysql_online():
                continue
            with Session(eng) as s:
                prod = s.get(Produto, produto_uuid)
                if prod and Decimal(str(prod.vuncom or "0")) <= Decimal("0.00"):
                    prod.vuncom = novo_preco
                    prod.vuntrib = novo_preco
                    prod.atualizado_em = agora_iso()
                    s.add(prod)
                    s.commit()
        except Exception as e:
            print(f"[Background Preco Zerado] Aviso ao atualizar {produto_uuid}: {e}")

@router.post("/calcular-cupom")
def api_simular_cupom(
    carrinho: CarrinhoInput,
    background_tasks: BackgroundTasks,
    session: Session = Depends(get_session),
):
    itens_aprovados = []
    itens_bloqueados = []
    v_prod = Decimal("0.00")
    v_ibs = Decimal("0.00")
    v_cbs = Decimal("0.00")
    ibpt_fed = Decimal("0.00")
    ibpt_est = Decimal("0.00")
    v_bc_ibscbs = Decimal("0.00")

    for item in carrinho.itens_carrinho:
        res = simular_item_cupom(session, item)
        if res["status"] in ("BLOQUEADO", "REJEITADO"):
            itens_bloqueados.append(res)
        else:
            itens_aprovados.append(res)
            v_prod += res["vProd"]
            v_ibs += res["IBSCBS"]["vIBS"]
            v_cbs += res["IBSCBS"]["vCBS"]
            ibpt_fed += res["ibpt"]["vFed"]
            ibpt_est += res["ibpt"]["vEst"]
            v_bc_ibscbs += res["IBSCBS"]["vBC"]

            if res.get("forcou_contingencia") or res.get("preco_incluido_manualmente"):
                background_tasks.add_task(
                    atualizar_preco_produto_background,
                    res["produto_uuid"],
                    res["vUnCom"],
                )

    soma_tributos_novos = any(i.get("somar_ibscbs_vnf") == 1 for i in itens_aprovados)
    vnf_total = (v_prod + v_ibs + v_cbs) if soma_tributos_novos else v_prod

    return {
        "resumo": {
            "vProd": float(v_prod),
            "vIBS_Total": float(v_ibs),
            "vCBS_Total": float(v_cbs),
            "vNF": float(vnf_total),
            "ibpt_total_fed": float(ibpt_fed),
            "ibpt_total_est": float(ibpt_est),
            "vTotTrib": float(ibpt_fed + ibpt_est),
            "vBC_IBSCBS_Total": float(v_bc_ibscbs),
        },
        "itens_aprovados": itens_aprovados,
        "itens_bloqueados": itens_bloqueados,
    }

@router.post("/finalizar-venda")
def api_finalizar_venda(
    dados: FinalizarVendaInput,
    background_tasks: BackgroundTasks,
    session: Session = Depends(get_session),
):
    try:
        resultado = gravar_venda_fiscal(session, dados)
        background_tasks.add_task(sincronizar_contingencia_para_mysql)
        return resultado
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erro ao finalizar venda: {str(e)}")
