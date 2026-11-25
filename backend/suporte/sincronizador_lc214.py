import csv
from pathlib import Path
from sqlalchemy import text
from sqlmodel import Session, select

from backend.models.model_unificado import ClassificacaoTributariaSvrs
from backend.suporte.validador_malha_sefaz import garantir_tabela_svrs

# Matriz Normativa Padrão LC 214/2025 (alinhada aos códigos oficiais SVRS IT 2025.002)
REGRAS_LC214_PADRAO = [
    ("0201", "ANEXO_I", "Carnes bovinas frescas/refrigeradas", "200", "200003", 100.0),
    ("0202", "ANEXO_I", "Carnes bovinas congeladas", "200", "200003", 100.0),
    ("0203", "ANEXO_I", "Carnes suinas", "200", "200003", 100.0),
    ("0204", "ANEXO_I", "Carnes ovinas e caprinas", "200", "200003", 100.0),
    ("0207", "ANEXO_I", "Carnes de aves", "200", "200003", 100.0),
    ("02074300", "ANEXO_VII", "Foie gras (Excecao Anexo I - Red. 60%)", "200", "200034", 60.0),
    ("0302", "ANEXO_I", "Peixes frescos/refrigerados", "200", "200003", 100.0),
    ("0303", "ANEXO_I", "Peixes congelados", "200", "200003", 100.0),
    ("0304", "ANEXO_I", "Files de peixes", "200", "200003", 100.0),
    ("03021", "ANEXO_VII", "Salmao fresco/refrigerado (Excecao Anexo I - Red. 60%)", "200", "200034", 60.0),
    ("03031", "ANEXO_VII", "Salmao congelado (Excecao Anexo I - Red. 60%)", "200", "200034", 60.0),
    ("03023", "ANEXO_VII", "Atum fresco/refrigerado (Excecao Anexo I - Red. 60%)", "200", "200034", 60.0),
    ("03036300", "ANEXO_VII", "Bacalhau congelado (Excecao Anexo I - Red. 60%)", "200", "200034", 60.0),
    ("0401", "ANEXO_I", "Leite fluido", "200", "200003", 100.0),
    ("0402", "ANEXO_I", "Leite em po / formulas infantis", "200", "200003", 100.0),
    ("0403", "ANEXO_VII", "Iogurtes e leites fermentados", "200", "200034", 60.0),
    ("04051000", "ANEXO_I", "Manteiga", "200", "200003", 100.0),
    ("0406", "ANEXO_I", "Queijos (mussarela, minas, prato, coalho, ricota)", "200", "200003", 100.0),
    ("0407", "ANEXO_XV", "Ovos in natura", "200", "200014", 100.0),
    ("0409", "ANEXO_VII", "Mel natural", "200", "200034", 60.0),
    ("0701", "ANEXO_XV", "Batatas frescas/refrigeradas", "200", "200014", 100.0),
    ("0702", "ANEXO_XV", "Tomates frescos/refrigerados", "200", "200014", 100.0),
    ("0703", "ANEXO_XV", "Cebolas, alhos e alhos-poros", "200", "200014", 100.0),
    ("0705", "ANEXO_XV", "Alfaces e chicorias frescas", "200", "200014", 100.0),
    ("0706", "ANEXO_XV", "Cenouras, nabos e raizes comestiveis", "200", "200014", 100.0),
    ("071333", "ANEXO_I", "Feijoes comuns", "200", "200003", 100.0),
    ("0714", "ANEXO_XV", "Mandioca, inhame e raizes frescas", "200", "200014", 100.0),
    ("0801", "ANEXO_VII", "Coco ralado / castanhas", "200", "200034", 60.0),
    ("0803", "ANEXO_XV", "Bananas frescas", "200", "200014", 100.0),
    ("0805", "ANEXO_XV", "Frutas citricas (laranja, limao, tangerina)", "200", "200014", 100.0),
    ("0808", "ANEXO_XV", "Macas e peras frescas", "200", "200014", 100.0),
    ("0901", "ANEXO_I", "Cafe", "200", "200003", 100.0),
    ("0903", "ANEXO_I", "Erva-mate", "200", "200003", 100.0),
    ("1006", "ANEXO_I", "Arroz", "200", "200003", 100.0),
    ("11010010", "ANEXO_I", "Farinha de trigo", "200", "200003", 100.0),
    ("11022000", "ANEXO_I", "Farinha de milho / fuba", "200", "200003", 100.0),
    ("11041200", "ANEXO_I", "Aveia", "200", "200003", 100.0),
    ("11062000", "ANEXO_I", "Farinha de mandioca", "200", "200003", 100.0),
    ("1507", "ANEXO_VII", "Oleo de soja", "200", "200034", 60.0),
    ("1512", "ANEXO_VII", "Oleo de girassol / milho", "200", "200034", 60.0),
    ("15171000", "ANEXO_I", "Margarina", "200", "200003", 100.0),
    ("1601", "ANEXO_VII", "Salsichas, linguicas e embutidos", "200", "200034", 60.0),
    ("1602", "ANEXO_VII", "Mortadelas, presuntos e preparacoes de carne", "200", "200034", 60.0),
    ("17011400", "ANEXO_VII", "Acucar mascavo / bruto de cana (Red. 60%)", "200", "200034", 60.0),
    ("17019900", "ANEXO_I", "Acucar cristal e refinado", "200", "200003", 100.0),
    ("19021", "ANEXO_I", "Massas alimenticias secas", "200", "200003", 100.0),
    ("19030000", "ANEXO_I", "Tapioca e seus sucedaneos", "200", "200003", 100.0),
    ("19059090", "ANEXO_I", "Pao comum coccao massa farinha de trigo fermento biologico agua e sal", "200", "200003", 100.0),
    ("2009", "ANEXO_VII", "Sucos naturais de frutas/hortalicas", "200", "200034", 60.0),
    ("25010020", "ANEXO_I", "Sal de cozinha iodado", "200", "200003", 100.0),
    ("28289011", "ANEXO_VIII", "Agua sanitaria", "200", "200035", 60.0),
    ("3306", "ANEXO_VIII", "Creme dental e fio dental", "200", "200035", 60.0),
    ("3401", "ANEXO_VIII", "Sabonetes", "200", "200035", 60.0),
    ("48181000", "ANEXO_VIII", "Papel higienico", "200", "200035", 60.0),
    ("96032100", "ANEXO_VIII", "Escovas de dentes", "200", "200035", 60.0),
    ("9619", "ANEXO_VIII", "Absorventes e fraldas", "200", "200035", 60.0),
]


