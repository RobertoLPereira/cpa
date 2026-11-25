import os
import webbrowser
from decimal import Decimal
from typing import List, Optional
import uvicorn
from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from sqlmodel import Session, select

from backend.apis.caixa_routes import caixa_router
from backend.apis.fiscal_ncm_routes import fiscal_ncm_route
from backend.apis.importa_nfe_router import importa_nfe_router
from backend.apis.mysql.orm.config import settings
from backend.apis.mysql.orm.database_unificado import get_session, inicializar_bancos
from backend.apis.produto_routes import produtos_router
from backend.apis.retaguarda.NfeNumeracao.numeracao_router import router as nfeNumeracao_router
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
from backend.apis.retaguarda.pacote_contador_routes import router as pacote_contador_router
from backend.apis.retaguarda.radar_compras_routes import router as radar_router
from backend.apis.retaguarda.relatorio_notas_routes import router as relatorio_notas_router
from backend.apis.usuario_crud_routes import usuarios_router
from backend.apis.usuario_routes import usuario_router
from backend.models.model_unificado import Produto, agora_iso
from gerador.gerar_todos_model import gerador_router
from gerador.gerador_crud_routes import gerador_crud_router
from backend.apis.retaguarda.sped_fiscal_router import router as sped_fiscal_router

app = FastAPI(
    title="API Central do Gerente Fiscal - PDV Espelho XML 4.00 + IBS/CBS",
    version="4.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.on_event("startup")
def on_startup():
    inicializar_bancos()

class ItemMMySQL(BaseModel):
    id_produto: str
    nome_produto: str
    ncm: str
    preco_venda: Decimal
    estoque_atual: Decimal
    cean: Optional[str] = None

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
app.include_router(caixa_router, tags=["1. Operação PDV"])

# --- 2. GERENCIAL & SUPRIMENTOS ---
app.include_router(produtos_router, tags=["2. Gerencial & Suprimentos"])
app.include_router(entrada_nfe_router, prefix="/api/v1", tags=["2. Gerencial & Suprimentos"])
app.include_router(entrada_nfe_ajustes_router, prefix="/api/v1", tags=["2. Gerencial & Suprimentos"])
app.include_router(importa_nfe_router, tags=["2. Gerencial & Suprimentos"])
app.include_router(malha_router, tags=["2. Gerencial & Suprimentos"])
app.include_router(radar_router, tags=["2. Gerencial & Suprimentos"])
app.include_router(cotacao_router, tags=["2. Gerencial & Suprimentos"])
app.include_router(contas_pagar, prefix="/api/v1", tags=["2. Gerencial & Suprimentos"])

# --- 3. MÓDULO CONTÁBIL & FISCAL ---
app.include_router(nfe_saida_router, tags=["3. Contábil & Fiscal"])
app.include_router(relatorio_notas_router, tags=["3. Contábil & Fiscal"])
app.include_router(danfe_a4_router, tags=["3. Contábil & Fiscal"])
app.include_router(inventario_cbs_router, prefix="/api/v1", tags=["3. Contábil & Fiscal"])
app.include_router(pacote_contador_router, tags=["3. Contábil & Fiscal"])
app.include_router(natureza_router, tags=["3. Contábil & Fiscal"])
app.include_router(fiscal_ncm_route, tags=["3. Contábil & Fiscal"])
app.include_router(sped_fiscal_router, prefix="/api/v1", tags=["3. Contábil & Fiscal"])

# --- 4. SUPORTE DE TI & IMPLANTAÇÃO ---
app.include_router(implantacao_router, prefix="/api/v1", tags=["4. Suporte TI & Setup"])
app.include_router(nfeNumeracao_router, tags=["4. Suporte TI & Setup"])
app.include_router(usuarios_router, tags=["4. Suporte TI & Setup"])

if getattr(settings, "DEBUG", False):
    app.include_router(gerador_router, tags=["4. Suporte TI & Setup (Dev)"])
    app.include_router(gerador_crud_router, tags=["4. Suporte TI & Setup (Dev)"])

caminho_frontend = os.path.join("frontend")
if os.path.exists(caminho_frontend):
    app.mount("/", StaticFiles(directory=caminho_frontend, html=True), name="frontend")

def abrir_navegador():
    webbrowser.open("http://localhost:8000")

if __name__ == "__main__":
    uvicorn.run("backend.apis.main:app", host="0.0.0.0", port=8000, reload=True)
