from decimal import Decimal
from sqlmodel import Session, select

from backend.models.model_unificado import (
    ClassificacaoTributariaSvrs,
    CronogramaTransicaoIbsCbs,
    RegraIbscbsNcm,
)
from backend.models.regimeTributario import RegimeTributario, seed_regime_tributario
from backend.service.natureza_fiscal_service import seed_naturezas_operacao
from backend.service.service_usuario import seed_usuario_suporte
from backend.suporte.validador_malha_sefaz import SEED_SVRS_ESSENCIAIS

SEED_CRONOGRAMA = [
    (2026, "Ano Teste (0,1% IBS + 0,9% CBS Informativo)", "0.1000", "0.0000", "0.9000", "0.00", 0, 0),
    (2027, "Extinção PIS/COFINS e Entrada CBS Cheia", "0.1000", "0.0000", "9.5000", "0.00", 1, 1),
    (2029, "Início Transição ICMS/ISS (90% ICMS / 10% IBS)", "1.7700", "0.0000", "9.5000", "10.00", 1, 1),
    (2030, "Transição ICMS/ISS (80% ICMS / 20% IBS)", "3.5400", "0.0000", "9.5000", "20.00", 1, 1),
    (2031, "Transição ICMS/ISS (70% ICMS / 30% IBS)", "5.3100", "0.0000", "9.5000", "30.00", 1, 1),
    (2032, "Transição ICMS/ISS (60% ICMS / 40% IBS)", "7.0800", "0.0000", "9.5000", "40.00", 1, 1),
    (2033, "Vigência Integral IBS/CBS (Extinção ICMS/ISS)", "17.7000", "0.0000", "9.5000", "100.00", 1, 1),
]
SEED_REGIME_TRIBUTARIO = [
    (1,"Simples Nacional"),(2,"Simples Nacional (Excesso Sublimite)"),(3,"Regime Normal (Lucro Presumido / Real)"),
]
SEED_REGRAS_NCM = [
    ("1006", "ANEXO_I_CESTA_BASICA", "200", "200001", "100.0000", "Arroz"),
    ("0713", "ANEXO_I_CESTA_BASICA", "200", "200001", "100.0000", "Feijão e leguminosas secas"),
    ("0401", "ANEXO_I_CESTA_BASICA", "200", "200001", "100.0000", "Leite fluido"),
    ("0402", "ANEXO_I_CESTA_BASICA", "200", "200001", "100.0000", "Leite em pó"),
    ("0405", "ANEXO_I_CESTA_BASICA", "200", "200001", "100.0000", "Manteiga"),
    ("1517", "ANEXO_I_CESTA_BASICA", "200", "200001", "100.0000", "Margarina"),
    ("1701", "ANEXO_I_CESTA_BASICA", "200", "200001", "100.0000", "Açúcar"),
    ("0901", "ANEXO_I_CESTA_BASICA", "200", "200001", "100.0000", "Café"),
    ("1101", "ANEXO_I_CESTA_BASICA", "200", "200001", "100.0000", "Farinha de trigo"),
    ("1102", "ANEXO_I_CESTA_BASICA", "200", "200001", "100.0000", "Farinha de milho / mandioca"),
    ("1902", "ANEXO_I_CESTA_BASICA", "200", "200001", "100.0000", "Massas alimentícias"),
    ("1905", "ANEXO_I_CESTA_BASICA", "200", "200001", "100.0000", "Pão comum"),
    ("0201", "ANEXO_I_CESTA_BASICA", "200", "200001", "100.0000", "Carnes bovinas"),
    ("0203", "ANEXO_I_CESTA_BASICA", "200", "200001", "100.0000", "Carnes suínas"),
    ("0207", "ANEXO_I_CESTA_BASICA", "200", "200001", "100.0000", "Carnes de aves"),
    ("0407", "ANEXO_I_CESTA_BASICA", "200", "200001", "100.0000", "Ovos"),
    ("0406", "ANEXO_VII_RED_60", "200", "200010", "60.0000", "Queijos e requeijão"),
    ("1507", "ANEXO_VII_RED_60", "200", "200010", "60.0000", "Óleo de soja"),
    ("3306", "ANEXO_VII_RED_60", "200", "200010", "60.0000", "Creme dental / higiene bucal"),
    ("3401", "ANEXO_VII_RED_60", "200", "200010", "60.0000", "Sabonetes"),
    ("4818", "ANEXO_VII_RED_60", "200", "200010", "60.0000", "Papel higiênico"),
]

def executar_todos_seeds_iniciais(session: Session) -> None:
    """Executa todos os seeds necessários para instalação limpa na ordem de dependência."""
    # 1. Tabela SVRS (deve vir antes de naturezas_operacao)
    if not session.exec(select(ClassificacaoTributariaSvrs)).first():
        for row in SEED_SVRS_ESSENCIAIS:
            session.add(ClassificacaoTributariaSvrs(
                cclasstrib=row[0],
                descricao_oficial=row[1],
                cst=row[2],
                descricao_cst=row[3],
                red_ibs=row[4],
                red_cbs=row[5],
                tipo_aliquota=row[6],
                usado_nfe=row[7],
                base_legal=row[8],
            ))
        session.flush()

    # 2. Naturezas de Operação (dependem da tabela SVRS)
    seed_naturezas_operacao(session)
    # 2.1 Regime Tributário
    seed_regime_tributario(session)

    # 3. Cronograma da Reforma Tributária (2026-2033)
    if not session.exec(select(CronogramaTransicaoIbsCbs)).first():
        for ano, desc, p_ibs_uf, p_ibs_mun, p_cbs, p_red_icms, ext_pis, soma_vnf in SEED_CRONOGRAMA:
            session.add(CronogramaTransicaoIbsCbs(
                ano=ano,
                descricao_fase=desc,
                p_ibs_uf_ref=Decimal(p_ibs_uf),
                p_ibs_mun_ref=Decimal(p_ibs_mun),
                p_cbs_ref=Decimal(p_cbs),
                perc_reducao_icms=Decimal(p_red_icms),
                extinguir_pis_cofins=ext_pis,
                somar_ibscbs_vnf=soma_vnf,
            ))
    # 4. Regras básicas NCM LC 214
    if not session.exec(select(RegraIbscbsNcm)).first():
        for pref, anexo, cst, cclass, red, desc in SEED_REGRAS_NCM:
            session.add(RegraIbscbsNcm(
                ncm_prefixo=pref,
                anexo_lc214=anexo[:20],
                descricao_regra=desc[:150],
                ibscbs_cst=cst,
                cclasstrib=cclass,
                perc_reducao=Decimal(red),
            ))

    # 5. Usuário SUPORTE para primeiro login
    seed_usuario_suporte(session)

    # 6. Regisme Tributario
    if not session.exec(select(RegimeTributario)).first():
        for id_reg, denominacao in SEED_REGIME_TRIBUTARIO:
            session.add(RegimeTributario(
                id=id_reg,
                denominacao=denominacao[:50],
            ))
        session.flush()