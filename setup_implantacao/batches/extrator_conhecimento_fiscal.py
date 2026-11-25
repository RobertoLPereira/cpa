import csv
import re
from pathlib import Path
from sqlalchemy import text
from sqlmodel import Session, delete

try:
    from pypdf import PdfReader
    PDF_ENGINE = "pypdf"
except ImportError:
    try:
        import pdfplumber
        PDF_ENGINE = "pdfplumber"
    except ImportError:
        PDF_ENGINE = None

from backend.models.fiscal_ncm_models import NcmConhecimentoFiscal
from backend.suporte.indexador_nesh_oma import indexar_nesh_e_oma_completo
from backend.suporte.sincronizador_lc214 import sincronizar_e_carregar_regras_lc214


def resolver_pasta_fontes(pasta_base: str = "") -> Path:
    """Localiza a pasta 'tipiIbpt' independentemente do diretório de execução."""
    raiz = Path(__file__).resolve().parents[2]
    candidatos = [
        Path(pasta_base) if pasta_base else None,
        raiz / "tipiIbpt",
        Path("tipiIbpt"),
        Path(r"D:\cpa\tipiIbpt"),
    ]
    for c in candidatos:
        if c and c.exists() and c.is_dir():
            return c
    raise FileNotFoundError(
        f"Pasta 'tipiIbpt' não encontrada no projeto. Caminhos testados: {[str(x) for x in candidatos if x]}"
    )


def ler_pdf_completo(caminho: Path) -> str:
    if PDF_ENGINE == "pypdf":
        reader = PdfReader(str(caminho))
        return "\n".join(p.extract_text() or "" for p in reader.pages)
    if PDF_ENGINE == "pdfplumber":
        partes = []
        with pdfplumber.open(str(caminho)) as pdf:
            for p in pdf.pages:
                partes.append(p.extract_text() or "")
        return "\n".join(partes)
    raise RuntimeError("Instale 'pypdf' (pip install pypdf) ou 'pdfplumber' para extrair os PDFs.")


def limpar_espacos(txt: str) -> str:
    return re.sub(r"\s+", " ", txt or "").strip(" -–—:;")


def _parse_float(val: str) -> float:
    v = (val or "").strip().upper().replace(",", ".").replace("%", "")
    if v in ("NT", "-", ""):
        return 0.0
    try:
        return float(v)
    except ValueError:
        return 0.0


def _calcular_nivel_hierarquia(codigo: str, desc_raw: str) -> int:
    """Define a profundidade do nó na árvore TIPI combinando dígitos do código e travessões."""
    digitos = len(codigo.replace(".", ""))
    m_tracos = re.match(r"^([-–—]*)", desc_raw.strip())
    tracos = len(m_tracos.group(1)) if m_tracos else 0

    if digitos == 4:
        return 0  # Posição (ex: 20.09)
    if digitos == 5:
        return 1  # Subposição de 1º nível (ex: 2009.1)
    if digitos == 6:
        return max(2, tracos)  # Subposição de 2º nível (ex: 2009.89)
    if digitos == 7:
        return 3  # Item sem travessão (ex: 2009.89.1)

    return tracos if tracos > 0 else 4


