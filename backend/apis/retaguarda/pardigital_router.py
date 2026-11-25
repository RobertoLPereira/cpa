from typing import Any, Dict
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlmodel import Session

from backend.apis.mysql.orm.database_unificado import get_session
from backend.models.model_unificado import Emitente, ParDigital
from backend.service.pardigital_service import PardigitalService

router = APIRouter(prefix="/retaguarda/pardigital", tags=["Retaguarda - Pardigital"])

@router.get("")
def listar_pardigital(limit: int = 100, session: Session = Depends(get_session)):
    return PardigitalService(session=session).listar(limit=limit)


@router.get("/{par_id}")
def obter_pardigital(par_id: int, session: Session = Depends(get_session)):
    try:
        return PardigitalService(session=session).buscar_por_id(par_id=par_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.post("")
def criar_pardigital(payload: Dict[str, Any], session: Session = Depends(get_session)):
    try:
        return PardigitalService(session=session).processar(payload)
    except ValueError as e:
        session.rollback()
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        session.rollback()
        raise HTTPException(status_code=500, detail=str(e))


@router.put("/{par_id}")
def atualizar_pardigital(par_id: int, payload: Dict[str, Any], session: Session = Depends(get_session)):
    try:
        return PardigitalService(session=session).processar(payload, par_id=par_id)
    except ValueError as e:
        session.rollback()
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        session.rollback()
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/{par_id}")
def excluir_pardigital(par_id: int, session: Session = Depends(get_session)):
    try:
        return PardigitalService(session=session).excluir(par_id=par_id)
    except ValueError as e:
        session.rollback()
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        session.rollback()
        raise HTTPException(status_code=500, detail=str(e))
    
def obter_parametros_emissao(self, emitente: Emitente, tpamb: str, modelo: str = "65") -> Dict[str, str]:
    """
    Busca CSC, ID Token, Série e verProc na tabela 'pardigital' conforme o ambiente (tpAmb).
    Mantém fallback para os campos legados de 'emitente' caso pardigital ainda não esteja preenchida.
    """
    par = self.session.exec(
        select(ParDigital).where(ParDigital.emitente_id == emitente.id)
    ).first()

    is_producao = str(tpamb).strip() == "1"

    if par:
        csc_escolhido = (par.csc_prod if is_producao else par.csc) or ""
        id_token = (par.idtoken or "").strip()
        serie_padrao = (par.serie55 if str(modelo) == "55" else par.serie65) or "1"
        verproc = (par.verproc or "PDV_REFORMA_1.0").strip()
        senha_cert = (par.senha_keystore or "").strip()
    else:
        # Fallback legado para não quebrar lojas que ainda não preencheram a tela ParDigital
        csc_escolhido = (emitente.csc_token or "") if not is_producao else ""
        id_token = (emitente.csc_id or "").strip()
        serie_padrao = "1"
        verproc = "PDV_REFORMA_1.0"
        senha_cert = ""

    # Validação obrigatória apenas para NFC-e (Modelo 65)
    if str(modelo) == "65":
        amb_texto = "Produção (tpAmb=1)" if is_producao else "Homologação (tpAmb=2)"
        if not id_token or not csc_escolhido.strip():
            raise ValueError(
                f"Credenciais QR Code NFC-e ausentes para {amb_texto}. "
                f"Configure o ID Token e o CSC correspondente em Retaguarda > Parâmetros Digitais."
            )

    return {
        "idtoken": id_token.zfill(6) if id_token else "",
        "csc": csc_escolhido.strip(),
        "serie": serie_padrao.strip(),
        "verproc": verproc,
        "senha_keystore": senha_cert,
    }
