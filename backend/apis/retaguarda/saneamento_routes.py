from decimal import Decimal
from typing import List, Optional
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from pydantic import BaseModel
from sqlmodel import Session, select

from backend.apis.caixa_service import classificar_ncm_lc214, obter_parametros_ano_reforma
from backend.apis.mysql.orm.database_unificado import get_session, mysql_online, engine_sqlite, engine_mysql
from backend.models.model_unificado import Emitente, Produto, agora_iso
from backend.suporte.validador_malha_sefaz import (
    ClassificacaoTributariaSvrs,
    garantir_tabela_svrs,
    importar_csv_oficial_svrs,
    validar_item_malha_sefaz,
)
from backend.suporte.xml_itens import sanitizar_gtin
from backend.suporte.compilador_fiscal_json import (
    classificar_produto_inteligente,
    buscar_ncm_por_descricao,
)

router = APIRouter()

NCMS_GENERICOS = {"00000000", "99999999", "11111111", "12345678"}


class NormalizarLoteInput(BaseModel):
    produto_ids: Optional[List[str]] = None
    corrigir_ncm_descricao: bool = True
    corrigir_gtin: bool = True
    corrigir_icms_cfop: bool = True
    corrigir_ibscbs: bool = True


def _diagnosticar_produto(prod: Produto, crt_loja: str, session: Session) -> dict:
    problemas = []
    sugestoes = {}

    # 1. NCM + Inferência Semântica via JSON Compilado (TIPI 2026 + MDS 966 + NESH)
    ncm_digs = "".join(filter(str.isdigit, str(prod.ncm or "")))
    ncm_invalido = len(ncm_digs) != 8 or ncm_digs in NCMS_GENERICOS
    ncm_bloqueante = False

    classif = None if ncm_invalido else classificar_produto_inteligente(ncm_digs, prod.xprod or "")

    if ncm_invalido or classif is None:
        candidatos = buscar_ncm_por_descricao(prod.xprod or "", limite=1)
        if candidatos:
            classif = candidatos[0]
            ncm_sug = classif["ncm"]
            problemas.append(
                f"NCM '{prod.ncm or 'VAZIO'}' ausente/inválido na TIPI 2026 → Sugestão: {ncm_sug} ({classif['descricao_curta']})"
            )
            sugestoes["ncm"] = ncm_sug
            ncm_digs = ncm_sug
            ncm_invalido = False
        elif ncm_invalido:
            problemas.append("NCM inválido ou genérico (não identificado pela descrição — exige revisão manual)")
            ncm_bloqueante = True

    # 2. GTIN / cEAN
    cean_atual = str(prod.cean or "").strip()
    cean_sugerido = sanitizar_gtin(cean_atual)
    if cean_atual != cean_sugerido:
        problemas.append(f"cEAN inválido ('{cean_atual}' -> '{cean_sugerido}')")
        sugestoes["cean"] = cean_sugerido

    # 3. ICMS e CFOP
    cst_atual = str(prod.icms_cst or "").strip()
    cfop_atual = str(prod.cfop_padrao or "").strip()

    if crt_loja == "1":
        if cst_atual in ("60", "500") or cfop_atual == "5405":
            cst_sug, cfop_sug = "500", "5405"
        else:
            cst_sug = cst_atual if cst_atual in ("102", "103", "300", "400") else "102"
            cfop_sug = "5102"
    else:
        if cst_atual in ("60", "500") or cfop_atual == "5405":
            cst_sug, cfop_sug = "60", "5405"
        else:
            cst_sug = cst_atual if cst_atual in ("00", "20", "40", "41") else "00"
            cfop_sug = "5102"

    if cst_atual != cst_sug:
        problemas.append(f"CST/CSOSN incompatível com CRT {crt_loja} ('{cst_atual}' -> '{cst_sug}')")
        sugestoes["icms_cst"] = cst_sug
    if cfop_atual != cfop_sug:
        problemas.append(f"CFOP padrão divergente ('{cfop_atual}' -> '{cfop_sug}')")
        sugestoes["cfop_padrao"] = cfop_sug
    # 4. Reforma Tributária 2026+ (LC 214/2025 + Malha Fina SVRS IT 2025.002 + IBPT)
    if not ncm_invalido:
        reg_ano = obter_parametros_ano_reforma(session)
        cst_ibs_sug = "000"
        cclass_sug = "000001"
        pred_sug = Decimal("0.00")
        anexo_nome = "Tributação Integral"
        mono_sug = 0

        if classif:
            lc = classif["lc214"]
            cst_ibs_sug = str(lc["cst"]).zfill(3)
            cclass_sug = str(lc["cClassTrib"]).zfill(6)
            pred_sug = Decimal(str(lc["pRedAliq"])).quantize(Decimal("0.01"))
            anexo_nome = lc.get("anexo") or "LC 214/2025"
            mono_sug = int(lc.get("indMonofasico") or 0)

            ibpt_fed_sug = Decimal(str(classif["ibpt_fed"]))
            ibpt_est_sug = Decimal(str(classif["ibpt_est"]))
            if Decimal(str(getattr(prod, "ibpt_fed", 0) or 0)) != ibpt_fed_sug or Decimal(str(getattr(prod, "ibpt_est", 0) or 0)) != ibpt_est_sug:
                sugestoes["ibpt_fed"] = ibpt_fed_sug
                sugestoes["ibpt_est"] = ibpt_est_sug
        else:
            enq = classificar_ncm_lc214(session, ncm_digs)
            cst_ibs_sug = str(enq["cst"]).zfill(3)
            cclass_sug = str(enq["cclasstrib"]).zfill(6)
            pred_sug = Decimal(str(enq["pred"])).quantize(Decimal("0.01"))
            anexo_nome = enq.get("anexo") or "LC 214/2025"

        cst_ibs_atual = str(getattr(prod, "ibscbs_cst", "") or "").zfill(3) if getattr(prod, "ibscbs_cst", None) else ""
        cclass_atual = str(getattr(prod, "ibscbs_cclasstrib", "") or "").zfill(6) if getattr(prod, "ibscbs_cclasstrib", None) else ""
        pred_atual = Decimal(str(getattr(prod, "ibscbs_pred", 0) or 0)).quantize(Decimal("0.01"))

        if classif and classif.get("alerta_condicional") and cst_ibs_atual != cst_ibs_sug:
            problemas.append(classif["alerta_condicional"])

        malha = validar_item_malha_sefaz(
            session=session,
            ncm=ncm_digs,
            ibscbs_cst=cst_ibs_atual or cst_ibs_sug,
            ibscbs_cclasstrib=cclass_atual or cclass_sug,
            ibscbs_pred=pred_atual,
            crt_emitente=crt_loja,
        )

        if not malha["valido"] or cst_ibs_atual != cst_ibs_sug or cclass_atual != cclass_sug or pred_atual != pred_sug or "ncm" in sugestoes:
            for err_malha in malha["erros"]:
                problemas.append(err_malha)
            if not malha["erros"]:
                problemas.append(f"Enquadramento IBS/CBS ({anexo_nome} • CST {cst_ibs_sug} / {cclass_sug} • Red. {pred_sug}%)")

            sugestoes["ibscbs_cst"] = cst_ibs_sug
            sugestoes["ibscbs_cclasstrib"] = cclass_sug
            sugestoes["ibscbs_pred"] = pred_sug
            sugestoes["ibs_pibsuf"] = Decimal("0") if mono_sug else reg_ano.p_ibs_uf_ref
            sugestoes["cbs_pcbs"] = Decimal("0") if mono_sug else reg_ano.p_cbs_ref
            sugestoes["ind_monofasico"] = mono_sug

    return {
        "id": prod.id,
        "cprod": prod.cprod,
        "xprod": prod.xprod,
        "ncm": prod.ncm or "",
        "cean": cean_atual,
        "icms_cst": cst_atual,
        "cfop": cfop_atual,
        "ibscbs_cst": getattr(prod, "ibscbs_cst", None) or "-",
        "ibscbs_cclasstrib": getattr(prod, "ibscbs_cclasstrib", None) or "-",
        "ncm_bloqueante": ncm_bloqueante,
        "problemas": problemas,
        "sugestoes": sugestoes,
    }
