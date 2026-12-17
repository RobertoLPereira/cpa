import uuid
from datetime import datetime, timezone, timedelta
from decimal import Decimal
from typing import List, Optional
from pydantic import BaseModel, NaiveDatetime
from sqlalchemy import inspect,Column, LargeBinary, Numeric, Text, UniqueConstraint,DateTime,text
from sqlmodel import Field, SQLModel
from sqlalchemy.dialects.mysql import LONGTEXT

def gerar_uuid() -> str:
    return str(uuid.uuid4())

def agora_iso() -> str:
    fuso_br = timezone(timedelta(hours=-3))
    return datetime.now(fuso_br).strftime('%Y-%m-%dT%H:%M:%S%z')[:-2] + ':00'
def agora_dt() -> datetime:
    return datetime.now(timezone(timedelta(hours=-3)))

# =====================================================================
# 1. SCHEMAS PYDANTIC (ENTRADA DA API DO CAIXA)
# =====================================================================

class ItemCarrinhoInput(BaseModel):
    codigo: str
    quantidade: Decimal
    preco_contingencia: Decimal = Decimal("0.00")
    preco_incluido_manualmente: bool = False
    eh_bonificacao: bool = False  # Art. 5º: Item bonificado na mesma nota de venda -> não tributa IBS/CBS

class CarrinhoInput(BaseModel):
    itens_carrinho: List[ItemCarrinhoInput]
    natureza_codigo: str = "VENDA"

class PagamentoInput(BaseModel):
    tpag: str = "01"
    vpag: Decimal
    vtroco: Decimal = Decimal("0.00")
    tband: Optional[str] = None
    caut: Optional[str] = None

class FinalizarVendaInput(BaseModel):
    terminal_id: str = "CAIXA-01"
    modelo: str = "65"
    serie: str = "1"
    natureza_codigo: str = "VENDA"  # VENDA | VENDA_FUNCIONARIO | TRANSFERENCIA | DOACAO | AMOSTRA
    cpf_cnpj_destinatario: Optional[str] = None
    nome_destinatario: Optional[str] = None
    desconto_total: Decimal = Decimal("0.00")
    itens_carrinho: List[ItemCarrinhoInput]
    pagamentos: List[PagamentoInput]
    venda_caderneta: bool = False
    tpamb: Optional[str] = None
    
class OaasControleSync(SQLModel, table=False):
    __tablename__: str = "oaas_controle_sync"

    id: Optional[int] = Field(default=None, primary_key=True)
    tabela_afetada: str = Field(max_length=50, nullable=False, description="'produtos' ou 'venda'")
    registro_id: str = Field(max_length=50, nullable=False, description="ID do produto ou da venda")
    status: str = Field(default="P", max_length=1, index=True, description="'P'endente, 'S'incronizado")
    data_modificacao: datetime = Field(
        default_factory=agora_dt,
        sa_column=Column(
            DateTime,
            server_default=text("CURRENT_TIMESTAMP"),
            onupdate=agora_dt,
            nullable=False,
        ),
    )

class RegraIbscbsNcm(SQLModel, table=True):
    __tablename__ = "regras_ibscbs_ncm"
    id: Optional[int] = Field(default=None, primary_key=True)
    ncm_prefixo: str = Field(index=True, max_length=8)
    anexo_lc214: str = Field(max_length=20)
    descricao_regra: str = Field(max_length=150)
    ibscbs_cst: str = Field(default="000", max_length=3)
    cclasstrib: str = Field(default="000001", max_length=6)
    perc_reducao: Decimal = Field(sa_column=Column(Numeric(7, 4), nullable=False, default=Decimal("0.0000")))

# =====================================================================
# 2. CADASTROS BASE (ESPELHO XML <emit>, <dest>, <prod>)
# =====================================================================
class NaturezaOperacao(SQLModel, table=True):
    __tablename__ = "natureza_operacao"
    id: str = Field(default_factory=gerar_uuid, primary_key=True, max_length=36)
    codigo: str = Field(unique=True, max_length=20)  # Ex: VENDA, BONIF_VENDA, VENDA_FUNC, TRANSF, AMOSTRA, DOACAO
    descricao: str = Field(max_length=100)
    cfop_padrao: str = Field(max_length=4)           # Ex: 5102, 5910, 5152, 5911
    finnfe: str = Field(default="1", max_length=1)   # 1=Normal, 4=Devolução
    ibscbs_cst: str = Field(default="000", max_length=3)
    ibscbs_cclasstrib: str = Field(default="000001", max_length=6)
    tributar_ibscbs: int = Field(default=1)          # 1=Tributa | 0=Não Incidência / Imune / Bonificação na venda
    usar_valor_mercado_vbc: int = Field(default=0)   # 1=Art. 5º (Venda funcionário/sócio a preço de custo -> vBC = vuncom cheio)
    ativo: int = Field(default=1)

class Emitente(SQLModel, table=True):
    __tablename__ = "emitente"
    id: str = Field(default_factory=gerar_uuid, primary_key=True, max_length=36)
    cnpj: str = Field(unique=True, max_length=14)
    xnome: str = Field(max_length=60)
    xfant: Optional[str] = Field(default=None, max_length=60)
    xlgr: str = Field(max_length=60)
    nro: str = Field(max_length=60)
    xbairro: str = Field(max_length=60)
    cmun: str = Field(max_length=7)
    xmun: str = Field(max_length=60)
    uf: str = Field(max_length=2)
    cep: str = Field(max_length=8)
    fone: Optional[str] = Field(default=None, max_length=14)
    ie: str = Field(max_length=14)
    crt: str = Field(default="1", max_length=1)
    csc_id: Optional[str] = Field(default=None, max_length=6)
    csc_token: Optional[str] = Field(default=None, max_length=36)
    atualizado_em: str = Field(default_factory=agora_iso, max_length=25)
    tpregim_ibscbs: Optional[str] = Field(default="1", max_length=2)  # Ex: 1 = Apuração pelo Simples Nacional | 2 = Regime Regular
    cativsn: Optional[str] = Field(default="1", max_length=4)         # Código de Atividade do Simples Nacional (Anexo I, II, III...)
    im: Optional[str] = Field(default=None, max_length=20)
    cnae: Optional[str] = Field(default=None, max_length=7)
    ramo_atividade: Optional[str] = Field(default=None, max_length=25)  # COMERCIO | OFICINA_OS | SERVICOS_SAUDE
    despesas_operacionais_padrao_pct: Decimal = Field(
        sa_column=Column(Numeric(7, 2), nullable=False, default=Decimal("15.00"))
    )
    margem_lucro_padrao_pct: Decimal = Field(
        sa_column=Column(Numeric(7, 2), nullable=False, default=Decimal("15.00"))
    )

