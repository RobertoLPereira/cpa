from decimal import Decimal, ROUND_HALF_UP
from sqlmodel import Session, select
from backend.models.model_unificado import (
    Produto,
    NfeItemImposto,
    NaturezaOperacao,
    ClassificacaoTributariaSvrs,
    CronogramaTransicaoIbsCbs,
)


def _d2(val: Decimal) -> Decimal:
    return val.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _buscar_cclasstrib_svrs(session: Session, termo_busca: str, cst_fallback: str, cclass_fallback: str):
    """Consulta a tabela oficial SVRS carregada no banco para obter CST e cClassTrib."""
    stmt = select(ClassificacaoTributariaSvrs).where(
        ClassificacaoTributariaSvrs.descricao_oficial.ilike(f"%{termo_busca}%")
    )
    reg = session.exec(stmt).first()
    if reg:
        return reg.cst, reg.cclasstrib
    return cst_fallback, cclass_fallback


def seed_naturezas_operacao(session: Session) -> None:
    """Cria as naturezas de operação padrão da LC 214/2025 vinculadas à tabela SVRS."""
    cst_bonif, cclass_bonif = _buscar_cclasstrib_svrs(session, "bonifica", "410", "410001")
    cst_transf, cclass_transf = _buscar_cclasstrib_svrs(session, "transfer", "410", "410002")
    cst_amostra, cclass_amostra = _buscar_cclasstrib_svrs(session, "amostra", "410", "410003")

    padroes = [
        {
            "codigo": "VENDA",
            "descricao": "Venda de Mercadoria (Art. 4º LC 214/2025 - Onerosa)",
            "cfop_padrao": "5102",
            "ibscbs_cst": "000",
            "ibscbs_cclasstrib": "000001",
            "tributar_ibscbs": 1,
            "usar_valor_mercado_vbc": 0,
        },
        {
            "codigo": "BONIF_VENDA",
            "descricao": "Bonificação na Mesma Nota de Venda (Art. 5º - Não Tributada)",
            "cfop_padrao": "5910",
            "ibscbs_cst": cst_bonif,
            "ibscbs_cclasstrib": cclass_bonif,
            "tributar_ibscbs": 0,
            "usar_valor_mercado_vbc": 0,
        },
        {
            "codigo": "VENDA_FUNC",
            "descricao": "Venda Funcionário/Sócio Abaixo do Mercado (Art. 5º - vBC Mercado)",
            "cfop_padrao": "5102",
            "ibscbs_cst": "000",
            "ibscbs_cclasstrib": "000001",
            "tributar_ibscbs": 1,
            "usar_valor_mercado_vbc": 1,
        },
        {
            "codigo": "TRANSF",
            "descricao": "Transferência entre Estabelecimentos (Art. 6º - Não Incidência)",
            "cfop_padrao": "5152",
            "ibscbs_cst": cst_transf,
            "ibscbs_cclasstrib": cclass_transf,
            "tributar_ibscbs": 0,
            "usar_valor_mercado_vbc": 0,
        },
        {
            "codigo": "AMOSTRA",
            "descricao": "Remessa de Amostra Grátis (Art. 6º - Não Incidência)",
            "cfop_padrao": "5911",
            "ibscbs_cst": cst_amostra,
            "ibscbs_cclasstrib": cclass_amostra,
            "tributar_ibscbs": 0,
            "usar_valor_mercado_vbc": 0,
        },
        {
            "codigo": "DOACAO_REL",
            "descricao": "Doação para Partes Relacionadas (Art. 5º - Tributada)",
            "cfop_padrao": "5910",
            "ibscbs_cst": "000",
            "ibscbs_cclasstrib": "000001",
            "tributar_ibscbs": 1,
            "usar_valor_mercado_vbc": 1,
        },
    ]

    for item in padroes:
        existe = session.exec(
            select(NaturezaOperacao).where(NaturezaOperacao.codigo == item["codigo"])
        ).first()
        if not existe:
            session.add(NaturezaOperacao(**item))
    session.commit()


