import traceback

import pymysql
from sqlalchemy import event, inspect, text
from sqlalchemy.engine import make_url
from sqlmodel import Session, SQLModel, create_engine, select

#from backend.service.OrdemServico.sync_rt_os_service import sincronizar_tabelas_rt_e_os
from backend.config.config import settings
from backend.models.fiscal_ncm_models import NcmConhecimentoFiscal
from backend.models.HistoricoCompraMalha import HistoricoCompraMalha
from backend.models.ordem_servico_models import (
    CatalogoOficialLc116Nbs,
    CorrelacaoCnaeServico,
    EmitenteCnae,
    Nfse,
    OrdemServico,
    OrdemServicoItem,
    ParametroNfseMunicipio,
    Servico,
    seed_parametro_nfse_inicial,
)

from backend.models.regimeTributario import RegimeTributario
from backend.models.precificacao_rt_models import (
    RegraCreditoRegime,
    VigenciaTributariaRT,
    seed_precificacao_rt,
)

from backend.models.model_unificado import (
    Caixa,
    ClassificacaoTributariaSvrs,
    CronogramaTransicaoIbsCbs,
    Destinatario,
    Emitente,
    Fornecedor,
    InventarioFechamento,
    InventarioFechamentoItem,
    NaturezaOperacao,
    Nfe,
    NfeDuplicata,
    NfeEntrada,
    NfeEntradaDuplicata,
    NfeEntradaItem,
    NfeEvento,
    NfeInutilizacao,
    NfeItem,
    NfeItemImposto,
    NfeNumeracao,
    NfePagamento,
    ParDigital,
    Produto,
    ProdutoFornecedor,
    RecebimentoCaderneta,
    RegraIbscbsNcm,
    ResponsavelTecnico,
    Sangria,
    Suprimento,
    Usuario,
    sincronizar_colunas_faltantes,
)
from backend.service.seed_inicial_service import executar_todos_seeds_iniciais

# Mantém compatibilidade caso algum script externo importe SQLITE_FILE ou SQLITE_URL
SQLITE_FILE = settings.sqlite_file_path
SQLITE_URL = settings.sqlite_url

# 1. Engines (SQLite Local = Principal do PDV | MySQL = Retaguarda/Sync)
engine_sqlite = create_engine(
    SQLITE_URL,
    connect_args={"check_same_thread": False},
    echo=settings.DEBUG,
)

engine_mysql = None
if settings.DATABASE_URL_MYSQL:
    engine_mysql = create_engine(
        settings.DATABASE_URL_MYSQL.strip(),
        pool_recycle=3600,
        pool_pre_ping=True,
        connect_args={"connect_timeout": 3},
        echo=settings.DEBUG,
    )

# Alias de compatibilidade: PDV sempre opera no SQLite local
engine = engine_sqlite


@event.listens_for(engine_sqlite, "connect")
def set_sqlite_pragma(dbapi_connection, connection_record):
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.execute("PRAGMA journal_mode=WAL")  # Melhora concorrência de leitura/escrita no PDV
    cursor.close()


def mysql_online() -> bool:
    """Testa em 2 segundos se o servidor MySQL configurado no .env está acessível."""
    if not engine_mysql or settings.DB_MODE == "sqlite":
        return False
    try:
        url = make_url(settings.DATABASE_URL_MYSQL.strip())
        conn = pymysql.connect(
            host=url.host or "localhost",
            user=url.username,
            password=url.password or "",
            port=url.port or 3306,
            connect_timeout=2,
        )
        conn.close()
        return True
    except Exception:
        return False


def get_active_engine():
    """O PDV sempre considera o banco local (SQLite) como principal."""
    return engine_sqlite

def sincronizar_numeracao_inicial(session_sq: Session, session_my: Session) -> None:
    """Garante que SQLite e MySQL comecem sempre com o maior ultimo_nnf entre eles."""
    nums_sq = session_sq.exec(select(NfeNumeracao)).all()
    nums_my = session_my.exec(select(NfeNumeracao)).all()

    mapa_my = {
        (n.emitente_id, n.terminal_id, n.modelo, str(n.serie), str(n.tpamb)): n
        for n in nums_my
    }

    alterou_sq = False
    alterou_my = False

    for sq in nums_sq:
        chave = (sq.emitente_id, sq.terminal_id, sq.modelo, str(sq.serie), str(sq.tpamb))
        my = mapa_my.get(chave)
        if my:
            maior = max(int(sq.ultimo_nnf or 0), int(my.ultimo_nnf or 0))
            if int(sq.ultimo_nnf or 0) < maior:
                sq.ultimo_nnf = maior
                session_sq.add(sq)
                alterou_sq = True
            if int(my.ultimo_nnf or 0) < maior:
                my.ultimo_nnf = maior
                session_my.add(my)
                alterou_my = True

    if alterou_sq:
        session_sq.commit()
    if alterou_my:
        session_my.commit()

