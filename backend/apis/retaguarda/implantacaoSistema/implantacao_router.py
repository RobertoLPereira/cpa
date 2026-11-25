from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlmodel import Session, select

from backend.apis.mysql.orm.database_unificado import get_session
from backend.models.fiscal_ncm_models import NcmConhecimentoFiscal
from backend.models.model_unificado import (
    ClassificacaoTributariaSvrs,
    CronogramaTransicaoIbsCbs,
    Emitente,
    NaturezaOperacao,
    NfeNumeracao,
    Produto,
    RegraIbscbsNcm,
    Usuario,
)

router = APIRouter(prefix="/retaguarda/instalacao/implantacao", tags=["Retaguarda - Assistente Implantação"])

@router.get("/checklist")
def obter_checklist_implantacao(session: Session = Depends(get_session)):
    emitente = session.exec(select(Emitente)).first()
    qtd_svrs = session.exec(select(func.count()).select_from(ClassificacaoTributariaSvrs)).one()
    qtd_regras_ncm = session.exec(select(func.count()).select_from(RegraIbscbsNcm)).one()
    qtd_cronograma = session.exec(select(func.count()).select_from(CronogramaTransicaoIbsCbs)).one()
    qtd_naturezas = session.exec(select(func.count()).select_from(NaturezaOperacao)).one()
    qtd_tipi_ibpt = session.exec(select(func.count()).select_from(NcmConhecimentoFiscal)).one()
    qtd_series = session.exec(select(func.count()).select_from(NfeNumeracao)).one()
    qtd_caixas_usr = session.exec(
        select(func.count()).select_from(Usuario).where(func.upper(Usuario.usua_grupo_geral) == "CAIXA")
    ).one()
    qtd_produtos = session.exec(select(func.count()).select_from(Produto)).one()

    etapas = [
        {
            "ordem": 1,
            "titulo": "Dados da Loja (Emitente) & Certificado / CSC",
            "descricao": "Cadastra CNPJ, IE, endereço, regime (CRT) e CSC. Pode ser feito importando o 1º XML de compra ou manualmente.",
            "concluido": emitente is not None,
            "detalhe": f"{emitente.xnome} (CNPJ: {emitente.cnpj})" if emitente else "Pendente: nenhum emitente cadastrado",
            "acao_label": "Importar 1º XML",
            "acao_js": "window.retImportaNFeCompra.abrir()",
            "acao_sec_label": "Editar Emitente",
            "acao_sec_js": "window.retEmitente.abrir()",
        },
        {
            "ordem": 2,
            "titulo": "Carga Tabela Oficial SVRS (cClassTrib)",
            "descricao": "Importa os códigos oficiais de classificação tributária IBS/CBS (tabela-cclasstrib CSV).",
            "concluido": qtd_svrs > 15,
            "detalhe": f"{qtd_svrs} classificações SVRS carregadas",
            "acao_label": "Importar CCLASStRIB (CSV)",
            "acao_js": "window.retSaneamento.abrir('importar_svrs')",
        },
        {
            "ordem": 3,
            "titulo": "Carga Base Mestra NCM (TIPI + IBPT + NESH)",
            "descricao": "Alimenta a inteligência fiscal de NCMs, alíquotas IPI e carga tributária aproximada. Baixe a tabela TIPI,IBPT e NESH do site oficial",
            "concluido": qtd_tipi_ibpt > 0,
            "detalhe": f"{qtd_tipi_ibpt} NCMs indexados na base mestra",
            "acao_label": "Importar TIPI / IBPT",
            "acao_js": "window.retSaneamento.abrir('importar_tipi')",
        },
        {
            "ordem": 4,
            "titulo": "Regras LC 214/2025, Cronograma & Naturezas Fiscais",
            "descricao": "Valida anexos de redução (Cesta Básica / 60%), cronograma 2026–2033 e naturezas de operação.",
            "concluido": qtd_regras_ncm > 0 and qtd_cronograma > 0 and qtd_naturezas > 0,
            "detalhe": f"Regras NCM: {qtd_regras_ncm} | Cronograma: {qtd_cronograma} anos | Naturezas: {qtd_naturezas}",
            "acao_label": "Conferir Naturezas",
            "acao_js": "window.retNaturezasFiscais.abrir()",
        },
        {
            "ordem": 5,
            "titulo": "Numeração NF-e / NFC-e & Operadores de Caixa",
            "descricao": "Define terminal (ex: CAIXA-01), série fiscal, última nota emitida e pelo menos (1) um usuário no grupo geral = a (CAIXA).",
            "concluido": qtd_series > 0 and qtd_caixas_usr > 0,
            "detalhe": f"Séries ativas: {qtd_series} | Operadores CAIXA: {qtd_caixas_usr}",
            "acao_label": "Configurar Séries",
            "acao_js": "window.retNumeracaoNFe.abrir()",
            "acao_sec_label": "Cadastrar Usuários",
            "acao_sec_js": "window.retUsuarios.abrirLista()",
        },
        {
            "ordem": 6,
            "titulo": "Catálogo de Produtos, Saneamento Fiscal & Sync PDV",
            "descricao": "Importa mercadorias via XML, aplica regras da Reforma Tributária nos produtos e sincroniza SQLite.",
            "concluido": qtd_produtos > 0,
            "detalhe": f"{qtd_produtos} produtos cadastrados no catálogo",
            "acao_label": "Executar Saneamento Fiscal",
            "acao_js": "window.retSaneamento.abrir()",
            "acao_sec_label": "Sincronizar Bancos",
            "acao_sec_js": "window.retImportaNFeCompra.sincronizarAgora()",
        },
    ]

    concluidas = sum(1 for e in etapas if e["concluido"])
    return {
        "total_etapas": len(etapas),
        "concluidas": concluidas,
        "pronto_para_venda": concluidas == len(etapas),
        "etapas": etapas,
    }
