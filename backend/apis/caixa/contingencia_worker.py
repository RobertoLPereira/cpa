import os
import threading
import time
from sqlalchemy import text
from sqlmodel import Session

from backend.apis.caixa.sync_service import sincronizar_contingencia_para_mysql
from backend.apis.mysql.orm.database_unificado import engine_sqlite
from backend.config.config import settings
from backend.suporte.transmissor_sefaz import transmitir_nfe_sefaz

_worker_iniciado = False
# Converte ms do .env para segundos (com mínimo de 30s para não sobrecarregar a SEFAZ)
INTERVALO_SEGUNDOS = max(30, int(getattr(settings, "tempoEsperaAssincrono", 180000)) // 1000)

def _processar_lote_contingencia() -> int:
    # Se a flag de teste estiver ativa no .env, mantém as notas em CONTINGENCIA sem transmitir
    if getattr(settings, "FORCAR_CONTINGENCIA", False):
        return 0
    """
    Busca NFC-e pendentes em CONTINGENCIA no SQLite local e tenta transmitir para a SEFAZ.
    Retorna a quantidade de notas autorizadas nesta rodada.
    """
    caminho_pfx = str(settings.certificado_path)
    if not os.path.exists(caminho_pfx):
        return 0

    senha_pfx = (settings.CERTIFICADO_SENHA or os.getenv("CERTIFICADO_SENHA", "")).strip()
    autorizadas = 0

    with Session(engine_sqlite) as session:
        # Busca até 20 notas mais antigas em contingência (prioriza as que estão mais perto do prazo de 24h)
        pendentes = session.exec(
            text("""
                SELECT id, nnf, serie, cuf, modelo, tpamb, xml_completo
                FROM nfe
                WHERE UPPER(status_sefaz) = 'CONTINGENCIA'
                  AND modelo = '65'
                  AND xml_completo IS NOT NULL
                  AND xml_completo != ''
                ORDER BY dhemi ASC
                LIMIT 20
            """)
        ).all()

        if not pendentes:
            return 0

        # Busca senha_keystore na pardigital caso não esteja no .env
        if not senha_pfx:
            row_par = session.exec(text("SELECT senha_keystore FROM pardigital LIMIT 1")).first()
            if row_par and getattr(row_par, "senha_keystore", None):
                senha_pfx = str(row_par.senha_keystore).strip()

        for nota in pendentes:
            try:
                res = transmitir_nfe_sefaz(
                    nota.xml_completo,
                    str(nota.cuf or "42"),
                    str(nota.modelo),
                    str(nota.tpamb),
                    caminho_pfx,
                    senha_pfx,
                )
                # Se falhou por falta de internet/rede, interrompe o lote e aguarda o próximo ciclo
                if res.get("erro_rede"):
                    print("[CONTINGENCIA-WORKER] SEFAZ inacessível no momento. Tentará novamente em 3 min.")
                    break

                # cStat 100 = Autorizada no prazo | cStat 150 = Autorizada fora do prazo (> 24h)
                if res.get("sucesso") or str(res.get("cstat")) in ("100", "150"):
                    session.exec(
                        text("""
                            UPDATE nfe
                            SET status_sefaz = 'AUTORIZADA',
                                cstat = :cstat,
                                xmotivo = :xmotivo,
                                nprot = :nprot,
                                dhrecbto = :dhrecbto,
                                xml_completo = COALESCE(:xml_aut, xml_completo),
                                sincronizado = 0
                            WHERE id = :id
                        """),
                        params={
                            "cstat": str(res["cstat"]),
                            "xmotivo": str(res["xmotivo"]),
                            "nprot": str(res["nprot"]),
                            "dhrecbto": str(res["dhrecbto"]),
                            "xml_aut": res.get("xml_autorizado"),
                            "id": nota.id,
                        },
                    )
                    session.commit()
                    autorizadas += 1
                    print(f"[CONTINGENCIA-WORKER] NFC-e Nº {nota.nnf} (Série {nota.serie}) AUTORIZADA (cStat {res['cstat']}).")
                else:
                    # Rejeição fiscal (ex: duplicidade 204 ou erro cadastral): marca REJEITADA para não ficar em loop
                    session.exec(
                        text("""
                            UPDATE nfe
                            SET status_sefaz = 'REJEITADA',
                                cstat = :cstat,
                                xmotivo = :xmotivo,
                                sincronizado = 0
                            WHERE id = :id
                        """),
                        params={
                            "cstat": str(res.get("cstat") or "999"),
                            "xmotivo": str(res.get("xmotivo") or "Rejeitada na retransmissão")[:255],
                            "id": nota.id,
                        },
                    )
                    session.commit()
                    print(f"[CONTINGENCIA-WORKER] NFC-e Nº {nota.nnf} REJEITADA [{res.get('cstat')}]: {res.get('xmotivo')}")

            except Exception as e:
                print(f"[CONTINGENCIA-WORKER] Erro ao processar NFC-e {nota.nnf}: {e}")
                break

    # Se autorizou alguma nota, envia imediatamente para o MySQL central
    if autorizadas > 0:
        try:
            sincronizar_contingencia_para_mysql()
        except Exception as e:
            print(f"[CONTINGENCIA-WORKER] Falha ao sincronizar com MySQL após autorização: {e}")

    return autorizadas


def _loop_worker_contingencia() -> None:
    # Aguarda 15 segundos após abrir o sistema para não competir com o boot do PDV
    time.sleep(55)
    while True:
        try:
            # 1. Transmite NFC-e pendentes em contingência (respeitando FORCAR_CONTINGENCIA)
            _processar_lote_contingencia()
            # 2. Sobe vendas/caixas pendentes e baixa novos produtos/preços do MySQL Central
            sincronizar_contingencia_para_mysql()
        except Exception as e:
            print(f"[WORKER-SYNC] Erro no ciclo automático: {e}")
        time.sleep(INTERVALO_SEGUNDOS)  # Ex: 120s (2 minutos)


def iniciar_worker_contingencia() -> None:
    """Inicia a thread daemon uma única vez no startup da aplicação."""
    global _worker_iniciado
    if _worker_iniciado:
        return
    _worker_iniciado = True
    thread = threading.Thread(target=_loop_worker_contingencia, name="WorkerContingenciaSEFAZ", daemon=True)
    thread.start()
