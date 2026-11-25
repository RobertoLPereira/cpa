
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