def extrair_arvore_tipi_enriquecida(
    pasta: Path, mapa_nesh: dict, mapa_oma: dict
) -> dict[tuple[str, str], NcmConhecimentoFiscal]:
    """Extrai a TIPI 2026 com agrupamento multilinhas + ordem reversa e acoplamento NESH/OMA."""
    pdfs = [p for p in pasta.glob("*.pdf") if "tipi" in p.name.lower()]
    if not pdfs:
        raise FileNotFoundError(f"Arquivo 'tipi.pdf' não encontrado em '{pasta}'.")

    print(f"[TIPI] Processando árvore hierárquica reversa: {pdfs[0].name}...")
    linhas_brutas = ler_pdf_completo(pdfs[0]).splitlines()

    ignorar = {"NCM", "DESCRIÇÃO", "ALÍQUOTA (%)", "ALÍQUOTA", "CÓDIGO"}
    linhas = [
        l.strip()
        for l in linhas_brutas
        if l.strip()
        and l.strip().upper() not in ignorar
        and not l.strip().upper().startswith("CAPÍTULO ")
        and not l.strip().upper().startswith("NCM DESCRIÇÃO")
    ]

    re_codigo = re.compile(r"^(\d{2}\.\d{2}|\d{4}\.\d{2}\.\d{2}|\d{4}\.\d{2}\.\d|\d{4}\.\d{2}|\d{4}\.\d)\b(.*)$")
    re_aliq = re.compile(r"^(NT|\d+(?:[.,]\d+)?)$", re.IGNORECASE)
    re_ex = re.compile(r"^Ex\s*(\d{2})\s*[-–—:]\s*(.+?)(?:\s+(NT|\d+(?:[.,]\d+)?))?$", re.IGNORECASE)

    registros: list[tuple[str, str, str | None]] = []
    cod_atual: str | None = None
    desc_buffer: list[str] = []

    for linha in linhas:
        m_ex = re_ex.match(linha)
        if m_ex:
            if cod_atual:
                registros.append((cod_atual, " ".join(desc_buffer), None))
            cod_atual = f"EX_{m_ex.group(1).zfill(2)}"
            desc_buffer = [m_ex.group(2).strip()]
            if m_ex.group(3):
                registros.append((cod_atual, " ".join(desc_buffer), m_ex.group(3)))
                cod_atual, desc_buffer = None, []
            continue

        m_cod = re_codigo.match(linha)
        if m_cod:
            if cod_atual:
                registros.append((cod_atual, " ".join(desc_buffer), None))
            cod_atual = m_cod.group(1)
            resto = m_cod.group(2).strip()
            desc_buffer = [resto] if resto else []
            continue

        if cod_atual and re_aliq.match(linha):
            is_ncm_8 = not cod_atual.startswith("EX_") and len(cod_atual.replace(".", "")) == 8
            is_ex = cod_atual.startswith("EX_")
            if is_ncm_8 or is_ex:
                registros.append((cod_atual, " ".join(desc_buffer), linha))
                cod_atual, desc_buffer = None, []
                continue

        if cod_atual:
            desc_buffer.append(linha)

    if cod_atual:
        registros.append((cod_atual, " ".join(desc_buffer), None))

    arvore: dict[tuple[str, str], NcmConhecimentoFiscal] = {}
    hierarquia: dict[int, str] = {}
    ultimo_ncm: str | None = None
    ultima_desc_reversa = ""

    for cod, desc_raw, aliq in registros:
        # 1. Trata Ex-tarifário (coloca a descrição do Ex na frente da cadeia reversa)
        if cod.startswith("EX_") and ultimo_ncm:
            ex_cod = cod.replace("EX_", "")
            if aliq is None:
                m_fim_ex = re.search(r"\s+(NT|\d+(?:[.,]\d+)?)$", desc_raw.strip(), re.IGNORECASE)
                if m_fim_ex:
                    aliq = m_fim_ex.group(1)
                    desc_raw = desc_raw.strip()[: m_fim_ex.start()]

            ex_desc = limpar_espacos(desc_raw)
            pos, subpos = ultimo_ncm[:4], ultimo_ncm[:6]
            arvore[(ultimo_ncm, ex_cod)] = NcmConhecimentoFiscal(
                ncm=ultimo_ncm,
                ex=ex_cod,
                capitulo=ultimo_ncm[:2],
                posicao=pos,
                subposicao=subpos,
                descricao_curta=ex_desc,
                descricao_reversa=f"Ex {ex_cod}: {ex_desc} | {ultima_desc_reversa}",
                aliq_ipi=_parse_float(aliq or "0"),
                regras_nesh_posicao=mapa_nesh.get(pos, ""),
                pareceres_oma=mapa_oma.get(subpos, ""),
            )
            continue

        # 2. Trata nós da árvore NCM (4, 5, 6, 7 ou 8 dígitos)
        ncm_limpo = cod.replace(".", "")

        # Remove a alíquota (ex: 0, 5, NT) caso tenha vindo colada no final da descrição
        if len(ncm_limpo) == 8 and aliq is None:
            m_fim = re.search(r"\s+(NT|\d+(?:[.,]\d+)?)$", desc_raw.strip(), re.IGNORECASE)
            if m_fim:
                aliq = m_fim.group(1)
                desc_raw = desc_raw.strip()[: m_fim.start()]

        nivel = _calcular_nivel_hierarquia(cod, desc_raw)
        desc_limpa = limpar_espacos(desc_raw)

        hierarquia[nivel] = desc_limpa
        for k in [k for k in hierarquia if k > nivel]:
            del hierarquia[k]

        if len(ncm_limpo) == 8:
            # Ordem REVERSA: do item específico de 8 dígitos até a posição (melhor usabilidade na busca)
            chaves_reversas = sorted(hierarquia.keys(), reverse=True)
            primeira_chave = chaves_reversas[0]

            partes: list[str] = []
            for k in chaves_reversas:
                texto_nivel = hierarquia[k]
                # Mantém "Outros"/"Outras" apenas se for o próprio NCM final de 8 dígitos
                if k != primeira_chave and texto_nivel.lower() in ("outros", "outras"):
                    continue
                if not partes or partes[-1].lower() != texto_nivel.lower():
                    partes.append(texto_nivel)

            desc_reversa_final = " | ".join(partes)
            ultimo_ncm, ultima_desc_reversa = ncm_limpo, desc_reversa_final
            pos, subpos = ncm_limpo[:4], ncm_limpo[:6]

            arvore[(ncm_limpo, "")] = NcmConhecimentoFiscal(
                ncm=ncm_limpo,
                ex="",
                capitulo=ncm_limpo[:2],
                posicao=pos,
                subposicao=subpos,
                descricao_curta=desc_limpa,
                descricao_reversa=desc_reversa_final,
                aliq_ipi=_parse_float(aliq or "0"),
                regras_nesh_posicao=mapa_nesh.get(pos, ""),
                pareceres_oma=mapa_oma.get(subpos, ""),
            )

    return arvore

