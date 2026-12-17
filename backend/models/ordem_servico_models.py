from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Optional
import uuid
from sqlalchemy import Column, Numeric, Text
from sqlmodel import Field, Session, SQLModel, select

from backend.models.model_unificado import Emitente

def _uuid() -> str:
    return str(uuid.uuid4())

def _agora_iso() -> str:
    fuso = timezone(timedelta(hours=-3))
    return datetime.now(fuso).strftime("%Y-%m-%dT%H:%M:%S%z")[:-2] + ":00"

class Servico(SQLModel, table=True):
    __tablename__ = "servico"
    __table_args__ = {"extend_existing": True}

    id: str = Field(default_factory=_uuid, primary_key=True, max_length=36)
    codigo: str = Field(unique=True, index=True, max_length=30)
    descricao: str = Field(max_length=160)
    item_lc116: str = Field(default="01.07", max_length=10)  # Ex: 01.07 Suporte técnico
    cnae: str = Field(default="6209100", max_length=10)
    valor_unitario: Decimal = Field(sa_column=Column(Numeric(15, 2), default=Decimal("0.00")))
    aliquota_iss: Decimal = Field(sa_column=Column(Numeric(7, 4), default=Decimal("2.0000")))
    iss_retido: int = Field(default=0)  # 0 = Não, 1 = Sim
    ibscbs_cst: str = Field(default="000", max_length=3)
    ibscbs_cclasstrib: str = Field(default="000001", max_length=6)
    ibscbs_pred: Decimal = Field(sa_column=Column(Numeric(7, 4), default=Decimal("0.0000")))
    ibs_pibsuf: Decimal = Field(sa_column=Column(Numeric(7, 4), default=Decimal("0.1000")))
    ibs_pibsmun: Decimal = Field(sa_column=Column(Numeric(7, 4), default=Decimal("0.0000")))
    cbs_pcbs: Decimal = Field(sa_column=Column(Numeric(7, 4), default=Decimal("0.9000")))
    ativo: int = Field(default=1)
    codigo_nbs: Optional[str] = Field(default=None, max_length=12)  # Ex: 120018100 (NBS Nacional)
    atualizado_em: str = Field(default_factory=_agora_iso, max_length=25)


class Nfse(SQLModel, table=True):
    __tablename__ = "nfse"
    __table_args__ = {"extend_existing": True}

    id: str = Field(default_factory=_uuid, primary_key=True, max_length=36)
    emitente_id: str = Field(foreign_key="emitente.id", max_length=36)
    destinatario_id: Optional[str] = Field(default=None, foreign_key="destinatario.id", max_length=36)
    status: str = Field(default="AUTORIZADA", max_length=20)  # PENDENTE | AUTORIZADA | CANCELADA
    tpamb: str = Field(default="2", max_length=1)

    numero_nfse: str = Field(index=True, max_length=30)
    codigo_verificacao: str = Field(max_length=40)
    dhemi: str = Field(default_factory=_agora_iso, max_length=25)
    competencia: str = Field(max_length=10)  # YYYY-MM-DD
    cmun_prestacao: str = Field(default="4205407", max_length=7)  # Florianópolis/SC
    xmun_prestacao: str = Field(default="Florianópolis", max_length=60)
    uf_prestacao: str = Field(default="SC", max_length=2)

    item_lc116: str = Field(max_length=10)
    cnae: str = Field(max_length=10)
    discriminacao: str = Field(sa_column=Column(Text))

    v_servicos: Decimal = Field(sa_column=Column(Numeric(15, 2), default=Decimal("0.00")))
    v_deducoes: Decimal = Field(sa_column=Column(Numeric(15, 2), default=Decimal("0.00")))
    v_bc_iss: Decimal = Field(sa_column=Column(Numeric(15, 2), default=Decimal("0.00")))
    aliq_iss: Decimal = Field(sa_column=Column(Numeric(7, 4), default=Decimal("0.0000")))
    v_iss: Decimal = Field(sa_column=Column(Numeric(15, 2), default=Decimal("0.00")))
    iss_retido: int = Field(default=0)
    v_liquido: Decimal = Field(sa_column=Column(Numeric(15, 2), default=Decimal("0.00")))

    v_bc_ibscbs: Decimal = Field(sa_column=Column(Numeric(15, 2), default=Decimal("0.00")))
    v_ibs: Decimal = Field(sa_column=Column(Numeric(15, 2), default=Decimal("0.00")))
    v_cbs: Decimal = Field(sa_column=Column(Numeric(15, 2), default=Decimal("0.00")))
    xml_nfse: Optional[str] = Field(default=None, sa_column=Column(Text))
