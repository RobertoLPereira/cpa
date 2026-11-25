import os
import sys
from decimal import Decimal
from pathlib import Path
from typing import Literal
from pydantic_settings import BaseSettings, SettingsConfigDict

if getattr(sys, "frozen", False):
    ENV_PATH = Path(sys.executable).resolve().parent / ".env"
else:
    # Sobe de orm -> mysql -> apis -> backend -> D:\cpa\.env
    ENV_PATH = Path(__file__).resolve().parents[4] / ".env"


class Settings(BaseSettings):
    ENVIRONMENT: Literal["development", "production", "testing"] = "development"
    DEBUG: bool = False
    SQLITE_PATH: str = ""
    DATABASE_URL_MYSQL: str
    TOTAL_CAIXAS_LOJA: int = 5
    ALIQUOTA_BASE_IBS: Decimal = Decimal("0.01")
    ALIQUOTA_BASE_CBS: Decimal = Decimal("0.09")
    MARGEM_LUCRO_PADRAO: Decimal = Decimal("1.40")
    MATRIZ_API_URL: str = "https://matriz-sistema.com.br"
    CNPJ_NOSSA_LOJA: str = ""
    CERTIFICADO_PFX: str = r"D:\cpa\backend\certificado.pfx"
    CERTIFICADO_SENHA: str = ""
    SENHA_SUPORTE_INICIAL: str = "1234"
    SYNC_ENTRADAS_AUTO: bool = True

    model_config = SettingsConfigDict(
        env_file=str(ENV_PATH),
        env_file_encoding="utf-8",
        extra="ignore"
    )

    @classmethod
    def settings_customise_sources(
        cls, settings_cls, init_settings, env_settings, dotenv_settings, file_secret_settings
    ):
        # Coloca dotenv_settings (.env) ANTES de env_settings (Windows)
        return (init_settings, dotenv_settings, env_settings, file_secret_settings)

settings = Settings()
