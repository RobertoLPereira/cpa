from typing import Dict
from sqlmodel import Session, select

from backend.apis.mysql.orm.config import settings
from backend.apis.mysql.orm.database_unificado import engine_mysql, engine_sqlite, mysql_online
from backend.models.model_unificado import (
    Fornecedor,
    NfeEntrada,
    NfeEntradaDuplicata,
    NfeEntradaItem,
    Produto,
    ProdutoFornecedor,
)

class SyncEntradasService:
    @staticmethod
    def _buscar_existente(session_destino: Session, model_cls, obj_origem):
        existente = session_destino.get(model_cls, obj_origem.id)
        if existente:
            return existente
        if model_cls is Fornecedor:
            return session_destino.exec(select(Fornecedor).where(Fornecedor.cnpj_cpf == obj_origem.cnpj_cpf)).first()
        if model_cls is NfeEntrada:
            return session_destino.exec(select(NfeEntrada).where(NfeEntrada.chnfe == obj_origem.chnfe)).first()
        if model_cls is Produto:
            return session_destino.exec(select(Produto).where(Produto.cprod == obj_origem.cprod)).first()
        return None

    @classmethod
    def _upsert_registro(cls, session_destino: Session, model_cls, obj_origem) -> None:
        dados = obj_origem.model_dump()
        if "sincronizado" in dados:
            dados["sincronizado"] = 1

        existente = cls._buscar_existente(session_destino, model_cls, obj_origem)
        if existente:
            for k, v in dados.items():
                if k != "id":
                    setattr(existente, k, v)
        else:
            session_destino.add(model_cls(**dados))

    @classmethod
    def sincronizar_pendentes(cls, session_origem: Session, session_destino: Session) -> Dict[str, int]:
        resumo = {"fornecedores": 0, "produtos": 0, "de_para": 0, "notas_entrada": 0}

        for f in session_origem.exec(select(Fornecedor).where(Fornecedor.sincronizado == 0)).all():
            cls._upsert_registro(session_destino, Fornecedor, f)
            f.sincronizado = 1
            resumo["fornecedores"] += 1
        session_destino.flush()

        for p in session_origem.exec(select(Produto).where(Produto.produto_unitario_id == None)).all():
            cls._upsert_registro(session_destino, Produto, p)
            resumo["produtos"] += 1
        session_destino.flush()

        for p in session_origem.exec(select(Produto).where(Produto.produto_unitario_id != None)).all():
            cls._upsert_registro(session_destino, Produto, p)
        session_destino.flush()

        for pf in session_origem.exec(select(ProdutoFornecedor).where(ProdutoFornecedor.sincronizado == 0)).all():
            cls._upsert_registro(session_destino, ProdutoFornecedor, pf)
            pf.sincronizado = 1
            resumo["de_para"] += 1
        session_destino.flush()

        for nota in session_origem.exec(select(NfeEntrada).where(NfeEntrada.sincronizado == 0)).all():
            cls._upsert_registro(session_destino, NfeEntrada, nota)
            session_destino.flush()

            for it in session_origem.exec(select(NfeEntradaItem).where(NfeEntradaItem.nfe_entrada_id == nota.id)).all():
                cls._upsert_registro(session_destino, NfeEntradaItem, it)

            for d in session_origem.exec(select(NfeEntradaDuplicata).where(NfeEntradaDuplicata.nfe_entrada_id == nota.id)).all():
                cls._upsert_registro(session_destino, NfeEntradaDuplicata, d)

            nota.sincronizado = 1
            resumo["notas_entrada"] += 1

        session_destino.commit()
        session_origem.commit()
        return resumo

    @classmethod
    def disparar_sync_entradas(cls, forcar: bool = False) -> Dict[str, dict]:
        """Executa a sincronização bidirecional se SYNC_ENTRADAS_AUTO=True ou se forçado manualmente."""
        if not forcar and not getattr(settings, "SYNC_ENTRADAS_AUTO", True):
            return {"status": "ADIADO_SYNC_MANUAL"}
        if not mysql_online():
            return {"status": "MYSQL_OFFLINE"}

        with Session(engine_sqlite) as s_local, Session(engine_mysql) as s_central:
            subida = cls.sincronizar_pendentes(s_local, s_central)
            descida = cls.sincronizar_pendentes(s_central, s_local)
            return {"status": "SINCRONIZADO", "sqlite_para_mysql": subida, "mysql_para_sqlite": descida}
