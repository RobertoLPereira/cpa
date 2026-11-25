from decimal import Decimal
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel
from sqlmodel import Session

from backend.apis.mysql.orm.database_unificado import get_session
from backend.service.inventario_cbs_service import InventarioCbsService

router = APIRouter(prefix="/retaguarda/inventario-cbs", tags=["Retaguarda - InventarioCbs"])

class GerarInventarioInput(BaseModel):
    data_inventario: str = "2026-12-31"
    descricao: str = "Inventário Estoque Abertura CBS (31/12/2026)"
    hipotese_legal: str = "1"
    responsavel_contagem: str = ""

class AtualizarItemInvInput(BaseModel):
    qtd_contada: Decimal
    elegivel_credito: int = 1
    motivo_exclusao: Optional[str] = None
    credito_manual: Optional[Decimal] = None

@router.get("")
def listar_inventarios(session: Session = Depends(get_session)):
    return InventarioCbsService(session).listar()

@router.get("/{inv_id}")
def detalhar_inventario(inv_id: str, session: Session = Depends(get_session)):
    try:
        return InventarioCbsService(session).obter_detalhe(inv_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))

@router.post("")
def gerar_previa_inventario(payload: GerarInventarioInput, session: Session = Depends(get_session)):
    try:
        return InventarioCbsService(session).gerar_inventario(
            data_inv=payload.data_inventario,
            descricao=payload.descricao,
            hipotese=payload.hipotese_legal,
            responsavel=payload.responsavel_contagem,
        )
    except ValueError as e:
        session.rollback()
        raise HTTPException(status_code=400, detail=str(e))

@router.patch("/itens/{item_id}")
def editar_item_inventario(item_id: str, payload: AtualizarItemInvInput, session: Session = Depends(get_session)):
    try:
        return InventarioCbsService(session).atualizar_item(
            item_id=item_id,
            qtd_contada=payload.qtd_contada,
            elegivel=payload.elegivel_credito,
            motivo=payload.motivo_exclusao,
            credito_manual=payload.credito_manual,
        )
    except ValueError as e:
        session.rollback()
        raise HTTPException(status_code=400, detail=str(e))

@router.post("/{inv_id}/fechar")
def fechar_inventario_definitivo(inv_id: str, session: Session = Depends(get_session)):
    try:
        return InventarioCbsService(session).fechar_definitivo(inv_id)
    except ValueError as e:
        session.rollback()
        raise HTTPException(status_code=400, detail=str(e))

@router.get("/{inv_id}/exportar-csv")
def exportar_memoria_calculo_csv(inv_id: str, session: Session = Depends(get_session)):
    try:
        csv_txt = InventarioCbsService(session).exportar_csv_memoria(inv_id)
        return Response(
            content="\ufeff" + csv_txt,
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": f"attachment; filename=Memoria_Calculo_CBS_{inv_id[:8]}.csv"},
        )
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))

@router.delete("/{inv_id}")
def excluir_inventario_previa(inv_id: str, session: Session = Depends(get_session)):
    try:
        return InventarioCbsService(session).excluir_previa(inv_id)
    except ValueError as e:
        session.rollback()
        raise HTTPException(status_code=400, detail=str(e))