class Destinatario(SQLModel, table=True):
    __tablename__ = "destinatario"
    id: str = Field(default_factory=gerar_uuid, primary_key=True, max_length=36)
    cnpj_cpf: str = Field(unique=True, max_length=14)
    xnome: str = Field(max_length=60)
    xlgr: Optional[str] = Field(default=None, max_length=60)
    nro: Optional[str] = Field(default=None, max_length=60)
    xbairro: Optional[str] = Field(default=None, max_length=60)
    cmun: Optional[str] = Field(default=None, max_length=7)
    xmun: Optional[str] = Field(default=None, max_length=60)
    uf: Optional[str] = Field(default=None, max_length=2)
    cep: Optional[str] = Field(default=None, max_length=8)
    cpais: str = Field(default="1058", max_length=4)
    xpais: str = Field(default="Brasil", max_length=60)
    fone: Optional[str] = Field(default=None, max_length=14)
    indiedest: str = Field(default="9", max_length=1)
    ie: Optional[str] = Field(default=None, max_length=14)
    sincronizado: int = Field(default=1)
    atualizado_em: str = Field(default_factory=agora_iso, max_length=25)

class Produto(SQLModel, table=True):
    __tablename__ = "produto"
    __table_args__ = {"extend_existing": True}
    id: str = Field(default_factory=gerar_uuid, primary_key=True, max_length=36)
    cprod: str = Field(unique=True, max_length=60)
    cean: Optional[str] = Field(default=None, index=True, max_length=14)
    xprod: str = Field(max_length=120)
    ncm: str = Field(max_length=8)
    cest: Optional[str] = Field(default=None, max_length=7)
    cbenef: Optional[str] = Field(default=None, max_length=10)
    cfop_padrao: str = Field(default="5102", max_length=4)
    ucom: str = Field(default="UN", max_length=6)
    vuncom: Decimal = Field(sa_column=Column(Numeric(15, 10), nullable=False, default=Decimal("0")))
    ceantrib: Optional[str] = Field(default=None, max_length=14)
    utrib: str = Field(default="UN", max_length=6)
    vuntrib: Decimal = Field(sa_column=Column(Numeric(15, 10), nullable=False, default=Decimal("0")))
    fator_conversao: Decimal = Field(sa_column=Column(Numeric(15, 4), default=Decimal("1.0000")))
    estoque_atual: Decimal = Field(sa_column=Column(Numeric(15, 4), default=Decimal("0.0000")))
    icms_orig: str = Field(default="0", max_length=1)
    icms_cst: str = Field(default="102", max_length=3)
    icms_picms: Decimal = Field(sa_column=Column(Numeric(7, 4), default=Decimal("0")))
    pis_cst: str = Field(default="07", max_length=2)
    pis_ppis: Decimal = Field(sa_column=Column(Numeric(7, 4), default=Decimal("0")))
    cofins_cst: str = Field(default="07", max_length=2)
    cofins_pcofins: Decimal = Field(sa_column=Column(Numeric(7, 4), default=Decimal("0")))
    ibscbs_cst: str = Field(default="000", max_length=3)
    ibscbs_cclasstrib: str = Field(default="000001", max_length=6)
    ibscbs_pred: Decimal = Field(sa_column=Column(Numeric(7, 4), default=Decimal("0.0000")))
    ibs_pibsuf: Decimal = Field(sa_column=Column(Numeric(7, 4), default=Decimal("0.1000")))
    cbs_pcbs: Decimal = Field(sa_column=Column(Numeric(7, 4), default=Decimal("0.9000")))
    ind_monofasico: int = Field(default=0)
    ibpt_fed: Decimal = Field(sa_column=Column(Numeric(7, 4), default=Decimal("0")))
    ibpt_est: Decimal = Field(sa_column=Column(Numeric(7, 4), default=Decimal("0")))
    atualizado_em: str = Field(default_factory=agora_iso, max_length=25)
    produto_unitario_id: Optional[str] = Field(default=None, max_length=36)
    preco_custo: Decimal = Field(sa_column=Column(Numeric(15, 10), nullable=False, default=Decimal("0")))
    custo_medio: Decimal = Field(sa_column=Column(Numeric(15, 10), nullable=False, default=Decimal("0")))
    # 2. Na classe Produto (exceção opcional por item):
    cativsn: Optional[str] = Field(default=None, max_length=4)
    ibs_psn: Decimal = Field(default=Decimal("0.0000"), max_digits=7, decimal_places=4)  # Alíquota IBS Simples Nacional (2027)
    cbs_psn: Decimal = Field(default=Decimal("0.0000"), max_digits=7, decimal_places=4)  # Alíquota CBS Simples Nacional (2027)


# =====================================================================
# 3. DOCUMENTO FISCAL E CONTROLE DE NUMERAÇÃO
# =====================================================================

class NfeNumeracao(SQLModel, table=True):
    __tablename__ = "nfe_numeracao"
    __table_args__ = (UniqueConstraint("emitente_id", "modelo", "serie", "tpamb"),)

    id: str = Field(default_factory=gerar_uuid, primary_key=True, max_length=36)
    emitente_id: str = Field(foreign_key="emitente.id", max_length=36)
    terminal_id: str = Field(max_length=50)
    modelo: str = Field(max_length=2)
    serie: str = Field(max_length=3)
    tpamb: str = Field(default="2", max_length=1)
    ultimo_nnf: int = Field(default=0)
    em_contingencia: int = Field(default=0)
    dh_inicio_contingencia: Optional[str] = Field(default=None, max_length=25)
    justificativa_contingencia: Optional[str] = Field(default=None, max_length=255)
    atualizado_em: str = Field(default_factory=agora_iso, max_length=25)

