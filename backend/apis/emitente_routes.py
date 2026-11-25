from typing import Optional
from fastapi import APIRouter, HTTPException
from fastapi.params import Depends
from pydantic import BaseModel
from sqlmodel import Session, select

from backend.apis.mysql.orm.database_unificado import get_session, mysql_online, engine_sqlite, engine_mysql
from backend.models.model_unificado import Emitente, agora_iso
emitente_router = APIRouter()

class EmitenteUpdateInput(BaseModel):
    cnpj: str
    xnome: str
    xfant: Optional[str] = None
    ie: str
    #iest: Optional[str] = None
    im: Optional[str] = None
    cnae: Optional[str] = None
    crt: str = "1"
    xlgr: str
    nro: str
    xcpl: Optional[str] = None
    xbairro: str
    cmun: str
    xmun: str
    uf: str
    cep: str
    fone: Optional[str] = None
    csc_id: Optional[str] = None
    csc_token: Optional[str] = None

@emitente_router.get("/retaguarda/emitente")
def obter_dados_emitente(session: Session = Depends(get_session)):
    emit = session.exec(select(Emitente)).first()
    if not emit:
        return {"emitente": None}
    return {"emitente": emit}

@emitente_router.put("/retaguarda/emitente")
def salvar_dados_emitente(dados: EmitenteUpdateInput, session: Session = Depends(get_session)):
    cnpj_limpo = "".join(filter(str.isdigit, dados.cnpj))
    if len(cnpj_limpo) != 14:
        raise HTTPException(status_code=400, detail="CNPJ inválido! Deve conter 14 dígitos.")

    fone_limpo = "".join(filter(str.isdigit, dados.fone or ""))[:14] or None
    ie_raw = (dados.ie or "").strip().upper()
    ie_limpa = ("ISENTO" if ie_raw == "ISENTO" else "".join(filter(str.isdigit, ie_raw)))[:14]
    csc_id_limpo = "".join(filter(str.isdigit, dados.csc_id or ""))[:6] or None
    csc_token_limpo = (dados.csc_token or "").strip()[:36] or None

    payload = {
        "cnpj": cnpj_limpo,
        "xnome": (dados.xnome or "").strip()[:60],
        "xfant": (dados.xfant or dados.xnome or "").strip()[:60] or None,
        "ie": ie_limpa,
        "crt": str(dados.crt or "3").strip()[:1],
        "xlgr": (dados.xlgr or "").strip()[:60],
        "nro": (dados.nro or "S/N").strip()[:60],
        "xbairro": (dados.xbairro or "").strip()[:60],
        "cmun": "".join(filter(str.isdigit, dados.cmun or ""))[:7],
        "xmun": (dados.xmun or "").strip()[:60],
        "uf": (dados.uf or "").strip().upper()[:2],
        "cep": "".join(filter(str.isdigit, dados.cep or ""))[:8],
        "fone": fone_limpo,
        "csc_id": csc_id_limpo,
        "csc_token": csc_token_limpo,
        "atualizado_em": agora_iso(),
    }

    try:
        emit_ativo = session.exec(select(Emitente)).first()
        if not emit_ativo:
            emit_ativo = Emitente(**payload)
        else:
            for k, v in payload.items():
                setattr(emit_ativo, k, v)
        session.add(emit_ativo)
        session.commit()
        session.refresh(emit_ativo)

        for eng in (engine_sqlite, engine_mysql):
            try:
                if eng is engine_mysql and not mysql_online():
                    continue
                with Session(eng) as s_sync:
                    em = s_sync.exec(select(Emitente)).first()
                    if not em:
                        s_sync.add(Emitente(id=emit_ativo.id, **payload))
                    else:
                        for k, v in payload.items():
                            setattr(em, k, v)
                        s_sync.add(em)
                    s_sync.commit()
            except Exception as e:
                print(f"[Sync Emitente] Aviso: {e}")

        return {"mensagem": "Dados do Emitente atualizados com sucesso!", "emitente": emit_ativo}
    except Exception as e:
        session.rollback()
        raise HTTPException(status_code=500, detail=f"Erro ao salvar emitente: {str(e)}")
