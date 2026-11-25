from collections import Counter
from decimal import Decimal, ROUND_HALF_UP
from typing import List, Optional

def fmt_num(val: Optional[Decimal | float | int], casas: int = 2, permitir_zero: bool = True) -> str:
    """Formata número no padrão SPED com vírgula decimal (ex: 1234,56)."""
    if val is None:
        return ""
    d = Decimal(str(val)).quantize(Decimal(f"0.{'0' * casas}"), rounding=ROUND_HALF_UP)
    if d == 0 and not permitir_zero:
        return ""
    return f"{d:.{casas}f}".replace(".", ",")

def fmt_data(dt_str: Optional[str]) -> str:
    """Converte AAAA-MM-DD (ou ISO completo) para DDMMAAAA."""
    if not dt_str:
        return ""
    parte = str(dt_str).strip()[:10]
    if "-" in parte:
        p = parte.split("-")
        if len(p) == 3:
            return f"{p[2]}{p[1]}{p[0]}"
    digs = "".join(filter(str.isdigit, parte))
    return digs[:8] if len(digs) >= 8 else ""

def so_digitos(val: Optional[str], max_len: Optional[int] = None) -> str:
    s = "".join(filter(str.isdigit, str(val or "")))
    return s[:max_len] if max_len else s

def limpar_txt(val: Optional[str], max_len: int = 120) -> str:
    if not val:
        return ""
    txt = str(val).replace("|", " ").replace("\n", " ").replace("\r", " ").strip()
    return txt[:max_len]

class ConstrutorSped:
    """Acumula registros |REG|...| e gera automaticamente os encerramentos de bloco e Bloco 9."""

    def __init__(self):
        self.linhas: List[str] = []

    def add(self, reg: str, *campos: object) -> None:
        vals = [reg] + ["" if c is None else str(c) for c in campos]
        self.linhas.append("|" + "|".join(vals) + "|")

    def encerrar_bloco(self, letra: str) -> None:
        qtd = sum(1 for l in self.linhas if l.startswith(f"|{letra}"))
        self.add(f"{letra}990", qtd + 1)

    def finalizar_com_bloco_9(self) -> str:
        """Conta todos os registros gerados, monta 9001, 9900, 9990 e 9999 e devolve o arquivo."""
        self.add("9001", "0")
        contagem = Counter(l.split("|")[1] for l in self.linhas)
        # Inclui na contagem os próprios registros do Bloco 9 (9001, 9900, 9990, 9999)
        total_tipos_9900 = len(contagem) + 3  # + 9900, 9990, 9999
        contagem["9900"] = total_tipos_9900
        contagem["9990"] = 1
        contagem["9999"] = 1

        for reg_nome in sorted(contagem.keys()):
            self.add("9900", reg_nome, contagem[reg_nome])

        qtd_bloco_9 = sum(1 for l in self.linhas if l.startswith("|9")) + 2  # + 9990 e 9999
        self.add("9990", qtd_bloco_9)
        self.add("9999", len(self.linhas) + 1)
        return "\r\n".join(self.linhas) + "\r\n"