class Nfe(SQLModel, table=True):
    __tablename__ = "nfe"
    id: str = Field(default_factory=gerar_uuid, primary_key=True, max_length=36)
    emitente_id: str = Field(foreign_key="emitente.id", max_length=36)
    destinatario_id: Optional[str] = Field(default=None, foreign_key="destinatario.id", max_length=36)

    status_sefaz: str = Field(default="PENDENTE", max_length=20)
    sincronizado: int = Field(default=0, index=True)

    chnfe: Optional[str] = Field(default=None, unique=True, max_length=44)
    versao: str = Field(default="4.00", max_length=4)
    cuf: str = Field(max_length=2)
    cnf: str = Field(max_length=8)
    natop: str = Field(default="VENDA DE MERCADORIA", max_length=60)
    modelo: str = Field(default="65", max_length=2)
    serie: str = Field(default="1", max_length=3)
    nnf: int
    dhemi: str = Field(default_factory=agora_iso, max_length=25)
    dhsaient: Optional[str] = Field(default=None, max_length=25)
    tpnf: str = Field(default="1", max_length=1)
    iddest: str = Field(default="1", max_length=1)
    cmunfg: str = Field(max_length=7)
    tpimp: str = Field(default="4", max_length=1)
    tpemis: str = Field(default="1", max_length=1)
    dhcont: Optional[str] = Field(default=None, max_length=25)
    xjust: Optional[str] = Field(default=None, max_length=255)
    cdv: str = Field(default="0", max_length=1)
    tpamb: str = Field(default="2", max_length=1)
    finnfe: str = Field(default="1", max_length=1)
    indfinal: str = Field(default="1", max_length=1)
    indpres: str = Field(default="1", max_length=1)
    procemi: str = Field(default="0", max_length=1)
    verproc: str = Field(default="PDV_REFORMA_1.0", max_length=20)

    vbc: Decimal = Field(sa_column=Column(Numeric(15, 2), default=Decimal("0.00")))
    vicms: Decimal = Field(sa_column=Column(Numeric(15, 2), default=Decimal("0.00")))
    vprod: Decimal = Field(sa_column=Column(Numeric(15, 2), default=Decimal("0.00")))
    vdesc: Decimal = Field(sa_column=Column(Numeric(15, 2), default=Decimal("0.00")))
    vpis: Decimal = Field(sa_column=Column(Numeric(15, 2), default=Decimal("0.00")))
    vcofins: Decimal = Field(sa_column=Column(Numeric(15, 2), default=Decimal("0.00")))
    vnf: Decimal = Field(sa_column=Column(Numeric(15, 2), default=Decimal("0.00")))

    vbcibscbs: Decimal = Field(sa_column=Column(Numeric(15, 2), default=Decimal("0.00")))
    vibsuf: Decimal = Field(sa_column=Column(Numeric(15, 2), default=Decimal("0.00")))
    vibsmun: Decimal = Field(sa_column=Column(Numeric(15, 2), default=Decimal("0.00")))
    vibs: Decimal = Field(sa_column=Column(Numeric(15, 2), default=Decimal("0.00")))
    vcbs: Decimal = Field(sa_column=Column(Numeric(15, 2), default=Decimal("0.00")))

    modfrete: str = Field(default="9", max_length=1)
    infcpl: Optional[str] = Field(default=None, sa_column=Column(Text))
    qrcode: Optional[str] = Field(default=None, sa_column=Column(Text))
    urlchave: Optional[str] = Field(default=None, max_length=255)
    cstat: Optional[str] = Field(default=None, max_length=10)
    xmotivo: Optional[str] = Field(default=None, max_length=255)
    nprot: Optional[str] = Field(default=None, max_length=15)
    dhrecbto: Optional[str] = Field(default=None, max_length=25)
    xml_completo: Optional[str] = Field(default=None, sa_column=Column(Text))

class NfeItem(SQLModel, table=True):
    __tablename__ = "nfe_item"
    id: str = Field(default_factory=gerar_uuid, primary_key=True, max_length=36)
    nfe_id: str = Field(foreign_key="nfe.id", max_length=36)
    produto_id: str = Field(foreign_key="produto.id", max_length=36)
    nitem: int
    cprod: str = Field(max_length=60)
    cean: Optional[str] = Field(default=None, max_length=14)
    xprod: str = Field(max_length=120)
    ncm: str = Field(max_length=8)
    cest: Optional[str] = Field(default=None, max_length=7)
    cfop: str = Field(max_length=4)
    ucom: str = Field(max_length=6)
    qcom: Decimal = Field(sa_column=Column(Numeric(15, 4)))
    vuncom: Decimal = Field(sa_column=Column(Numeric(15, 10)))
    vprod: Decimal = Field(sa_column=Column(Numeric(15, 2)))
    ceantrib: Optional[str] = Field(default=None, max_length=14)
    utrib: str = Field(max_length=6)
    qtrib: Decimal = Field(sa_column=Column(Numeric(15, 4)))
    vuntrib: Decimal = Field(sa_column=Column(Numeric(15, 10)))
    indtot: str = Field(default="1", max_length=1)
    vitem: Decimal = Field(sa_column=Column(Numeric(15, 2)))
    vdesc: Decimal = Field(sa_column=Column(Numeric(15, 2), default=Decimal("0.00")))
    tpregim_ibscbs: Optional[str] = Field(default=None, max_length=2)
    cativsn: Optional[str] = Field(default=None, max_length=4)
    ibs_psn: Decimal = Field(default=Decimal("0.0000"), max_digits=7, decimal_places=4)
    ibs_vibssn: Decimal = Field(default=Decimal("0.00"), max_digits=15, decimal_places=2)
    cbs_psn: Decimal = Field(default=Decimal("0.0000"), max_digits=7, decimal_places=4)
    cbs_vcbssn: Decimal = Field(default=Decimal("0.00"), max_digits=15, decimal_places=2)

class NfeItemImposto(SQLModel, table=True):
    __tablename__ = "nfe_item_imposto"
    id: str = Field(default_factory=gerar_uuid, primary_key=True, max_length=36)
    nfe_item_id: str = Field(foreign_key="nfe_item.id", unique=True, max_length=36)

    icms_orig: str = Field(default="0", max_length=1)
    icms_cst: str = Field(default="102", max_length=3)
    icms_vbc: Decimal = Field(sa_column=Column(Numeric(15, 2), default=Decimal("0.00")))
    icms_picms: Decimal = Field(sa_column=Column(Numeric(7, 4), default=Decimal("0.0000")))
    icms_vicms: Decimal = Field(sa_column=Column(Numeric(15, 2), default=Decimal("0.00")))

    pis_cst: str = Field(default="07", max_length=2)
    pis_vbc: Decimal = Field(sa_column=Column(Numeric(15, 2), default=Decimal("0.00")))
    pis_ppis: Decimal = Field(sa_column=Column(Numeric(7, 4), default=Decimal("0.0000")))
    pis_vpis: Decimal = Field(sa_column=Column(Numeric(15, 2), default=Decimal("0.00")))

    cofins_cst: str = Field(default="07", max_length=2)
    cofins_vbc: Decimal = Field(sa_column=Column(Numeric(15, 2), default=Decimal("0.00")))
    cofins_pcofins: Decimal = Field(sa_column=Column(Numeric(7, 4), default=Decimal("0.0000")))
    cofins_vcofins: Decimal = Field(sa_column=Column(Numeric(15, 2), default=Decimal("0.00")))

    ibscbs_cst: str = Field(default="000", max_length=3)
    ibscbs_cclasstrib: str = Field(default="000001", max_length=6)
    ibscbs_pred: Decimal = Field(sa_column=Column(Numeric(7, 4), default=Decimal("0.0000")))
    ibscbs_vbc: Decimal = Field(sa_column=Column(Numeric(15, 2), default=Decimal("0.00")))
    ibs_pibsuf: Decimal = Field(sa_column=Column(Numeric(7, 4), default=Decimal("0.0000")))
    ibs_vibsuf: Decimal = Field(sa_column=Column(Numeric(15, 2), default=Decimal("0.00")))
    ibs_pibsmun: Decimal = Field(sa_column=Column(Numeric(7, 4), default=Decimal("0.0000")))
    ibs_vibsmun: Decimal = Field(sa_column=Column(Numeric(15, 2), default=Decimal("0.00")))
    ibs_vibs: Decimal = Field(sa_column=Column(Numeric(15, 2), default=Decimal("0.00")))
    cbs_pcbs: Decimal = Field(sa_column=Column(Numeric(7, 4), default=Decimal("0.0000")))
    cbs_vcbs: Decimal = Field(sa_column=Column(Numeric(15, 2), default=Decimal("0.00")))

