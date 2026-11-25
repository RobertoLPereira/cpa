from decimal import Decimal
from typing import List
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlmodel import Session, select

# Ajuste o import do get_session conforme o arquivo de conexão do seu projeto
from backend.apis.mysql.orm.database_unificado import get_session
from backend.models.model_unificado import  Produto, agora_iso,Fornecedor, NfeEntrada, NfeEntradaDuplicata, NfeEntradaItem
from backend.suporte.xml_entrada_parser import NfeXmlParser
from backend.service.entrada_estoque_service import EntradaEstoqueService
from backend.service.sync_entradas_service import SyncEntradasService

router = APIRouter(prefix="/retaguarda/estoque/entradas-nfe", tags=["Retaguarda - Entrada NF-e"])


@router.post("/importar-xml")
async def importar_xml_nfe(
    arquivos: List[UploadFile] = File(...),
    margem_lucro: Decimal = Form(Decimal("1.40")),
    usuario: str = Form("RETAGUARDA"),
    session: Session = Depends(get_session),
):
    """Recebe 1 ou mais arquivos XML de NF-e pela tela da Retaguarda e lança no estoque."""
    resultados = []
    service = EntradaEstoqueService(session=session, margem_lucro=margem_lucro, usuario=usuario)

    for arquivo in arquivos:
        try:
            conteudo_bytes = await arquivo.read()
            xml_str = conteudo_bytes.decode("utf-8-sig", errors="replace")
            dados_xml = NfeXmlParser.parse(xml_str)
            entrada = service.importar_nota(dados_xml)
            resultados.append({
                "arquivo": arquivo.filename,
                "status": "IMPORTADA",
                "entrada_id": entrada.id,
                "nnf": entrada.nnf,
                "chnfe": entrada.chnfe,
                "vnf": float(entrada.vnf),
            })
        except ValueError as e:
            session.rollback()
            resultados.append({"arquivo": arquivo.filename, "status": "IGNORADA", "motivo": str(e)})
        except Exception as e:
            session.rollback()
            resultados.append({"arquivo": arquivo.filename, "status": "ERRO", "motivo": str(e)})
    SyncEntradasService.disparar_sync_entradas(forcar=False)
    return {"total": len(arquivos), "resultados": resultados}


@router.get("")
def listar_entradas_nfe(limit: int = 50, offset: int = 0, session: Session = Depends(get_session)):
    """Lista as notas de compra lançadas para exibição no menu Retaguarda."""
    stmt = (
        select(NfeEntrada, Fornecedor.xnome, Fornecedor.cnpj_cpf)
        .join(Fornecedor, NfeEntrada.fornecedor_id == Fornecedor.id)
        .order_by(NfeEntrada.criado_em.desc())
        .offset(offset)
        .limit(limit)
    )
    rows = session.exec(stmt).all()
    return [
        {
            "id": ent.id,
            "nnf": ent.nnf,
            "serie": ent.serie,
            "chnfe": ent.chnfe,
            "fornecedor_nome": forn_nome,
            "fornecedor_cnpj": forn_cnpj,
            "dhemi": ent.dhemi,
            "data_entrada_estoque": ent.data_entrada_estoque,
            "vnf": float(ent.vnf),
            "status_entrada": ent.status_entrada,
        }
        for ent, forn_nome, forn_cnpj in rows
    ]


@router.get("/{entrada_id}")
def detalhar_entrada_nfe(entrada_id: str, session: Session = Depends(get_session)):
    """Retorna cabeçalho, fornecedor, itens convertidos e duplicatas de uma nota."""
    entrada = session.get(NfeEntrada, entrada_id)
    if not entrada:
        raise HTTPException(status_code=404, detail="Nota de entrada não encontrada.")

    fornecedor = session.get(Fornecedor, entrada.fornecedor_id)
    itens = session.exec(
        select(NfeEntradaItem)
        .where(NfeEntradaItem.nfe_entrada_id == entrada_id)
        .order_by(NfeEntradaItem.nitem.asc())
    ).all()
    duplicatas = session.exec(
        select(NfeEntradaDuplicata)
        .where(NfeEntradaDuplicata.nfe_entrada_id == entrada_id)
        .order_by(NfeEntradaDuplicata.ndup.asc())
    ).all()

    return {
        "nota": entrada.model_dump(exclude={"xml_completo"}),
        "fornecedor": fornecedor,
        "itens": itens,
        "duplicatas": duplicatas,
    }


@router.post("/{entrada_id}/cancelar")
def cancelar_entrada_nfe(entrada_id: str, session: Session = Depends(get_session)):
    """Estorna a entrada no estoque e marca a nota como CANCELADA."""
    entrada = session.get(NfeEntrada, entrada_id)
    if not entrada:
        raise HTTPException(status_code=404, detail="Nota de entrada não encontrada.")
    if entrada.status_entrada == "CANCELADA":
        raise HTTPException(status_code=400, detail="Esta nota já está cancelada.")

    itens = session.exec(select(NfeEntradaItem).where(NfeEntradaItem.nfe_entrada_id == entrada_id)).all()
    for item in itens:
        if item.produto_id:
            prod = session.get(Produto, item.produto_id)
            if prod:
                prod.estoque_atual = (prod.estoque_atual or Decimal("0")) - item.qtd_estoque_entrada
                prod.atualizado_em = agora_iso()

    entrada.status_entrada = "CANCELADA"
    entrada.sincronizado = 0
    session.commit()
    SyncEntradasService.disparar_sync_entradas(forcar=False)
    return {"mensagem": f"Entrada NF-e {entrada.nnf} cancelada e estoque estornado com sucesso."}