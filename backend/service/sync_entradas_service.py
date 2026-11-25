from datetime import datetime, timedelta, timezone
from typing import Dict, Optional
from sqlmodel import Session, select

from backend.apis.mysql.orm.database_unificado import engine_mysql, engine_sqlite, mysql_online
from backend.config.config import settings
from backend.models.model_unificado import (
    Fornecedor,
    Nfe,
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
    def _upsert_registro(
        cls,
        session_destino: Session,
        model_cls,
        obj_origem,
        preservar_estoque: bool = False,
    ) -> None:
        dados = obj_origem.model_dump()
        if "sincronizado" in dados:
            dados["sincronizado"] = 1

        existente = cls._buscar_existente(session_destino, model_cls, obj_origem)
        if existente:
            for k, v in dados.items():
                if k == "id":
                    continue
                # Na descida para o caixa, não sobrescreve estoque se houver vendas locais pendentes de subida
                if preservar_estoque and model_cls is Produto and k == "estoque_atual":
                    continue
                setattr(existente, k, v)
        else:
            session_destino.add(model_cls(**dados))

    @staticmethod
    def _corte_incremental_produtos(session_destino: Session) -> Optional[str]:
        """Calcula timestamp de corte (última atualização local - 5 min) para evitar tráfego total."""
        ultimo = session_destino.exec(
            select(Produto.atualizado_em).order_by(Produto.atualizado_em.desc()).limit(1)
        ).first()
        if not ultimo:
            return None
        try:
            dt = datetime.fromisoformat(str(ultimo))
            return (dt - timedelta(minutes=5)).isoformat()
        except Exception:
            return None

    @classmethod
    def sincronizar_pendentes(
        cls,
        session_origem: Session,
        session_destino: Session,
        is_descida: bool = False,
    ) -> Dict[str, int]:
        resumo = {"fornecedores": 0, "produtos": 0, "de_para": 0, "notas_entrada": 0}

        # Se estiver baixando do MySQL para o caixa, checa se o caixa ainda tem vendas não subidas
        preservar_estoque = False
        if is_descida:
            venda_pendente = session_destino.exec(
                select(Nfe.id).where(Nfe.sincronizado == 0).limit(1)
            ).first()
            preservar_estoque = venda_pendente is not None

        for f in session_origem.exec(select(Fornecedor).where(Fornecedor.sincronizado == 0)).all():
            cls._upsert_registro(session_destino, Fornecedor, f)
            f.sincronizado = 1
            resumo["fornecedores"] += 1
        session_destino.flush()

        corte_prod = cls._corte_incremental_produtos(session_destino) if is_descida else None

        stmt_unit = select(Produto).where(Produto.produto_unitario_id == None)
        if corte_prod:
            stmt_unit = stmt_unit.where(Produto.atualizado_em >= corte_prod)

        for p in session_origem.exec(stmt_unit).all():
            cls._upsert_registro(session_destino, Produto, p, preservar_estoque=preservar_estoque)
            resumo["produtos"] += 1
        session_destino.flush()

        stmt_emb = select(Produto).where(Produto.produto_unitario_id != None)
        if corte_prod:
            stmt_emb = stmt_emb.where(Produto.atualizado_em >= corte_prod)

        for p in session_origem.exec(stmt_emb).all():
            cls._upsert_registro(session_destino, Produto, p, preservar_estoque=preservar_estoque)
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
            subida = cls.sincronizar_pendentes(s_local, s_central, is_descida=False)
            descida = cls.sincronizar_pendentes(s_central, s_local, is_descida=True)
            return {"status": "SINCRONIZADO", "sqlite_para_mysql": subida, "mysql_para_sqlite": descida}