class NfePagamento(SQLModel, table=True):
    __tablename__ = "nfe_pagamento"
    id: str = Field(default_factory=gerar_uuid, primary_key=True, max_length=36)
    nfe_id: str = Field(foreign_key="nfe.id", max_length=36)
    indpag: str = Field(default="0", max_length=1)
    tpag: str = Field(default="01", max_length=2)
    vpag: Decimal = Field(sa_column=Column(Numeric(15, 2)))
    vtroco: Decimal = Field(sa_column=Column(Numeric(15, 2), default=Decimal("0.00")))
    tpintegra: Optional[str] = Field(default=None, max_length=1)
    cnpj_credenciadora: Optional[str] = Field(default=None, max_length=14)
    tband: Optional[str] = Field(default=None, max_length=2)
    caut: Optional[str] = Field(default=None, max_length=20)
# =====================================================================
# 4. USUÁRIOS, CONTROLE DE TURNOS E MOVIMENTAÇÕES DE CAIXA
# =====================================================================

class Usuario(SQLModel, table=True):
    __tablename__ = "usuarios"

    id_usuario: Optional[int] = Field(default=None, primary_key=True)
    usua_nome: Optional[str] = Field(default=None, max_length=50, index=True)
    usua_cliente: Optional[int] = Field(default=None)
    usua_grupo_geral: Optional[str] = Field(default=None, max_length=20)
    usua_grupo_pdv: Optional[str] = Field(default=None, max_length=20)
    usua_senha: Optional[str] = Field(default=None, max_length=20)
    data_cadastro: Optional[NaiveDatetime] = Field(default_factory=lambda: agora_dt().replace(tzinfo=None))
    ult_gravacao: Optional[NaiveDatetime] = Field(default_factory=lambda: agora_dt().replace(tzinfo=None))
    lembrete: Optional[str] = Field(default=None, max_length=100)
    dias_validade: Optional[int] = Field(default=None)
    validade_senha: Optional[NaiveDatetime] = Field(default=None)
    usua_foto: Optional[bytes] = Field(default=None, sa_column=Column(LargeBinary))
    usua_obs: Optional[bytes] = Field(default=None, sa_column=Column(LargeBinary))
    situacao: Optional[str] = Field(default="A", max_length=1)
    usua_config1: Optional[bytes] = Field(default=None, sa_column=Column(LargeBinary))
    modelonfe: Optional[str] = Field(default="65", max_length=2)
    nivel: Optional[str] = Field(default="1", max_length=1)
    alterar_qtde: Optional[str] = Field(default="S", max_length=1)

class LoginInput(BaseModel):
    usua_nome: str
    grupo: str
    usua_senha: str

class Suprimento(SQLModel, table=True):
    __tablename__ = "suprimento"
    id: Optional[int] = Field(default=None, primary_key=True)
    terminal_id: str = Field(index=True)
    operador: str
    gerente_autorizador: Optional[str] = None
    data_suprimento: NaiveDatetime = Field(default_factory=agora_dt)
    valor: Decimal = Field(default=Decimal("0.00"), max_digits=12, decimal_places=2)
    sincronizado: int = Field(default=0, index=True)

class Sangria(SQLModel, table=True):
    __tablename__ = "sangria"
    id: Optional[int] = Field(default=None, primary_key=True)
    terminal_id: str = Field(index=True)
    operador: str
    gerente_autorizador: Optional[str] = None
    data_sangria: NaiveDatetime = Field(default_factory=agora_dt)
    valor: Decimal = Field(default=Decimal("0.00"), max_digits=12, decimal_places=2)
    sincronizado: int = Field(default=0, index=True)

class MovCaixaPayload(SQLModel):
    terminal_id: str
    operador: str
    gerente_autorizador: Optional[str] = None
    valor: Decimal

class Caixa(SQLModel, table=True):
    __tablename__ = "caixa"
    id: Optional[int] = Field(default=None, primary_key=True)
    pdv_id: Optional[int] = Field(default=1)
    numero_caixa: int = Field(index=True)
    usuario_id: Optional[int] = Field(default=None, index=True)
    data_abertura: NaiveDatetime = Field(default_factory=agora_dt)
    data_fechamento: Optional[NaiveDatetime] = Field(default=None)
    valor_abertura: Decimal = Field(sa_column=Column(Numeric(10, 2), default=Decimal("0.00")))
    valor_fechamento: Optional[Decimal] = Field(sa_column=Column(Numeric(10, 2), default=None))
    valor_sangria: Decimal = Field(sa_column=Column(Numeric(10, 2), default=Decimal("0.00")))
    valor_suprimento: Decimal = Field(sa_column=Column(Numeric(10, 2), default=Decimal("0.00")))
    diferenca: Optional[Decimal] = Field(sa_column=Column(Numeric(10, 2), default=None))
    status: str = Field(default="ABERTO", max_length=20)
    observacao: Optional[str] = Field(default=None, max_length=255)
    sincronizado: int = Field(default=0, index=True)

class AbrirCaixaInput(BaseModel):
    numero_caixa: int
    pdv_id: int = 1
    usuario_id: Optional[int] = None
    operador_nome: str = ""
    valor_abertura: Decimal = Decimal("0.00")

class FecharCaixaCegoInput(BaseModel):
    numero_caixa: int
    usuario_id: Optional[int] = None
    operador_nome: str = ""
    serie: Optional[str] = None
    valor_dinheiro: Decimal = Decimal("0.00")
    valor_fiado: Decimal = Decimal("0.00")
    valor_maquininha: Decimal = Decimal("0.00")
    valor_cheque: Decimal = Decimal("0.00")
    valor_pix: Decimal = Decimal("0.00")
    valor_outros: Decimal = Decimal("0.00")
    observacao_extra: Optional[str] = None

