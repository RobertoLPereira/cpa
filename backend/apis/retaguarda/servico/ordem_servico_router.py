from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
import unicodedata
import os
import random
import tempfile
from typing import List, Optional
import uuid
from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel
from sqlalchemy import func
from sqlmodel import Session, select
import csv
import io
from fastapi import File, UploadFile
from backend.suporte.NFSe.danfse_pdf import gerar_danfse_a4_bytes
from backend.models.ordem_servico_models import CatalogoOficialLc116Nbs
from backend.suporte.NFSe.nfse_emissor import transmitir_nfse_oficial
from backend.service.OrdemServico.sync_rt_os_service import sincronizar_tabelas_rt_e_os
from backend.apis.caixa_service import obter_parametros_ano_reforma
from backend.apis.mysql.orm.database_unificado import get_session
from backend.config.config import settings
from backend.models.model_unificado import (
    Destinatario, Emitente, Nfe, NfeItem, NfeItemImposto, NfeNumeracao, NfePagamento, ParDigital, Produto
)
from backend.models.ordem_servico_models import (
    Nfse, OrdemServico, OrdemServicoItem, ParametroNfseMunicipio, Servico,CorrelacaoCnaeServico,EmitenteCnae
)
from backend.suporte.danfe_nfce_80mm import gerar_danfe_nfce_80mm
from backend.suporte.pdv_emissor import emitir_nota

os_router = APIRouter(prefix="/api/v1/retaguarda/os", tags=["Retaguarda - Ordem de Serviço & NFS-e"])

Q2 = Decimal("0.01")
def _r2(v: Decimal) -> Decimal:
    return v.quantize(Q2, rounding=ROUND_HALF_UP)

def _agora_iso() -> str:
    fuso = timezone(timedelta(hours=-3))
    return datetime.now(fuso).strftime("%Y-%m-%dT%H:%M:%S%z")[:-2] + ":00"

class ItemOSPayload(BaseModel):
    tipo_item: str
    produto_id: Optional[str] = None
    servico_id: Optional[str] = None
    codigo: str
    descricao: str
    quantidade: Decimal = Decimal("1.0000")
    valor_unitario: Decimal
    desconto: Decimal = Decimal("0.00")

class OrdemServicoPayload(BaseModel):
    status: str = "ORCAMENTO"
    destinatario_id: Optional[str] = None
    cliente_nome: str = "CONSUMIDOR FINAL"
    cliente_doc: Optional[str] = None
    equipamento: Optional[str] = None
    defeito_relatado: Optional[str] = None
    laudo_tecnico: Optional[str] = None
    desconto_total: Decimal = Decimal("0.00")
    itens: List[ItemOSPayload] = []

class FaturarOSPayload(BaseModel):
    modelo_pecas: str = "65"
    terminal_id: str = "CAIXA-01"
    tpag: str = "01"
    tpamb: Optional[str] = None
    competencia: Optional[str] = None
    cmun_prestacao: Optional[str] = None
    xmun_prestacao: Optional[str] = None
    uf_prestacao: Optional[str] = None

class ServicoInput(BaseModel):
    codigo: str
    descricao: str
    item_lc116: str = "01.07"
    codigo_nbs: Optional[str] = None
    cnae: str = "6209100"
    valor_unitario: Decimal = Decimal("0.00")
    aliquota_iss: Decimal = Decimal("2.0000")
    iss_retido: int = 0
    ibscbs_cst: str = "000"
    ibscbs_cclasstrib: str = "000001"
    ibscbs_pred: Decimal = Decimal("0.0000")
    ibs_pibsuf: Decimal = Decimal("0.1000")
    ibs_pibsmun: Decimal = Decimal("0.0000")
    cbs_pcbs: Decimal = Decimal("0.9000")

class EmitenteCnaeInput(BaseModel):
    cnae: str
    descricao: str
    principal: int = 0

def _decodificar_csv_oficial(raw: bytes) -> str:
    """Detecta UTF-8, CP850 (Excel DOS) ou CP1252 (Windows) evitando caracteres corrompidos."""
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        pass
    # Caracteres típicos de CP850/OEM DOS para ç (0x87), ã (0xC6), ú (0xA3), é (0x82), ó (0xA2)
    if any(b in raw for b in (b"\x87", b"\xc6", b"\xa3", b"\x82", b"\xa2")):
        return raw.decode("cp850", errors="replace")
    return raw.decode("cp1252", errors="replace")

def _obter_credenciais_certificado(session: Session, emitente_id: str) -> tuple[str, str, str]:
    """Busca caminho do PFX, senha_keystore da tabela ParDigital e ambiente ativo (tpAmb)."""
    pasta_cert = getattr(settings, "CERTIFICADO_PASTA", "digital") or "digital"
    nome_pfx = getattr(settings, "CERTIFICADO_PFX", "certificado.pfx") or "certificado.pfx"
    caminho_pfx = os.path.join(pasta_cert, nome_pfx)

    pardig = session.exec(select(ParDigital).where(ParDigital.emitente_id == emitente_id)).first()
    senha_pfx = (
        (pardig.senha_keystore if pardig and pardig.senha_keystore else None)
        or getattr(settings, "CERTIFICADO_SENHA", "")
        or ""
    )

    num_ativa = session.exec(select(NfeNumeracao).where(NfeNumeracao.emitente_id == emitente_id)).first()
    tpamb_ativo = str(num_ativa.tpamb) if num_ativa and num_ativa.tpamb else "2"
    return caminho_pfx, senha_pfx, tpamb_ativo

@os_router.get("/servicos", response_model=List[Servico])
def listar_servicos(q: Optional[str] = None, session: Session = Depends(get_session)):
    stmt = select(Servico).where(Servico.ativo == 1)
    if q:
        termo = f"%{q.strip()}%"
        stmt = stmt.where((Servico.descricao.ilike(termo)) | (Servico.codigo.ilike(termo)))
    return session.exec(stmt.order_by(Servico.descricao)).all()

