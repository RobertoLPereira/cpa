import json
import os
import re
import unicodedata
from datetime import datetime
from pathlib import Path
from sqlmodel import Session, select

from backend.models.fiscal_ncm_models import NcmConhecimentoFiscal

CAMINHO_JSON_DEFAULT = Path(__file__).resolve().parents[2] / "frontend" / "data" / "base_fiscal_ncm.json"
_CACHE_BASE_FISCAL: dict | None = None

# Sinônimos regionais da Portaria MDS nº 966/2024 + equivalências técnicas NESH
SINONIMOS_SEMANTICOS = {
    # Portaria MDS nº 966/2024 - Regionalismos e Alimentos
    "mandioca": ["aipim", "macaxeira", "polvilho", "tapioca", "fecula de mandioca", "farinha de mandioca", "beiju"],
    "tangerina": ["mexerica", "bergamota", "ponkan", "mimosa", "laranja cravo"],
    "abobora": ["moranga", "cabotia", "jerimum"],
    "feijao": ["carioca", "feijao preto", "fradinho", "mulatinho", "rajado", "macassar", "de corda"],
    "batata": ["batata inglesa", "batata monalisa", "batata asterix", "batata doce", "inhame", "cara"],
    "alface": ["crespa", "americana", "lisa", "roxa", "verduras", "folhosas"],
    "cheiro verde": ["cebolinha", "salsinha", "coentro"],
    "pao comum": ["pao frances", "cacetinho", "pao de sal", "pao carioquinha", "pao media", "pao agua e sal", "pao d agua"],
    "pao de queijo": ["chipa", "massa pao de queijo", "mistura pao de queijo", "polvilho queijo"],
    "farinha de milho": ["fuba", "milharina", "flocao", "cuscuz", "canjica"],
    "carne bovina": ["acem", "patinho", "contrafile", "alcatra", "coxao mole", "coxao duro", "musculo", "costela", "picanha", "carne moida"],
    "carne de aves": ["frango", "peito de frango", "coxa", "sobrecoxa", "asa", "file de peito", "sassami"],
    "carne suina": ["lombo", "pernil", "bisteca", "costelinha", "panceta"],
    "ovo": ["ovos", "ovo branco", "ovo vermelho", "cartela de ovos", "duzia de ovos"],
    "leite": ["leite integral", "leite desnatado", "leite semidesnatado", "leite uht", "leite de caixinha", "leite em po"],
    # Equivalências Técnicas NESH (Composição / Nomenclatura Aduaneira)
    "dentifricio": ["creme dental", "pasta de dente", "gel dental"],
    "mozarela": ["mussarela", "queijo mussarela"],
    "macarrao": ["espaguete", "massa alimenticia", "talharim", "parafuso", "penne", "miojo", "lamen"],
    "conserva": ["sardinha lata", "atum lata", "milho verde lata", "ervilha lata", "enlatado"],
    "agua sanitaria": ["cloro", "alvejante"],
    "papel higienico": ["rolo higienico", "papel toalha"],
    "fralda": ["fralda descartavel", "absorvente", "lenco umedecido"],
    "refrigerante": ["agua gaseificada acucarada", "soda", "guarana", "cola"],
}


STOPWORDS_FISCAIS = {"de", "da", "do", "das", "dos", "para", "com", "sem", "em", "ou", "tipo", "outros", "outras"}


def normalizar_txt(texto: str) -> str:
    txt = unicodedata.normalize("NFD", str(texto or ""))
    txt = "".join(c for c in txt if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9\s]", " ", txt.lower()).strip()


def tokens_relevantes(texto: str) -> set[str]:
    return {t for t in normalizar_txt(texto).split() if len(t) >= 3 and t not in STOPWORDS_FISCAIS}