class CaixaAdminCreateInput(BaseModel):
    pdv_id: int = 1
    numero_caixa: int
    usuario_id: Optional[int] = None
    data_abertura: Optional[NaiveDatetime] = None
    data_fechamento: Optional[NaiveDatetime] = None
    valor_abertura: Decimal = Decimal("0.00")
    valor_fechamento: Optional[Decimal] = None
    valor_sangria: Decimal = Decimal("0.00")
    valor_suprimento: Decimal = Decimal("0.00")
    diferenca: Optional[Decimal] = None
    status: str = "ABERTO"
    observacao: Optional[str] = None

class CaixaAdminUpdateInput(BaseModel):
    pdv_id: Optional[int] = None
    numero_caixa: Optional[int] = None
    usuario_id: Optional[int] = None
    data_abertura: Optional[NaiveDatetime] = None
    data_fechamento: Optional[NaiveDatetime] = None
    valor_abertura: Optional[Decimal] = None
    valor_fechamento: Optional[Decimal] = None
    valor_sangria: Optional[Decimal] = None
    valor_suprimento: Optional[Decimal] = None
    diferenca: Optional[Decimal] = None
    status: Optional[str] = None
    observacao: Optional[str] = None

# =====================================================================
# 5. REFORMA TRIBUTÁRIA (2026–2033) & FINANCEIRO CADERNETA
# =====================================================================

class CronogramaTransicaoIbsCbs(SQLModel, table=True):
    __tablename__ = "cronograma_transicao_ibscbs"
    ano: int = Field(primary_key=True)
    descricao_fase: str = Field(max_length=100)
    p_ibs_uf_ref: Decimal = Field(sa_column=Column(Numeric(7, 4), default=Decimal("0.1000")))
    p_ibs_mun_ref: Decimal = Field(sa_column=Column(Numeric(7, 4), default=Decimal("0.0000")))
    p_cbs_ref: Decimal = Field(sa_column=Column(Numeric(7, 4), default=Decimal("0.9000")))
    perc_reducao_icms: Decimal = Field(sa_column=Column(Numeric(6, 2), default=Decimal("0.00")))
    extinguir_pis_cofins: int = Field(default=0)
    somar_ibscbs_vnf: int = Field(default=0)

class RecebimentoCaderneta(SQLModel, table=True):
    __tablename__ = "recebimento_caderneta"
    id: Optional[int] = Field(default=None, primary_key=True)
    destinatario_id: Optional[str] = Field(default=None, index=True)
    cliente_doc: str = Field(max_length=14, index=True)
    cliente_nome: str = Field(max_length=120)
    data_recebimento: NaiveDatetime = Field(default_factory=agora_dt)
    forma_pagamento: str = Field(default="01", max_length=2)
    valor_recebido: Decimal = Field(sa_column=Column(Numeric(12, 2), default=Decimal("0.00")))
    operador: str = Field(default="OPERADOR", max_length=60)
    terminal_id: str = Field(default="RETAGUARDA", max_length=30)
    observacao: Optional[str] = Field(default=None, max_length=255)
    sincronizado: int = Field(default=0, index=True)

class ClassificacaoTributariaSvrs(SQLModel, table=True):
    __tablename__ = "classificacao_tributaria_svrs"
    cclasstrib: str = Field(primary_key=True, max_length=6)
    descricao_oficial: str = Field(max_length=500)
    cst: str = Field(max_length=3, index=True)
    descricao_cst: str = Field(max_length=120)
    red_ibs: Decimal = Field(sa_column=Column(Numeric(7, 4), nullable=False, default=Decimal("0.0000")))
    red_cbs: Decimal = Field(sa_column=Column(Numeric(7, 4), nullable=False, default=Decimal("0.0000")))
    tipo_aliquota: str = Field(default="Padrão", max_length=40)
    usado_nfe: str = Field(default="Sim", max_length=10)
    base_legal: Optional[str] = Field(default=None, max_length=60)
    inicio_vigencia: Optional[str] = Field(default=None, max_length=15)
    fim_vigencia: Optional[str] = Field(default=None, max_length=15)

class ResponsavelTecnico(SQLModel, table=True):
    __tablename__ = "responsavel_tecnico"
    id: int = Field(primary_key=True, max_length=2)
    cnpj : str = Field(max_length=14)
    contato : str = Field(max_length=60)
    email : str = Field(max_length=60)
    fone : str = Field(max_length=14)
    idcsrt : str = Field(max_length=2)
    csrt : str = Field(max_length=36)

class Fornecedor(SQLModel, table=True):
    __tablename__ = "fornecedor"
    id: str = Field(default_factory=gerar_uuid, primary_key=True, max_length=36)
    cnpj_cpf: str = Field(unique=True, index=True, max_length=14)
    xnome: str = Field(max_length=60)
    xfant: Optional[str] = Field(default=None, max_length=60)
    ie: Optional[str] = Field(default=None, max_length=14)
    crt: Optional[str] = Field(default=None, max_length=1)
    xlgr: Optional[str] = Field(default=None, max_length=60)
    nro: Optional[str] = Field(default=None, max_length=60)
    xbairro: Optional[str] = Field(default=None, max_length=60)
    cmun: Optional[str] = Field(default=None, max_length=7)
    xmun: Optional[str] = Field(default=None, max_length=60)
    uf: Optional[str] = Field(default=None, max_length=2)
    cep: Optional[str] = Field(default=None, max_length=8)
    fone: Optional[str] = Field(default=None, max_length=14)
    sincronizado: int = Field(default=0, index=True)
    atualizado_em: str = Field(default_factory=agora_iso, max_length=25)

class ProdutoFornecedor(SQLModel, table=True):
    __tablename__ = "produto_fornecedor"
    __table_args__ = (UniqueConstraint("fornecedor_id", "cprod_fornecedor"),)

    id: str = Field(default_factory=gerar_uuid, primary_key=True, max_length=36)
    fornecedor_id: str = Field(foreign_key="fornecedor.id", index=True, max_length=36)
    produto_id: str = Field(foreign_key="produto.id", index=True, max_length=36)
    cprod_fornecedor: str = Field(max_length=60)
    cean_fornecedor: Optional[str] = Field(default=None, max_length=14)
    ucom_fornecedor: str = Field(default="UN", max_length=6)
    fator_conversao: Decimal = Field(sa_column=Column(Numeric(15, 4), default=Decimal("1.0000")))
    ultimo_custo_unit: Decimal = Field(sa_column=Column(Numeric(15, 6), default=Decimal("0.000000")))
    sincronizado: int = Field(default=0, index=True)
    atualizado_em: str = Field(default_factory=agora_iso, max_length=25)


