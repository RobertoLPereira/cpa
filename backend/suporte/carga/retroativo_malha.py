import os
import uuid
import sqlite3
import pymysql
import xml.etree.ElementTree as ET
from malha_motor import (
    NS, get_text, agora_iso, executar_sql,
    garantir_tabela_malha, avaliar_preco_e_malha
)
from backend.config.config import settings
MYSQL_CFG = {
    "host": os.getenv("MYSQL_HOST", "localhost"),
    "user": os.getenv("MYSQL_USER", "Roberto"),
    "password": os.getenv("MYSQL_PASSWORD", "rlp562@"),
    "database": os.getenv("MYSQL_DATABASE", "pdv_cpa"),
    "port": int(os.getenv("MYSQL_PORT", 3306)),
    "charset": "utf8mb4"
}

SQLITE_PATH = settings.sqlite_file_path
CNPJ_NOSSA_LOJA = settings.CNPJ_NOSSA_LOJA


def _local_name(tag):
    return tag.split('}', 1)[-1] if '}' in tag else tag


def _find_agn(elem, path):
    if elem is None:
        return None
    if path.startswith('.//'):
        alvo = path[3:].split('/')[-1]
        for e in elem.iter():
            if _local_name(e.tag) == alvo:
                return e
        return None
    atual = elem
    for p in path.split('/'):
        atual = next((c for c in atual if _local_name(c.tag) == p), None)
        if atual is None:
            return None
    return atual


def listar_xmls_ordenados_por_data(diretorio_raiz):
    """Lê os XMLs ignorando namespaces e mostra diagnóstico caso algum falhe."""
    lista = []
    total_arquivos = 0
    erros_exemplo = []

    if not os.path.exists(diretorio_raiz):
        print(f"[ERRO] Diretório não encontrado: {diretorio_raiz}")
        return []

    for r, _, files in os.walk(diretorio_raiz):
        for f in files:
            if not f.lower().endswith(".xml"):
                continue
            total_arquivos += 1
            caminho = os.path.join(r, f)
            try:
                root = ET.parse(caminho).getroot()
                inf_nfe = _find_agn(root, './/infNFe')
                if inf_nfe is None:
                    if len(erros_exemplo) < 3:
                        erros_exemplo.append(f"{f} -> Sem tag <infNFe> (Tag raiz: {_local_name(root.tag)})")
                    continue

                dest = _find_agn(inf_nfe, 'dest')
                cnpj_node = _find_agn(dest, 'CNPJ')
                cnpj_dest = cnpj_node.text.strip() if (cnpj_node is not None and cnpj_node.text) else ''

                if cnpj_dest != CNPJ_NOSSA_LOJA:
                    if len(erros_exemplo) < 3:
                        erros_exemplo.append(f"{f} -> CNPJ dest divergente: '{cnpj_dest}'")
                    continue

                ide = _find_agn(inf_nfe, 'ide')
                dh_node = _find_agn(ide, 'dhEmi')
                dh_emi = dh_node.text.strip() if (dh_node is not None and dh_node.text) else ''
                lista.append((dh_emi, caminho))

            except Exception as e:
                if len(erros_exemplo) < 3:
                    erros_exemplo.append(f"{f} -> Erro XML: {e}")

    print(f"Arquivos .xml varridos na pasta: {total_arquivos}")
    if not lista and erros_exemplo:
        print("Exemplos do porquê foram ignorados:")
        for ex in erros_exemplo:
            print(f"  - {ex}")

    lista.sort(key=lambda x: x[0])
    return [item[1] for item in lista]

def _findall_agn(elem, tag_name):
    if elem is None:
        return []
    return [c for c in elem if _local_name(c.tag) == tag_name]


def _get_val(elem, path, default=None):
    found = _find_agn(elem, path)
    return found.text.strip() if (found is not None and found.text) else default