def inicializar_bancos() -> None:
    #"""Cria exclusivamente as tabelas oficiais no SQLite (principal) e no MySQL (se ativo)."""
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
        ParDigital.__table__,
        RegimeTributario.__table__,
        VigenciaTributariaRT.__table__,
        RegraCreditoRegime.__table__,
        Servico.__table__,
        Nfse.__table__,
        OrdemServico.__table__,
        OrdemServicoItem.__table__,
        ParametroNfseMunicipio.__table__,
        CorrelacaoCnaeServico.__table__,
        EmitenteCnae.__table__,
        CatalogoOficialLc116Nbs.__table__,            
    ]
    insp = inspect(engine_sqlite)
    tabelas_existentes = set(insp.get_table_names())
    instalacao_nova = len(tabelas_existentes) == 0

    if instalacao_nova:
        SQLModel.metadata.create_all(engine_sqlite, tables=tabelas_oficiais)
        with Session(engine_sqlite) as session_sq:
            executar_todos_seeds_iniciais(session_sq)
            seed_parametro_nfse_inicial(session_sq)
            session_sq.commit()
    else:
        tabelas_faltantes = [t for t in tabelas_oficiais if t.name not in tabelas_existentes]
        if tabelas_faltantes:
            SQLModel.metadata.create_all(engine_sqlite, tables=tabelas_faltantes)
        sincronizar_colunas_faltantes(engine_sqlite, tabelas_oficiais)

    # Garante o seed da precificação RT no SQLite (mesmo se a tabela foi criada vazia antes)
    with Session(engine_sqlite) as session_sq:
        seed_precificacao_rt(session_sq)

    # Faz a mesma verificação segura no MySQL quando estiver online
    if settings.DB_MODE in ("hybrid", "mysql") and mysql_online():
        try:
            url = make_url(settings.DATABASE_URL_MYSQL.strip())
            conn = pymysql.connect(
                host=url.host or "localhost",
                user=url.username,
                password=url.password or "",
                port=url.port or 3306,
                connect_timeout=2,
            )
            with conn.cursor() as cur:
                cur.execute(
                    f"CREATE DATABASE IF NOT EXISTS `{url.database}` "
                    f"CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;"
                )
            conn.close()

            insp_my = inspect(engine_mysql)
            existentes_my = set(insp_my.get_table_names())
            if len(existentes_my) == 0:
                SQLModel.metadata.create_all(engine_mysql, tables=tabelas_oficiais)
                with Session(engine_mysql) as session_my:
                    executar_todos_seeds_iniciais(session_my)
                    seed_parametro_nfse_inicial(session_my)
                    session_my.commit()
            else:
                faltantes_my = [t for t in tabelas_oficiais if t.name not in existentes_my]
                if faltantes_my:
                    SQLModel.metadata.create_all(engine_mysql, tables=faltantes_my)
                sincronizar_colunas_faltantes(engine_mysql, tabelas_oficiais)

                with engine_mysql.begin() as conn_my:
                    for tabela in tabelas_oficiais:
                        if tabela.name in existentes_my:
                            cols_my = {c["name"] for c in insp_my.get_columns(tabela.name)}
                            for col in tabela.columns:
                                if col.name not in cols_my:
                                    tipo_sql = col.type.compile(dialect=engine_mysql.dialect)
                                    conn_my.execute(
                                        text(f"ALTER TABLE `{tabela.name}` ADD COLUMN `{col.name}` {tipo_sql} NULL")
                                    )

            # Garante o seed da precificação RT diretamente no MySQL
            with Session(engine_mysql) as session_my:
                seed_precificacao_rt(session_my)
            # ---> AQUI: Alinha a numeração (ultimo_nnf) entre SQLite e MySQL <---
            with Session(engine_sqlite) as session_sq, Session(engine_mysql) as session_my:
                sincronizar_numeracao_inicial(session_sq, session_my)
            from backend.service.OrdemServico.sync_rt_os_service import sincronizar_tabelas_rt_e_os
            sincronizar_tabelas_rt_e_os()
        except Exception as e:
            print(f"[AVISO] Falha ao verificar estrutura no MySQL: {e}")
            traceback.print_exc()
# Alias para manter compatibilidade caso algum script chame init_db()
init_db = inicializar_bancos

def get_session():
    """Entrega sessão local (SQLite) para operação rápida e offline-first do PDV."""
    with Session(engine_sqlite) as session:
        yield session


def get_mysql_session():
    """Entrega sessão remota (MySQL) exclusivamente para rotinas de sincronização."""
    if not engine_mysql:
        raise RuntimeError("DATABASE_URL_MYSQL não configurada no .env.")
    with Session(engine_mysql) as session:
        yield session
