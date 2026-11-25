import csv
import io
from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Dict, List, Optional
from sqlmodel import Session, select
from sqlalchemy import or_
from backend.models.model_unificado import NfeEntrada, NfeEntradaItem, Produto

# Prefixos NCM elegíveis na Hipótese II (Art. 605, II - Medicamentos/Perfumaria/Autopeças/Cigarros)
PREFIXOS_LISTA_FECHADA_II = {
    "3003": "5", "3004": "5", "3303": "5", "3304": "5", "3305": "5", "3306": "5", "3307": "5", "3401": "5",
    "8429": "6", "8701": "6", "8702": "6", "8703": "6", "8704": "6", "8708": "6", "4011": "6", "4013": "6",
    "2402": "8",
}

def buscar_lastro_nfe(session: Session, prod: Produto, qtd_alvo: Decimal) -> tuple[str, str]:
    """Rastreia as últimas NF-es de entrada (PEPS) que comprovam o saldo em estoque."""
    stmt = (
        select(NfeEntrada.chnfe, NfeEntradaItem.qtd_estoque_entrada, NfeEntradaItem.pis_cst)
        .join(NfeEntrada, NfeEntradaItem.nfe_entrada_id == NfeEntrada.id)
        .where(
            or_(
                NfeEntradaItem.produto_id == prod.id,
                NfeEntradaItem.cprod_forn == prod.cprod,
            ),
            NfeEntrada.status_entrada != "CANCELADA",
        )
        .order_by(NfeEntrada.dhemi.desc())
    )
    entradas = session.exec(stmt).all()
    chaves, acumulado, pis_cst_ult = [], Decimal("0"), "01"

    for idx, (chnfe, qtd_ent, pis_cst) in enumerate(entradas):
        if idx == 0 and pis_cst:
            pis_cst_ult = str(pis_cst).zfill(2)
        if chnfe and chnfe not in chaves:
            chaves.append(chnfe)
        acumulado += Decimal(str(qtd_ent or 0))
        if acumulado >= qtd_alvo:
            break

    return "; ".join(chaves), pis_cst_ult

def classificar_item_cbs(prod: Produto, hipotese: str, pis_cst: str, tem_nf: bool) -> tuple[int, Optional[str], str, Decimal]:
    """Aplica as regras dos Arts. 605 e 607 do Regulamento da CBS."""
    if not tem_nf:
        return 0, "Sem NF-e de aquisição localizável (Art. 606)", "1", Decimal("0.0000")

    ncm4 = "".join(filter(str.isdigit, str(prod.ncm or "")))[:4]
    eh_importado = str(prod.icms_orig or "0") in ("1", "2", "6", "7")

    if hipotese == "2":
        cod_f150 = PREFIXOS_LISTA_FECHADA_II.get(ncm4)
        if not cod_f150:
            return 0, "Fora da lista fechada da Hipótese II (Art. 605, II)", "5", Decimal("0.0000")
        aliq = Decimal("0.0000") if eh_importado else Decimal("9.2500")
        return 1, None, cod_f150, aliq

    if pis_cst in ("04", "05", "06", "07", "08", "09"):
        return 0, f"Aquisição com alíquota zero/isenta/monofásica (CST PIS {pis_cst})", "1", Decimal("0.0000")

    if eh_importado:
        cod_f150 = "2" if hipotese == "1" else "4"
        return 1, "Importado: informar PIS/COFINS-Importação pago (sem adicional)", cod_f150, Decimal("0.0000")

    cod_f150 = "1" if hipotese == "1" else "3"
    return 1, None, cod_f150, Decimal("9.2500")

def gerar_csv_memoria_cbs(itens: List[Dict[str, Any]]) -> str:
    """Gera a planilha CSV item a item exigida pelo Decreto 13.194/2026 (guarda 5 anos)."""
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";")
    w.writerow([
        "CODIGO", "DESCRICAO", "NCM", "UNIDADE", "ORIGEM", "CST_PIS_AQUISICAO",
        "QTD_SISTEMA", "QTD_CONTADA", "CUSTO_UNITARIO", "CUSTO_TOTAL",
        "ELEGIVEL_CBS", "CODIGO_TABELA_F150", "ALIQUOTA_CREDITO", "VALOR_CREDITO_CBS",
        "PARCELA_1_12", "MOTIVO_EXCLUSAO", "CHAVES_NFE_AQUISICAO_LASTRO",
    ])
    for it in itens:
        parc = (Decimal(str(it["valor_credito_cbs"])) / Decimal("12")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        w.writerow([
            it["cprod"], it["xprod"], it["ncm"], it["ucom"],
            "IMPORTADO" if it["icms_orig"] in ("1", "2", "6", "7") else "NACIONAL",
            it["pis_cst_aquisicao"], it["qtd_sistema"], it["qtd_contada"],
            it["custo_unitario"], it["custo_total"],
            "SIM" if it["elegivel_credito"] == 1 else "NAO",
            it["codigo_tabela_f150"], it["aliquota_credito"], it["valor_credito_cbs"],
            parc, it["motivo_exclusao"] or "", it["chaves_nfe_lastro"] or "",
        ])
    return buf.getvalue()
