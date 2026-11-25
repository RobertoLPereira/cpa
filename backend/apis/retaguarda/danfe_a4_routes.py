from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session, text
from backend.apis.mysql.orm.database_unificado import get_session
router = APIRouter(prefix="/api/v1/danfe-a4", tags=["DANFE A4 (NF-e Mod. 55)"])

@router.get("/{nfe_id}")
def obter_dados_danfe_a4(nfe_id: str, session: Session = Depends(get_session)):
    """Retorna todos os dados fiscais estruturados para renderização do DANFE A4."""
    nfe_row = session.exec(text("SELECT * FROM nfe WHERE id = :id"), params={"id": nfe_id}).first()
    if not nfe_row:
        raise HTTPException(status_code=404, detail="NF-e não encontrada.")
    nfe = dict(nfe_row._mapping)

    emit_row = session.exec(
        text("SELECT * FROM emitente WHERE id = :id"),
        params={"id": nfe["emitente_id"]}
    ).first()
    emit = dict(emit_row._mapping) if emit_row else {}

    dest = {}
    if nfe.get("destinatario_id"):
        dest_row = session.exec(
            text("SELECT * FROM destinatario WHERE id = :id"),
            params={"id": nfe["destinatario_id"]}
        ).first()
        if dest_row:
            dest = dict(dest_row._mapping)

    itens_rows = session.exec(text("""
        SELECT i.nitem, i.cprod, i.cean, i.xprod, i.ncm, i.cfop, i.ucom,
               i.qcom, i.vuncom, i.vprod, COALESCE(i.vdesc, 0) AS vdesc,
               imp.icms_orig, imp.icms_cst, imp.icms_vbc, imp.icms_picms, imp.icms_vicms,
               imp.ibscbs_cst, imp.ibscbs_cclasstrib, imp.ibs_vibs, imp.cbs_vcbs
        FROM nfe_item i
        LEFT JOIN nfe_item_imposto imp ON imp.nfe_item_id = i.id
        WHERE i.nfe_id = :id
        ORDER BY i.nitem ASC
    """), params={"id": nfe_id}).all()

    dups_rows = session.exec(
        text("SELECT ndup, dvenc, vdup FROM nfe_duplicata WHERE nfe_id = :id ORDER BY ndup ASC"),
        params={"id": nfe_id}
    ).all()

    return {
        "nfe": nfe,
        "emitente": emit,
        "destinatario": dest,
        "itens": [dict(r._mapping) for r in itens_rows],
        "duplicatas": [dict(r._mapping) for r in dups_rows],
    }
