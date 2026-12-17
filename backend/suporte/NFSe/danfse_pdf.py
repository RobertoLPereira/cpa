from decimal import Decimal
import io
from typing import Optional
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas

from backend.models.model_unificado import Destinatario, Emitente
from backend.models.ordem_servico_models import Nfse, OrdemServico

def _fmt_brl(valor) -> str:
    v = Decimal(str(valor or 0))
    txt = f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"R$ {txt}"

def _quebrar_linhas(texto: str, max_chars: int = 92) -> list[str]:
    linhas = []
    for paragrafo in (texto or "").splitlines():
        palavras = paragrafo.split(" ")
        atual = ""
        for p in palavras:
            if len(atual) + len(p) + 1 <= max_chars:
                atual = f"{atual} {p}".strip()
            else:
                if atual:
                    linhas.append(atual)
                atual = p
        if atual:
            linhas.append(atual)
    return linhas

def gerar_danfse_a4_bytes(
    nfse: Nfse,
    emitente: Emitente,
    os_obj: Optional[OrdemServico] = None,
    dest: Optional[Destinatario] = None,
) -> bytes:
    """Gera o PDF A4 oficial do DANFSE (Documento Auxiliar da NFS-e + Reforma Tributária LC 214/2025)."""
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    largura, altura = A4
    margem = 12 * mm
    y = altura - margem

    # Cabeçalho Principal
    c.setStrokeColor(colors.HexColor("#1e293b"))
    c.setLineWidth(1)
    c.rect(margem, y - 24 * mm, largura - 2 * margem, 24 * mm)
    c.setFont("Helvetica-Bold", 13)
    c.drawString(margem + 4 * mm, y - 7 * mm, "DANFSE — DOCUMENTO AUXILIAR DA NFS-e")
    c.setFont("Helvetica", 9)
    c.drawString(margem + 4 * mm, y - 12 * mm, f"Município Gerador: {nfse.xmun_prestacao} / {nfse.uf_prestacao} (IBGE {nfse.cmun_prestacao})")
    c.drawString(margem + 4 * mm, y - 17 * mm, f"Competência: {nfse.competencia}  |  Emissão: {nfse.dhemi}  |  Ambiente: {'PRODUÇÃO' if nfse.tpamb == '1' else 'HOMOLOGAÇÃO'}")

    # Quadro Número e Código de Verificação
    x_dir = largura - margem - 58 * mm
    c.line(x_dir, y, x_dir, y - 24 * mm)
    c.setFont("Helvetica-Bold", 8)
    c.drawString(x_dir + 3 * mm, y - 5 * mm, "NÚMERO DA NFS-e")
    c.setFont("Helvetica-Bold", 12)
    c.drawString(x_dir + 3 * mm, y - 10 * mm, str(nfse.numero_nfse))
    c.setFont("Helvetica-Bold", 8)
    c.drawString(x_dir + 3 * mm, y - 15 * mm, "CÓDIGO DE VERIFICAÇÃO")
    c.setFont("Helvetica-Bold", 10)
    c.drawString(x_dir + 3 * mm, y - 20 * mm, str(nfse.codigo_verificacao))
    y -= 27 * mm

    # Prestador de Serviços
    c.rect(margem, y - 22 * mm, largura - 2 * margem, 22 * mm)
    c.setFont("Helvetica-Bold", 9)
    c.drawString(margem + 4 * mm, y - 5 * mm, "PRESTADOR DE SERVIÇOS")
    c.setFont("Helvetica", 8.5)
    c.drawString(margem + 4 * mm, y - 10 * mm, f"Razão Social: {emitente.xnome}")
    c.drawString(margem + 4 * mm, y - 14.5 * mm, f"CNPJ: {emitente.cnpj}   |   IE: {emitente.ie}   |   IM: {getattr(emitente, 'im', None) or 'N/I'}")
    c.drawString(margem + 4 * mm, y - 19 * mm, f"Endereço: {emitente.xlgr}, {emitente.nro} - {emitente.xbairro} - {emitente.xmun}/{emitente.uf} - CEP {emitente.cep}")
    y -= 25 * mm

    # Tomador de Serviços
    nome_tom = (dest.xnome if dest else (os_obj.cliente_nome if os_obj else "CONSUMIDOR FINAL"))
    doc_tom = (dest.cnpj_cpf if dest else (os_obj.cliente_doc if os_obj else "")) or "NÃO INFORMADO"
    c.rect(margem, y - 18 * mm, largura - 2 * margem, 18 * mm)
    c.setFont("Helvetica-Bold", 9)
    c.drawString(margem + 4 * mm, y - 5 * mm, "TOMADOR DE SERVIÇOS")
    c.setFont("Helvetica", 8.5)
    c.drawString(margem + 4 * mm, y - 10 * mm, f"Nome / Razão Social: {nome_tom}")
    c.drawString(margem + 4 * mm, y - 14.5 * mm, f"CPF / CNPJ: {doc_tom}")
    y -= 21 * mm

    # Discriminação dos Serviços
    alt_disc = 62 * mm
    c.rect(margem, y - alt_disc, largura - 2 * margem, alt_disc)
    c.setFont("Helvetica-Bold", 9)
    c.drawString(margem + 4 * mm, y - 5 * mm, f"DISCRIMINAÇÃO DOS SERVIÇOS (LC 116/2003: {nfse.item_lc116} | CNAE: {nfse.cnae})")
    c.setFont("Helvetica", 8.5)
    y_txt = y - 10 * mm
    for linha in _quebrar_linhas(nfse.discriminacao or "", 96)[:12]:
        c.drawString(margem + 4 * mm, y_txt, linha)
        y_txt -= 4.2 * mm
    y -= (alt_disc + 3 * mm)

    # Quadro de Valores ISSQN + Reforma Tributária (IBS/CBS LC 214/2025)
    c.rect(margem, y - 28 * mm, largura - 2 * margem, 28 * mm)
    c.setFont("Helvetica-Bold", 9)
    c.drawString(margem + 4 * mm, y - 5 * mm, "VALORES & TRIBUTAÇÃO (ISSQN + REFORMA TRIBUTÁRIA LC 214/2025)")
    c.setFont("Helvetica", 8.5)
    c.drawString(margem + 4 * mm, y - 11 * mm, f"Valor Bruto Serviços: {_fmt_brl(nfse.v_servicos)}   |   Deduções/Desc.: {_fmt_brl(nfse.v_deducoes)}   |   Base Cálculo ISS: {_fmt_brl(nfse.v_bc_iss)}")
    c.drawString(margem + 4 * mm, y - 16 * mm, f"Alíquota ISS: {Decimal(str(nfse.aliq_iss)):.2f}%   |   Valor ISS: {_fmt_brl(nfse.v_iss)}   |   ISS Retido: {'SIM' if nfse.iss_retido == 1 else 'NÃO'}")
    c.drawString(margem + 4 * mm, y - 21 * mm, f"Base IBS/CBS: {_fmt_brl(nfse.v_bc_ibscbs)}   |   IBS (LC 214): {_fmt_brl(nfse.v_ibs)}   |   CBS (LC 214): {_fmt_brl(nfse.v_cbs)}")
    c.setFont("Helvetica-Bold", 10)
    c.drawString(margem + 4 * mm, y - 26 * mm, f"VALOR LÍQUIDO DA NFS-e: {_fmt_brl(nfse.v_liquido)}")

    c.showPage()
    c.save()
    return buf.getvalue()