class OrdemServico(SQLModel, table=True):
    __tablename__ = "ordem_servico"
    __table_args__ = {"extend_existing": True}

    id: str = Field(default_factory=_uuid, primary_key=True, max_length=36)
    numero_os: int = Field(index=True)
    status: str = Field(default="ORCAMENTO", index=True, max_length=20)  # ORCAMENTO | EM_EXECUCAO | CONCLUIDA | FATURADA | CANCELADA
    destinatario_id: Optional[str] = Field(default=None, foreign_key="destinatario.id", max_length=36)
    cliente_nome: str = Field(default="CONSUMIDOR FINAL", max_length=120)
    cliente_doc: Optional[str] = Field(default=None, max_length=14)

    equipamento: Optional[str] = Field(default=None, max_length=120)
    defeito_relatado: Optional[str] = Field(default=None, sa_column=Column(Text))
    laudo_tecnico: Optional[str] = Field(default=None, sa_column=Column(Text))

    total_pecas: Decimal = Field(sa_column=Column(Numeric(15, 2), default=Decimal("0.00")))
    total_servicos: Decimal = Field(sa_column=Column(Numeric(15, 2), default=Decimal("0.00")))
    desconto_total: Decimal = Field(sa_column=Column(Numeric(15, 2), default=Decimal("0.00")))
    total_geral: Decimal = Field(sa_column=Column(Numeric(15, 2), default=Decimal("0.00")))

    # Vínculos fiscais gerados na conclusão
    nfe_pecas_id: Optional[str] = Field(default=None, foreign_key="nfe.id", max_length=36)
    modelo_nota_pecas: Optional[str] = Field(default=None, max_length=2)  # "55" ou "65"
    nfse_id: Optional[str] = Field(default=None, foreign_key="nfse.id", max_length=36)

    criado_em: str = Field(default_factory=_agora_iso, max_length=25)
    atualizado_em: str = Field(default_factory=_agora_iso, max_length=25)

class OrdemServicoItem(SQLModel, table=True):
    __tablename__ = "ordem_servico_item"
    __table_args__ = {"extend_existing": True}

    id: str = Field(default_factory=_uuid, primary_key=True, max_length=36)
    os_id: str = Field(foreign_key="ordem_servico.id", index=True, max_length=36)
    tipo_item: str = Field(max_length=10)  # "PECA" ou "SERVICO"
    produto_id: Optional[str] = Field(default=None, foreign_key="produto.id", max_length=36)
    servico_id: Optional[str] = Field(default=None, foreign_key="servico.id", max_length=36)

    codigo: str = Field(max_length=60)
    descricao: str = Field(max_length=160)
    quantidade: Decimal = Field(sa_column=Column(Numeric(15, 4), default=Decimal("1.0000")))
    valor_unitario: Decimal = Field(sa_column=Column(Numeric(15, 4), default=Decimal("0.0000")))
    desconto: Decimal = Field(sa_column=Column(Numeric(15, 2), default=Decimal("0.00")))
    subtotal: Decimal = Field(sa_column=Column(Numeric(15, 2), default=Decimal("0.00")))

def seed_servicos_iniciais(session: Session) -> None:
    """Popula serviços padrão de exemplo se a tabela estiver vazia."""
    if session.exec(select(Servico)).first():
        return
    exemplos = [
        Servico(
            codigo="SRV-0107",
            descricao="Suporte técnico e manutenção preventiva em estação de trabalho",
            item_lc116="01.07",
            cnae="6209100",
            valor_unitario=Decimal("150.00"),
            aliquota_iss=Decimal("2.0000"),
            iss_retido=0,
        ),
        Servico(
            codigo="SRV-1401",
            descricao="Mão de obra especializada - instalação e substituição de peças",
            item_lc116="14.01",
            cnae="9511800",
            valor_unitario=Decimal("120.00"),
            aliquota_iss=Decimal("2.0000"),
            iss_retido=0,
        ),
    ]
    session.add_all(exemplos)
    session.commit()
    
class ParametroNfseMunicipio(SQLModel, table=True):
    __tablename__ = "parametro_nfse_municipio"
    __table_args__ = {"extend_existing": True}

    id: str = Field(default_factory=_uuid, primary_key=True, max_length=36)
    cmun: str = Field(unique=True, index=True, max_length=7)
    municipio: str = Field(max_length=60)
    uf: str = Field(max_length=2)
    provedor_nfse: str = Field(default="NACIONAL", max_length=25)  # NACIONAL | ABRASF | IPM | BETHA
    url_homologacao: Optional[str] = Field(default=None, max_length=255)
    url_producao: Optional[str] = Field(default=None, max_length=255)
    serie_rps: str = Field(default="1", max_length=5)
    ultimo_rps: int = Field(default=0)
    aliquota_iss_padrao: Decimal = Field(sa_column=Column(Numeric(7, 4), default=Decimal("2.0000")))
    reter_irrf_pct: Decimal = Field(sa_column=Column(Numeric(7, 4), default=Decimal("0.0000")))
    reter_csrf_pct: Decimal = Field(sa_column=Column(Numeric(7, 4), default=Decimal("0.0000")))
    ativo: int = Field(default=1)
    atualizado_em: str = Field(default_factory=_agora_iso, max_length=25)

