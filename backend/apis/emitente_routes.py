from decimal import Decimal
from typing import Optional
from fastapi import APIRouter, HTTPException
from fastapi.params import Depends
from pydantic import BaseModel
from sqlmodel import Session, select

from backend.apis.mysql.orm.database_unificado import engine_mysql, engine_sqlite, get_session, mysql_online
from backend.models.model_unificado import Emitente, agora_iso

emitente_router = APIRouter()


class EmitenteUpdateInput(BaseModel):
    cnpj: str
    xnome: str
    xfant: Optional[str] = None
    ie: str
    im: Optional[str] = None
    cnae: Optional[str] = None
    crt: str = "1"
    ramo_atividade: Optional[str] = None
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
    despesas_operacionais_padrao_pct: Decimal = Decimal("15.00")
    margem_lucro_padrao_pct: Decimal = Decimal("25.00")
    tpregim_ibscbs: Optional[str] = "1"
    cativsn: Optional[str] = None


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
    im_limpa = "".join(filter(str.isdigit, dados.im or ""))[:20] or None
    cnae_limpo = "".join(filter(str.isdigit, dados.cnae or ""))[:7] or None
    csc_id_limpo = "".join(filter(str.isdigit, dados.csc_id or ""))[:6] or None
    csc_token_limpo = (dados.csc_token or "").strip()[:36] or None
    ramo_limpo = (dados.ramo_atividade or "COMERCIO").strip().upper()[:25]
        
    print(f"[DEBUG EMITENTE] Recebido ramo_atividade='{dados.ramo_atividade}' -> ramo_limpo='{ramo_limpo}'")
    
    payload = {
        "cnpj": cnpj_limpo,
        "xnome": (dados.xnome or "").strip()[:60],
        "xfant": (dados.xfant or dados.xnome or "").strip()[:60] or None,
        "ie": ie_limpa,
        "im": im_limpa,
        "cnae": cnae_limpo,
        "crt": str(dados.crt or "1").strip()[:1],
        "ramo_atividade": ramo_limpo,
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
        "despesas_operacionais_padrao_pct": dados.despesas_operacionais_padrao_pct,
        "margem_lucro_padrao_pct": dados.margem_lucro_padrao_pct,
        "tpregim_ibscbs": str(dados.tpregim_ibscbs or "1").strip()[:2],
        "cativsn": str(dados.cativsn or "1").strip()[:4],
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
