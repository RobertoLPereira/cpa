import re
from pathlib import Path


def _limpar(txt: str) -> str:
    return re.sub(r"\s+", " ", txt or "").strip(" -–—:;")


def _extrair_corpo_nesh(corpo: str) -> str:
    """Preserva o cabeçalho completo da posição/subposições + notas técnicas e exemplos."""
    # Os primeiros 1.200 caracteres contêm o texto literal da posição e das subposições (ex: 2009.1 - Suco de laranja)
    cabecalho_posicao = corpo[:1200]
    restante = corpo[1200:]

    frases = re.split(r"(?<=[.;])\s+", restante)
    gatilhos = (
        "compreende", "inclui", "exclui", "por exemplo", "tais como", "denominad",
        "massa", "cozido", "cru", "congelad", "fresc", "seco", "em po", "em pó",
        "farinha", "fecula", "fécula", "polvilho", "queijo", "leite", "carne",
        "peixe", "fruta", "planta", "erva", "cha", "chá", "suco", "sumo", "prepara", "mistura"
    )
    notas = [
        _limpar(f) for f in frases
        if len(_limpar(f)) >= 15 and (
            any(g in f.lower() for g in gatilhos) or re.match(r"^(?:\d+\)|[A-Z]\)|[a-z]\))", _limpar(f))
        )
    ]
    texto_notas = " | ".join(notas) if notas else restante[:1800]
    return f"{cabecalho_posicao} || {texto_notas}"[:3200]


def indexar_nesh_e_oma_completo(pasta: Path, leitor_pdf_fn) -> tuple[dict[str, str], dict[str, str]]:
    """Indexa Considerações Gerais de Capítulo + Posições/Subposições (NESH) e Pareceres (OMA)."""
    mapa_nesh: dict[str, list[str]] = {}
    mapa_oma: dict[str, list[str]] = {}
    cg_capitulo: dict[str, str] = {}

    for pdf in pasta.glob("*.pdf"):
        nome = pdf.name.lower()
        if "tipi" in nome:
            continue

        texto = leitor_pdf_fn(pdf)

        if "nesh" in nome or "nota" in nome:
            print(f"[NESH] Indexando Capítulos, Considerações Gerais e Posições: {pdf.name}...")
            caps = re.split(r"(?:^|\n)\s*Capítulo\s+(\d{1,2})\b", texto, flags=re.IGNORECASE)
            for i in range(1, len(caps) - 1, 2):
                cap_num = caps[i].zfill(2)
                m_cg = re.search(r"CONSIDERAÇÕES GERAIS(.+?)(?=\d{2}\.\d{2}\s*[-–—]|\Z)", caps[i + 1], re.DOTALL | re.IGNORECASE)
                if m_cg:
                    cg_capitulo[cap_num] = _limpar(m_cg.group(1))[:800]

            matches = list(re.finditer(r"(?:^|\s)(\d{2})\.(\d{2})\s*[-–—]\s*", texto))
            for idx, m in enumerate(matches):
                cap_num, pos = m.group(1), f"{m.group(1)}{m.group(2)}"
                inicio = m.end()
                fim = matches[idx + 1].start() if idx + 1 < len(matches) else len(texto)
                corpo = _limpar(texto[inicio:fim])
                if len(corpo) < 25:
                    continue
                resumo_pos = _extrair_corpo_nesh(corpo)
                cg = cg_capitulo.get(cap_num, "")
                combinado = f"{resumo_pos} || [CG Cap.{cap_num}] {cg}" if cg else resumo_pos
                mapa_nesh.setdefault(pos, []).append(combinado[:3500])

        elif "oma" in nome or "parecer" in nome:
            print(f"[OMA] Indexando Pareceres e Faixas de Subposições: {pdf.name}...")
            blocos = re.split(r"\n(?=\d{4}\.\d{2})", texto)
            for b in blocos:
                m_cab = re.match(r"^([^\n]+)\n(.+)", b.strip(), re.DOTALL)
                if not m_cab:
                    continue
                subposicoes = re.findall(r"(\d{4})\.(\d{2})", m_cab.group(1))
                if not subposicoes:
                    continue
                resumo = _limpar(m_cab.group(2))[:1400]
                for p1, p2 in subposicoes:
                    mapa_oma.setdefault(f"{p1}{p2}", []).append(resumo)

    nesh_final = {k: " || ".join(v)[:3500] for k, v in mapa_nesh.items()}
    oma_final = {k: " || ".join(v)[:2000] for k, v in mapa_oma.items()}
    return nesh_final, oma_final