@os_router.post("/servicos")
def criar_servico(payload: ServicoInput, session: Session = Depends(get_session)):
    cod = payload.codigo.strip().upper()
    existente = session.exec(select(Servico).where(Servico.codigo == cod)).first()
    if existente and existente.ativo == 1:
        raise HTTPException(status_code=400, detail=f"Código de serviço '{cod}' já está em uso.")
    srv = existente or Servico(codigo=cod)
    for k, v in payload.model_dump().items():
        setattr(srv, k, cod if k == "codigo" else v)
    srv.ativo = 1
    srv.atualizado_em = _agora_iso()
    session.add(srv)
    session.commit()
    session.refresh(srv)
    return {"mensagem": "Serviço salvo com sucesso!", "servico": srv}

@os_router.put("/servicos/{servico_id}")
def atualizar_servico(servico_id: str, payload: ServicoInput, session: Session = Depends(get_session)):
    srv = session.get(Servico, servico_id)
    if not srv:
        raise HTTPException(status_code=404, detail="Serviço não encontrado.")
    cod = payload.codigo.strip().upper()
    dup = session.exec(select(Servico).where(Servico.codigo == cod, Servico.id != servico_id)).first()
    if dup:
        raise HTTPException(status_code=400, detail=f"Código '{cod}' pertence a outro serviço.")
    for k, v in payload.model_dump().items():
        setattr(srv, k, cod if k == "codigo" else v)
    srv.atualizado_em = _agora_iso()
    session.add(srv)
    session.commit()
    session.refresh(srv)
    return {"mensagem": "Serviço atualizado com sucesso!", "servico": srv}

@os_router.delete("/servicos/{servico_id}")
def excluir_servico(servico_id: str, session: Session = Depends(get_session)):
    srv = session.get(Servico, servico_id)
    if not srv:
        raise HTTPException(status_code=404, detail="Serviço não encontrado.")
    srv.ativo = 0
    srv.atualizado_em = _agora_iso()
    session.add(srv)
    session.commit()
    return {"mensagem": "Serviço inativado com sucesso!"}

@os_router.get("/ordens")
def listar_ordens(status: Optional[str] = None, q: Optional[str] = None, session: Session = Depends(get_session)):
    stmt = select(OrdemServico)
    if status and status != "TODOS":
        stmt = stmt.where(OrdemServico.status == status)
    if q:
        termo = f"%{q.strip()}%"
        stmt = stmt.where((OrdemServico.cliente_nome.ilike(termo)) | (OrdemServico.equipamento.ilike(termo)))
    return session.exec(stmt.order_by(OrdemServico.numero_os.desc())).all()

@os_router.get("/ordens/{os_id}")
def obter_ordem_detalhe(os_id: str, session: Session = Depends(get_session)):
    os_obj = session.get(OrdemServico, os_id)
    if not os_obj:
        raise HTTPException(status_code=404, detail="Ordem de Serviço não encontrada.")
    itens = session.exec(select(OrdemServicoItem).where(OrdemServicoItem.os_id == os_id)).all()
    nfe_pecas = session.get(Nfe, os_obj.nfe_pecas_id) if os_obj.nfe_pecas_id else None
    nfse = session.get(Nfse, os_obj.nfse_id) if os_obj.nfse_id else None
    return {"os": os_obj, "itens": itens, "nfe_pecas": nfe_pecas, "nfse": nfse}

def _gravar_itens_e_totais(session: Session, os_obj: OrdemServico, itens_in: List[ItemOSPayload]):
    antigos = session.exec(select(OrdemServicoItem).where(OrdemServicoItem.os_id == os_obj.id)).all()
    for a in antigos:
        session.delete(a)

    tot_pecas = Decimal("0.00")
    tot_servicos = Decimal("0.00")
    for it in itens_in:
        sub = _r2((it.quantidade * it.valor_unitario) - it.desconto)
        if it.tipo_item == "PECA":
            tot_pecas += sub
        else:
            tot_servicos += sub
        session.add(OrdemServicoItem(
            os_id=os_obj.id, tipo_item=it.tipo_item, produto_id=it.produto_id, servico_id=it.servico_id,
            codigo=it.codigo, descricao=it.descricao[:160], quantidade=it.quantidade,
            valor_unitario=it.valor_unitario, desconto=it.desconto, subtotal=sub,
        ))

    os_obj.total_pecas = _r2(tot_pecas)
    os_obj.total_servicos = _r2(tot_servicos)
    os_obj.total_geral = _r2(max(Decimal("0.00"), tot_pecas + tot_servicos - os_obj.desconto_total))
    os_obj.atualizado_em = _agora_iso()

@os_router.post("/ordens")
def criar_ordem_servico(payload: OrdemServicoPayload, session: Session = Depends(get_session)):
    max_num = session.exec(select(func.max(OrdemServico.numero_os))).one() or 0
    nova_os = OrdemServico(
        numero_os=int(max_num) + 1, status=payload.status, destinatario_id=payload.destinatario_id,
        cliente_nome=payload.cliente_nome.upper(), cliente_doc=payload.cliente_doc,
        equipamento=payload.equipamento, defeito_relatado=payload.defeito_relatado,
        laudo_tecnico=payload.laudo_tecnico, desconto_total=payload.desconto_total,
    )
    session.add(nova_os)
    session.flush()
    _gravar_itens_e_totais(session, nova_os, payload.itens)
    session.commit()
    session.refresh(nova_os)
    return nova_os

