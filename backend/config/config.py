import sys
from decimal import Decimal
from pathlib import Path
from typing import Literal
from pydantic_settings import BaseSettings, SettingsConfigDict


def resolve_app_root() -> Path:
    """
    Descobre a pasta raiz da aplicação de forma agnóstica ao SO (Windows/Linux):
    - Se compilado (.exe ou binário Linux): pasta onde o executável está.
    - Se em desenvolvimento (.py): procura a pasta que contém o '.env' subindo a partir do arquivo.
    """
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent

    # Sobe os diretórios a partir deste arquivo até achar o .env na raiz do projeto
    current = Path(__file__).resolve().parent
    for parent in [current, *current.parents]:
        if (parent / ".env").exists():
            return parent

    return Path.cwd().resolve()


APP_ROOT = resolve_app_root()


class Settings(BaseSettings):
    # Ambiente e Modo de Banco
    DB_MODE: Literal["sqlite", "mysql", "hybrid"] = "hybrid"
    ENVIRONMENT: Literal["development", "production", "testing"] = "development"
    DEBUG: bool = False

    # Conexões de Banco (nomes exatos do .env)
    DATABASE_URL_MYSQL: str = ""
    SQLITE_SUBDIR: str = "database"
    SQLITE_PATH: str = ""
    DATABSE_LOCAL: str = "pdvcpa.db"

    # Certificado Digital (sem caminho fixo)
    CERTIFICADO_PASTA: str = "digital"
    CERTIFICADO_PFX: str = "certificado.pfx"
    CERTIFICADO_SENHA: str = ""

    # Configurações de Negócio e Fiscais (mantidas como Decimal para evitar erro com SQLAlchemy)
    TOTAL_CAIXAS_LOJA: int = 5
    ALIQUOTA_BASE_IBS: Decimal = Decimal("0.01")
    ALIQUOTA_BASE_CBS: Decimal = Decimal("0.09")
    MARGEM_LUCRO_PADRAO: Decimal = Decimal("1.20")
    # Servidor Local e Matriz (lidos do .env)
    SERVIDOR_LOCAL: str = "http://localhost"
    PORTA_LOCAL: int = 8000

    CNPJ_NOSSA_LOJA: str = ""
    SENHA_SUPORTE_INICIAL: str = "1234"
    SYNC_ENTRADAS_AUTO: bool = True

    # Parâmetros Operacionais do PDV / Cupom / TEF
    INFORMARCNPJCARTAO: str = "S"
    IMPRIMIRCUPOMNATELA: str = "S"
    TIPOINFOBALANCA: str = "V"
    DESLOCAMENTOIMPRNFCe: int = 0
    AUTORIZARNFe: str = "S"
    TITULOCUPOM: str = "Pedido"
    UTILIZARTEF: str = "S"
    tempoEsperaAssincrono: int = 5000
    fusoHorario: str = "-03:00"
    intervaloCaptura: int = 3
    FORCAR_CONTINGENCIA: bool = False
    ATIVAR_LEIAUTE_SN_2027: bool = False
    
    model_config = SettingsConfigDict(
        env_file=str(APP_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @classmethod
    def settings_customise_sources(
        cls, settings_cls, init_settings, env_settings, dotenv_settings, file_secret_settings
    ):
        # Garante que o .env da pasta do .exe tenha prioridade sobre variáveis do Windows/Linux
        return (init_settings, dotenv_settings, env_settings, file_secret_settings)

    @property
    def sqlite_file_path(self) -> Path:
        raw_path = (self.SQLITE_SUBDIR or self.SQLITE_PATH or "").strip()
        db_name = (self.DATABSE_LOCAL or "pdvcpa.db").strip()

        if not raw_path:
            return APP_ROOT / db_name

        target = Path(raw_path)
        if not target.is_absolute():
            target = APP_ROOT / target

        if target.suffix.lower() in (".db", ".sqlite", ".sqlite3") or target.is_file():
            target.parent.mkdir(parents=True, exist_ok=True)
            return target

        target.mkdir(parents=True, exist_ok=True)
        return target / db_name

    @property
    def sqlite_url(self) -> str:
        """Retorna a URI válida tanto no Windows quanto no Linux."""
        return f"sqlite:///{self.sqlite_file_path.as_posix()}"

    @property
    def certificado_path(self) -> Path:
        pfx_name = Path(self.CERTIFICADO_PFX.strip()).name
        pasta = (self.CERTIFICADO_PASTA or "digital").strip()
        root_pfx = APP_ROOT / pfx_name
        if root_pfx.exists():
            return root_pfx
        return APP_ROOT / pasta / pfx_name

settings = Settings()
