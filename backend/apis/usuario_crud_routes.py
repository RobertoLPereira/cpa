from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session, select
from sqlalchemy import LargeBinary
from backend.apis.mysql.orm.database_unificado import engine_sqlite, get_session, mysql_online
from backend.models.model_unificado import agora_dt,Usuario

usuarios_router = APIRouter(prefix="/api/v1/retaguarda/usuarios", tags=["Retaguarda - Usuario"])

def _agora_naive() -> datetime:
    return agora_dt().replace(tzinfo=None)

def _sanitizar_usuario_payload(dados: Usuario, is_novo: bool = True) -> None:
    _normalizar_datas_usuario(dados, is_novo=is_novo)

    # Converte strings em bytes (UTF-8) ou None para colunas BLOB/LargeBinary
    for col in Usuario.__table__.columns:
        if isinstance(col.type, LargeBinary):
            val = getattr(dados, col.name, None)
            if isinstance(val, str):
                setattr(dados, col.name, val.encode("utf-8") if val else None)

def _normalizar_datas_usuario(dados: Usuario, is_novo: bool = True) -> None:
    if is_novo or not isinstance(dados.data_cadastro, datetime):
        dados.data_cadastro = _agora_naive()
    else:
        dados.data_cadastro = dados.data_cadastro.replace(tzinfo=None)

    dados.ult_gravacao = _agora_naive()
 
    if not dados.validade_senha or str(dados.validade_senha).strip() == "":
        dados.validade_senha = None
    elif isinstance(dados.validade_senha, str):
        val_str = dados.validade_senha.strip()
        if "/" in val_str:
            dados.validade_senha = datetime.strptime(val_str[:10], "%d/%m/%Y")
        else:
            dados.validade_senha = datetime.fromisoformat(val_str).replace(tzinfo=None)
    elif isinstance(dados.validade_senha, datetime):
        dados.validade_senha = dados.validade_senha.replace(tzinfo=None)

@usuarios_router.get("")
def listar_Usuario(q: str = "", session: Session = Depends(get_session)):
    try:
        stmt = select(Usuario)
        if q.strip():
            termo = f"%{q.strip()}%"
            stmt = stmt.where(
                (Usuario.usua_nome.ilike(termo)) |
                (Usuario.usua_grupo_geral.ilike(termo)) |
                (Usuario.usua_grupo_pdv.ilike(termo)) |
                (Usuario.usua_senha.ilike(termo))
            )
        registros = session.exec(stmt.order_by(Usuario.usua_nome).limit(100)).all()
        return {"registros": registros}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@usuarios_router.get("/{item_id}")
def obter_Usuario(item_id: int, session: Session = Depends(get_session)):
    reg = session.get(Usuario, item_id)
    if not reg:
        raise HTTPException(status_code=404, detail="Registro não encontrado.")
    return reg


@usuarios_router.post("")
def criar_Usuario(dados: Usuario, session: Session = Depends(get_session)):
    try:
        _normalizar_datas_usuario(dados, is_novo=True)
        _sanitizar_usuario_payload(dados, is_novo=True)
        dados.id_usuario = None
        session.add(dados)
        session.commit()
        session.refresh(dados)

        # Replica o novo usuário no SQLite local para permitir login offline no PDV
        if mysql_online():
            with Session(engine_sqlite) as s_local:
                existe = s_local.exec(select(Usuario).where(Usuario.usua_nome == dados.usua_nome)).first()
                if not existe:
                    s_local.add(Usuario(**dados.model_dump(exclude={"id_usuario"})))
                    s_local.commit()

        return {"mensagem": "Registro cadastrado com sucesso!", "registro": dados}
    except Exception as e:
        session.rollback()
        raise HTTPException(status_code=500, detail=str(e))


@usuarios_router.put("/{item_id}")
def atualizar_Usuario(item_id: int, dados: Usuario, session: Session = Depends(get_session)):
    reg = session.get(Usuario, item_id)
    if not reg:
        raise HTTPException(status_code=404, detail="Registro não encontrado.")
    try:
        _normalizar_datas_usuario(dados, is_novo=False)
        _sanitizar_usuario_payload(dados, is_novo=False)        
        campos_ignorar = {"id_usuario", "data_cadastro"}
        if not dados.usua_senha or set(str(dados.usua_senha)) == {"*"}:
            campos_ignorar.add("usua_senha")

        for chave, valor in dados.model_dump(exclude=campos_ignorar).items():
            setattr(reg, chave, valor)

        session.add(reg)
        session.commit()
        session.refresh(reg)
        return {"mensagem": "Registro atualizado com sucesso!", "registro": reg}
    except Exception as e:
        session.rollback()
        raise HTTPException(status_code=500, detail=str(e))


@usuarios_router.delete("/{item_id}")
def excluir_Usuario(item_id: int, session: Session = Depends(get_session)):
    reg = session.get(Usuario, item_id)
    if not reg:
        raise HTTPException(status_code=404, detail="Registro não encontrado.")
    try:
        session.delete(reg)
        session.commit()
        return {"mensagem": "Registro excluído com sucesso!"}
    except Exception as e:
        session.rollback()
        raise HTTPException(status_code=500, detail=str(e))
