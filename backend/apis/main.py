import os
import signal
import threading
import time
import subprocess
import sys
import webbrowser
from contextlib import asynccontextmanager
from decimal import Decimal
from pathlib import Path
from typing import List, Optional
import uvicorn
from fastapi import Depends, FastAPI, HTTPException,APIRouter
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from sqlmodel import Session, select

from backend.apis.caixa.contingencia_worker import INTERVALO_SEGUNDOS, _processar_lote_contingencia, iniciar_worker_contingencia
from backend.apis.caixa.sync_service import baixar_atualizacoes_do_mysql
from backend.apis.caixa_routes import caixa_router
from backend.apis.fiscal_ncm_routes import fiscal_ncm_route
from backend.apis.importa_nfe_router import importa_nfe_router
from backend.apis.mysql.orm.database_unificado import get_session, inicializar_bancos
from backend.apis.produto_routes import produtos_router
from backend.apis.retaguarda.contas_pagar_router import router as contas_pagar
from backend.apis.retaguarda.cotacao_routes import router as cotacao_router
from backend.apis.retaguarda.danfe_a4_routes import router as danfe_a4_router
from backend.apis.retaguarda.entrada_nfe_ajustes_router import router as entrada_nfe_ajustes_router
from backend.apis.retaguarda.entrada_nfe_router import router as entrada_nfe_router
from backend.apis.retaguarda.implantacaoSistema.implantacao_router import router as implantacao_router
from backend.apis.retaguarda.inventario_cbs_router import router as inventario_cbs_router
from backend.apis.retaguarda.malha_routes import router as malha_router
from backend.apis.retaguarda.natureza_routes import router as natureza_router
from backend.apis.retaguarda.nfe_saida_routes import router as nfe_saida_router
from backend.apis.retaguarda.NfeNumeracao.numeracao_router import router as nfeNumeracao_router
from backend.apis.retaguarda.pacote_contador_routes import router as pacote_contador_router
from backend.apis.retaguarda.pardigital_router import router as pardigital_router
from backend.apis.retaguarda.precificacao.precificacao_router import precificacao_router
from backend.apis.retaguarda.radar_compras_routes import router as radar_router
from backend.apis.retaguarda.relatorio_notas_routes import router as relatorio_notas_router
from backend.apis.retaguarda.sped_fiscal_router import router as sped_fiscal_router
from backend.apis.usuario_crud_routes import usuarios_router
from backend.apis.usuario_routes import usuario_router
from backend.config.config import APP_ROOT, settings
from backend.models.model_unificado import Produto, agora_iso
from gerador.gerador_crud_routes import gerador_crud_router
from gerador.gerar_todos_model import gerador_router
from backend.apis.retaguarda.servico.ordem_servico_router import os_router
from backend.apis.emitente_routes import emitente_router
from backend.apis.retaguarda.destinatario.destinatario_routes import router as destinatario_router
def _loop_worker_contingencia() -> None:
    time.sleep(15)
    while True:
        try:
            # 1. Baixa novos produtos/preços que o gerente deu entrada na retaguarda
            baixar_atualizacoes_do_mysql()
            # 2. Transmite NFC-e pendentes em contingência (se houver)
            _processar_lote_contingencia()
        except Exception as e:
            print(f"[WORKER-SYNC] Erro no ciclo: {e}")
        time.sleep(INTERVALO_SEGUNDOS)  # Ex: 120s (2 minutos)

@asynccontextmanager
async def lifespan(app: FastAPI):
    inicializar_bancos()
    iniciar_worker_contingencia()
    yield


