import io
import csv
import zipfile
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlmodel import Session, text

from backend.apis.mysql.orm.database_unificado import get_session


router = APIRouter(prefix="/api/v1/pacote-contador", tags=["Pacote Fiscal Contador (LC 214/2025)"])

def _consultar_dados_mes(session: Session, ano_mes: str):
    prefixo_mes = f"{ano_mes.strip()}%"

    # 1. Saídas Autorizadas agrupadas por Modelo, Natureza, CFOP, CST, cClassTrib e Segregação DAS
    saidas_rows = session.exec(text("""
        SELECT 
            n.modelo,
            n.natop,
            i.cfop,
            COALESCE(imp.ibscbs_cst, '000') AS cst_ibscbs,
            COALESCE(imp.ibscbs_cclasstrib, '000001') AS cclasstrib,
            CASE 
                WHEN imp.icms_cst IN ('60', '500') OR i.cfop = '5405' THEN 'ICMS-ST'
                ELSE 'ICMS-NORMAL'
            END AS regime_icms,
            CASE WHEN COALESCE(p.ind_monofasico, 0) = 1 THEN 'MONOFASICO' ELSE 'TRIBUTADO' END AS regime_piscofins,
            COUNT(DISTINCT n.id) AS qtd_notas,
            SUM(i.qcom) AS qtd_itens,
            SUM(i.vprod) AS vprod_bruto,
            SUM(COALESCE(i.vdesc, 0)) AS vdesc_total,
            SUM(i.vprod - COALESCE(i.vdesc, 0)) AS valor_liquido_cobrado,
            SUM(COALESCE(imp.ibscbs_vbc, 0)) AS base_calculo_ibscbs,
            SUM(COALESCE(imp.ibs_vibs, 0)) AS total_ibs,
            SUM(COALESCE(imp.cbs_vcbs, 0)) AS total_cbs
        FROM nfe n
        JOIN nfe_item i ON i.nfe_id = n.id
        LEFT JOIN nfe_item_imposto imp ON imp.nfe_item_id = i.id
        LEFT JOIN produto p ON p.id = i.produto_id
        WHERE n.status_sefaz = 'AUTORIZADA'
          AND n.dhemi LIKE :mes
        GROUP BY n.modelo, n.natop, i.cfop, cst_ibscbs, cclasstrib, regime_icms, regime_piscofins
        ORDER BY n.modelo ASC, n.natop ASC, cst_ibscbs ASC
    """), params={"mes": prefixo_mes}).all()

    # 2. Entradas / Compras registradas na Malha (Rastreio de Créditos IBS/CBS)
    entradas_rows = session.exec(text("""
        SELECT 
            cnpj_fornecedor,
            MAX(nome_fornecedor) AS fornecedor,
            MAX(crt_fornecedor) AS crt,
            COUNT(DISTINCT chnfe) AS qtd_notas,
            SUM(qtd_compra * custo_bruto_unit) AS total_compras_bruto,
            SUM(qtd_compra * frete_despesas_unit) AS total_frete_desp,
            SUM(qtd_compra * v_ibs_unit) AS credito_ibs_rastreado,
            SUM(qtd_compra * v_cbs_unit) AS credito_cbs_rastreado
        FROM historico_compra_malha
        WHERE data_emissao LIKE :mes
        GROUP BY cnpj_fornecedor
        ORDER BY total_compras_bruto DESC
    """), params={"mes": prefixo_mes}).all()

    # 3. Notas Não Autorizadas / Quebras de Sequência no Mês
    pendencias_rows = session.exec(text("""
        SELECT modelo, serie, nnf, dhemi, natop, vnf, status_sefaz, cstat, xmotivo
        FROM nfe
        WHERE status_sefaz <> 'AUTORIZADA'
          AND dhemi LIKE :mes
        ORDER BY modelo ASC, nnf ASC
    """), params={"mes": prefixo_mes}).all()

    return {
        "saidas": [dict(r._mapping) for r in saidas_rows],
        "entradas": [dict(r._mapping) for r in entradas_rows],
        "pendencias": [dict(r._mapping) for r in pendencias_rows],
    }

@router.get("/resumo")
def obter_resumo_pacote_contador(ano_mes: str, session: Session = Depends(get_session)):
    if len(ano_mes.strip()) != 7 or "-" not in ano_mes:
        raise HTTPException(status_code=400, detail="Informe ano_mes no formato YYYY-MM (ex: 2026-12).")
    return _consultar_dados_mes(session, ano_mes)

def _gerar_csv_bytes(linhas: list) -> bytes:
    buf = io.StringIO()
    if linhas:
        writer = csv.DictWriter(buf, fieldnames=list(linhas[0].keys()), delimiter=";")
        writer.writeheader()
        writer.writerows(linhas)
    else:
        buf.write("Sem registros no periodo.\n")
    return ("\ufeff" + buf.getvalue()).encode("utf-8")

@router.get("/exportar-zip")
def exportar_zip_contador(ano_mes: str, session: Session = Depends(get_session)):
    if len(ano_mes.strip()) != 7 or "-" not in ano_mes:
        raise HTTPException(status_code=400, detail="Informe ano_mes no formato YYYY-MM.")

    dados = _consultar_dados_mes(session, ano_mes)
    xml_rows = session.exec(text("""
        SELECT modelo, chnfe, nnf, xml_completo
        FROM nfe
        WHERE status_sefaz = 'AUTORIZADA'
          AND dhemi LIKE :mes
          AND xml_completo IS NOT NULL
    """), params={"mes": f"{ano_mes.strip()}%"}).all()

    zip_buffer = io.BytesIO()
    mes_slug = ano_mes.replace("-", "_")

    with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(f"1_resumo_saidas_lc214_{mes_slug}.csv", _gerar_csv_bytes(dados["saidas"]))
        zf.writestr(f"2_resumo_entradas_creditos_{mes_slug}.csv", _gerar_csv_bytes(dados["entradas"]))
        zf.writestr(f"3_alertas_pendencias_quebras_{mes_slug}.csv", _gerar_csv_bytes(dados["pendencias"]))

        for r in xml_rows:
            m = dict(r._mapping)
            pasta = "XML_SAIDAS_NFCE_65" if str(m["modelo"]) == "65" else "XML_SAIDAS_NFE_55"
            nome_arq = f"{m['chnfe'] or ('NFe_' + str(m['nnf']))}.xml"
            zf.writestr(f"{pasta}/{nome_arq}", m["xml_completo"])

    zip_buffer.seek(0)
    return StreamingResponse(
        zip_buffer,
        media_type="application/zip",
        headers={"Content-Disposition": f"attachment; filename=pacote_contador_{mes_slug}.zip"}
    )
