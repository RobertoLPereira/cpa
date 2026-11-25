from fastapi import APIRouter

from backend.apis.caixa.vendas_routes import router as vendas_router
from backend.apis.caixa.turno_routes import router as turno_router
from backend.apis.caixa.notas_routes import router as notas_router
#from backend.apis.caixa.sync_service import sincronizar_contingencia_para_mysql  # noqa: F401

from backend.apis.retaguarda.cadastros_routes import router as ret_cadastros_router
from backend.apis.retaguarda.relatorios_routes import router as ret_relatorios_router
from backend.apis.retaguarda.financeiro_routes import router as ret_financeiro_router
from backend.apis.retaguarda.saneamento_routes import router as ret_saneamento_router

caixa_router = APIRouter(prefix="/api/v1/caixa", tags=["Frente de Caixa & Retaguarda"])

# Frente de Caixa (PDV)
caixa_router.include_router(vendas_router)
caixa_router.include_router(turno_router)
caixa_router.include_router(notas_router)

# Retaguarda (Cadastros, Relatórios, Financeiro e Saneamento Fiscal)
caixa_router.include_router(ret_cadastros_router)
caixa_router.include_router(ret_relatorios_router)
caixa_router.include_router(ret_financeiro_router)
caixa_router.include_router(ret_saneamento_router)