@os_router.put("/ordens/{os_id}")
def atualizar_ordem_servico(os_id: str, payload: OrdemServicoPayload, session: Session = Depends(get_session)):
    os_obj = session.get(OrdemServico, os_id)
    if not os_obj:
        raise HTTPException(status_code=404, detail="Ordem de Serviço não encontrada.")
    if os_obj.status == "FATURADA":
        raise HTTPException(status_code=400, detail="OS já faturada não pode ser editada.")
    for campo in ("status", "destinatario_id", "cliente_doc", "equipamento", "defeito_relatado", "laudo_tecnico", "desconto_total"):
        setattr(os_obj, campo, getattr(payload, campo))
    os_obj.cliente_nome = payload.cliente_nome.upper()
    _gravar_itens_e_totais(session, os_obj, payload.itens)
    session.add(os_obj)
    session.commit()
    session.refresh(os_obj)
    return os_obj

def _gerar_nota_pecas(
    session: Session, emitente: Emitente, os_obj: OrdemServico, itens_peca: List[OrdemServicoItem], fat: FaturarOSPayload
) -> Nfe:
    tpamb = str(fat.tpamb or getattr(emitente, "tpamb", "2") or "2")

    num_row = session.exec(
        select(NfeNumeracao).where(
            NfeNumeracao.emitente_id == emitente.id, NfeNumeracao.modelo == fat.modelo_pecas, NfeNumeracao.tpamb == tpamb,
        )
    ).first()
    if not num_row:
        num_row = NfeNumeracao(
            emitente_id=emitente.id, terminal_id=fat.terminal_id, modelo=fat.modelo_pecas, serie="1", tpamb=tpamb, ultimo_nnf=0
        )
    num_row.ultimo_nnf += 1
    session.add(num_row)

    reg_ano = obter_parametros_ano_reforma(session)
    nfe = Nfe(
        emitente_id=emitente.id, destinatario_id=os_obj.destinatario_id, status_sefaz="PENDENTE",
        cnf=f"{random.randint(10000000, 99999999)}", cuf=str(emitente.cmun or "42")[:2],
        cmunfg=str(emitente.cmun), modelo=fat.modelo_pecas, serie=num_row.serie, nnf=num_row.ultimo_nnf,
        tpamb=tpamb, tpimp="1" if fat.modelo_pecas == "55" else "4",
        indfinal="0" if (fat.modelo_pecas == "55" and os_obj.cliente_doc and len(os_obj.cliente_doc) == 14) else "1",
        vprod=os_obj.total_pecas, vnf=os_obj.total_pecas, infcpl=f"Pecas referentes a Ordem de Servico #{os_obj.numero_os}",
    )
    session.add(nfe)
    session.flush()

    tot_icms = tot_vbc_iva = tot_ibs = tot_cbs = Decimal("0.00")
    for idx, it in enumerate(itens_peca, start=1):
        prod = session.get(Produto, it.produto_id) if it.produto_id else None
        if prod:
            prod.estoque_atual = max(Decimal("0.0000"), Decimal(str(prod.estoque_atual or 0)) - it.quantidade)
            session.add(prod)
        v_item = it.subtotal
        aliq_icms = Decimal(str(prod.icms_picms if prod else 0))
        v_icms = _r2(v_item * aliq_icms / Decimal("100"))
        v_bc_iva = _r2(max(Decimal("0.00"), v_item - v_icms))
        v_ibs = _r2(v_bc_iva * Decimal(str(reg_ano.p_ibs_uf_ref or 0)) / Decimal("100"))
        v_cbs = _r2(v_bc_iva * Decimal(str(reg_ano.p_cbs_ref or 0)) / Decimal("100"))
        tot_icms += v_icms; tot_vbc_iva += v_bc_iva; tot_ibs += v_ibs; tot_cbs += v_cbs

        nfe_it = NfeItem(
            nfe_id=nfe.id, produto_id=prod.id if prod else "", nitem=idx, cprod=it.codigo,
            cean=prod.cean if prod else "SEM GTIN", xprod=it.descricao[:120],
            ncm=prod.ncm if prod else "00000000", cfop=prod.cfop_padrao if prod else "5102",
            ucom=prod.ucom if prod else "UN", qcom=it.quantidade, vuncom=it.valor_unitario, vprod=v_item,
            utrib=prod.utrib if prod else "UN", qtrib=it.quantidade, vuntrib=it.valor_unitario,
            vitem=v_item, vdesc=it.desconto,
        )
        session.add(nfe_it)
        session.flush()
        session.add(NfeItemImposto(
            nfe_item_id=nfe_it.id, icms_orig=prod.icms_orig if prod else "0",
            icms_cst=prod.icms_cst if prod else "102", icms_vbc=v_item if aliq_icms > 0 else Decimal("0.00"),
            icms_picms=aliq_icms, icms_vicms=v_icms, ibscbs_cst=prod.ibscbs_cst if prod else "000",
            ibscbs_cclasstrib=prod.ibscbs_cclasstrib if prod else "000001", ibscbs_vbc=v_bc_iva,
            ibs_pibsuf=Decimal(str(reg_ano.p_ibs_uf_ref or 0)), ibs_vibsuf=v_ibs, ibs_vibs=v_ibs,
            cbs_pcbs=Decimal(str(reg_ano.p_cbs_ref or 0)), cbs_vcbs=v_cbs,
        ))

    nfe.vicms = _r2(tot_icms); nfe.vbcibscbs = _r2(tot_vbc_iva)
    nfe.vibsuf = _r2(tot_ibs); nfe.vibs = _r2(tot_ibs); nfe.vcbs = _r2(tot_cbs)
    if not getattr(reg_ano, "compensavel_pis_cofins", True):
        nfe.vnf = _r2(nfe.vprod + tot_ibs + tot_cbs)
    session.add(NfePagamento(nfe_id=nfe.id, tpag=fat.tpag, vpag=nfe.vnf))
    session.add(nfe)
    return nfe