def compilar_base_fiscal_json(session: Session, destino: Path = CAMINHO_JSON_DEFAULT) -> dict:
    global _CACHE_BASE_FISCAL

    rows = session.exec(select(NcmConhecimentoFiscal)).all()
    ncms_dict: dict[str, dict] = {}
    versao_ibpt = rows[0].versao_ibpt if rows else "26.2.C"

    for r in rows:
        if r.ex == "":
            # d_norm focado 100% na descrição oficial TIPI + termos de varejo + sinônimos (sem ruído da NESH/OMA)
            base_oficial = normalizar_txt(f"{r.descricao_reversa} {r.palavras_chave_varejo or ''}")
            d_norm_enriquecido = _expandir_texto_por_palavra(base_oficial, SINONIMOS_SEMANTICOS)

            ncms_dict[r.ncm] = {
                "d_curta": r.descricao_curta,
                "d_rev": r.descricao_reversa,
                "nesh": r.regras_nesh_posicao[:600],
                "oma": r.pareceres_oma[:400],
                "d_norm": d_norm_enriquecido,
                "ipi": float(r.aliq_ipi or 0.0),
                "ibpt": {
                    "fed": float(r.ibpt_nac_fed or 0.0),
                    "imp": float(r.ibpt_imp_fed or 0.0),
                    "est": float(r.ibpt_est or 0.0),
                },
                "ex_tipi": {},
                "lc214": {
                    "setor": r.setor_varejo,
                    "anexo": r.lc214_anexo,
                    "tipo_regra": r.lc214_tipo_regra,
                    "cst": r.lc214_cst,
                    "cClassTrib": r.lc214_cclasstrib,
                    "pRedAliq": float(r.lc214_pred or 0.0),
                    "indMonofasico": int(r.ind_monofasico or 0),
                    "exigencia_legal": r.lc214_exigencia_legal or "",
                },
            }

    for r in rows:
        if r.ex != "" and r.ncm in ncms_dict:
            ncms_dict[r.ncm]["ex_tipi"][r.ex] = {
                "desc": r.descricao_curta,
                "d_rev": r.descricao_reversa,
                "ipi": float(r.aliq_ipi or 0.0),
                "ibpt_fed": float(r.ibpt_nac_fed or 0.0),
                "ibpt_est": float(r.ibpt_est or 0.0),
                "cst": r.lc214_cst,
                "cClassTrib": r.lc214_cclasstrib,
                "pRedAliq": float(r.lc214_pred or 0.0),
                "anexo": r.lc214_anexo,
            }

    payload = {
        "versao_ibpt": versao_ibpt,
        "gerado_em": datetime.now().isoformat(timespec="seconds"),
        "total_ncms": len(ncms_dict),
        "sinonimos": SINONIMOS_SEMANTICOS,
        "ncms": ncms_dict,
    }

    os.makedirs(destino.parent, exist_ok=True)
    with open(destino, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, separators=(",", ":"), default=float)

    _CACHE_BASE_FISCAL = payload
    return {"total_ncms": len(ncms_dict), "arquivo": str(destino), "gerado_em": payload["gerado_em"]}

def carregar_base_fiscal(caminho: Path = CAMINHO_JSON_DEFAULT) -> dict:
    global _CACHE_BASE_FISCAL
    if _CACHE_BASE_FISCAL is not None:
        return _CACHE_BASE_FISCAL
    if not caminho.exists():
        return {"ncms": {}, "sinonimos": SINONIMOS_SEMANTICOS}
    with open(caminho, "r", encoding="utf-8") as f:
        _CACHE_BASE_FISCAL = json.load(f)
    return _CACHE_BASE_FISCAL


def _expandir_texto_por_palavra(texto_norm: str, sinonimos: dict) -> str:
    """Expande sinônimos apenas quando a palavra-chave ou sinônimo aparece como palavra inteira."""
    extras = []
    for chave, lista in sinonimos.items():
        chave_n = normalizar_txt(chave)
        lista_n = [normalizar_txt(s) for s in lista if normalizar_txt(s)]
        todos = [chave_n] + lista_n
        if any(re.search(rf"\b{re.escape(termo)}\b", texto_norm) for termo in todos if termo):
            extras.extend(todos)
    return f"{texto_norm} {' '.join(dict.fromkeys(extras))}".strip()

