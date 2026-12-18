from sqlmodel import Session, select

from backend.apis.mysql.orm.database_unificado import engine_mysql, engine_sqlite, mysql_online

from backend.models.ordem_servico_models import ( CatalogoOficialLc116Nbs,
    CorrelacaoCnaeServico,
    EmitenteCnae,
    Nfse,
    OrdemServico,
    OrdemServicoItem,
    ParametroNfseMunicipio,
    Servico,
)
from backend.models.precificacao_rt_models import RegraCreditoRegime, VigenciaTributariaRT

def _upsert_registro(session_dest: Session, model_cls, obj_origem) -> None:
    """Copia ou atualiza um registro SQLModel no banco de destino preservando a chave primária."""
    dados = obj_origem.model_dump()
    pk_val = dados.get("id")
    existente = session_dest.get(model_cls, pk_val) if pk_val is not None else None
    if existente:
        for k, v in dados.items():
            setattr(existente, k, v)
        session_dest.add(existente)
    else:
        session_dest.add(model_cls(**dados))

def sincronizar_tabelas_rt_e_os() -> dict:
    """Sincroniza de forma segura (SQLite <-> MySQL) os cadastros RT/NFS-e e as OS/NFS-e emitidas."""
    if not engine_mysql or not mysql_online():
        return {"status": "OFFLINE", "mensagem": "MySQL inacessível no momento. Operando 100% no SQLite local."}

    resumo = {
        "vigencias_sync": 0,
        "regras_credito_sync": 0,
        "parametros_nfse_sync": 0,
        "emitente_cnaes_sync": 0,
        "correlacoes_cnae_sync": 0,
        "catalogo_nbs_sync": 0,
        "servicos_sync": 0,
        "nfse_enviadas": 0,
        "os_enviadas": 0,
    }

    with Session(engine_sqlite) as s_sq, Session(engine_mysql) as s_my:
        # 1. Configs RT & NFS-e: sincroniza bidirecionalmente priorizando o registro mais recente
        for model_cls, chave_resumo in [
            (ParametroNfseMunicipio, "parametros_nfse_sync"),
            (EmitenteCnae, "emitente_cnaes_sync"),
            (CorrelacaoCnaeServico, "correlacoes_cnae_sync"),
            (CatalogoOficialLc116Nbs, "catalogo_nbs_sync"),
            (Servico, "servicos_sync"),
        ]:
            itens_sq = s_sq.exec(select(model_cls)).all()
            itens_my = s_my.exec(select(model_cls)).all()
            # Se o SQLite teve edições locais, replica para o MySQL; senão puxa do MySQL
            origem, destino = (itens_sq, s_my) if len(itens_sq) >= len(itens_my) else (itens_my, s_sq)
            for item in origem:
                _upsert_registro(destino, model_cls, item)
                resumo[chave_resumo] += 1
            destino.commit()

        # 2. ParametroNfseMunicipio e Servico (compara atualizado_em para manter o mais novo)
        for model_cls, chave_resumo in [
            (ParametroNfseMunicipio, "parametros_nfse_sync"),
            (EmitenteCnae, "emitente_cnaes_sync"),
            (CorrelacaoCnaeServico, "correlacoes_cnae_sync"),
            (CatalogoOficialLc116Nbs, "catalogo_nbs_sync"),
            (Servico, "servicos_sync"),
        ]:
            mapa_sq = {x.id: x for x in s_sq.exec(select(model_cls)).all()}
            mapa_my = {x.id: x for x in s_my.exec(select(model_cls)).all()}
            todos_ids = set(mapa_sq.keys()) | set(mapa_my.keys())

            for reg_id in todos_ids:
                r_sq = mapa_sq.get(reg_id)
                r_my = mapa_my.get(reg_id)
                if r_sq and not r_my:
                    _upsert_registro(s_my, model_cls, r_sq)
                    resumo[chave_resumo] += 1
                elif r_my and not r_sq:
                    _upsert_registro(s_sq, model_cls, r_my)
                    resumo[chave_resumo] += 1
                elif r_sq and r_my:
                    dt_sq = str(getattr(r_sq, "atualizado_em", "") or "")
                    dt_my = str(getattr(r_my, "atualizado_em", "") or "")
                    if dt_sq > dt_my:
                        _upsert_registro(s_my, model_cls, r_sq)
                        resumo[chave_resumo] += 1
                    elif dt_my > dt_sq:
                        _upsert_registro(s_sq, model_cls, r_my)
                        resumo[chave_resumo] += 1
            s_sq.commit()
            s_my.commit()

        # 3. Documentos Emitidos no Terminal (SQLite -> MySQL): primeiro Nfse, depois OrdemServico e Itens
        for nfse_row in s_sq.exec(select(Nfse)).all():
            _upsert_registro(s_my, Nfse, nfse_row)
            resumo["nfse_enviadas"] += 1
        s_my.commit()

        for os_row in s_sq.exec(select(OrdemServico)).all():
            _upsert_registro(s_my, OrdemServico, os_row)
            resumo["os_enviadas"] += 1
        s_my.commit()

        for item_row in s_sq.exec(select(OrdemServicoItem)).all():
            _upsert_registro(s_my, OrdemServicoItem, item_row)
        s_my.commit()

    return {"status": "OK", "mensagem": "Sincronização RT & OS/NFS-e concluída!", "resumo": resumo}
