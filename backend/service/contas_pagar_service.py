from datetime import datetime, timezone, timedelta
from typing import Any, Dict, List, Optional
from sqlmodel import Session, select

from backend.models.model_unificado import Fornecedor, NfeEntrada, NfeEntradaDuplicata

class ContasPagarService:
    def __init__(self, session: Session, usuario: str = "RETAGUARDA"):
        self.session = session
        self.usuario = usuario

    @staticmethod
    def _hoje_iso() -> str:
        return datetime.now(timezone(timedelta(hours=-3))).strftime("%Y-%m-%d")

    def listar(self, status: str = "TODOS", venc_inicio: Optional[str] = None, venc_fim: Optional[str] = None, limit: int = 200) -> List[Dict[str, Any]]:
        stmt = (
            select(NfeEntradaDuplicata, NfeEntrada.nnf, NfeEntrada.serie, Fornecedor.xnome, Fornecedor.cnpj_cpf)
            .join(NfeEntrada, NfeEntradaDuplicata.nfe_entrada_id == NfeEntrada.id)
            .join(Fornecedor, NfeEntrada.fornecedor_id == Fornecedor.id)
            .where(NfeEntrada.status_entrada != "CANCELADA")
        )

        if status == "ABERTAS":
            stmt = stmt.where(NfeEntradaDuplicata.pago == 0)
        elif status == "PAGAS":
            stmt = stmt.where(NfeEntradaDuplicata.pago == 1)

        if venc_inicio:
            stmt = stmt.where(NfeEntradaDuplicata.dvenc >= venc_inicio)
        if venc_fim:
            stmt = stmt.where(NfeEntradaDuplicata.dvenc <= venc_fim)

        rows = self.session.exec(stmt.order_by(NfeEntradaDuplicata.dvenc.asc()).limit(limit)).all()
        hoje = self._hoje_iso()

        return [
            {
                "id": dup.id,
                "nfe_entrada_id": dup.nfe_entrada_id,
                "nnf": nnf,
                "serie": serie,
                "fornecedor_nome": forn_nome,
                "fornecedor_cnpj": forn_cnpj,
                "ndup": dup.ndup,
                "dvenc": dup.dvenc,
                "vdup": float(dup.vdup or 0),
                "pago": dup.pago,
                "vencida": (dup.pago == 0 and (dup.dvenc or "") < hoje),
            }
            for dup, nnf, serie, forn_nome, forn_cnpj in rows
        ]

    def alternar_baixa(self, dup_id: str, pagar: bool) -> Dict[str, Any]:
        dup = self.session.get(NfeEntradaDuplicata, dup_id)
        if not dup:
            raise ValueError("Parcela/duplicata não encontrada.")

        dup.pago = 1 if pagar else 0
        entrada = self.session.get(NfeEntrada, dup.nfe_entrada_id)
        if entrada:
            entrada.sincronizado = 0

        self.session.commit()
        return {"mensagem": "Parcela baixada como PAGA." if pagar else "Baixa estornada (EM ABERTO).", "pago": dup.pago}