def _gerar_nfse_servicos(
    session: Session,
    emitente: Emitente,
    os_obj: OrdemServico,
    itens_srv: List[OrdemServicoItem],
    fat: FaturarOSPayload,
) -> Nfse:
    """Gera e persiste a NFS-e dos serviços da OS usando ParametroNfseMunicipio, MEI e reduções LC 214/2025."""
    total_bruto_srv = sum((Decimal(str(i.subtotal or 0)) for i in itens_srv), Decimal("0.00"))
    if total_bruto_srv <= Decimal("0.00"):
        raise HTTPException(status_code=400, detail="Total de serviços deve ser maior que zero para emitir NFS-e.")

    eh_mei = str(emitente.crt) == "4"
    cmun_alvo = (fat.cmun_prestacao or emitente.cmun).strip()
    xmun_alvo = (fat.xmun_prestacao or emitente.xmun).strip()
    uf_alvo = (fat.uf_prestacao or emitente.uf).strip().upper()

    param_mun = session.exec(
        select(ParametroNfseMunicipio).where(
            ParametroNfseMunicipio.cmun == cmun_alvo,
            ParametroNfseMunicipio.ativo == 1,
        )
    ).first()

    total_geral_bruto = Decimal(str(os_obj.total_pecas or 0)) + total_bruto_srv
    desc_geral = Decimal(str(os_obj.desconto_total or 0))
    desc_srv = (
        _r2(desc_geral * (total_bruto_srv / total_geral_bruto))
        if total_geral_bruto > 0 and desc_geral > 0
        else Decimal("0.00")
    )
    fator_desc = ((total_bruto_srv - desc_srv) / total_bruto_srv) if total_bruto_srv > 0 else Decimal("1")

    srv_principal = session.get(Servico, itens_srv[0].servico_id) if itens_srv[0].servico_id else None
    aliq_iss_default = param_mun.aliquota_iss_padrao if param_mun else Decimal("2.0000")
    aliq_iss = Decimal("0.0000") if eh_mei else Decimal(str(srv_principal.aliquota_iss if srv_principal and srv_principal.aliquota_iss is not None else aliq_iss_default))
    iss_retido = 0 if eh_mei else int(srv_principal.iss_retido if srv_principal else 0)
    item_lc116 = srv_principal.item_lc116 if srv_principal else "01.07"
    cnae = srv_principal.cnae if srv_principal else (emitente.cnae or "6209100")

    v_bc_iss = Decimal("0.00") if eh_mei else _r2(total_bruto_srv - desc_srv)
    v_iss = Decimal("0.00") if eh_mei else _r2(v_bc_iss * aliq_iss / Decimal("100"))
    pct_ret_fed = (
        (Decimal(str(param_mun.reter_irrf_pct or 0)) + Decimal(str(param_mun.reter_csrf_pct or 0)))
        if (param_mun and not eh_mei) else Decimal("0.0000")
    )
    v_ret_fed = _r2((total_bruto_srv - desc_srv) * pct_ret_fed / Decimal("100"))
    v_liquido = _r2((total_bruto_srv - desc_srv) - (v_iss if iss_retido == 1 else Decimal("0.00")) - v_ret_fed)

    v_ibs_total = Decimal("0.00")
    v_cbs_total = Decimal("0.00")
    linhas_discriminacao = []

    for it in itens_srv:
        srv = session.get(Servico, it.servico_id) if it.servico_id else None
        base_item = _r2(Decimal(str(it.subtotal or 0)) * fator_desc)
        if not eh_mei:
            p_red = Decimal(str(srv.ibscbs_pred or 0)) if srv else Decimal("0.0000")
            fator_red = (Decimal("100.0000") - p_red) / Decimal("100.0000")
            p_ibs = ((srv.ibs_pibsuf if srv else Decimal("0.1000")) + (srv.ibs_pibsmun if srv else Decimal("0.0000"))) * fator_red
            p_cbs = (srv.cbs_pcbs if srv else Decimal("0.9000")) * fator_red
            v_ibs_total += _r2(base_item * p_ibs / Decimal("100"))
            v_cbs_total += _r2(base_item * p_cbs / Decimal("100"))
        linhas_discriminacao.append(f"{it.quantidade}x {it.descricao} (R$ {base_item:.2f})")

    if param_mun:
        param_mun.ultimo_rps += 1
        numero_nfse = f"{param_mun.serie_rps}-{param_mun.ultimo_rps:06d}"
        session.add(param_mun)
    else:
        qtd_existente = len(session.exec(select(Nfse)).all())
        numero_nfse = f"{datetime.now().year}{qtd_existente + 1:06d}"

    hoje_iso = _agora_iso()
    discriminacao = f"OS #{os_obj.numero_os} - " + " | ".join(linhas_discriminacao)
    if os_obj.laudo_tecnico:
        discriminacao += f" || Obs/Laudo: {os_obj.laudo_tecnico}"

    nfse = Nfse(
        emitente_id=emitente.id,
        destinatario_id=os_obj.destinatario_id,
        status="AUTORIZADA",
        tpamb=str(fat.tpamb or getattr(emitente, "tpamb", "2") or "2"),
        numero_nfse=numero_nfse,
        codigo_verificacao=uuid.uuid4().hex[:12].upper(),
        dhemi=hoje_iso,
        competencia=(fat.competencia or hoje_iso[:10]),
        cmun_prestacao=cmun_alvo,
        xmun_prestacao=xmun_alvo,
        uf_prestacao=uf_alvo,
        item_lc116=item_lc116,
        cnae=cnae,
        discriminacao=discriminacao,
        v_servicos=_r2(total_bruto_srv),
        v_deducoes=desc_srv,
        v_bc_iss=v_bc_iss,
        aliq_iss=aliq_iss,
        v_iss=v_iss,
        iss_retido=iss_retido,
        v_liquido=v_liquido,
        v_bc_ibscbs=Decimal("0.00") if eh_mei else v_bc_iss,
        v_ibs=_r2(v_ibs_total),
        v_cbs=_r2(v_cbs_total),
    )
    session.add(nfse)
    session.flush()
    return nfse