class NfeEntrada(SQLModel, table=True):
    __tablename__ = "nfe_entrada"
    id: str = Field(default_factory=gerar_uuid, primary_key=True, max_length=36)
    fornecedor_id: str = Field(foreign_key="fornecedor.id", index=True, max_length=36)
    cnpj_destinatario: str = Field(max_length=14)
    ie_destinatario: Optional[str] = Field(default=None, max_length=14)

    chnfe: str = Field(unique=True, index=True, max_length=44)
    modelo: str = Field(default="55", max_length=2)
    serie: str = Field(max_length=3)
    nnf: int
    natop: str = Field(max_length=60)
    dhemi: str = Field(max_length=25)
    dhsaient: Optional[str] = Field(default=None, max_length=25)
    data_entrada_estoque: str = Field(default_factory=agora_iso, max_length=25)

    nprot: Optional[str] = Field(default=None, max_length=20)
    dhrecbto: Optional[str] = Field(default=None, max_length=25)
    manifestacao_status: Optional[str] = Field(default=None, max_length=30)
    manifestacao_protocolo: Optional[str] = Field(default=None, max_length=20)
    manifestacao_data: Optional[str] = Field(default=None, max_length=25)

    vbc: Decimal = Field(sa_column=Column(Numeric(15, 2), default=Decimal("0.00")))
    vicms: Decimal = Field(sa_column=Column(Numeric(15, 2), default=Decimal("0.00")))
    vbcst: Decimal = Field(sa_column=Column(Numeric(15, 2), default=Decimal("0.00")))
    vst: Decimal = Field(sa_column=Column(Numeric(15, 2), default=Decimal("0.00")))
    vprod: Decimal = Field(sa_column=Column(Numeric(15, 2), default=Decimal("0.00")))
    vfrete: Decimal = Field(sa_column=Column(Numeric(15, 2), default=Decimal("0.00")))
    vseg: Decimal = Field(sa_column=Column(Numeric(15, 2), default=Decimal("0.00")))
    vdesc: Decimal = Field(sa_column=Column(Numeric(15, 2), default=Decimal("0.00")))
    vipi: Decimal = Field(sa_column=Column(Numeric(15, 2), default=Decimal("0.00")))
    vpis: Decimal = Field(sa_column=Column(Numeric(15, 2), default=Decimal("0.00")))
    vcofins: Decimal = Field(sa_column=Column(Numeric(15, 2), default=Decimal("0.00")))
    voutro: Decimal = Field(sa_column=Column(Numeric(15, 2), default=Decimal("0.00")))
    vnf: Decimal = Field(sa_column=Column(Numeric(15, 2), default=Decimal("0.00")))

    vbcibscbs: Decimal = Field(sa_column=Column(Numeric(15, 2), default=Decimal("0.00")))
    vibs: Decimal = Field(sa_column=Column(Numeric(15, 2), default=Decimal("0.00")))
    vcbs: Decimal = Field(sa_column=Column(Numeric(15, 2), default=Decimal("0.00")))

    modfrete: str = Field(default="9", max_length=1)
    transp_cnpj_cpf: Optional[str] = Field(default=None, max_length=14)
    transp_xnome: Optional[str] = Field(default=None, max_length=60)
    transp_placa: Optional[str] = Field(default=None, max_length=10)
    vol_qvol: Optional[int] = Field(default=None)
    vol_esp: Optional[str] = Field(default=None, max_length=60)
    vol_pesol: Optional[Decimal] = Field(default=None, sa_column=Column(Numeric(15, 3)))
    vol_pesob: Optional[Decimal] = Field(default=None, sa_column=Column(Numeric(15, 3)))

    status_entrada: str = Field(default="LANCADA", max_length=20)
    usuario_lancamento: str = Field(default="RETAGUARDA", max_length=50)
    criado_em: str = Field(default_factory=agora_iso, max_length=25)
    xml_completo: str = Field(sa_column=Column(Text().with_variant(LONGTEXT, "mysql"), nullable=False))
    sincronizado: int = Field(default=0, index=True)


class NfeEntradaItem(SQLModel, table=True):
    __tablename__ = "nfe_entrada_item"
    id: str = Field(default_factory=gerar_uuid, primary_key=True, max_length=36)
    nfe_entrada_id: str = Field(foreign_key="nfe_entrada.id", index=True, max_length=36)
    produto_id: Optional[str] = Field(default=None, foreign_key="produto.id", max_length=36)

    nitem: int
    cprod_forn: str = Field(max_length=60)
    xprod_forn: str = Field(max_length=120)
    ncm: str = Field(max_length=8)
    cest: Optional[str] = Field(default=None, max_length=7)
    cfop_nota: str = Field(max_length=4)
    cean: Optional[str] = Field(default=None, max_length=14)
    ceantrib: Optional[str] = Field(default=None, max_length=14)

    ucom: str = Field(max_length=6)
    qcom: Decimal = Field(sa_column=Column(Numeric(15, 4)))
    vuncom: Decimal = Field(sa_column=Column(Numeric(15, 10)))
    vprod: Decimal = Field(sa_column=Column(Numeric(15, 2)))

    utrib: str = Field(max_length=6)
    qtrib: Decimal = Field(sa_column=Column(Numeric(15, 4)))
    vuntrib: Decimal = Field(sa_column=Column(Numeric(15, 10)))

    vfrete: Decimal = Field(sa_column=Column(Numeric(15, 2), default=Decimal("0.00")))
    vseg: Decimal = Field(sa_column=Column(Numeric(15, 2), default=Decimal("0.00")))
    vdesc: Decimal = Field(sa_column=Column(Numeric(15, 2), default=Decimal("0.00")))
    voutro: Decimal = Field(sa_column=Column(Numeric(15, 2), default=Decimal("0.00")))

    fator_conversao: Decimal = Field(sa_column=Column(Numeric(15, 4), default=Decimal("1.0000")))
    qtd_estoque_entrada: Decimal = Field(sa_column=Column(Numeric(15, 4)))
    custo_unitario_efetivo: Decimal = Field(sa_column=Column(Numeric(15, 6)))
    custo_medio_anterior: Decimal = Field(sa_column=Column(Numeric(15, 6), default=Decimal("0.000000")))
    custo_medio_novo: Decimal = Field(sa_column=Column(Numeric(15, 6), default=Decimal("0.000000")))

    icms_orig: str = Field(default="0", max_length=1)
    icms_cst: str = Field(default="00", max_length=3)
    icms_vbc: Decimal = Field(sa_column=Column(Numeric(15, 2), default=Decimal("0.00")))
    icms_picms: Decimal = Field(sa_column=Column(Numeric(7, 4), default=Decimal("0.0000")))
    icms_vicms: Decimal = Field(sa_column=Column(Numeric(15, 2), default=Decimal("0.00")))
    icms_vbcst: Decimal = Field(sa_column=Column(Numeric(15, 2), default=Decimal("0.00")))
    icms_vicmsst: Decimal = Field(sa_column=Column(Numeric(15, 2), default=Decimal("0.00")))
    icms_vbcstret: Decimal = Field(sa_column=Column(Numeric(15, 2), default=Decimal("0.00")))
    icms_vicmsstret: Decimal = Field(sa_column=Column(Numeric(15, 2), default=Decimal("0.00")))

    ipi_cst: Optional[str] = Field(default=None, max_length=2)
    ipi_vbc: Decimal = Field(sa_column=Column(Numeric(15, 2), default=Decimal("0.00")))
    ipi_pipi: Decimal = Field(sa_column=Column(Numeric(7, 4), default=Decimal("0.0000")))
    ipi_vipi: Decimal = Field(sa_column=Column(Numeric(15, 2), default=Decimal("0.00")))

    pis_cst: str = Field(default="01", max_length=2)
    pis_vbc: Decimal = Field(sa_column=Column(Numeric(15, 2), default=Decimal("0.00")))
    pis_ppis: Decimal = Field(sa_column=Column(Numeric(7, 4), default=Decimal("0.0000")))
    pis_vpis: Decimal = Field(sa_column=Column(Numeric(15, 2), default=Decimal("0.00")))

    cofins_cst: str = Field(default="01", max_length=2)
    cofins_vbc: Decimal = Field(sa_column=Column(Numeric(15, 2), default=Decimal("0.00")))
    cofins_pcofins: Decimal = Field(sa_column=Column(Numeric(7, 4), default=Decimal("0.0000")))
    cofins_vcofins: Decimal = Field(sa_column=Column(Numeric(15, 2), default=Decimal("0.00")))

    ibscbs_cst: Optional[str] = Field(default=None, max_length=3)
    ibscbs_cclasstrib: Optional[str] = Field(default=None, max_length=6)
    ibscbs_vbc: Decimal = Field(sa_column=Column(Numeric(15, 2), default=Decimal("0.00")))
    ibs_vibs: Decimal = Field(sa_column=Column(Numeric(15, 2), default=Decimal("0.00")))
    cbs_vcbs: Decimal = Field(sa_column=Column(Numeric(15, 2), default=Decimal("0.00")))