def processar_retroativo_xml(caminho_xml, cursor, is_mysql):
    root = ET.parse(caminho_xml).getroot()
    inf_nfe = _find_agn(root, './/infNFe')
    if inf_nfe is None:
        return "SEM_INFNFE"

    chnfe = inf_nfe.attrib.get('Id', '').replace('NFe', '')

    executar_sql(cursor, is_mysql, "SELECT id FROM nfe WHERE chnfe = ?", (chnfe,))
    if not cursor.fetchone():
        return "NAO_IMPORTADA_AINDA"

    executar_sql(cursor, is_mysql, "SELECT id FROM historico_compra_malha WHERE chnfe = ? LIMIT 1", (chnfe,))
    if cursor.fetchone():
        return "JA_NO_HISTORICO"

    agora = agora_iso()
    ide = _find_agn(inf_nfe, 'ide')
    emit = _find_agn(inf_nfe, 'emit')

    dados_forn = {
        "cnpj": _get_val(emit, 'CNPJ') or _get_val(emit, 'CPF', ''),
        "nome": (_get_val(emit, 'xNome') or '')[:120],
        "crt": _get_val(emit, 'CRT', '3')
    }
    nnf = int(_get_val(ide, 'nNF', '0'))
    dhemi = _get_val(ide, 'dhEmi', agora)

    itens_inseridos = 0
    for det in _findall_agn(inf_nfe, 'det'):
        prod = _find_agn(det, 'prod')
        imposto = _find_agn(det, 'imposto')

        cprod = _get_val(prod, 'cProd')
        u_com = (_get_val(prod, 'uCom') or '').upper()
        c_ean = _get_val(prod, 'cEAN')
        c_ean_trib = _get_val(prod, 'cEANTrib')
        ean_cx = c_ean if c_ean and c_ean != 'SEM GTIN' else None
        ean_un = c_ean_trib if c_ean_trib and c_ean_trib != 'SEM GTIN' else None

        q_com = float(_get_val(prod, 'qCom', '1'))
        q_trib = float(_get_val(prod, 'qTrib', '1'))
        fator_conv = round(q_trib / q_com, 4) if q_com > 0 else 1.0
        qtd_total_un = q_com * fator_conv

        icms_node = _find_agn(imposto, 'ICMS')
        ibscbs_node = _find_agn(imposto, 'IBSCBS')

        valores_fiscais = {
            "v_prod": float(_get_val(prod, 'vProd', '0')),
            "v_frete": float(_get_val(prod, 'vFrete', '0')),
            "v_outro": float(_get_val(prod, 'vOutro', '0')),
            "v_desc": float(_get_val(prod, 'vDesc', '0')),
            "v_ipi": float(_get_val(imposto, './/vIPI', '0')),
            "v_st": float(_get_val(icms_node, './/vICMSST', '0')),
            "v_ibs": float(_get_val(ibscbs_node, './/vIBS', '0')),
            "v_cbs": float(_get_val(ibscbs_node, './/vCBS', '0'))
        }

        alvos = []
        if u_com in ('CX', 'CD') and ean_cx and ean_un and ean_cx != ean_un:
            alvos.append((cprod, ean_un, qtd_total_un, 1.0))
            alvos.append((f"{cprod}-{u_com}", ean_cx, q_com, fator_conv))
        else:
            ean_final = ean_un if (u_com in ('CX', 'CD') and ean_un) else (ean_cx or ean_un)
            alvos.append((cprod, ean_final, qtd_total_un, fator_conv))

        for cod_busca, ean_busca, qtd_div, fat in alvos:
            executar_sql(
                cursor, is_mysql,
                "SELECT id, vuncom FROM produto WHERE cprod = ? OR (cean IS NOT NULL AND cean = ?)",
                (cod_busca, ean_busca)
            )
            row = cursor.fetchone()
            if not row:
                continue

            prod_id, preco_atual = row[0], float(row[1] or 0)
            res = avaliar_preco_e_malha(
                cursor, is_mysql, prod_id, preco_atual, dados_forn,
                qtd_base=qtd_div, **valores_fiscais
            )

            executar_sql(cursor, is_mysql, """
                INSERT INTO historico_compra_malha (
                    id, produto_id, cnpj_fornecedor, nome_fornecedor, crt_fornecedor,
                    chnfe, nnf, data_emissao, qtd_compra, fator_conversao,
                    custo_bruto_unit, frete_despesas_unit, v_ibs_unit, v_cbs_unit,
                    custo_liquido_unit, preco_venda_anterior, preco_venda_sugerido,
                    margem_atual_perc, status_malha, motivo_malha, criado_em
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                str(uuid.uuid4()), prod_id, dados_forn["cnpj"], dados_forn["nome"], dados_forn["crt"],
                chnfe, nnf, dhemi, qtd_div, fat,
                res["custo_bruto_unit"], res["frete_despesas_unit"], res["v_ibs_unit"], res["v_cbs_unit"],
                res["custo_liquido_unit"], res["preco_atual"], res["preco_sugerido"],
                res["margem_atual_perc"], res["status_malha"], res["motivo_malha"], agora
            ))
            itens_inseridos += 1

    return f"HISTORICO_GERADO ({itens_inseridos} itens)"


def executar_carga_retroativa(diretorio_raiz):
    xmls = listar_xmls_ordenados_por_data(diretorio_raiz)
    print(f"XMLs da loja ordenados cronologicamente: {len(xmls)}\n")

    conn_sqlite = sqlite3.connect(SQLITE_PATH)
    conn_mysql = pymysql.connect(**MYSQL_CFG)

    for conn, is_mysql in [(conn_sqlite, False), (conn_mysql, True)]:
        cur = conn.cursor()
        garantir_tabela_malha(cur, is_mysql)
        conn.commit()

    gerados = 0
    stats = {"HISTORICO_GERADO": 0, "NAO_IMPORTADA_AINDA": 0, "JA_NO_HISTORICO": 0, "ERRO": 0}
    for caminho in xmls:
        for nome_banco, conn, is_mysql in [("SQLite", conn_sqlite, False), ("MySQL", conn_mysql, True)]:
            cur = conn.cursor()
            try:
                status = processar_retroativo_xml(caminho, cur, is_mysql)
                conn.commit()
                if nome_banco == "MySQL":
                    stats[status] = stats.get(status, 0) + 1
                    if status == "HISTORICO_GERADO":
                        print(f"[OK] Histórico gerado: {os.path.basename(caminho)}")
            except Exception as e:
                conn.rollback()
                if nome_banco == "MySQL":
                    stats["ERRO"] += 1
                print(f"[ERRO {nome_banco}] {os.path.basename(caminho)}: {e}")

    conn_sqlite.close()
    conn_mysql.close()
    print("\n=== RESUMO RETROATIVO ===")
    for k, v in stats.items():
        print(f"  {k}: {v}")


if __name__ == "__main__":
    pasta_notas = r"C:\Users\teste\Downloads\CPA_RADAR_03540677000100_PRODUCAO\03540677000100\2026"
    executar_carga_retroativa(pasta_notas)