def classificar_produto_inteligente(ncm_input: str, descricao_produto: str = "") -> dict | None:
    """Classificação técnico-fiscal baseada em TIPI 2026 + NESH + OMA + Texto Legal LC 214/2025."""
    base = carregar_base_fiscal()
    ncm = re.sub(r"\D", "", str(ncm_input or ""))
    item = base.get("ncms", {}).get(ncm)
    if not item:
        return None

    sinonimos = base.get("sinonimos", SINONIMOS_SEMANTICOS)
    desc_expandida = _expandir_texto_por_palavra(normalizar_txt(descricao_produto), sinonimos)
    tokens_prod = tokens_relevantes(desc_expandida)

    lc214_final = dict(item["lc214"])
    ex_aplicado = ""
    ibpt_fed = item["ibpt"]["fed"]
    ibpt_est = item["ibpt"]["est"]
    alerta_condicional = ""

    # Avalia automaticamente NCMs condicionais confrontando a descrição contra a exigência legal da LC 214/2025 e os Ex da TIPI
    if lc214_final.get("tipo_regra") == "CONDICIONAL_EX":
        exigencia = lc214_final.get("exigencia_legal", "")        
        tokens_lei = tokens_relevantes(_expandir_texto_por_palavra(normalizar_txt(exigencia), sinonimos))
        # Verifica aderência semântica ao texto da lei e/ou aos Ex tarifários da TIPI (ex: Ex 01 - Pão comum)
        melhor_ex = None
        for ex_cod, ex_info in item.get("ex_tipi", {}).items():
            #tokens_ex = tokens_relevantes(_expandir_descricao(ex_info["desc"], sinonimos))
            tokens_ex = tokens_relevantes(_expandir_texto_por_palavra(ex_info["desc"], sinonimos))
            tokens_lei = tokens_relevantes
            intersec_ex = tokens_prod & tokens_ex
            if len(intersec_ex) >= 2 and ex_info["pRedAliq"] > 0:
                melhor_ex = (ex_cod, ex_info)
                break

        intersec_lei = tokens_prod & tokens_lei
        # Para enquadrar na exceção legal sem hardcode: exige correspondência forte com os termos da lei
        # e ausência de ingredientes estranhos à composição estrita (ex: "queijo" não está na lei do pão comum)
        termos_estranhos = tokens_relevantes(descricao_produto) - tokens_lei - {"congelado", "assado", "fresco", "unidade", "pacote"}
        atende_lei = len(intersec_lei) >= 2 and len(termos_estranhos) == 0

        if melhor_ex and atende_lei:
            ex_cod, ex_info = melhor_ex
            ex_aplicado = ex_cod
            ibpt_fed = ex_info["ibpt_fed"]
            ibpt_est = ex_info["ibpt_est"]
            lc214_final.update({
                "anexo": ex_info["anexo"],
                "cst": ex_info["cst"],
                "cClassTrib": ex_info["cClassTrib"],
                "pRedAliq": ex_info["pRedAliq"],
                "obs": f"Atende à condição legal: {ex_info['desc']}.",
            })
        elif atende_lei:
            lc214_final.update({
                "anexo": "Anexo I - Cesta Básica (Condição Atendida)",
                "cst": "200",
                "cClassTrib": "200001",
                "pRedAliq": 100.0,
                "obs": f"Enquadrado na exigência legal: {exigencia}.",
            })
        else:
            alerta_condicional = (
                f"⚠️ NCM {ncm} exige '{exigencia}' para alíquota zero. "
                f"Como '{descricao_produto or 'item'}' diverge da descrição legal, aplica-se {lc214_final['anexo']} (CST {lc214_final['cst']})."
            )

    return {
        "ncm": ncm,
        "ex": ex_aplicado,
        "descricao_curta": item["d_curta"],
        "descricao_reversa": item["d_rev"],
        "nesh": item.get("nesh", ""),
        "oma": item.get("oma", ""),
        "aliq_ipi": item["ipi"],
        "ibpt_fed": ibpt_fed,
        "ibpt_est": ibpt_est,
        "lc214": lc214_final,
        "alerta_condicional": alerta_condicional,
    }


def buscar_ncm_por_descricao(termo: str, limite: int = 12) -> list[dict]:
    """Busca semântica multi-fonte: TIPI Reversa + NESH + Pareceres OMA + MDS 966."""
    base = carregar_base_fiscal()
    termo_norm = normalizar_txt(termo)
    if len(termo_norm) < 2:
        return []

    sinonimos = base.get("sinonimos", SINONIMOS_SEMANTICOS)
    #tokens = list(tokens_relevantes(_expandir_descricao(termo_norm, sinonimos)))
    tokens = list(tokens_relevantes(_expandir_texto_por_palavra(termo_norm, sinonimos)))
    resultados = []

    for ncm, item in base.get("ncms", {}).items():
        d_norm = item["d_norm"]
        score = 50 if termo_norm in d_norm else 0
        for tk in tokens:
            if tk in d_norm:
                score += 10
        if score > 0:
            resultados.append((score, classificar_produto_inteligente(ncm, termo)))

    resultados.sort(key=lambda x: (-x[0], x[1]["ncm"]))
    return [r[1] for r in resultados[:limite]]