@router.get("/retaguarda/saneamento/auditar")
def auditar_cadastro_produtos(session: Session = Depends(get_session)):
    emit = session.exec(select(Emitente)).first()
    crt_loja = str(emit.crt) if emit else "1"

    produtos = session.exec(select(Produto).order_by(Produto.xprod.asc())).all()
    pendencias = []
    qtd_ncm_invalido = 0
    qtd_corrigiveis_auto = 0

    for p in produtos:
        diag = _diagnosticar_produto(p, crt_loja, session)
        if diag["problemas"]:
            pendencias.append(diag)
            if diag["ncm_bloqueante"]:
                qtd_ncm_invalido += 1
            if diag["sugestoes"]:
                qtd_corrigiveis_auto += 1

    return {
        "crt_loja": crt_loja,
        "total_produtos": len(produtos),
        "total_com_pendencias": len(pendencias),
        "qtd_ncm_invalido": qtd_ncm_invalido,
        "qtd_corrigiveis_auto": qtd_corrigiveis_auto,
        "itens": pendencias,
    }


@router.post("/retaguarda/saneamento/normalizar-lote")
def normalizar_produtos_em_lote(dados: NormalizarLoteInput, session: Session = Depends(get_session)):
    emit = session.exec(select(Emitente)).first()
    crt_loja = str(emit.crt) if emit else "1"

    stmt = select(Produto)
    if dados.produto_ids:
        stmt = stmt.where(Produto.id.in_(dados.produto_ids))
    produtos = session.exec(stmt).all()

    atualizados = []
    for p in produtos:
        diag = _diagnosticar_produto(p, crt_loja, session)
        sug = diag["sugestoes"]
        if not sug:
            continue

        alterou = False
        if dados.corrigir_ncm_descricao and "ncm" in sug:
            p.ncm = sug["ncm"]
            alterou = True
        if dados.corrigir_gtin and "cean" in sug:
            p.cean = sug["cean"]
            alterou = True
        if dados.corrigir_icms_cfop:
            if "icms_cst" in sug:
                p.icms_cst = sug["icms_cst"]
                alterou = True
            if "cfop_padrao" in sug:
                p.cfop_padrao = sug["cfop_padrao"]
                alterou = True
        if dados.corrigir_ibscbs:
            if "ibscbs_cst" in sug:
                p.ibscbs_cst = sug["ibscbs_cst"]
                p.ibscbs_cclasstrib = sug["ibscbs_cclasstrib"]
                p.ibscbs_pred = sug["ibscbs_pred"]
                p.ibs_pibsuf = sug["ibs_pibsuf"]
                p.cbs_pcbs = sug["cbs_pcbs"]
                p.ind_monofasico = sug.get("ind_monofasico", p.ind_monofasico)
                alterou = True
            if "ibpt_fed" in sug:
                p.ibpt_fed = sug["ibpt_fed"]
                p.ibpt_est = sug["ibpt_est"]
                alterou = True

        if alterou:
            p.atualizado_em = agora_iso()
            session.add(p)
            atualizados.append(p.id)

    session.commit()

    if atualizados:
        campos_sync = (
            "ncm", "cean", "icms_cst", "cfop_padrao",
            "ibscbs_cst", "ibscbs_cclasstrib", "ibscbs_pred",
            "ibs_pibsuf", "cbs_pcbs", "ind_monofasico",
            "ibpt_fed", "ibpt_est", "atualizado_em",
        )
        for eng in (engine_sqlite, engine_mysql):
            try:
                if eng is engine_mysql and not mysql_online():
                    continue
                with Session(eng) as s_sync:
                    for pid in atualizados:
                        p_orig = session.get(Produto, pid)
                        p_dest = s_sync.get(Produto, pid)
                        if p_orig and p_dest:
                            for campo in campos_sync:
                                setattr(p_dest, campo, getattr(p_orig, campo))
                            s_sync.add(p_dest)
                    s_sync.commit()
            except Exception as e:
                print(f"[Sync Saneamento] Aviso: {e}")

    return {
        "mensagem": f"Saneamento concluído! {len(atualizados)} produto(s) normalizado(s) automaticamente.",
        "total_atualizado": len(atualizados),
    }


