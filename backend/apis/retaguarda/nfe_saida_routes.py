import os
import random
from decimal import Decimal
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlmodel import Session, select
from dotenv import load_dotenv

from backend.apis.mysql.orm.database_unificado import get_session
from backend.models.model_unificado import (
    Emitente, Destinatario, NfePagamento, Produto, NfeNumeracao,
    Nfe, NfeItem, NfeItemImposto, NaturezaOperacao, agora_iso
)
from backend.apis.caixa_service import obter_parametros_ano_reforma
from backend.suporte.pdv_emissor import emitir_nota

router = APIRouter(prefix="/api/v1/nfe-saida", tags=["Emissor NF-e Saída (Mod. 55)"])

class DestinatarioSaidaInput(BaseModel):
    cnpj_cpf: str
    xnome: str
    ie: Optional[str] = None
    indiedest: str = "9"  # 1=Contribuinte ICMS, 2=Isento, 9=Não Contribuinte
    xlgr: str
    nro: str
    xbairro: str
    cmun: str
    xmun: str
    uf: str
    cep: str

class ItemNfeSaidaInput(BaseModel):
    codigo: str
    quantidade: Decimal
    valor_unitario: Optional[Decimal] = None

class EmitirNfeSaidaPayload(BaseModel):
    natureza_codigo: str  # TRANSF | AMOSTRA | DOACAO_REL
    serie: str = "1"
    modfrete: str = "9"   # 0=Emitente, 1=Destinatário, 9=Sem Frete
    destinatario: DestinatarioSaidaInput
    itens: List[ItemNfeSaidaInput]
    observacoes: Optional[str] = None

@router.get("/auxiliares")
def listar_dados_auxiliares_nfe55(session: Session = Depends(get_session)):
    nats = session.exec(
        select(NaturezaOperacao).where(
            NaturezaOperacao.codigo.in_(["TRANSF", "AMOSTRA", "DOACAO_REL"])
        )
    ).all()
    dests = session.exec(select(Destinatario).limit(100)).all()
    return {"naturezas": nats, "destinatarios": dests}

