*Ler o documento:CONTEXTO_ARQUITETURA_REFORMA_OS.md*
1. Diagnóstico do CSS da Tela de Emitente (Na Imagem Enviada)

Na captura da tela Dados do Emitente & Parâmetros Fiscais, há dois ajustes rápidos de CSS para resolver o corte no <select> de Regime Tributário e o aperto nas colunas:
• O <select> cortando o texto "3 - Regime Normal (Lucro Pres...": Isso acontece porque o grid superior está dividido em 1fr 2fr 1fr (deixando a 1ª coluna estreita para o campo Regime Tributário (CRT) na segunda linha).
• Solução CSS: Mudar o grid da Seção 1 para grid-template-columns: 160px 1fr 160px; na primeira linha e grid-template-columns: 1fr 240px 140px; na segunda linha (dando espaço total para Nome Fantasia, Regime Tributário (CRT) e CNAE Principal sem cortar texto), além de adicionar text-overflow: ellipsis; e padding-right: 24px; no <select>.

2. Inventário Completo das Tabelas Variáveis (Zero Hardcode)

Para que nenhuma regra tributária, alíquota municipal, código de serviço ou comportamento de ramo exija alteração em código no futuro, precisamos garantir que todas as 6 tabelas de apoio tenham CRUD na retaguarda:

Tabela de Apoio	O que guarda (Dados Variáveis)	Status Atual
1. emitente (Perfil & Parâmetros)	Além de CNPJ/IE/CRT, incluir: im (Inscrição Municipal), ramo_atividade (COMERCIO | OFICINA_OS | SERVICOS_SAUDE), despesas_operacionais_padrao_pct e margem_lucro_padrao_pct.	Já existe (falta incluir esses 4 campos e ajustar CSS).
2. vigencia_tributaria_rt	Datas (data_inicio, data_fim), tributo, aliquota_base, fator_reducao, tipo_incidencia, compensavel_legado.	Já tem CRUD (falta apenas botão + Nova Vigência na tela para incluir anos/tributos novos).
3. regra_credito_regime	Matriz por regime_tributario_id x tributo: gera_credito_entrada e recolhe_por_fora_saida.	Já existe (falta liberar toggle/edição na tela precificacao-rt.js e rota POST/PUT).
4. servico (Catálogo LC 116 / CNAE)	codigo, descricao, item_lc116, cnae, valor_unitario, aliquota_iss, iss_retido, ibscbs_cst, ibscbs_cclasstrib, ibscbs_pred (ex: 60% saúde), ibs_pibsuf, cbs_pcbs.	Já tem GET/POST/PUT, falta na tela ordem-servico.js os campos de Reforma (CST, cClassTrib, % Redução), edição (PUT) e exclusão lógica (DELETE).
5. parametro_nfse_municipio (Nova)	Configurações variáveis da NFS-e por município/provedor: cmun, municipio, uf, provedor_nfse (NACIONAL | ABRASF | IPM), url_homologacao, url_producao, serie_rps, ultimo_rps, aliquota_iss_padrao, reter_irrf_pct, reter_csrf_pct.	Falta criar (evita chumbamento de URL, série RPS e alíquotas de retenção no código).
6. regra_ibscbs_ncm (Já existe no banco)	Enquadramento por NCM/Anexo da LC 214/2025 (cst, cclasstrib, pred, ind_monofasico).	Falta tela CRUD na retaguarda para o contador/suporte cadastrar novos NCMs ou mudar reduções sem mexer no JSON/código.


3. Como Organizar os CRUDs na Retaguarda (Sem Poluir o Menu)

Para manter a interface limpa e intuitiva para o usuário, concentramos todas essas tabelas administrativas em 2 módulos coesos:
1. Na tela Dados do Emitente (Ajuste de CSS + Perfil):
	• Adiciona Inscrição Municipal (IM), Ramo de Atividade (Comércio, Oficina/OS, Saúde/Odontologia) e % Padrão de Despesas/Margem.
2. No painel Parâmetros Fiscais & Reforma Tributária (Abas Unificadas):
	• Aba 1: Vigências Tributárias (2026–2033+) — com + Nova Vigência, Editar e Excluir.
	• Aba 2: Regras de Crédito por Regime — com checkboxes editáveis (Gera Crédito Entrada / Recolhe Por Fora) e botão Salvar.
	• Aba 3: Parâmetros NFS-e & Retenções (Município, Provedor, Série RPS, URLs Homologação/Produção, % IRRF/CSRF).
	• Aba 4: Regras NCM / LC 214 (CRUD da tabela regra_ibscbs_ncm).
3. Na tela Serviços (ISS/LC116) dentro de ordem-servico.js:
	• Completar o formulário com CST IBS/CBS, cClassTrib, % Redução LC 214 (ex: 60% para dentistas/saúde), ISS Retido, além de botões Editar e Excluir na tabela.