@router.get("/retaguarda/saneamento/tabela-svrs")
def listar_tabela_svrs(q: str = "", session: Session = Depends(get_session)):
    garantir_tabela_svrs(session)
    stmt = select(ClassificacaoTributariaSvrs)
    if q.strip():
        termo = f"%{q.strip()}%"
        stmt = stmt.where(
            (ClassificacaoTributariaSvrs.cclasstrib.ilike(termo))
            | (ClassificacaoTributariaSvrs.descricao_oficial.ilike(termo))
            | (ClassificacaoTributariaSvrs.cst.ilike(termo))
        )
    registros = session.exec(stmt.order_by(ClassificacaoTributariaSvrs.cclasstrib.asc())).all()
    return {"total": len(registros), "registros": registros}


@router.post("/retaguarda/saneamento/importar-csv-svrs")
async def upload_csv_oficial_svrs(
    arquivo: UploadFile = File(...),
    session: Session = Depends(get_session),
):
    if not arquivo.filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Envie um arquivo .csv oficial da SVRS / Conformidade Fácil.")

    raw = await arquivo.read()
    try:
        conteudo = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        conteudo = raw.decode("latin-1")

    if "cClassTrib" not in conteudo or ";" not in conteudo:
        raise HTTPException(
            status_code=400,
            detail="Formato inválido. Certifique-se de enviar o CSV separado por ponto e vírgula (;) contendo a coluna 'cClassTrib'.",
        )

    total_importado = importar_csv_oficial_svrs(conteudo, session)

    for eng in (engine_sqlite, engine_mysql):
        try:
            if eng is engine_mysql and not mysql_online():
                continue
            with Session(eng) as s_sync:
                importar_csv_oficial_svrs(conteudo, s_sync)
        except Exception as e:
            print(f"[Sync Tabela SVRS] Aviso: {e}")

    return {
        "mensagem": f"Tabela Oficial SVRS importada com sucesso! {total_importado} classificações tributárias (cClassTrib) atualizadas.",
        "total_importado": total_importado,
    }