def construir_base_mestra_unificada(session: Session, pasta_base: str = "") -> dict:
    pasta = resolver_pasta_fontes(pasta_base)
    mapa_nesh, mapa_oma = indexar_nesh_e_oma_completo(pasta, ler_pdf_completo)

    arvore = extrair_arvore_tipi_enriquecida(pasta, mapa_nesh, mapa_oma)

    # 1. Acopla IBPT 26.2.C diretamente na árvore unificada
    csvs = [c for c in pasta.glob("*.csv") if "ibpt" in c.name.lower()]
    if csvs:
        with open(csvs[0], mode="r", encoding="latin-1", errors="replace") as f:
            delim = ";" if ";" in f.read(2048) else ","
            f.seek(0)
            for row in csv.DictReader(f, delimiter=delim):
                r = {k.strip().lower(): (v or "").strip() for k, v in row.items() if k}
                if r.get("tipo", "0") != "0":
                    continue
                ncm = re.sub(r"\D", "", r.get("codigo", ""))
                if len(ncm) != 8:
                    continue
                ex = re.sub(r"\D", "", r.get("ex", "")).zfill(2) if r.get("ex", "").strip() else ""
                reg = arvore.get((ncm, ex))
                if not reg:
                    desc = limpar_espacos(r.get("descricao", ""))
                    reg = NcmConhecimentoFiscal(
                        ncm=ncm,
                        ex=ex,
                        capitulo=ncm[:2],
                        posicao=ncm[:4],
                        subposicao=ncm[:6],
                        descricao_curta=desc,
                        descricao_reversa=desc,
                        regras_nesh_posicao=mapa_nesh.get(ncm[:4], ""),
                        pareceres_oma=mapa_oma.get(ncm[:6], ""),
                    )
                    arvore[(ncm, ex)] = reg
                reg.ibpt_nac_fed = _parse_float(r.get("nacionalfederal"))
                reg.ibpt_imp_fed = _parse_float(r.get("importadosfederal"))
                reg.ibpt_est = _parse_float(r.get("estadual"))
                reg.ibpt_mun = _parse_float(r.get("municipal"))
                reg.versao_ibpt = r.get("versao", "26.2.C")

    # 2. Aplica regras da LC 214/2025 ordenando do prefixo mais específico (8 dígitos) para o mais genérico
    regras_banco = sincronizar_e_carregar_regras_lc214(session, pasta)
    regras_banco.sort(key=lambda r: len(r.get("prefixo", "")), reverse=True)

    for (ncm, ex), reg in arvore.items():
        for rb in regras_banco:
            if ncm.startswith(rb["prefixo"]):
                reg.lc214_anexo = rb["anexo"]
                reg.lc214_cst = rb["cst"]
                reg.lc214_cclasstrib = rb["cclasstrib"]
                reg.lc214_pred = rb["pred"]
                reg.ind_monofasico = rb["monofasico"]
                reg.lc214_exigencia_legal = rb["exigencia_legal"]
                reg.lc214_tipo_regra = "CONDICIONAL_EX" if (rb["exigencia_legal"] and ex == "") else "INCONDICIONAL"
                break

        # Quando a regra é CONDICIONAL_EX, o NCM pai (ex="") assume Tributação Integral por padrão
        if reg.lc214_tipo_regra == "CONDICIONAL_EX":
            reg.lc214_anexo = f"Tributação Integral (Benefício restrito a: {reg.lc214_exigencia_legal})"
            reg.lc214_cst = "000"
            reg.lc214_cclasstrib = "000001"
            reg.lc214_pred = 0.0
        elif ex != "" and reg.lc214_pred > 0:
            reg.lc214_tipo_regra = "INCONDICIONAL"

    # 3. Preserva palavras-chave manuais cadastradas anteriormente no banco
    manuais = {
        (row[0], row[1] or ""): row[2]
        for row in session.exec(
            text(
                "SELECT ncm, ex, palavras_chave_varejo FROM ncm_conhecimento_fiscal "
                "WHERE palavras_chave_varejo IS NOT NULL AND palavras_chave_varejo <> ''"
            )
        ).all()
    }
    for chave, termos_manuais in manuais.items():
        if chave in arvore:
            arvore[chave].palavras_chave_varejo = termos_manuais

    # 4. Atualização atômica no banco (evita tabela parcialmente vazia em caso de falha)
    session.exec(delete(NcmConhecimentoFiscal))
    itens = list(arvore.values())
    for i in range(0, len(itens), 1500):
        session.add_all(itens[i : i + 1500])
        session.flush()
    session.commit()

    return {
        "total_unificado": len(itens),
        "posicoes_nesh": len(mapa_nesh),
        "pareceres_oma": len(mapa_oma),
    }