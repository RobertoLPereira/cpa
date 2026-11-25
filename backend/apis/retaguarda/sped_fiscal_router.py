from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Response
from sqlmodel import Session

from backend.apis.mysql.orm.database_unificado import get_session
from backend.service.spedFiscal.sped_contribuicoes_service import SpedContribuicoesService
from backend.service.spedFiscal.sped_icms_service import SpedIcmsService

router = APIRouter(prefix="/retaguarda/sped-fiscal", tags=["3. Contábil & Fiscal"])

@router.get("/efd-icms")
def baixar_efd_icms_ipi(
    ano: int,
    mes: int,
    perfil: str = "B",
    inventario_id: Optional[str] = None,
    session: Session = Depends(get_session),
):
    try:
        conteudo = SpedIcmsService(session).gerar_efd_icms(ano=ano, mes=mes, perfil=perfil, incluir_inventario_id=inventario_id)
        nome = f"SPED_EFD_ICMS_IPI_{ano}{mes:02d}.txt"
        return Response(
            content=conteudo.encode("latin-1", errors="replace"),
            media_type="text/plain; charset=iso-8859-1",
            headers={"Content-Disposition": f"attachment; filename={nome}"},
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.get("/efd-contribuicoes")
def baixar_efd_contribuicoes(
    ano: int,
    mes: int,
    inventario_cbs_id: Optional[str] = None,
    session: Session = Depends(get_session),
):
    try:
        conteudo = SpedContribuicoesService(session).gerar_efd_contribuicoes(ano=ano, mes=mes, inventario_cbs_id=inventario_cbs_id)
        nome = f"SPED_EFD_CONTRIBUICOES_{ano}{mes:02d}.txt"
        return Response(
            content=conteudo.encode("latin-1", errors="replace"),
            media_type="text/plain; charset=iso-8859-1",
            headers={"Content-Disposition": f"attachment; filename={nome}"},
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