class NfeEntradaDuplicata(SQLModel, table=True):
    __tablename__ = "nfe_entrada_duplicata"
    id: str = Field(default_factory=gerar_uuid, primary_key=True, max_length=36)
    nfe_entrada_id: str = Field(foreign_key="nfe_entrada.id", index=True, max_length=36)
    ndup: str = Field(max_length=60)
    dvenc: str = Field(max_length=15)
    vdup: Decimal = Field(sa_column=Column(Numeric(15, 2)))
    pago: int = Field(default=0)

# =====================================================================
# 7. EVENTOS SEFAZ, INUTILIZAÇÃO E DUPLICATAS DE SAÍDA
# =====================================================================

class NfeEvento(SQLModel, table=True):
    __tablename__ = "nfe_evento"
    __table_args__ = (UniqueConstraint("chnfe", "tpevento", "nseqevento"),)

    id: str = Field(default_factory=gerar_uuid, primary_key=True, max_length=36)
    nfe_id: str = Field(foreign_key="nfe.id", index=True, max_length=36)
    status_sefaz: str = Field(default="PENDENTE", max_length=20)
    sincronizado: int = Field(default=0, index=True)
    id_evento: Optional[str] = Field(default=None, unique=True, max_length=54)
    corgao: str = Field(max_length=2)
    tpamb: str = Field(max_length=1)
    cnpj_cpf: str = Field(max_length=14)
    chnfe: str = Field(max_length=44)
    dhevento: str = Field(default_factory=agora_iso, max_length=25)
    tpevento: str = Field(max_length=6)
    nseqevento: int = Field(default=1)
    verevento: str = Field(default="1.00", max_length=4)
    descevento: str = Field(max_length=60)
    nprot_nfe: Optional[str] = Field(default=None, max_length=15)
    xjust: Optional[str] = Field(default=None, max_length=255)
    chnfe_ref: Optional[str] = Field(default=None, max_length=44)
    xcorrecao: Optional[str] = Field(default=None, sa_column=Column(Text))
    xconduso: Optional[str] = Field(default=None, sa_column=Column(Text))
    cstat: Optional[str] = Field(default=None, max_length=3)
    xmotivo: Optional[str] = Field(default=None, max_length=255)
    nprot_evento: Optional[str] = Field(default=None, max_length=15)
    dhregevento: Optional[str] = Field(default=None, max_length=25)
    xml_evento: Optional[str] = Field(default=None, sa_column=Column(Text))

class NfeInutilizacao(SQLModel, table=True):
    __tablename__ = "nfe_inutilizacao"
    id: str = Field(default_factory=gerar_uuid, primary_key=True, max_length=36)
    emitente_id: str = Field(foreign_key="emitente.id", index=True, max_length=36)
    modelo: str = Field(max_length=2)
    serie: str = Field(max_length=3)
    tpamb: str = Field(max_length=1)
    ano: str = Field(max_length=2)
    nnf_inicial: int
    nnf_final: int
    xjust: str = Field(max_length=255)
    cstat: Optional[str] = Field(default=None, max_length=3)
    xmotivo: Optional[str] = Field(default=None, max_length=255)
    nprot: Optional[str] = Field(default=None, max_length=15)
    dhrecbto: Optional[str] = Field(default=None, max_length=25)
    xml_inutilizacao: Optional[str] = Field(default=None, sa_column=Column(Text))
    sincronizado: int = Field(default=0, index=True)

class NfeDuplicata(SQLModel, table=True):
    __tablename__ = "nfe_duplicata"
    id: str = Field(default_factory=gerar_uuid, primary_key=True, max_length=36)
    nfe_id: str = Field(foreign_key="nfe.id", index=True, max_length=36)
    nfat: Optional[str] = Field(default=None, max_length=60)
    ndup: str = Field(max_length=60)
    dvenc: str = Field(max_length=10)
    vdup: Decimal = Field(sa_column=Column(Numeric(15, 2), nullable=False))

# =====================================================================
# 8. INVENTÁRIO DE ESTOQUE & CRÉDITO PRESUMIDO CBS (DECRETO 13.194/2026)
# =====================================================================