def sincronizar_e_carregar_regras_lc214(session: Session, pasta: Path) -> list[dict]:
    """Sincroniza via UPSERT (CSV externo ou matriz padrão) e devolve as regras validadas com a Tabela SVRS."""
    session.exec(text("DELETE FROM regras_ibscbs_ncm WHERE ncm_prefixo IN ('1905', '1701', '0405', '1517', '1101', '1902')"))

    regras_upsert = list(REGRAS_LC214_PADRAO)
    for csv_file in pasta.glob("*.csv"):
        if "ibpt" in csv_file.name.lower():
            continue
        with open(csv_file, mode="r", encoding="utf-8-sig", errors="replace") as f:
            if "cClassTrib" in f.readline():
                f.seek(0)
                for row in csv.DictReader(f, delimiter=";"):
                    r = {k.strip().lower(): (v or "").strip() for k, v in row.items() if k}
                    ncm_p = "".join(c for c in r.get("ncm", "") if c.isdigit())
                    cclass = r.get("cclasstrib", "").zfill(6)
                    if len(ncm_p) >= 2 and cclass.isdigit():
                        regras_upsert.append((
                            ncm_p,
                            r.get("anexo", "LC_214_OFICIAL")[:20],
                            r.get("descricao", r.get("descricao oficial", ""))[:150],
                            r.get("cst", "200").zfill(3),
                            cclass,
                            float((r.get("reducao", r.get("perc_reducao", "0")) or "0").replace(",", ".")),
                        ))

    for pref, anexo, desc, cst, cclass, pred in regras_upsert:
        existe = session.exec(text("SELECT id FROM regras_ibscbs_ncm WHERE ncm_prefixo = :p"), params={"p": pref}).first()
        sql = (
            "UPDATE regras_ibscbs_ncm SET anexo_lc214=:a, descricao_regra=:d, ibscbs_cst=:cst, cclasstrib=:cc, perc_reducao=:pr WHERE ncm_prefixo=:p"
            if existe else
            "INSERT INTO regras_ibscbs_ncm (ncm_prefixo, anexo_lc214, descricao_regra, ibscbs_cst, cclasstrib, perc_reducao) VALUES (:p, :a, :d, :cst, :cc, :pr)"
        )
        session.exec(text(sql), params={"p": pref, "a": anexo, "d": desc, "cst": cst, "cc": cclass, "pr": pred})
    session.commit()

    garantir_tabela_svrs(session)
    svrs_map = {str(obj.cclasstrib).strip().zfill(6): obj for obj in session.exec(select(ClassificacaoTributariaSvrs)).all()}
    rows = session.exec(text("SELECT ncm_prefixo, anexo_lc214, descricao_regra, ibscbs_cst, cclasstrib, perc_reducao FROM regras_ibscbs_ncm")).all()

    regras = []
    for raw_row in rows:
        r = {k.lower(): v for k, v in raw_row._mapping.items()}
        pref = "".join(c for c in str(r.get("ncm_prefixo") or "") if c.isdigit())
        if not pref:
            continue
        anexo = str(r.get("anexo_lc214") or "").upper()
        cclass = str(r.get("cclasstrib") or "000001").strip().zfill(6)
        if cclass not in svrs_map:
            cclass = "200014" if "ANEXO_XV" in anexo else "200003" if "ANEXO_I" in anexo else "200035" if "ANEXO_VIII" in anexo else "200034" if "ANEXO_VII" in anexo else "000001"
        reg_svrs = svrs_map.get(cclass)
        cst_oficial = reg_svrs.cst if reg_svrs else str(r.get("ibscbs_cst") or "000").zfill(3)
        desc_regra = str(r.get("descricao_regra") or "").strip()
        regras.append({
            "prefixo": pref,
            "anexo": reg_svrs.descricao_oficial[:250] if reg_svrs else anexo,
            "cst": cst_oficial,
            "cclasstrib": cclass,
            "pred": float(reg_svrs.red_ibs) if reg_svrs else float(r.get("perc_reducao") or 0.0),
            "monofasico": 1 if cst_oficial == "620" else 0,
            "exigencia_legal": desc_regra if any(k in desc_regra.upper() for k in ("EXCETO", "APENAS", "COMUM")) else "",
        })

    regras.sort(key=lambda x: len(x["prefixo"]), reverse=True)
    return regras