app = FastAPI(
    title="API Central do Gerente Fiscal - PDV Espelho XML 4.00 + IBS/CBS",
    version="4.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


class ItemMMySQL(BaseModel):
    id_produto: str
    nome_produto: str
    ncm: str
    preco_venda: Decimal
    estoque_atual: Decimal
    cean: Optional[str] = None

@app.post("/api/v1/sistema/encerrar-servidor", tags=["4. Suporte TI & Setup"])
def encerrar_servidor_pdv():
    def _desligar():
        time.sleep(0.8)
        os.kill(os.getpid(), signal.SIGTERM)
    threading.Thread(target=_desligar, daemon=True).start()
    return {"status": "OK", "mensagem": "Servidor encerrado com segurança."}
class ControleServidorInput(BaseModel):
    acao: str = "reiniciar"  # "encerrar" ou "reiniciar"

@app.post("/api/v1/sistema/controle-servidor", tags=["4. Suporte TI & Setup"])
def controlar_servidor_pdv(dados: ControleServidorInput):
    """Encerra ou reinicia o executável PDV_CPA_Server.exe de forma limpa."""
    acao = (dados.acao or "").strip().lower()
    if acao not in ("encerrar", "reiniciar"):
        raise HTTPException(status_code=400, detail="Ação inválida. Use 'encerrar' ou 'reiniciar'.")

    def _executar_acao():
        time.sleep(0.8)  # Aguarda o envio da resposta HTTP para o navegador
        if acao == "reiniciar":
            if getattr(sys, "frozen", False):
                # Reabre o próprio PDV_CPA_Server.exe sem janela de console
                creationflags = subprocess.DETACHED_PROCESS if os.name == "nt" else 0
                subprocess.Popen(
                    [sys.executable, *sys.argv[1:]],
                    cwd=str(APP_ROOT),
                    creationflags=creationflags,
                    close_fds=True,
                )
            else:
                # Em modo desenvolvimento (.py), relança o run_server.py
                subprocess.Popen([sys.executable, *sys.argv], close_fds=True)

        # Encerra o processo atual de forma limpa (consolida o SQLite -wal)
        os.kill(os.getpid(), signal.SIGTERM)

    threading.Thread(target=_executar_acao, daemon=True).start()

    msg = (
        "Servidor reiniciando! Aguarde 3 segundos e recarregue a página."
        if acao == "reiniciar"
        else "Servidor encerrado com segurança. Você já pode fechar esta aba."
    )
    return {"status": "OK", "acao": acao, "mensagem": msg}

@app.post("/api/v1/retaguarda/produtos/importar-lote", tags=["4. Suporte TI & Setup"])
def importar_lote_mysql_json(produtos: List[ItemMMySQL], session: Session = Depends(get_session)):
    contador = 0
    try:
        for p in produtos:
            ncm_limpo = p.ncm.replace(".", "").replace("/", "").strip() if p.ncm else "00000000"
            prod_existente = session.exec(select(Produto).where(Produto.cprod == p.id_produto)).first()
            if prod_existente:
                prod_existente.xprod = p.nome_produto[:120]
                prod_existente.ncm = ncm_limpo[:8]
                prod_existente.vuncom = p.preco_venda
                prod_existente.vuntrib = p.preco_venda
                prod_existente.estoque_atual = p.estoque_atual
                prod_existente.atualizado_em = agora_iso()
                session.add(prod_existente)
            else:
                session.add(Produto(
                    cprod=p.id_produto, cean=p.cean, xprod=p.nome_produto[:120],
                    ncm=ncm_limpo[:8], vuncom=p.preco_venda, vuntrib=p.preco_venda,
                    estoque_atual=p.estoque_atual,
                ))
            contador += 1
        session.commit()
    except Exception as e:
        session.rollback()
        raise HTTPException(status_code=400, detail=f"Erro ao processar lote: {e}")

    return {"status": "sucesso", "mensagem": f"{contador} produtos importados na tabela espelho XML."}


@app.get("/api/v1/produtos/buscar", tags=["1. Operação PDV"])
def buscar_produtos_pdv(q: str = "", session: Session = Depends(get_session)):
    try:
        termo = q.strip()
        stmt = select(Produto).where(Produto.vuncom > Decimal("0.00"))
        if termo:
            busca_like = f"%{termo}%"
            stmt = stmt.where(
                (Produto.xprod.ilike(busca_like)) |
                (Produto.cean.ilike(busca_like)) |
                (Produto.cprod.ilike(busca_like))
            )
        produtos = session.exec(stmt.order_by(Produto.xprod).limit(50)).all()
        return {"produtos": produtos}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# --- 1. OPERAÇÃO PDV & AUTENTICAÇÃO ---
app.include_router(usuario_router, tags=["1. Operação PDV"])
app.include_router(emitente_router, prefix="/api/v1/caixa", tags=["1. Operação PDV"])
app.include_router(caixa_router, tags=["1. Operação PDV"])
app.include_router(pardigital_router, prefix="/api/v1", tags=["1. Operação PDV"])
app.include_router(destinatario_router, prefix="/api/v1", tags=["1. Operacao PDV"])

# --- 2. GERENCIAL & SUPRIMENTOS ---
app.include_router(produtos_router, tags=["2. Gerencial & Suprimentos"])
app.include_router(entrada_nfe_router, prefix="/api/v1", tags=["2. Gerencial & Suprimentos"])
app.include_router(entrada_nfe_ajustes_router, prefix="/api/v1", tags=["2. Gerencial & Suprimentos"])
app.include_router(importa_nfe_router, tags=["2. Gerencial & Suprimentos"])
app.include_router(malha_router, tags=["2. Gerencial & Suprimentos"])
app.include_router(radar_router, tags=["2. Gerencial & Suprimentos"])
app.include_router(cotacao_router, tags=["2. Gerencial & Suprimentos"])
app.include_router(contas_pagar, prefix="/api/v1", tags=["2. Gerencial & Suprimentos"])
app.include_router(precificacao_router, tags=["2. Gerencial & Suprimentos"])
# --- 3. MÓDULO CONTÁBIL & FISCAL ---
app.include_router(nfe_saida_router, tags=["3. Contábil & Fiscal"])
app.include_router(relatorio_notas_router, tags=["3. Contábil & Fiscal"])
app.include_router(danfe_a4_router, tags=["3. Contábil & Fiscal"])
app.include_router(inventario_cbs_router, prefix="/api/v1", tags=["3. Contábil & Fiscal"])
app.include_router(pacote_contador_router, tags=["3. Contábil & Fiscal"])
app.include_router(natureza_router, tags=["3. Contábil & Fiscal"])
app.include_router(fiscal_ncm_route, tags=["3. Contábil & Fiscal"])
app.include_router(sped_fiscal_router, prefix="/api/v1", tags=["3. Contábil & Fiscal"])
#app.include_router(financeiro_router, prefix="/api/v1",tags=["3. Contábil & Fiscal"])
# --- 4. SUPORTE DE TI & IMPLANTAÇÃO ---
app.include_router(implantacao_router, prefix="/api/v1", tags=["4. Suporte TI & Setup"])
app.include_router(nfeNumeracao_router, tags=["4. Suporte TI & Setup"])
app.include_router(usuarios_router, tags=["4. Suporte TI & Setup"])
# --- 5. Serviços
app.include_router(os_router, tags=["2. Gerencial & Suprimentos"])

if getattr(settings, "DEBUG", False):
    app.include_router(gerador_router, tags=["4. Suporte TI & Setup (Dev)"])
    app.include_router(gerador_crud_router, tags=["4. Suporte TI & Setup (Dev)"])


def resolve_frontend_dir() -> Path | None:
    """Localiza a pasta 'frontend' tanto em desenvolvimento quanto empacotado no .exe."""
    candidatos = [
        APP_ROOT / "frontend",
        Path(getattr(sys, "_MEIPASS", APP_ROOT)) / "frontend",
    ]
    for pasta in candidatos:
        if pasta.is_dir():
            return pasta
    return None


caminho_frontend = resolve_frontend_dir()
if caminho_frontend:
    app.mount("/", StaticFiles(directory=str(caminho_frontend), html=True), name="frontend")


def abrir_navegador():
    host_url = (settings.SERVIDOR_LOCAL or "http://localhost").rstrip("/")
    webbrowser.open(f"{host_url}:{settings.PORTA_LOCAL}")


if __name__ == "__main__":
    uvicorn.run("backend.apis.main:app", host="0.0.0.0", port=settings.PORTA_LOCAL, reload=True)