class InventarioFechamento(SQLModel, table=True):
    __tablename__ = "inventario_fechamento"

    id: str = Field(default_factory=gerar_uuid, primary_key=True, max_length=36)
    emitente_id: str = Field(foreign_key="emitente.id", index=True, max_length=36)
    data_inventario: str = Field(default="2026-12-31", index=True, max_length=10)
    descricao: str = Field(max_length=120)
    hipotese_legal: str = Field(default="1", max_length=2)  # 1=Cumulativo, 2=Monofasico/ST Lista, 3=Misto
    status: str = Field(default="ABERTO", max_length=25)  # ABERTO | FECHADO_DEFINITIVO
    responsavel_contagem: Optional[str] = Field(default=None, max_length=80)
    valor_estoque_total: Decimal = Field(sa_column=Column(Numeric(15, 2), nullable=False, default=Decimal("0.00")))
    valor_base_elegivel: Decimal = Field(sa_column=Column(Numeric(15, 2), nullable=False, default=Decimal("0.00")))
    valor_credito_cbs: Decimal = Field(sa_column=Column(Numeric(15, 2), nullable=False, default=Decimal("0.00")))
    parcela_mensal_12x: Decimal = Field(sa_column=Column(Numeric(15, 2), nullable=False, default=Decimal("0.00")))
    observacoes: Optional[str] = Field(default=None, sa_column=Column(Text))
    criado_em: str = Field(default_factory=agora_iso, max_length=25)
    fechado_em: Optional[str] = Field(default=None, max_length=25)
    sincronizado: int = Field(default=0, index=True)


class InventarioFechamentoItem(SQLModel, table=True):
    __tablename__ = "inventario_fechamento_item"

    id: str = Field(default_factory=gerar_uuid, primary_key=True, max_length=36)
    inventario_id: str = Field(foreign_key="inventario_fechamento.id", index=True, max_length=36)
    produto_id: str = Field(foreign_key="produto.id", index=True, max_length=36)
    cprod: str = Field(max_length=60)
    xprod: str = Field(max_length=120)
    ncm: str = Field(max_length=8)
    ucom: str = Field(max_length=6)
    icms_orig: str = Field(default="0", max_length=1)  # 0=Nacional | 1,2,6,7=Importado
    pis_cst_aquisicao: str = Field(default="01", max_length=2)
    qtd_sistema: Decimal = Field(sa_column=Column(Numeric(15, 4), nullable=False, default=Decimal("0.0000")))
    qtd_contada: Decimal = Field(sa_column=Column(Numeric(15, 4), nullable=False, default=Decimal("0.0000")))
    custo_unitario: Decimal = Field(sa_column=Column(Numeric(15, 6), nullable=False, default=Decimal("0.000000")))
    custo_total: Decimal = Field(sa_column=Column(Numeric(15, 2), nullable=False, default=Decimal("0.00")))
    elegivel_credito: int = Field(default=1)  # 1=Elegivel | 0=Excluido (Aliq Zero, Isento, Sem NF, Terceiros)
    motivo_exclusao: Optional[str] = Field(default=None, max_length=120)
    codigo_tabela_f150: str = Field(default="1", max_length=2)  # Tabela Campo 13 do F150 (1 a 8)
    aliquota_credito: Decimal = Field(sa_column=Column(Numeric(7, 4), nullable=False, default=Decimal("9.2500")))
    valor_credito_cbs: Decimal = Field(sa_column=Column(Numeric(15, 2), nullable=False, default=Decimal("0.00")))
    chaves_nfe_lastro: Optional[str] = Field(default=None, sa_column=Column(Text))  # Chaves 44 digitos das NF-es de compra
    numero_di_duimp: Optional[str] = Field(default=None, max_length=40)

class ParDigital(SQLModel, table=True):
    __tablename__ = "pardigital"

    id: Optional[int] = Field(default=None, primary_key=True)
    emitente_id: str = Field(foreign_key="emitente.id", index=True, max_length=36)
    senha_truststore: Optional[str] = Field(default=None, max_length=20)
    senha_token: Optional[str] = Field(default=None, max_length=20)
    senha_keystore: Optional[str] = Field(default=None, max_length=20)
    serie55: Optional[str] = Field(default=None, max_length=3)
    serie65: Optional[str] = Field(default=None, max_length=3)
    verproc: Optional[str] = Field(default=None, max_length=30)
    idtoken: Optional[str] = Field(default=None, max_length=6)
    csc: Optional[str] = Field(default=None, max_length=40)
    csc_prod: Optional[str] = Field(default=None, max_length=40)
    sincronizado: int = Field(default=0, index=True)

def _extrair_default_sql(col) -> str:
    """Extrai valores padrão literais seguros para ALTER TABLE no SQLite e MySQL."""
    if col.default is not None and col.default.is_scalar:
        val = col.default.arg
        if isinstance(val, bool):
            return f" DEFAULT {1 if val else 0}"
        if isinstance(val, (int, float)):
            return f" DEFAULT {val}"
        if isinstance(val, str):
            val_esc = val.replace("'", "''")
            return f" DEFAULT '{val_esc}'"
    return ""

def sincronizar_colunas_faltantes(target_engine, tabelas_oficiais: list) -> None:
    """
    Compara os modelos SQLModel com as tabelas físicas (SQLite ou MySQL)
    e executa ALTER TABLE ADD COLUMN automaticamente para colunas novas.
    """
    insp = inspect(target_engine)
    tabelas_db = set(insp.get_table_names())
    is_sqlite = target_engine.dialect.name == "sqlite"

    with target_engine.begin() as conn:
        for tabela in tabelas_oficiais:
            if tabela.name not in tabelas_db:
                continue

            colunas_existentes = {c["name"].lower() for c in insp.get_columns(tabela.name)}

            for col in tabela.columns:
                if col.name.lower() in colunas_existentes:
                    continue

                tipo_sql = col.type.compile(dialect=target_engine.dialect)
                default_sql = _extrair_default_sql(col)

                # SQLite não aceita NOT NULL sem DEFAULT literal no ALTER TABLE
                not_null_sql = ""
                if not col.nullable and default_sql:
                    not_null_sql = " NOT NULL"

                if is_sqlite:
                    sql = f'ALTER TABLE "{tabela.name}" ADD COLUMN "{col.name}" {tipo_sql}{not_null_sql}{default_sql}'
                else:
                    sql = f"ALTER TABLE `{tabela.name}` ADD COLUMN `{col.name}` {tipo_sql}{not_null_sql}{default_sql}"

                try:
                    conn.execute(text(sql))
                    print(f"[AUTO-MIGRATE] Coluna '{tabela.name}.{col.name}' adicionada com sucesso ({target_engine.dialect.name}).")
                except Exception as e:
                    print(f"[AUTO-MIGRATE AVISO] Falha ao adicionar '{tabela.name}.{col.name}': {e}")
