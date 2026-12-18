from typing import Any, Dict, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlmodel import Session

from backend.apis.mysql.orm.database_unificado import get_session
from backend.service.destinatario.destinatario_service import DestinatarioService

router = APIRouter(prefix="/retaguarda/destinatarios", tags=["Retaguarda - Destinatários"])


@router.get("")
def listar_destinatarios(
    q: Optional[str] = Query(default=None),
    limit: int = 100,
    session: Session = Depends(get_session),
):
    return DestinatarioService(session=session).listar(q=q, limit=limit)


@router.get("/{dest_id}")
def obter_destinatario(dest_id: str, session: Session = Depends(get_session)):
    try:
        return DestinatarioService(session=session).buscar_por_id(dest_id=dest_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.post("")
def criar_destinatario(payload: Dict[str, Any], session: Session = Depends(get_session)):
    try:
        return DestinatarioService(session=session).processar(payload)
    except ValueError as e:
        session.rollback()
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        session.rollback()
        raise HTTPException(status_code=500, detail=str(e))


@router.put("/{dest_id}")
def atualizar_destinatario(dest_id: str, payload: Dict[str, Any], session: Session = Depends(get_session)):
    try:
        return DestinatarioService(session=session).processar(payload, dest_id=dest_id)
    except ValueError as e:
        session.rollback()
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        session.rollback()
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/{dest_id}")
def excluir_destinatario(dest_id: str, session: Session = Depends(get_session)):
    try:
        return DestinatarioService(session=session).excluir(dest_id=dest_id)
    except ValueError as e:
        session.rollback()
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        session.rollback()
        raise HTTPException(status_code=500, detail=str(e))
