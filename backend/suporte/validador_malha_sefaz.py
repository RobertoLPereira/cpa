import csv
import io
from decimal import Decimal
from typing import Optional
from sqlmodel import Field, Session, SQLModel, select

from backend.models.model_unificado import ClassificacaoTributariaSvrs

# Seed oficial SVRS IT 2025.002 v1.71 para os códigos essenciais do varejo/supermercado
SEED_SVRS_ESSENCIAIS = [
    ("000001", "Situações tributadas integralmente pelo IBS e CBS.", "000", "Tributação integral", Decimal("0.00"), Decimal("0.00"), "Padrão", "Sim", "art. 4º"),
    ("200003", "Vendas de produtos destinados à alimentação humana (Anexo I)", "200", "Alíquota reduzida", Decimal("100.00"), Decimal("100.00"), "Padrão", "Sim", "art. 125"),
    ("200009", "Fornecimento dos medicamentos registrados na Anvisa", "200", "Alíquota reduzida", Decimal("100.00"), Decimal("100.00"), "Padrão", "Sim", "art. 146"),
    ("200013", "Fornecimento de tampões higiênicos, absorventes higiênicos internos ou externos", "200", "Alíquota reduzida", Decimal("100.00"), Decimal("100.00"), "Padrão", "Sim", "art. 147"),
    ("200014", "Fornecimento dos produtos hortícolas, frutas e ovos (Anexo XV)", "200", "Alíquota reduzida", Decimal("100.00"), Decimal("100.00"), "Padrão", "Sim", "art. 148"),
    ("200032", "Fornecimento dos medicamentos registrados na Anvisa (redução 60%)", "200", "Alíquota reduzida", Decimal("60.00"), Decimal("60.00"), "Padrão", "Sim", "art. 133"),
    ("200034", "Fornecimento dos alimentos destinados ao consumo humano (Anexo VII)", "200", "Alíquota reduzida", Decimal("60.00"), Decimal("60.00"), "Padrão", "Sim", "art. 135"),
    ("200035", "Fornecimento dos produtos de higiene pessoal e limpeza (Anexo VIII)", "200", "Alíquota reduzida", Decimal("60.00"), Decimal("60.00"), "Padrão", "Sim", "art. 136"),
    ("200036", "Fornecimento de produtos agropecuários, aquícolas, pesqueiros in natura", "200", "Alíquota reduzida", Decimal("60.00"), Decimal("60.00"), "Padrão", "Sim", "art. 137"),
    ("200038", "Fornecimento dos insumos agropecuários e aquícolas (Anexo IX)", "200", "Alíquota reduzida", Decimal("60.00"), Decimal("60.00"), "Padrão", "Sim", "art. 138"),
    ("200047", "Bares e Restaurantes", "200", "Alíquota reduzida", Decimal("40.00"), Decimal("40.00"), "Padrão", "Sim", "art. 275"),
    ("410001", "Fornecimento de bonificações quando constem no documento fiscal", "410", "Imunidade e não incidência", Decimal("0.00"), Decimal("0.00"), "Sem alíquota", "Sim", "art. 5º"),
    ("410003", "Doações e amostras grátis sem contraprestação em benefício do doador", "410", "Imunidade e não incidência", Decimal("0.00"), Decimal("0.00"), "Sem alíquota", "Sim", "art. 6º"),
    ("620001", "Tributação monofásica sobre combustíveis", "620", "Tributação Monofásica", Decimal("0.00"), Decimal("0.00"), "Padrão", "Sim", "art. 172"),
    ("620006", "Tributação monofásica sobre combustíveis cobrada anteriormente", "620", "Tributação Monofásica", Decimal("0.00"), Decimal("0.00"), "Padrão", "Sim", "art. 180"),
]

def garantir_tabela_svrs(session: Session) -> None:
    ClassificacaoTributariaSvrs.__table__.create(session.get_bind(), checkfirst=True)
    existe = session.exec(select(ClassificacaoTributariaSvrs)).first()
    if not existe:
        for row in SEED_SVRS_ESSENCIAIS:
            session.add(ClassificacaoTributariaSvrs(
                cclasstrib=row[0], descricao_oficial=row[1], cst=row[2],
                descricao_cst=row[3], red_ibs=row[4], red_cbs=row[5],
                tipo_aliquota=row[6], usado_nfe=row[7], base_legal=row[8]
            ))
        session.commit()

def importar_csv_oficial_svrs(conteudo_csv: str, session: Session) -> int:
    """Importa o CSV oficial do Portal da Conformidade Fácil (separado por ';')."""
    ClassificacaoTributariaSvrs.__table__.create(session.get_bind(), checkfirst=True)
    reader = csv.DictReader(io.StringIO(conteudo_csv), delimiter=";")
    count = 0
    for r in reader:
        cod = str(r.get("cClassTrib") or "").strip().zfill(6)
        if not cod or not cod.isdigit():
            continue
        red_ibs = Decimal(str(r.get("Reducao aliquota IBS (%)") or "0").replace(",", "."))
        red_cbs = Decimal(str(r.get("Reducao aliquota CBS (%)") or "0").replace(",", "."))
        cst = str(r.get("CST") or "000").strip().zfill(3)

        reg = session.get(ClassificacaoTributariaSvrs, cod) or ClassificacaoTributariaSvrs(cclasstrib=cod, descricao_oficial="", cst=cst, descricao_cst="")
        reg.descricao_oficial = str(r.get("Descricao oficial") or "")[:500]
        reg.cst = cst
        reg.descricao_cst = str(r.get("Descricao do CST") or "")[:120]
        reg.red_ibs = red_ibs
        reg.red_cbs = red_cbs
        reg.tipo_aliquota = str(r.get("Tipo de aliquota") or "Padrão")[:40]
        reg.usado_nfe = str(r.get("Usado na NF-e") or "Sim")[:10]
        reg.base_legal = str(r.get("Base legal (LC 214/2025)") or "")[:60] or None
        reg.inicio_vigencia = str(r.get("Inicio de vigencia") or "")[:15] or None
        reg.fim_vigencia = str(r.get("Fim de vigencia") or "")[:15] or None
        session.add(reg)
        count += 1
    session.commit()
    return count