@os_router.post("/ordens/{os_id}/faturar")
def faturar_ordem_servico(os_id: str, payload: FaturarOSPayload, session: Session = Depends(get_session)):
    os_obj = session.get(OrdemServico, os_id)
    if not os_obj:
        raise HTTPException(status_code=404, detail="Ordem de Serviço não encontrada.")
    if os_obj.status == "FATURADA":
        raise HTTPException(status_code=400, detail="Esta Ordem de Serviço já foi faturada.")

    itens = session.exec(select(OrdemServicoItem).where(OrdemServicoItem.os_id == os_id)).all()
    if not itens:
        raise HTTPException(status_code=400, detail="Adicione ao menos uma peça ou serviço antes de faturar.")

    emitente = session.exec(select(Emitente)).first()
    if not emitente:
        raise HTTPException(status_code=400, detail="Emitente não configurado no sistema.")

    itens_peca = [i for i in itens if i.tipo_item == "PECA"]
    itens_srv = [i for i in itens if i.tipo_item == "SERVICO"]

    ie_emit = (emitente.ie or "").strip().upper()
    if itens_peca and (not ie_emit or ie_emit == "ISENTO"):
        raise HTTPException(
            status_code=400,
            detail="Emitente com IE ISENTO não pode emitir NF-e/NFC-e de peças. Lance o valor total como Serviço na NFS-e ou cadastre uma Inscrição Estadual ativa.",
        )

    caminho_pfx, senha_pfx, tpamb_padrao = _obter_credenciais_certificado(session, emitente.id)
    payload.tpamb = str(payload.tpamb or tpamb_padrao or "2")

    nfe_gerada = _gerar_nota_pecas(session, emitente, os_obj, itens_peca, payload) if itens_peca else None
    nfse_gerada = _gerar_nfse_servicos(session, emitente, os_obj, itens_srv, payload) if itens_srv else None

    os_obj.status = "FATURADA"
    os_obj.nfe_pecas_id = nfe_gerada.id if nfe_gerada else None
    os_obj.modelo_nota_pecas = payload.modelo_pecas if nfe_gerada else None
    os_obj.nfse_id = nfse_gerada.id if nfse_gerada else None
    os_obj.atualizado_em = _agora_iso()
    session.add(os_obj)
    session.commit()

    res_sefaz = None
    if nfe_gerada:
        try:
            res_sefaz = emitir_nota(nfe_gerada.id, caminho_pfx, senha_pfx, session)
            session.refresh(nfe_gerada)
        except Exception as err_sfz:
            res_sefaz = {"status": "ERRO_TRANSMISSAO", "motivo": str(err_sfz)}

    res_nfse_ws = None
    if nfse_gerada:
        param_mun = session.exec(
            select(ParametroNfseMunicipio).where(
                ParametroNfseMunicipio.cmun == nfse_gerada.cmun_prestacao,
                ParametroNfseMunicipio.ativo == 1,
            )
        ).first()
        dest_obj = session.get(Destinatario, os_obj.destinatario_id) if os_obj.destinatario_id else None
        srv_p = session.get(Servico, itens_srv[0].servico_id) if (itens_srv and itens_srv[0].servico_id) else None

        res_nfse_ws = transmitir_nfse_oficial(
            nfse=nfse_gerada,
            emitente=emitente,
            dest=dest_obj,
            param_mun=param_mun,
            caminho_pfx=caminho_pfx,
            senha_pfx=senha_pfx,
            cliente_nome=os_obj.cliente_nome,
            cliente_doc=os_obj.cliente_doc,
            codigo_nbs=srv_p.codigo_nbs if srv_p else None,
        )
        nfse_gerada.xml_nfse = res_nfse_ws.get("xml_nfse")
        if res_nfse_ws.get("numero_nfse"):
            nfse_gerada.numero_nfse = res_nfse_ws["numero_nfse"]
        if res_nfse_ws.get("codigo_verificacao"):
            nfse_gerada.codigo_verificacao = res_nfse_ws["codigo_verificacao"]
        nfse_gerada.status = "AUTORIZADA" if res_nfse_ws.get("sucesso") else "PENDENTE"
        session.add(nfse_gerada)
        session.commit()
        session.refresh(nfse_gerada)

    try:
        sincronizar_tabelas_rt_e_os()
    except Exception as err_sync:
        print(f"[Sync OS/NFS-e] Aviso offline: {err_sync}")

    return {
        "status": "OK",
        "mensagem": f"OS #{os_obj.numero_os} faturada com sucesso!",
        "sefaz_pecas": res_sefaz,
        "sefaz_nfse": res_nfse_ws,
        "nfe_pecas": {
            "id": nfe_gerada.id, "modelo": nfe_gerada.modelo, "serie": nfe_gerada.serie,
            "nnf": nfe_gerada.nnf, "chnfe": nfe_gerada.chnfe, "nprot": nfe_gerada.nprot,
            "status_sefaz": nfe_gerada.status_sefaz, "xmotivo": nfe_gerada.xmotivo,
            "vnf": float(nfe_gerada.vnf), "tem_xml": bool(nfe_gerada.xml_completo),
        } if nfe_gerada else None,
        "nfse_servico": {
            "id": nfse_gerada.id, "numero_nfse": nfse_gerada.numero_nfse,
            "codigo_verificacao": nfse_gerada.codigo_verificacao, "competencia": nfse_gerada.competencia,
            "xmun_prestacao": nfse_gerada.xmun_prestacao, "uf_prestacao": nfse_gerada.uf_prestacao,
            "item_lc116": nfse_gerada.item_lc116, "cnae": nfse_gerada.cnae,
            "discriminacao": nfse_gerada.discriminacao, "v_servicos": float(nfse_gerada.v_servicos),
            "aliq_iss": float(nfse_gerada.aliq_iss), "v_iss": float(nfse_gerada.v_iss),
            "v_liquido": float(nfse_gerada.v_liquido), "v_ibs": float(nfse_gerada.v_ibs),
            "v_cbs": float(nfse_gerada.v_cbs),
        } if nfse_gerada else None,
    }

