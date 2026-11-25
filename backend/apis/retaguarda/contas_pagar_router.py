from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session

from backend.apis.mysql.orm.database_unificado import get_session
from backend.service.contas_pagar_service import ContasPagarService
from backend.service.sync_entradas_service import SyncEntradasService

router = APIRouter(prefix="/retaguarda/contas-pagar", tags=["Retaguarda - ContasPagar"])

@router.get("")
def listar_contas_pagar(
    status: str = "TODOS",
    venc_inicio: Optional[str] = None,
    venc_fim: Optional[str] = None,
    limit: int = 200,
    session: Session = Depends(get_session),
):
    service = ContasPagarService(session=session)
    return service.listar(status=status, venc_inicio=venc_inicio, venc_fim=venc_fim, limit=limit)

@router.post("/{dup_id}/baixar")
def baixar_parcela(dup_id: str, pagar: bool = True, session: Session = Depends(get_session)):
    try:
        service = ContasPagarService(session=session)
        res = service.alternar_baixa(dup_id=dup_id, pagar=pagar)
        SyncEntradasService.disparar_sync_entradas(forcar=False)
        return res
    except ValueError as e:
        session.rollback()
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        session.rollback()
        raise HTTPException(status_code=500, detail=str(e))
