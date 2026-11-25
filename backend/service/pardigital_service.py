from typing import Any, Dict, List, Optional
from sqlmodel import Session, select
from backend.models.model_unificado import Emitente, ParDigital, agora_iso


class PardigitalService:
    def __init__(self, session: Session, usuario: str = "RETAGUARDA"):
        self.session = session
        self.usuario = usuario

    def _serializar(self, par: ParDigital) -> Dict[str, Any]:
        return {
            "id": par.id,
            "emitente_id": par.emitente_id,
            "senha_truststore": par.senha_truststore or "",
            "senha_token": par.senha_token or "",
            "senha_keystore": par.senha_keystore or "",
            "serie55": par.serie55 or "1",
            "serie65": par.serie65 or "1",
            "verproc": par.verproc or "PDV_REFORMA_1.0",
            "idtoken": par.idtoken or "",
            "csc": par.csc or "",
            "csc_prod": par.csc_prod or "",
            "sincronizado": par.sincronizado,
        }

    def listar(self, limit: int = 100) -> List[Dict[str, Any]]:
        stmt = select(ParDigital).limit(limit)
        rows = self.session.exec(stmt).all()
        return [self._serializar(par) for par in rows]

    def buscar_por_id(self, par_id: int) -> Dict[str, Any]:
        par = self.session.get(ParDigital, par_id)
        if not par:
            raise ValueError(f"Parâmetro digital ID {par_id} não encontrado.")
        return self._serializar(par)

    def _resolver_emitente_id(self, emitente_id: Optional[str]) -> str:
        if emitente_id:
            emitente = self.session.get(Emitente, emitente_id)
            if not emitente:
                raise ValueError("Emitente informado não encontrado.")
            return emitente.id

        emitente = self.session.exec(select(Emitente)).first()
        if not emitente:
            raise ValueError("Nenhum emitente cadastrado. Cadastre os dados da empresa primeiro.")
        return emitente.id

    def processar(self, payload: Dict[str, Any], par_id: Optional[int] = None) -> Dict[str, Any]:
        target_id = par_id or payload.get("id")
        emitente_id = self._resolver_emitente_id(payload.get("emitente_id"))

        if target_id:
            par = self.session.get(ParDigital, int(target_id))
            if not par:
                raise ValueError(f"Parâmetro digital ID {target_id} não encontrado para edição.")
        else:
            par = self.session.exec(
                select(ParDigital).where(ParDigital.emitente_id == emitente_id)
            ).first()
            if not par:
                par = ParDigital(emitente_id=emitente_id)

        par.emitente_id = emitente_id
        par.senha_truststore = (payload.get("senha_truststore") or "").strip() or None
        par.senha_token = (payload.get("senha_token") or "").strip() or None
        par.senha_keystore = (payload.get("senha_keystore") or "").strip() or None
        par.serie55 = (payload.get("serie55") or "1").strip()
        par.serie65 = (payload.get("serie65") or "1").strip()
        par.verproc = (payload.get("verproc") or "PDV_REFORMA_1.0").strip()
        par.idtoken = (payload.get("idtoken") or "").strip() or None
        par.csc = (payload.get("csc") or "").strip() or None
        par.csc_prod = (payload.get("csc_prod") or "").strip() or None
        par.sincronizado = 0

        self.session.add(par)
        self.session.commit()
        self.session.refresh(par)

        return {
            "status": "OK",
            "mensagem": "Parâmetros digitais salvos com sucesso!",
            "atualizado_em": agora_iso(),
            "dados": self._serializar(par),
        }

    def excluir(self, par_id: int) -> Dict[str, Any]:
        par = self.session.get(ParDigital, par_id)
        if not par:
            raise ValueError(f"Parâmetro digital ID {par_id} não encontrado.")
        self.session.delete(par)
        self.session.commit()
        return {"status": "OK", "mensagem": f"Parâmetro digital #{par_id} excluído com sucesso."}

    def obter_credenciais_nfce(self, emitente_id: str, tpamb: str) -> Dict[str, str]:
        """Helper pronto para o emissor SEFAZ: retorna CSC correto para tpAmb ('1'=Prod, '2'=Homolog)."""
        par = self.session.exec(
            select(ParDigital).where(ParDigital.emitente_id == emitente_id)
        ).first()
        if not par:
            raise ValueError("Parâmetros digitais (CSC / Séries) não configurados para este emitente.")

        csc_ativo = par.csc_prod if str(tpamb) == "1" else par.csc
        if not par.idtoken or not csc_ativo:
            amb_nome = "Produção" if str(tpamb) == "1" else "Homologação"
            raise ValueError(f"CSC ou ID Token de {amb_nome} não preenchido nos Parâmetros Digitais.")

        return {
            "idtoken": par.idtoken.strip().zfill(6),
            "csc": csc_ativo.strip(),
            "serie55": (par.serie55 or "1").strip(),
            "serie65": (par.serie65 or "1").strip(),
            "verproc": (par.verproc or "PDV_REFORMA_1.0").strip(),
            "senha_keystore": par.senha_keystore or "",
        }