@os_router.get("/ordens/{os_id}/danfe-pecas-pdf")
def baixar_danfe_pecas_os(os_id: str, session: Session = Depends(get_session)):
    os_obj = session.get(OrdemServico, os_id)
    if not os_obj or not os_obj.nfe_pecas_id:
        raise HTTPException(status_code=404, detail="Nota fiscal de peças não encontrada para esta OS.")
    nfe = session.get(Nfe, os_obj.nfe_pecas_id)
    if not nfe or not nfe.xml_completo:
        raise HTTPException(status_code=400, detail="XML da nota de peças ainda não foi gerado.")
    with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
        caminho_pdf = tmp.name
    try:
        gerar_danfe_nfce_80mm(nfe.xml_completo, arquivo_saida=caminho_pdf)
        with open(caminho_pdf, "rb") as f:
            pdf_bytes = f.read()
        return Response(content=pdf_bytes, media_type="application/pdf")
    finally:
        if os.path.exists(caminho_pdf):
            os.remove(caminho_pdf)

class ParametroNfseInput(BaseModel):
    cmun: str
    municipio: str
    uf: str
    provedor_nfse: str = "NACIONAL"
    url_homologacao: Optional[str] = None
    url_producao: Optional[str] = None
    serie_rps: str = "1"
    ultimo_rps: int = 0
    aliquota_iss_padrao: Decimal = Decimal("2.0000")
    reter_irrf_pct: Decimal = Decimal("0.0000")
    reter_csrf_pct: Decimal = Decimal("0.0000")

@os_router.get("/parametros-nfse")
def listar_parametros_nfse(session: Session = Depends(get_session)):
    return {"parametros": session.exec(select(ParametroNfseMunicipio).where(ParametroNfseMunicipio.ativo == 1)).all()}

@os_router.post("/parametros-nfse")
def criar_parametro_nfse(payload: ParametroNfseInput, session: Session = Depends(get_session)):
    cmun = payload.cmun.strip()
    existente = session.exec(select(ParametroNfseMunicipio).where(ParametroNfseMunicipio.cmun == cmun)).first()
    if existente and existente.ativo == 1:
        raise HTTPException(status_code=400, detail=f"Município IBGE {cmun} já cadastrado.")
    obj = existente or ParametroNfseMunicipio(cmun=cmun)
    for k, v in payload.model_dump().items():
        setattr(obj, k, v.upper() if k == "uf" else v)
    obj.ativo = 1
    obj.atualizado_em = _agora_iso()
    session.add(obj)
    session.commit()
    session.refresh(obj)
    return {"mensagem": "Parâmetro NFS-e salvo com sucesso!", "parametro": obj}

@os_router.put("/parametros-nfse/{param_id}")
def atualizar_parametro_nfse(param_id: str, payload: ParametroNfseInput, session: Session = Depends(get_session)):
    obj = session.get(ParametroNfseMunicipio, param_id)
    if not obj:
        raise HTTPException(status_code=404, detail="Parâmetro não encontrado.")
    for k, v in payload.model_dump().items():
        setattr(obj, k, v.upper() if k == "uf" else v)
    obj.atualizado_em = _agora_iso()
    session.add(obj)
    session.commit()
    session.refresh(obj)
    return {"mensagem": "Parâmetro NFS-e atualizado!", "parametro": obj}

@os_router.delete("/parametros-nfse/{param_id}")
def excluir_parametro_nfse(param_id: str, session: Session = Depends(get_session)):
    obj = session.get(ParametroNfseMunicipio, param_id)
    if not obj:
        raise HTTPException(status_code=404, detail="Parâmetro não encontrado.")
    obj.ativo = 0
    session.add(obj)
    session.commit()
    return {"mensagem": "Parâmetro removido com sucesso!"}

@os_router.post("/sincronizar")
def executar_sync_rt_os():
    return sincronizar_tabelas_rt_e_os()

class CorrelacaoCnaeInput(BaseModel):
    cnae: str
    descricao_cnae: str
    item_lc116: str
    codigo_nbs: Optional[str] = None
    ibscbs_cst: str = "000"
    ibscbs_cclasstrib: str = "000001"
    ibscbs_pred: Decimal = Decimal("0.0000")

# --- CNAES DO EMITENTE (PRINCIPAL + SECUNDÁRIOS) ---
@os_router.get("/emitente-cnaes")
def listar_emitente_cnaes(session: Session = Depends(get_session)):
    emit = session.exec(select(Emitente)).first()
    if not emit:
        return {"cnaes": []}
    lista = session.exec(
        select(EmitenteCnae)
        .where(EmitenteCnae.emitente_id == emit.id, EmitenteCnae.ativo == 1)
        .order_by(EmitenteCnae.principal.desc(), EmitenteCnae.cnae)
    ).all()
    # Garante que o CNAE principal do Emitente sempre apareça mesmo antes de cadastrar secundários
    if emit.cnae and not any(x.cnae == emit.cnae for x in lista):
        c_prin = EmitenteCnae(
            emitente_id=emit.id,
            cnae=emit.cnae,
            descricao="Atividade Econômica Principal (Cadastro Emitente)",
            principal=1,
        )
        session.add(c_prin)
        session.commit()
        session.refresh(c_prin)
        lista = [c_prin, *lista]
    return {"cnaes": lista}

