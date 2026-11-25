from pathlib import Path
import sys
import pymysql
from sqlalchemy import event
from sqlalchemy.engine import make_url
from sqlmodel import SQLModel, Session, create_engine

from backend.models.fiscal_ncm_models import NcmConhecimentoFiscal
from backend.models.HistoricoCompraMalha import HistoricoCompraMalha
from backend.models.model_unificado import ClassificacaoTributariaSvrs
from backend.service.natureza_fiscal_service import seed_naturezas_operacao
from backend.service.service_usuario import seed_usuario_suporte
from backend.service.seed_inicial_service import executar_todos_seeds_iniciais
from .config import settings

# 1. Caminho absoluto do SQLite: ao lado do .exe em produção ou na raiz D:\cpa em desenvolvimento
if getattr(sys, "frozen", False):
    BASE_DIR = Path(sys.executable).resolve().parent
else:
    BASE_DIR = Path(__file__).resolve().parents[4]  # orm -> mysql -> apis -> backend -> raiz (cpa)

if settings.SQLITE_PATH:
    SQLITE_PATH = Path(settings.SQLITE_PATH)
elif getattr(sys, "frozen", False):
    SQLITE_PATH = Path(sys.executable).resolve().parent / "pdvcpa.db"
else:
    SQLITE_PATH = Path(__file__).resolve().parents[4] / "pdvcpa.db"

SQLITE_URL = f"sqlite:///{SQLITE_PATH}"

# 2. Engines (MySQL central via .env + SQLite contingência local)
engine_mysql = create_engine(
    settings.DATABASE_URL_MYSQL,
    pool_recycle=3600,
    pool_pre_ping=True,
    echo=settings.DEBUG
)

engine_sqlite = create_engine(
    SQLITE_URL,
    connect_args={"check_same_thread": False},
    echo=settings.DEBUG
)

# Alias para manter compatibilidade com scripts que importam 'engine'
engine = engine_sqlite

@event.listens_for(engine_sqlite, "connect")
def set_sqlite_pragma(dbapi_connection, connection_record):
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()

def mysql_online() -> bool:
    """Testa em 2 segundos se o servidor MySQL configurado no .env está acessível."""
    try:
        url = make_url(settings.DATABASE_URL_MYSQL)
        conn = pymysql.connect(
            host=url.host or "localhost",
            user=url.username,
            password=url.password or "",
            port=url.port or 3306,
            connect_timeout=2
        )
        conn.close()
        return True
    except Exception:
        return False

def get_active_engine():
    return engine_mysql if mysql_online() else engine_sqlite

def inicializar_bancos() -> None:
    """Cria exclusivamente as tabelas oficiais do model_unificado no MySQL e no SQLite."""
    from backend.models.model_unificado import (
        Emitente,
        Destinatario,
        Produto,
        NfeNumeracao,
        Nfe,
        NfeItem,
        NfeItemImposto,
        NfePagamento,
        Usuario,
        Suprimento,
        Sangria,
        Caixa,
        CronogramaTransicaoIbsCbs,
        RecebimentoCaderneta,
        NaturezaOperacao,
        ResponsavelTecnico,
        Fornecedor,
        NfeEntrada,
        NfeEntradaDuplicata,
        NfeEntradaItem,
        ProdutoFornecedor,
        RegraIbscbsNcm,
        NfeEvento, NfeInutilizacao ,NfeDuplicata,
        InventarioFechamento, InventarioFechamentoItem,
    )

    tabelas_oficiais = [
        Emitente.__table__,
        Destinatario.__table__,
        Produto.__table__,
        NfeNumeracao.__table__,
        Nfe.__table__,
        NfeItem.__table__,
        NfeItemImposto.__table__,
        NfePagamento.__table__,
        Usuario.__table__,
        Suprimento.__table__,
        Sangria.__table__,
        Caixa.__table__,
        CronogramaTransicaoIbsCbs.__table__,
        RecebimentoCaderneta.__table__,
        NcmConhecimentoFiscal.__table__,
        ClassificacaoTributariaSvrs.__table__,
        HistoricoCompraMalha.__table__,
        NaturezaOperacao.__table__,
        ResponsavelTecnico.__table__,
        Fornecedor.__table__,
        NfeEntrada.__table__,
        NfeEntradaDuplicata.__table__,
        NfeEntradaItem.__table__,
        ProdutoFornecedor.__table__,
        RegraIbscbsNcm.__table__,
        NfeEvento.__table__, 
        NfeInutilizacao.__table__, 
        NfeDuplicata.__table__,
        InventarioFechamento.__table__,
        InventarioFechamentoItem.__table__,
    ]

    if mysql_online():
        try:
            url = make_url(settings.DATABASE_URL_MYSQL)
            conn = pymysql.connect(
                host=url.host or "localhost",
                user=url.username,
                password=url.password or "",
                port=url.port or 3306
            )
            cur = conn.cursor()
            cur.execute(
                f"CREATE DATABASE IF NOT EXISTS `{url.database}` "
                f"CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;"
            )
            conn.close()
            SQLModel.metadata.create_all(engine_mysql, tables=tabelas_oficiais)
        except Exception as e:
            print(f"[AVISO] Falha ao criar tabelas no MySQL: {e}")

        # Roda o seed no MySQL em bloco separado para expor qualquer erro de insert
        try:
            with Session(engine_mysql) as session_my:
                executar_todos_seeds_iniciais(session_my)
                session_my.commit()
        except Exception as e:
            print(f"[AVISO] Falha ao popular NaturezaOperacao no MySQL: {e}")

    SQLModel.metadata.create_all(engine_sqlite, tables=tabelas_oficiais)
    with Session(engine_sqlite) as session_sq:
        executar_todos_seeds_iniciais(session_sq)
        session_sq.commit()

# Alias para manter compatibilidade caso algum script chame init_db()
init_db = inicializar_bancos

def get_session():
    """Entrega sessão ativa (MySQL se online, SQLite se em contingência)."""
    active_engine = get_active_engine()
    with Session(active_engine) as session:
        yield session