def seed_parametro_nfse_inicial(session: Session) -> None:
    """Cria parâmetro inicial usando o município do Emitente cadastrado, se existir."""
    if session.exec(select(ParametroNfseMunicipio)).first():
        return
    
    emit = session.exec(select(Emitente)).first()
    if not emit or not emit.cmun:
        return
    param = ParametroNfseMunicipio(
        cmun=emit.cmun,
        municipio=emit.xmun,
        uf=emit.uf,
        provedor_nfse="NACIONAL",
        url_homologacao="https://nfse.gov.br",
        url_producao="https://nfse.gov.br",
        serie_rps="1",
        ultimo_rps=0,
        aliquota_iss_padrao=Decimal("2.0000"),
    )
    session.add(param)
    session.commit()

class EmitenteCnae(SQLModel, table=True):
    __tablename__ = "emitente_cnae"
    __table_args__ = {"extend_existing": True}

    id: str = Field(default_factory=_uuid, primary_key=True, max_length=36)
    emitente_id: str = Field(foreign_key="emitente.id", index=True, max_length=36)
    cnae: str = Field(index=True, max_length=7)
    descricao: str = Field(max_length=180)
    principal: int = Field(default=0)  # 1 = Principal | 0 = Secundário
    ativo: int = Field(default=1)
    atualizado_em: str = Field(default_factory=_agora_iso, max_length=25)

class CorrelacaoCnaeServico(SQLModel, table=True):
    __tablename__ = "correlacao_cnae_servico"
    __table_args__ = {"extend_existing": True}

    id: str = Field(default_factory=_uuid, primary_key=True, max_length=36)
    cnae: str = Field(index=True, max_length=7)
    descricao_cnae: str = Field(max_length=180)
    item_lc116: str = Field(max_length=10)       # Ex: 14.01.01
    codigo_nbs: Optional[str] = Field(default=None, max_length=12)  # Ex: 120018100
    ibscbs_cst: str = Field(default="000", max_length=3)
    ibscbs_cclasstrib: str = Field(default="000001", max_length=6)
    ibscbs_pred: Decimal = Field(sa_column=Column(Numeric(7, 4), default=Decimal("0.0000")))
    ativo: int = Field(default=1)
    atualizado_em: str = Field(default_factory=_agora_iso, max_length=25)

class CatalogoOficialLc116Nbs(SQLModel, table=True):
    __tablename__ = "catalogo_oficial_lc116_nbs"
    __table_args__ = {"extend_existing": True}

    id: str = Field(default_factory=_uuid, primary_key=True, max_length=36)
    item_lc116: str = Field(index=True, max_length=12)              # Ex: 14.01.01
    descricao_lc116: str = Field(max_length=255)
    codigo_nbs: str = Field(index=True, max_length=12)              # Ex: 120018100
    descricao_nbs: str = Field(max_length=255)
    ibscbs_cst: str = Field(default="000", max_length=3)
    ibscbs_cclasstrib: str = Field(default="000001", max_length=6)
    ibscbs_pred: Decimal = Field(sa_column=Column(Numeric(7, 4), default=Decimal("0.0000")))
    atualizado_em: str = Field(default_factory=_agora_iso, max_length=25)

def seed_correlacoes_cnae_iniciais(session: Session) -> None:
    """Popula correlações iniciais CNAE -> LC 116 + NBS se a tabela estiver vazia."""
    if session.exec(select(CorrelacaoCnaeServico)).first():
        return
    regras = [
        CorrelacaoCnaeServico(
            cnae="4322302",
            descricao_cnae="Instalação e manutenção de sistemas centrais de ar condicionado, ventilação e refrigeração",
            item_lc116="14.01.01",
            codigo_nbs="120018100",
        ),
        CorrelacaoCnaeServico(
            cnae="9521500",
            descricao_cnae="Reparação e manutenção de equipamentos eletroeletrônicos de uso pessoal e doméstico",
            item_lc116="14.01.01",
            codigo_nbs="120018100",
        ),
        CorrelacaoCnaeServico(
            cnae="4321500",
            descricao_cnae="Instalação e manutenção elétrica",
            item_lc116="07.02",
            codigo_nbs="101052100",
        ),
        CorrelacaoCnaeServico(
            cnae="4322301",
            descricao_cnae="Instalações hidráulicas, sanitárias e de gás",
            item_lc116="07.02",
            codigo_nbs="101052200",
        ),
        CorrelacaoCnaeServico(
            cnae="4330404",
            descricao_cnae="Serviços de pintura de edifícios em geral",
            item_lc116="07.02",
            codigo_nbs="101054100",
        ),
        CorrelacaoCnaeServico(
            cnae="4399103",
            descricao_cnae="Obras de alvenaria",
            item_lc116="07.02",
            codigo_nbs="101051100",
        ),
    ]
    session.add_all(regras)
    session.commit()