@os_router.post("/emitente-cnaes")
def salvar_emitente_cnae(payload: EmitenteCnaeInput, session: Session = Depends(get_session)):
    emit = session.exec(select(Emitente)).first()
    if not emit:
        raise HTTPException(status_code=400, detail="Cadastre o Emitente primeiro.")
    cnae_limpo = "".join(filter(str.isdigit, payload.cnae))[:7]
    if len(cnae_limpo) != 7:
        raise HTTPException(status_code=400, detail="CNAE deve conter 7 dígitos.")
    existente = session.exec(
        select(EmitenteCnae).where(EmitenteCnae.emitente_id == emit.id, EmitenteCnae.cnae == cnae_limpo)
    ).first()
    obj = existente or EmitenteCnae(emitente_id=emit.id, cnae=cnae_limpo)
    obj.descricao = payload.descricao.strip()[:180]
    obj.principal = 1 if payload.principal == 1 else 0
    obj.ativo = 1
    obj.atualizado_em = _agora_iso()
    session.add(obj)
    session.commit()
    session.refresh(obj)
    return {"mensagem": "CNAE vinculado ao emitente!", "cnae": obj}

@os_router.delete("/emitente-cnaes/{cnae_id}")
def excluir_emitente_cnae(cnae_id: str, session: Session = Depends(get_session)):
    obj = session.get(EmitenteCnae, cnae_id)
    if not obj:
        raise HTTPException(status_code=404, detail="CNAE não encontrado.")
    obj.ativo = 0
    session.add(obj)
    session.commit()
    return {"mensagem": "CNAE removido!"}

# --- TABELA DE CORRELAÇÃO CNAE -> LC 116 + NBS + LC 214/2025 ---
@os_router.get("/correlacao-cnae")
def listar_correlacoes_cnae(cnae: Optional[str] = None, session: Session = Depends(get_session)):
    stmt = select(CorrelacaoCnaeServico).where(CorrelacaoCnaeServico.ativo == 1)
    if cnae:
        stmt = stmt.where(CorrelacaoCnaeServico.cnae == "".join(filter(str.isdigit, cnae))[:7])
    return {"correlacoes": session.exec(stmt.order_by(CorrelacaoCnaeServico.cnae)).all()}

@os_router.post("/correlacao-cnae")
def criar_correlacao_cnae(payload: CorrelacaoCnaeInput, session: Session = Depends(get_session)):
    cnae_limpo = "".join(filter(str.isdigit, payload.cnae))[:7]
    if len(cnae_limpo) != 7:
        raise HTTPException(status_code=400, detail="CNAE deve conter 7 dígitos.")
    obj = CorrelacaoCnaeServico(
        cnae=cnae_limpo,
        descricao_cnae=payload.descricao_cnae.strip()[:180],
        item_lc116=payload.item_lc116.strip()[:10],
        codigo_nbs="".join(filter(str.isdigit, payload.codigo_nbs or ""))[:12] or None,
        ibscbs_cst=payload.ibscbs_cst.strip()[:3],
        ibscbs_cclasstrib=payload.ibscbs_cclasstrib.strip()[:6],
        ibscbs_pred=payload.ibscbs_pred,
    )
    session.add(obj)
    session.commit()
    session.refresh(obj)
    return {"mensagem": "Correlação CNAE x LC 116 / NBS salva!", "correlacao": obj}

@os_router.delete("/correlacao-cnae/{corr_id}")
def excluir_correlacao_cnae(corr_id: str, session: Session = Depends(get_session)):
    obj = session.get(CorrelacaoCnaeServico, corr_id)
    if not obj:
        raise HTTPException(status_code=404, detail="Correlação não encontrada.")
    obj.ativo = 0
    session.add(obj)
    session.commit()
    return {"mensagem": "Correlação removida!"}

@os_router.get("/catalogo-oficial-nbs")
def buscar_catalogo_oficial_nbs(q: str = "", session: Session = Depends(get_session)):
    termo_norm = _norm_col(q)
    todos = session.exec(select(CatalogoOficialLc116Nbs).order_by(CatalogoOficialLc116Nbs.item_lc116)).all()
    if not termo_norm:
        return {"itens": todos[:40]}

    filtrados = [
        it for it in todos
        if termo_norm in _norm_col(it.item_lc116)
        or termo_norm in _norm_col(it.codigo_nbs)
        or termo_norm in _norm_col(it.descricao_lc116)
        or termo_norm in _norm_col(it.descricao_nbs)
    ]
    return {"itens": filtrados[:40]}

def _norm_col(texto: str) -> str:
    s = unicodedata.normalize("NFKD", str(texto or "")).encode("ascii", "ignore").decode("ascii")
    return "".join(ch for ch in s.lower() if ch.isalnum())