@router.post("/emitir")
def emitir_nfe_saida_mod55(payload: EmitirNfeSaidaPayload, session: Session = Depends(get_session)):
    if not payload.itens:
        raise HTTPException(status_code=400, detail="Informe ao menos um item para emitir a NF-e.")

    emitente = session.exec(select(Emitente)).first()
    if not emitente:
        raise HTTPException(status_code=400, detail="Emitente (loja) não cadastrado.")

    nat_op = session.exec(
        select(NaturezaOperacao).where(NaturezaOperacao.codigo == payload.natureza_codigo)
    ).first()
    if not nat_op:
        raise HTTPException(status_code=404, detail=f"Natureza '{payload.natureza_codigo}' não encontrada.")

    # 1. Cadastra ou atualiza Destinatário completo (Obrigatório no Modelo 55)
    doc = "".join(filter(str.isdigit, payload.destinatario.cnpj_cpf))
    dest = session.exec(select(Destinatario).where(Destinatario.cnpj_cpf == doc)).first()
    if not dest:
        dest = Destinatario(cnpj_cpf=doc, xnome=payload.destinatario.xnome.upper()[:60])
    dest.xnome = payload.destinatario.xnome.upper()[:60]
    dest.ie = "".join(filter(str.isdigit, payload.destinatario.ie or "")) or None
    dest.indiedest = payload.destinatario.indiedest
    dest.xlgr = payload.destinatario.xlgr[:60]
    dest.nro = payload.destinatario.nro[:60]
    dest.xbairro = payload.destinatario.xbairro[:60]
    dest.cmun = payload.destinatario.cmun
    dest.xmun = payload.destinatario.xmun[:60]
    dest.uf = payload.destinatario.uf.upper()[:2]
    dest.cep = "".join(filter(str.isdigit, payload.destinatario.cep))[:8]
    session.add(dest)
    session.flush()

    # 2. Controle de Numeração Modelo 55
    num_ctrl = session.exec(
        select(NfeNumeracao).where(
            NfeNumeracao.emitente_id == emitente.id,
            NfeNumeracao.modelo == "55",
            NfeNumeracao.serie == payload.serie
        )
    ).first()
    if not num_ctrl:
        num_ctrl = NfeNumeracao(
            emitente_id=emitente.id, terminal_id="RETAGUARDA",
            modelo="55", serie=payload.serie, tpamb="2", ultimo_nnf=0
        )
        session.add(num_ctrl)
        session.flush()
    num_ctrl.ultimo_nnf += 1
    session.add(num_ctrl)

    # 3. Processa Itens e Tributação LC 214/2025
    reg_ano = obter_parametros_ano_reforma(session)
    interestadual = dest.uf.upper() != emitente.uf.upper()
    cfop_base = nat_op.cfop_padrao
    if interestadual and cfop_base.startswith("5"):
        cfop_base = "6" + cfop_base[1:]

    itens_preparados = []
    v_prod_tot = v_bc_iva_tot = v_ibs_tot = v_cbs_tot = Decimal("0.00")

    for it in payload.itens:
        cod = it.codigo.strip()
        prod = session.exec(
            select(Produto).where((Produto.cprod == cod) | (Produto.cean == cod))
        ).first()
        if not prod:
            raise HTTPException(status_code=404, detail=f"Produto '{cod}' não encontrado.")

        v_un = it.valor_unitario if (it.valor_unitario and it.valor_unitario > 0) else Decimal(str(prod.vuncom or "0"))
        v_prod = (it.quantidade * v_un).quantize(Decimal("0.01"))

        if int(nat_op.tributar_ibscbs) == 0:
            v_bc_iva = v_ibs = v_cbs = p_uf = p_cbs = Decimal("0.00")
        else:
            v_bc_iva = (it.quantidade * Decimal(str(prod.vuncom or v_un))).quantize(Decimal("0.01")) if int(nat_op.usar_valor_mercado_vbc) == 1 else v_prod
            p_uf = Decimal(str(reg_ano.p_ibs_uf_ref))
            p_cbs = Decimal(str(reg_ano.p_cbs_ref))
            v_ibs = (v_bc_iva * (p_uf / Decimal("100.00"))).quantize(Decimal("0.01"))
            v_cbs = (v_bc_iva * (p_cbs / Decimal("100.00"))).quantize(Decimal("0.01"))

        v_prod_tot += v_prod
        v_bc_iva_tot += v_bc_iva
        v_ibs_tot += v_ibs
        v_cbs_tot += v_cbs
        itens_preparados.append((prod, it.quantidade, v_un, v_prod, v_bc_iva, p_uf, v_ibs, p_cbs, v_cbs))

    cuf_map = {"RS": "43", "SC": "42", "PR": "41", "SP": "35", "MG": "31"}
    nova_nfe = Nfe(
        emitente_id=emitente.id, destinatario_id=dest.id, status_sefaz="PENDENTE", sincronizado=0,
        cuf=cuf_map.get(emitente.uf.upper(), "43"), cnf=str(random.randint(10000000, 99999999)),
        natop=nat_op.descricao[:60].upper(), modelo="55", serie=payload.serie,
        nnf=num_ctrl.ultimo_nnf, iddest="2" if interestadual else "1",
        cmunfg=emitente.cmun, tpimp="1", tpamb=num_ctrl.tpamb, finnfe="1",
        indfinal="0" if dest.indiedest == "1" else "1", indpres="0",
        vprod=v_prod_tot, vnf=v_prod_tot, vbcibscbs=v_bc_iva_tot,
        vibsuf=v_ibs_tot, vibs=v_ibs_tot, vcbs=v_cbs_tot, modfrete=payload.modfrete,
        infcpl=(payload.observacoes or f"Operacao {nat_op.descricao} - LC 214/2025")[:500]
    )
    session.add(nova_nfe)
    session.flush()

    for idx, (prod, qtd, v_un, v_prod, v_bc_iva, p_uf, v_ibs, p_cbs, v_cbs) in enumerate(itens_preparados, start=1):
        nfe_it = NfeItem(
            nfe_id=nova_nfe.id, produto_id=prod.id, nitem=idx, cprod=prod.cprod,
            cean=prod.cean, xprod=prod.xprod, ncm=prod.ncm, cest=prod.cest,
            cfop=cfop_base, ucom=prod.ucom, qcom=qtd, vuncom=v_un, vprod=v_prod,
            ceantrib=prod.cean, utrib=prod.ucom, qtrib=qtd, vuntrib=v_un, vitem=v_prod
        )
        session.add(nfe_it)
        session.flush()
        session.add(NfeItemImposto(
            nfe_item_id=nfe_it.id, icms_orig=prod.icms_orig or "0", icms_cst="400" if str(emitente.crt) == "1" else "41",
            pis_cst="08", cofins_cst="08",
            ibscbs_cst=nat_op.ibscbs_cst, ibscbs_cclasstrib=nat_op.ibscbs_cclasstrib,
            ibscbs_vbc=v_bc_iva, ibs_pibsuf=p_uf, ibs_vibsuf=v_ibs, ibs_vibs=v_ibs,
            cbs_pcbs=p_cbs, cbs_vcbs=v_cbs
        ))
        prod.estoque_atual = Decimal(str(prod.estoque_atual or "0")) - (qtd * Decimal(str(prod.fator_conversao or "1")))
        prod.atualizado_em = agora_iso()
        session.add(prod)
    
    session.add(NfePagamento(
        nfe_id=nova_nfe.id,
        tpag="90",
        vpag=Decimal("0.00"),
        vtroco=Decimal("0.00")
    ))
    session.commit()

    # 4. Transmite via pdv_emissor se certificado estiver configurado no Emitente
    load_dotenv()
    pfx_path = os.getenv("CERTIFICADO_PFX") or getattr(emitente, "certificado_path", None)
    pfx_senha = os.getenv("CERTIFICADO_SENHA") or getattr(emitente, "certificado_senha", None)
    if pfx_path and pfx_senha and os.path.exists(pfx_path):
        res_sefaz = emitir_nota(nova_nfe.id, pfx_path, pfx_senha, session)
        return {"nfe_id": nova_nfe.id, "nnf": nova_nfe.nnf, "emissao": res_sefaz}

    return {"nfe_id": nova_nfe.id, "nnf": nova_nfe.nnf, "emissao": {"status": "GRAVADA_PENDENTE_TRANSMISSAO"}}
