from typing import Any, Dict, List, Optional
from sqlalchemy import or_
from sqlmodel import Session, select

from backend.models.model_unificado import Destinatario, agora_iso


class DestinatarioService:
    def __init__(self, session: Session):
        self.session = session

    @staticmethod
    def _limpar_numeros(valor: Optional[str]) -> Optional[str]:
        if not valor:
            return None
        limpo = "".join(filter(str.isdigit, str(valor)))
        return limpo if limpo else None

    def listar(self, q: Optional[str] = None, limit: int = 100) -> List[Destinatario]:
        stmt = select(Destinatario).order_by(Destinatario.xnome)
        if q and q.strip():
            termo = f"%{q.strip()}%"
            termo_num = f"%{self._limpar_numeros(q) or q.strip()}%"
            stmt = stmt.where(
                or_(
                    Destinatario.xnome.ilike(termo),
                    Destinatario.cnpj_cpf.ilike(termo_num),
                    Destinatario.xmun.ilike(termo),
                )
            )
        return list(self.session.exec(stmt.limit(limit)).all())

    def buscar_por_id(self, dest_id: str) -> Destinatario:
        dest = self.session.get(Destinatario, dest_id)
        if not dest:
            raise ValueError("Destinatário não encontrado.")
        return dest

    def processar(self, payload: Dict[str, Any], dest_id: Optional[str] = None) -> Destinatario:
        doc = self._limpar_numeros(payload.get("cnpj_cpf"))
        if not doc or len(doc) not in (11, 14):
            raise ValueError("CPF deve ter 11 dígitos ou CNPJ 14 dígitos.")

        xnome = str(payload.get("xnome") or "").strip().upper()[:60]
        if not xnome:
            raise ValueError("Nome / Razão Social é obrigatório.")

        stmt_dup = select(Destinatario).where(Destinatario.cnpj_cpf == doc)
        if dest_id:
            stmt_dup = stmt_dup.where(Destinatario.id != dest_id)
        if self.session.exec(stmt_dup).first():
            raise ValueError("Já existe um destinatário cadastrado com este CPF/CNPJ.")

        dest = self.buscar_por_id(dest_id) if dest_id else Destinatario()
        indiedest = str(payload.get("indiedest") or "9").strip()[:1]

        dest.cnpj_cpf = doc
        dest.xnome = xnome
        dest.xlgr = str(payload.get("xlgr") or "").strip().upper()[:60] or None
        dest.nro = str(payload.get("nro") or "").strip().upper()[:60] or None
        dest.xbairro = str(payload.get("xbairro") or "").strip().upper()[:60] or None
        dest.cmun = self._limpar_numeros(payload.get("cmun"))
        dest.xmun = str(payload.get("xmun") or "").strip().upper()[:60] or None
        dest.uf = str(payload.get("uf") or "").strip().upper()[:2] or None
        dest.cep = self._limpar_numeros(payload.get("cep"))
        dest.cpais = self._limpar_numeros(payload.get("cpais")) or "1058"
        dest.xpais = str(payload.get("xpais") or "Brasil").strip()[:60]
        dest.fone = self._limpar_numeros(payload.get("fone"))
        dest.indiedest = indiedest
        dest.ie = self._limpar_numeros(payload.get("ie")) if indiedest == "1" else None
        dest.sincronizado = 0
        dest.atualizado_em = agora_iso()

        self.session.add(dest)
        self.session.commit()
        self.session.refresh(dest)
        return dest

    def excluir(self, dest_id: str) -> Dict[str, Any]:
        dest = self.buscar_por_id(dest_id)
        self.session.delete(dest)
        self.session.commit()
        return {"ok": True, "mensagem": "Destinatário excluído com sucesso."}