@os_router.post("/catalogo-oficial-nbs/importar-csv")
async def importar_catalogo_oficial_nbs(arquivo: UploadFile = File(...), session: Session = Depends(get_session)):
    """Importa o Anexo B Oficial (Item LC 116, Descrição Item, NBS, DESCRIÇÃO NBS, cClassTrib) tratando células mescladas."""
    raw = await arquivo.read()
    nome = (arquivo.filename or "").lower()
    linhas_tabela: list[list[str]] = []

    if nome.endswith(".xlsx"):
        import openpyxl
        wb = openpyxl.load_workbook(io.BytesIO(raw), read_only=True, data_only=True)
        ws = wb.active
        for row in ws.iter_rows(values_only=True):
            linhas_tabela.append([str(c or "").strip() for c in row])
    else:
        try:
            texto = _decodificar_csv_oficial(raw)
            delim = ";" if texto.count(";") >= texto.count(",") else ","
            linhas_tabela = [[c.strip() for c in r] for r in csv.reader(io.StringIO(texto), delimiter=delim)]
        except UnicodeDecodeError:
            texto = raw.decode("latin-1", errors="replace")
        delim = ";" if texto.count(";") >= texto.count(",") else ","
        linhas_tabela = [[c.strip() for c in r] for r in csv.reader(io.StringIO(texto), delimiter=delim)]

    idx_header = -1
    mapa_cols: dict[str, int] = {}
    for idx, cols in enumerate(linhas_tabela[:25]):
        norm = [_norm_col(c) for c in cols]
        col_lc = next((i for i, c in enumerate(norm) if any(k in c for k in ("lc116", "ctribnac", "itemlista", "subitem"))), None)
        col_nbs = next((i for i, c in enumerate(norm) if "nbs" in c and "desc" not in c), None)
        if col_lc is not None and col_nbs is not None:
            idx_header = idx
            mapa_cols = {
                "lc116": col_lc,
                "nbs": col_nbs,
                "desc_lc": next((i for i, c in enumerate(norm) if "desc" in c and ("item" in c or "lc116" in c or "servico" in c)), -1),
                "desc_nbs": next((i for i, c in enumerate(norm) if "desc" in c and "nbs" in c), -1),
                "cclass": next((i for i, c in enumerate(norm) if c == "cclasstrib" or ("cclasstrib" in c and "nome" not in c)), -1),
            }
            break

    if idx_header < 0:
        raise HTTPException(status_code=400, detail="Cabeçalho não identificado (colunas Item LC 116 e NBS).")

    # Forward-fill para células mescladas do Anexo B oficial
    ultimo_lc116 = ""
    ultima_desc_lc = ""
    ultimo_nbs = ""
    ultima_desc_nbs = ""
    ultimo_cclass = "000001"
    registros_unicos: dict[tuple[str, str], dict] = {}

    for cols in linhas_tabela[idx_header + 1:]:
        primeira_col = (cols[0] if cols else "").lower()
        if "aplicacao indop" in primeira_col or "aplicação indop" in primeira_col or "onerosa" in primeira_col:
            break

        raw_lc = cols[mapa_cols["lc116"]].strip() if len(cols) > mapa_cols["lc116"] else ""
        raw_desc_lc = cols[mapa_cols["desc_lc"]].strip() if (mapa_cols["desc_lc"] >= 0 and len(cols) > mapa_cols["desc_lc"]) else ""
        raw_nbs = "".join(filter(str.isdigit, cols[mapa_cols["nbs"]])) if len(cols) > mapa_cols["nbs"] else ""
        raw_desc_nbs = cols[mapa_cols["desc_nbs"]].strip() if (mapa_cols["desc_nbs"] >= 0 and len(cols) > mapa_cols["desc_nbs"]) else ""
        raw_cclass = "".join(filter(str.isdigit, cols[mapa_cols["cclass"]])) if (mapa_cols["cclass"] >= 0 and len(cols) > mapa_cols["cclass"]) else ""

        if raw_lc:
            ultimo_lc116 = raw_lc[:12]
            ultima_desc_lc = (raw_desc_lc or raw_lc)[:255]
            ultimo_nbs = ""  # Reseta NBS ao trocar de Item LC 116
        if raw_nbs:
            ultimo_nbs = raw_nbs[:12]
            ultima_desc_nbs = (raw_desc_nbs or ultima_desc_lc)[:255]
        if raw_cclass:
            ultimo_cclass = raw_cclass.zfill(6)[:6]

        if not ultimo_lc116 or not ultimo_nbs:
            continue

        cst = ultimo_cclass[:3]
        pred = Decimal("60.0000") if cst == "200" else Decimal("0.0000")

        # Prioriza o registro base (000001) ou o primeiro cClassTrib encontrado para a dupla (LC116, NBS)
        chave = (ultimo_lc116, ultimo_nbs)
        if chave not in registros_unicos or (raw_nbs and ultimo_cclass == "000001"):
            registros_unicos[chave] = {
                "descricao_lc116": ultima_desc_lc,
                "descricao_nbs": ultima_desc_nbs,
                "ibscbs_cst": cst,
                "ibscbs_cclasstrib": ultimo_cclass,
                "ibscbs_pred": pred,
            }

    for (lc116, nbs), dados in registros_unicos.items():
        existente = session.exec(
            select(CatalogoOficialLc116Nbs).where(
                CatalogoOficialLc116Nbs.item_lc116 == lc116,
                CatalogoOficialLc116Nbs.codigo_nbs == nbs,
            )
        ).first()
        obj = existente or CatalogoOficialLc116Nbs(item_lc116=lc116, codigo_nbs=nbs)
        for k, v in dados.items():
            setattr(obj, k, v)
        obj.atualizado_em = _agora_iso()
        session.add(obj)

    session.commit()
    return {"mensagem": f"{len(registros_unicos)} correlações oficiais LC 116 × NBS importadas com sucesso!"}
@os_router.get("/ordens/{os_id}/nfse-xml")
def baixar_xml_nfse_os(os_id: str, session: Session = Depends(get_session)):
    os_obj = session.get(OrdemServico, os_id)
    if not os_obj or not os_obj.nfse_id:
        raise HTTPException(status_code=404, detail="NFS-e não encontrada para esta OS.")
    nfse = session.get(Nfse, os_obj.nfse_id)
    if not nfse or not nfse.xml_nfse:
        raise HTTPException(status_code=400, detail="XML da NFS-e ainda não foi gerado.")
    return Response(
        content=nfse.xml_nfse.encode("utf-8"),
        media_type="application/xml",
        headers={"Content-Disposition": f'attachment; filename="NFSe_{nfse.numero_nfse}.xml"'},
    )

@os_router.get("/ordens/{os_id}/danfse-pdf")
def baixar_danfse_pdf_os(os_id: str, session: Session = Depends(get_session)):
    os_obj = session.get(OrdemServico, os_id)
    if not os_obj or not os_obj.nfse_id:
        raise HTTPException(status_code=404, detail="NFS-e não encontrada para esta OS.")
    nfse = session.get(Nfse, os_obj.nfse_id)
    if not nfse:
        raise HTTPException(status_code=404, detail="Registro de NFS-e não encontrado.")
    emitente = session.exec(select(Emitente)).first()
    if not emitente:
        raise HTTPException(status_code=400, detail="Emitente não configurado.")
    dest = session.get(Destinatario, os_obj.destinatario_id) if os_obj.destinatario_id else None

    pdf_bytes = gerar_danfse_a4_bytes(nfse, emitente, os_obj, dest)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="DANFSE_{nfse.numero_nfse}.pdf"'},
    )
