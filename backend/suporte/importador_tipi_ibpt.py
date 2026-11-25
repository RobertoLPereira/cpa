import csv
import glob
import os
import re
from pathlib import Path
from sqlmodel import Session, delete, select

try:
    from pypdf import PdfReader
    PDF_ENGINE = "pypdf"
except ImportError:
    try:
        import pdfplumber
        PDF_ENGINE = "pdfplumber"
    except ImportError:
        PDF_ENGINE = None

def resolver_pasta_tipi_ibpt(pasta_base: str = "") -> Path:
    """Localiza D:\\cpa\\tipiIbpt independentemente de onde o Uvicorn foi iniciado."""
    raiz_projeto = Path(__file__).resolve().parents[2]
    candidatos = [
        Path(pasta_base) if pasta_base else None,
        raiz_projeto / "tipiIbpt",
        Path("tipiIbpt"),
        Path(r"D:\cpa\tipiIbpt"),
    ]
    for c in candidatos:
        if c and c.exists() and c.is_dir():
            return c
    raise FileNotFoundError(f"Pasta 'tipiIbpt' não encontrada. Caminhos testados: {[str(x) for x in candidatos if x]}")


def extrair_texto_pdf(caminho_pdf: Path) -> str:
    if PDF_ENGINE == "pypdf":
        reader = PdfReader(str(caminho_pdf))
        return "\n".join(page.extract_text() or "" for page in reader.pages)
    if PDF_ENGINE == "pdfplumber":
        texto = []
        with pdfplumber.open(str(caminho_pdf)) as pdf:
            for page in pdf.pages:
                texto.append(page.extract_text() or "")
        return "\n".join(texto)
    raise RuntimeError("Instale 'pypdf' (pip install pypdf) para extrair a árvore da TIPI.")


def parse_aliq_ipi(valor: str) -> float:
    v = (valor or "").strip().upper()
    if v in ("NT", "0", "0,0", "-", ""):
        return 0.0
    try:
        return float(v.replace(",", ".").replace("%", ""))
    except ValueError:
        return 0.0


def limpar_texto(txt: str) -> str:
    return re.sub(r"\s+", " ", txt).strip(" -–—:;")

def _parse_float_br(valor: str) -> float:
    v = (valor or "").strip().replace(",", ".")
    try:
        return float(v) if v else 0.0
    except ValueError:
        return 0.0
