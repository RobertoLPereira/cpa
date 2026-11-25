from sqlalchemy import select
from sqlmodel import Session
from backend.models.model_unificado import Usuario, agora_dt
from backend.apis.mysql.orm.config import settings

def seed_usuario_suporte(session: Session) -> None:
    """Garante o usuário SUPORTE inicial caso a tabela usuarios esteja vazia."""
    existe = session.exec(
        select(Usuario).where(Usuario.usua_nome == "SUPORTE")
    ).first()
    if not existe:
        session.add(
            Usuario(
                usua_nome="SUPORTE",
                usua_grupo_geral="SUPORTE",
                usua_grupo_pdv="SUPORTE",
                usua_senha=settings.SENHA_SUPORTE_INICIAL,
                data_cadastro=agora_dt(),
                ult_gravacao=agora_dt(),
                situacao="A",
                nivel="9",
                alterar_qtde="S",
            )
        )