def validar_item_malha_sefaz(
    session: Session,
    ncm: str,
    ibscbs_cst: Optional[str],
    ibscbs_cclasstrib: Optional[str],
    ibscbs_pred: Decimal,
    modelo: str = "65",
    cean: Optional[str] = None,
    icms_cst: Optional[str] = None,
    cfop: Optional[str] = None,
    crt_emitente: str = "1",
) -> dict:
    """
    Executa a 'Malha Fina Local' antes de salvar/emitir o item, replicando
    as validações da NT 2025.002 v1.71 (SVRS) e evitando rejeições como 1034.
    """
    garantir_tabela_svrs(session)

    erros = []
    correcoes = {}

    # 1. Validação estrutural de NCM
    ncm_limpo = "".join(filter(str.isdigit, str(ncm or "")))
    if len(ncm_limpo) != 8 or ncm_limpo in {"00000000", "99999999", "11111111", "12345678"}:
        erros.append(f"NCM inválido ou genérico ('{ncm or 'VAZIO'}'). Deve conter 8 dígitos válidos.")

    # 2. Validação de cClassTrib na Tabela Oficial SVRS
    cclass = str(ibscbs_cclasstrib or "000001").strip().zfill(6)
    cst_informado = str(ibscbs_cst or "000").strip().zfill(3)
    pred_informado = Decimal(str(ibscbs_pred or "0.00")).quantize(Decimal("0.01"))

    reg_svrs = session.get(ClassificacaoTributariaSvrs, cclass)
    if not reg_svrs:
        erros.append(f"cClassTrib '{cclass}' não encontrado na Tabela Oficial SVRS (IT 2025.002).")
        correcoes["ibscbs_cst"] = "000"
        correcoes["ibscbs_cclasstrib"] = "000001"
        correcoes["ibscbs_pred"] = Decimal("0.00")
    else:
        # 2a. Verifica se é permitido na NF-e / NFC-e
        if str(reg_svrs.usado_nfe).strip().lower() != "sim":
            erros.append(
                f"cClassTrib '{cclass}' ({reg_svrs.descricao_oficial}) NÃO é permitido na NF-e/NFC-e (Usado na NF-e = Não)."
            )
            correcoes["ibscbs_cst"] = "000"
            correcoes["ibscbs_cclasstrib"] = "000001"
            correcoes["ibscbs_pred"] = Decimal("0.00")

        # 2b. Verifica coerência CST x cClassTrib
        if cst_informado != reg_svrs.cst:
            erros.append(
                f"Divergência CST x cClassTrib: '{cclass}' exige CST '{reg_svrs.cst}' ({reg_svrs.descricao_cst}), mas consta '{cst_informado}'."
            )
            correcoes["ibscbs_cst"] = reg_svrs.cst

        # 2c. Verifica coerência pRedAliq x cClassTrib (Bloqueia Rejeição 1034!)
        pred_oficial = Decimal(str(reg_svrs.red_ibs)).quantize(Decimal("0.01"))
        if pred_informado != pred_oficial:
            erros.append(
                f"Rejeição 1034 prevenida: cClassTrib '{cclass}' ({reg_svrs.descricao_oficial}) exige redução de {pred_oficial}%, mas está com {pred_informado}%."
            )
            correcoes["ibscbs_cst"] = reg_svrs.cst
            correcoes["ibscbs_pred"] = pred_oficial

    # 3. Coerência ICMS x CRT do Emitente
    if icms_cst:
        cst_icms = str(icms_cst).strip()
        if str(crt_emitente) == "1" and cst_icms in ("00", "20", "40", "41", "60"):
            sug_csosn = "500" if (cst_icms == "60" or str(cfop) == "5405") else "102"
            erros.append(f"Emitente Simples Nacional (CRT 1) não pode usar CST '{cst_icms}'; usar CSOSN '{sug_csosn}'.")
            correcoes["icms_cst"] = sug_csosn
        elif str(crt_emitente) != "1" and cst_icms in ("102", "103", "300", "400", "500"):
            sug_cst = "60" if (cst_icms == "500" or str(cfop) == "5405") else "00"
            erros.append(f"Emitente Regime Normal (CRT {crt_emitente}) não pode usar CSOSN '{cst_icms}'; usar CST '{sug_cst}'.")
            correcoes["icms_cst"] = sug_cst

    return {
        "valido": len(erros) == 0,
        "erros": erros,
        "correcoes": correcoes,
        "regra_svrs": reg_svrs.model_dump() if reg_svrs else None,
    }
