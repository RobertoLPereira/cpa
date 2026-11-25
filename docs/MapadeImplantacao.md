# Guia Oficial de Implantação (Instalação Zero — PDV CPA)

Este runbook descreve a ordem obrigatória para levantar uma instalação nova do zero (MySQL central + SQLite contingência local) com suporte completo à **NF-e/NFC-e** e à **Reforma Tributária (LC 214/2025)**.

---

## 1. Preparação do Ambiente e `.env`

1. Instale Python 3.11+ e crie o ambiente virtual:
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```
2. Configure o arquivo `.env` na raiz do projeto com os dados da loja:
   ```env
   DATABASE_URL_MYSQL=mysql+pymysql://usuario:senha@localhost:3306/pdvcpa
   SQLITE_PATH=D:\cpa\pdvcpa.db
   CNPJ_NOSSA_LOJA=00000000000000
   MARGEM_LUCRO_PADRAO=1.40
   SENHA_SUPORTE_INICIAL=1234
   SYNC_ENTRADAS_AUTO=True
   DEBUG=False
   ```
3. Posicione o certificado digital A1 da loja (`certificado.pfx`) e inicie o servidor (`python run_server.py`).
   * O startup cria automaticamente todas as **28 tabelas oficiais** no MySQL e no SQLite, além do usuário inicial **`SUPORTE`**.

---

## 2. Primeiro Acesso & Assistente Guiado (6 Etapas)

1. Acesse o sistema no navegador, selecione o terminal **`RETAGUARDA`** e faça login com:
   * **Usuário**: `SUPORTE` | **Grupo**: `SUPORTE` | **Senha**: *(valor de `SENHA_SUPORTE_INICIAL`)*
2. Abra o menu **⚙ Administração → 🚀 Assistente de Implantação (Setup)** e siga os 6 passos na ordem:

| Passo | Módulo / Tela | O que executar | Arquivos Base (`setup_implantacao/`) |
| :--- | :--- | :--- | :--- |
| **1. Loja & Certificado** | `📥 Importar XML(s)` ou `Dados do Emitente` | Importe a **1ª NF-e de compra** da loja (auto-cadastra CNPJ, IE, endereço e IBGE) e confira CRT, CSC e `.pfx`. | XML autorizado da loja |
| **2. Tabela Oficial SVRS** | `Importar CCLASStRIB (CSV)` | Carregue a tabela oficial de códigos `cClassTrib` e reduções de IBS/CBS. | `dados_oficiais/tabela-cclasstrib-2026-11-03.csv` |
| **3. Base Mestra NCM** | `Importar TIPI / IBPT` | Indexe os NCMs oficiais, alíquotas de IPI e carga aproximada IBPT. | `dados_oficiais/tipi.pdf` e `TabelaIBPTax*.csv` |
| **4. Regras LC 214 & Cronograma** | `Naturezas Fiscais` / `Cronograma` | Valide as regras de Cesta Básica (100%), Redução 60%, Cronograma 2026–2033 e Naturezas. | `dados_oficiais/regras_lc214.json` |
| **5. Séries & Operadores** | `Numeração NF-e/NFC-e` e `Usuários` | Cadastre cada terminal (`CAIXA-01`, etc.), modelo (`65`), série e última nota emitida. Crie os usuários do grupo `CAIXA`. | — |
| **6. Saneamento & Sync** | `Saneamento Fiscal` e `🔄 Sincronizar Bancos` | Importe o catálogo/XMLs do cliente, rode o **Saneamento Fiscal** nos produtos e sincronize o SQLite local. | — |

---

## 3. Validação Final Antes de Abrir o Caixa

Confirme se todos os indicadores do **Assistente de Implantação** estão verdes (`✅ AMBIENTE 100% IMPLANTADO`):
1. Faça logoff (`F10`) da Retaguarda.
2. Na tela de login, selecione **`CAIXA-01 (Fechado • Série X)`** e entre com um usuário do grupo **`CAIXA`**.
3. Abra o turno (`[F7] -> [F5]`), bipe um produto de teste e finalize uma venda em **Homologação (`tpAmb=2`)** para validar XML, assinatura A1 e impressão DANFE NFC-e.


## Camada 1: Estrutura e Dados Mestres Governamentais (Seed / Carga Base)

Tudo aquilo que não muda de cliente para cliente, pois vem de fontes oficiais (SEFAZ, SVRS, Receita Federal, IBPT/NCM):
• Tabela classificacao_tributaria_svrs: Códigos cClassTrib, CSTs, percentuais de redução de IBS/CBS e base legal (NT/IT SVRS).
• Tabela regras_ibscbs_ncm: Mapeamento de prefixos NCM por Anexo da LC 214 (Cesta Básica 100%, Redução 60%, Alíquota Padrão, etc.).
• Tabela cronograma_transicao_ibscbs: Fases de transição de 2026 a 2033.
• Tabela natureza_operacao: Naturezas padrão vinculadas aos códigos SVRS.
• Usuário inicial (SUPORTE): Credencial mestre para o técnico acessar a Retaguarda.

## Camada 2: Dados da Loja & Migração do Cliente Novo (Onboarding)

Tudo aquilo que é específico de cada supermercado/loja sendo implantado:
• Cadastro do Emitente + Certificados/CSC + Séries (nfe_numeracao): Seja via importação do primeiro XML da loja ou preenchimento guiado.
• Saneamento e Classificação Fiscal do Cadastro de Produtos: O processamento em lote que enriquece os produtos legados do cliente (normalizando GTIN/cEAN, ajustando CFOP/CST ao regime CRT da loja e preenchendo ibscbs_cst, cclasstrib, ibs_pibsuf, cbs_pcbs a partir do NCM).

## Camada 3: Checklist Técnico de Implantação (Runbook)

Um documento vivo (ou tela de "Diagnóstico de Instalação" dentro do menu Suporte/Administração) que valida com sinal verde/vermelho se o ambiente está pronto para abrir o caixa:
• [OK] Tabelas criadas no MySQL e SQLite sincronizados;
• [OK] Carga SVRS e Regras NCM LC 214 populadas;
• [OK] Emitente configurado e Série NFC-e/NF-e ativa para o terminal;
• [OK] 100% dos produtos saneados para Reforma Tributária.


## 1. Diagnóstico: Os Batches & Fontes Governamentais Encontrados

Esses são os scripts que populam o cérebro tributário do sistema e precisam estar integrados ao ciclo de implantação:

Arquivo / Script Atual	Fonte de Dados (tipiIbpt/ ou Raiz)	O que ele alimenta no Banco / Sistema
exportar_regras_lc224.py	Planilhas / Legislação LC 214	Gera o tipiIbpt/regras_lc214.json com os anexos da Reforma Tributária.
backend/suporte/sincronizador_lc214.py	tipiIbpt/regras_lc214.json + tabela-cclasstrib-2026-11-03.csv	Popula classificacao_tributaria_svrs e regras_ibscbs_ncm.
backend/suporte/importador_tipi_ibpt.py	tipiIbpt/tipi.pdf + TabelaIBPTaxRS26.2.C.csv	Tabela NCM, alíquotas IPI e carga tributária aproximada (Lei da Transparência).
backend/suporte/indexador_nesh_oma.py	tipiIbpt/nesh-2022.pdf + coletanea-pareceres-da-oma...pdf	Notas Explicativas do Sistema Harmonizado (pareceres OMA).
backend/suporte/compilador_fiscal_json.py + extrator_conhecimento_fiscal.py	PDFs / Bases extraídas	Compila frontend/data/base_fiscal_ncm.json usado nas telas de consulta NCM.
backend/suporte/validador_malha_sefaz.py + backend/suporte/carga/*	XMLs de entrada / cadastro	Saneamento tributário e auditoria de malha fiscal.
popular_produtos_anexos.py / popular_produtos_anexos_preco_zero.py	Carga de demonstração	Scripts de teste para popular produtos de exemplo.

Arquitetura do Assistente de Implantação (Menu Retaguarda)

Podemos desenhar esse fluxo em 6 passos sequenciais e auditáveis:
1. Passo 1 — Dados da Loja (Emitente) & Certificado A1 / CSC:
	• Status: Verifica se emitente está cadastrado (via primeiro XML de compra ou formulário).
	• Ação: Botão direto para abrir Dados do Emitente ou Importar 1º XML de Compra.
2. Passo 2 — Tabela Oficial SVRS (cClassTrib):
	• Status: Mostra quantos códigos estão em classificacao_tributaria_svrs.
	• Ação: Dispara a carga completa do arquivo setup_implantacao/dados_oficiais/tabela-cclasstrib-2026-11-03.csv.
3. Passo 3 — Regras da Reforma Tributária (LC 214/2025 & Anexos NCM):
	• Status: Mostra quantas regras estão em regras_ibscbs_ncm e cronograma_transicao_ibscbs.
	• Ação: Dispara o sincronizador_lc214.py lendo regras_lc214.json.
4. Passo 4 — Base Mestra NCM (TIPI + IBPT + NESH/OMA):
	• Status: Mostra quantos NCMs estão indexados em ncm_conhecimento_fiscal e se o base_fiscal_ncm.json foi compilado.
	• Ação: Dispara em sequência importador_tipi_ibpt.py → indexador_nesh_oma.py → compilador_fiscal_json.py.
5. Passo 5 — Numeração Fiscal (nfe_numeracao) & Operadores de Caixa:
	• Status: Verifica se existe pelo menos 1 série NFC-e (65) configurada e 1 usuário com grupo CAIXA.
	• Ação: Atalhos diretos para Numeração NF-e/NFC-e e Usuários.
6. Passo 6 — Saneamento Fiscal dos Produtos & Sincronização Final:
	• Status: Mostra total de produtos cadastrados vs. pendentes de saneamento, e dispara SyncEntradasService para espelhar tudo no SQLite local dos caixas.
	• Ação: Abre Saneamento Fiscal e libera o status "✅ LOJA PRONTA PARA OPERAR O PDV".