def calcular_imposto_ibscbs_item(
    session: Session,
    nfe_item_id: str,
    produto: Produto,
    quantidade: Decimal,
    valor_total_cobrado: Decimal,
    desconto_item: Decimal,
    natureza: NaturezaOperacao,
    eh_bonificacao_na_venda: bool = False,
    ano_exercicio: int = 2026,
) -> NfeItemImposto:
    """Calcula e retorna o objeto NfeItemImposto conforme LC 214/2025."""
    # 1. Regra Art. 5º: Item bonificado dentro da mesma venda assume a natureza BONIF_VENDA
    nat_efetiva = natureza
    if eh_bonificacao_na_venda:
        nat_bonif = session.exec(
            select(NaturezaOperacao).where(NaturezaOperacao.codigo == "BONIF_VENDA")
        ).first()
        if nat_bonif:
            nat_efetiva = nat_bonif

    # 2. Define CST / cClassTrib (prioriza imunidade/regra específica do produto se for venda normal)
    if nat_efetiva.tributar_ibscbs == 0:
        cst_final = nat_efetiva.ibscbs_cst
        cclass_final = nat_efetiva.ibscbs_cclasstrib
        vbc_ibscbs = Decimal("0.00")
        p_ibs_uf = Decimal("0.0000")
        p_ibs_mun = Decimal("0.0000")
        p_cbs = Decimal("0.0000")
    else:
        cst_final = produto.ibscbs_cst or nat_efetiva.ibscbs_cst
        cclass_final = produto.ibscbs_cclasstrib or nat_efetiva.ibscbs_cclasstrib

        # Art. 5º: Venda a funcionário/sócio a preço de custo exige vBC pelo valor de mercado
        if nat_efetiva.usar_valor_mercado_vbc == 1:
            vbc_ibscbs = _d2(produto.vuncom * quantidade)
        else:
            vbc_ibscbs = _d2(max(Decimal("0.00"), valor_total_cobrado - desconto_item))

        # Busca alíquotas do cronograma de transição (2026–2033) ou do produto
        crono = session.get(CronogramaTransicaoIbsCbs, ano_exercicio)
        p_ibs_uf = crono.p_ibs_uf_ref if crono else produto.ibs_pibsuf
        p_ibs_mun = crono.p_ibs_mun_ref if crono else Decimal("0.0000")
        p_cbs = crono.p_cbs_ref if crono else produto.cbs_pcbs

        # Aplica redução de alíquota (ibscbs_pred) se houver benefício no produto
        fator_red = Decimal("1.00") - (produto.ibscbs_pred / Decimal("100.00"))
        p_ibs_uf = (p_ibs_uf * fator_red).quantize(Decimal("0.0001"))
        p_ibs_mun = (p_ibs_mun * fator_red).quantize(Decimal("0.0001"))
        p_cbs = (p_cbs * fator_red).quantize(Decimal("0.0001"))

    v_ibs_uf = _d2(vbc_ibscbs * (p_ibs_uf / Decimal("100.00")))
    v_ibs_mun = _d2(vbc_ibscbs * (p_ibs_mun / Decimal("100.00")))
    v_ibs = v_ibs_uf + v_ibs_mun
    v_cbs = _d2(vbc_ibscbs * (p_cbs / Decimal("100.00")))

    return NfeItemImposto(
        nfe_item_id=nfe_item_id,
        ibscbs_cst=cst_final,
        ibscbs_cclasstrib=cclass_final,
        ibscbs_pred=produto.ibscbs_pred,
        ibscbs_vbc=vbc_ibscbs,
        ibs_pibsuf=p_ibs_uf,
        ibs_vibsuf=v_ibs_uf,
        ibs_pibsmun=p_ibs_mun,
        ibs_vibsmun=v_ibs_mun,
        ibs_vibs=v_ibs,
        cbs_pcbs=p_cbs,
        cbs_vcbs=v_cbs,
    )
