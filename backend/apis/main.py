import os
from decimal import Decimal
from typing import List, Optional
import webbrowser
from fastapi import FastAPI, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from sqlmodel import Session, select
import uvicorn

from backend.apis.mysql.orm.database_unificado import get_session, inicializar_bancos
from backend.models.model_unificado import Produto, agora_iso
from backend.apis.usuario_routes import usuario_router
from backend.apis.caixa_routes import caixa_router
from gerador.gerar_todos_model import gerador_router
from gerador.gerador_crud_routes import gerador_crud_router
from backend.apis.produto_routes import produtos_router
from backend.apis.importa_nfe_router import importa_nfe_router
from backend.apis.usuario_crud_routes import usuarios_router

app = FastAPI(
    title="API Central do Gerente Fiscal - PDV Espelho XML 4.00 + IBS/CBS",
    version="4.0"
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

@app.post("/api/v1/retaguarda/produtos/importar-lote")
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
                    cprod=p.id_produto,
                    cean=p.cean,
                    xprod=p.nome_produto[:120],
                    ncm=ncm_limpo[:8],
                    vuncom=p.preco_venda,
                    vuntrib=p.preco_venda,
                    estoque_atual=p.estoque_atual
                ))
            contador += 1
        session.commit()
    except Exception as e:
        session.rollback()
        raise HTTPException(status_code=400, detail=f"Erro ao processar lote: {e}")

    return {"status": "sucesso", "mensagem": f"{contador} produtos importados na tabela espelho XML."}

@app.get("/api/v1/produtos/buscar")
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

app.include_router(usuario_router)
app.include_router(caixa_router)
app.include_router(gerador_router)
app.include_router(produtos_router)
app.include_router(importa_nfe_router)
app.include_router(gerador_crud_router)
app.include_router(usuarios_router)

caminho_frontend = os.path.join("frontend")
if os.path.exists(caminho_frontend):
    app.mount("/", StaticFiles(directory=caminho_frontend, html=True), name="frontend")

def abrir_navegador():
    webbrowser.open("http://localhost:8000")

if __name__ == "__main__":
    uvicorn.run("backend.apis.main:app", host="0.0.0.0", port=8000, reload=True)
