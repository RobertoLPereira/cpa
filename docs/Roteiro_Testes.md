
Passo 0 — Preparação do Ambiente (Subida & Cache PWA)

1. Reinicie o servidor Python (FastAPI):
	• Observe no terminal se aparecem logs [AUTO-MIGRATE] criando as novas colunas da tabela emitente (im, ramo_atividade, despesas_operacionais_padrao_pct, margem_lucro_padrao_pct) e a nova tabela parametro_nfse_municipio.
	• Confirme que não há nenhum ImportError ou SyntaxError na inicialização.
2. Atualize o Cache do Navegador:
	• Abra o sistema no navegador, pressione Ctrl + Shift + R (ou F12 -> Application -> Service Workers -> Unregister e recarregue) para ativar o pdv-modular-v2.
	• Verifique no Console (F12) se não há nenhum erro 404 ao carregar os scripts.

Passo 1 — Dados do Emitente & Parâmetros Padrão (Zero Hardcode)

• Onde acessar: Menu Retaguarda -> Suporte de TI & Implantação -> Dados do Emitente & Certificado.
• O que testar:
	1. Confira se o campo Regime Tributário (CRT) está visível e sem cortes visuais.
	2. Preencha a Inscrição Municipal (IM), Desp. Operacionais Padrão (%) (ex.: 15.00) e Margem Lucro Padrão (%) (ex.: 25.00).
	3. Selecione o Ramo de Atividade como OFICINA_OS (depois testaremos SERVICOS_SAUDE) e clique em Salvar Dados do Emitente.
	4. Feche e reabra o modal para confirmar que todos os dados persistiram no SQLite e no MySQL.

Passo 2 — Simulador de Precificação RT & Cadastros Tributários

• Onde acessar: Menu Retaguarda -> Gerencial & Suprimentos -> 🧮 Simulador Precificação (RT).
• O que testar:
	1. Aba 🧮 Simulador: Verifique se Regime Emitente, Desp. Operac. (%), Margem Lucro (%) e Data Simulação já abriram preenchidos automaticamente com os dados salvos no Emitente (sem hardcode). Clique em ⚡ Auditar & Calcular.
	2. Aba 📅 Vigências (2026–2033+): Crie uma vigência de teste, clique em Editar, altere a alíquota e depois clique em Excluir.
	3. Aba ⚖️ Créditos por Regime: Marque/desmarque um checkbox de crédito, crie uma regra nova e exclua-a.
	4. Aba 📦 Regras NCM (LC 214): Cadastre um prefixo NCM de teste (ex.: 9999 com redução 60.00%), edite e exclua.
	5. Importação XML (📥 Importar XML(s) para Estoque): Abra a tela e confirme se os campos de Despesas e Margem também puxaram os percentuais padrão do Emitente.

Passo 3 — Parâmetros NFS-e por Município (SC e RS)

• Onde acessar: Menu Retaguarda -> Módulo Contábil & Fiscal -> 🏛️ Parâmetros NFS-e (Município / RPS).
• O que testar:
	1. Verifique se o município do seu Emitente já foi populado automaticamente pelo seed inicial.
	2. Edite o registro (ex.: Florianópolis/SC 4205407 ou um município do RS 43...), defina o provedor (Padrão Nacional (ADN) ou ABRASF 2.04 / IPM), série RPS 1 e salve.

Passo 4 — Catálogo de Serviços & Redução LC 214/2025

• Onde acessar: Menu Retaguarda -> Módulo Contábil & Fiscal -> 📋 Catálogo de Serviços (LC 116 / RT).
• O que testar:
	1. Cadastre um serviço comum (ex.: SRV-01, LC 116 01.07, ISS 2.00%, Redução LC 214 0.00%). Onde baixar as tabelas envolvidas:
*NBS de para compilado*
	https://www.gov.br/nfse/pt-br/biblioteca/documentacao-tecnica/rtc/anexo_viii-tabela-correlacao-v01-02-00-20261026.xlsx
	1. Importação Única (Admin / Suporte): Você baixa a planilha oficial "Anexo B — Correlação Item LC 116 × NBS × cClassTrib" do Portal Nacional da NFS-e (gov.br/nfse), salva em CSV e importa com 1 clique.
**2. Seleção Guiada na Tela:** Na tela Tabela de Correlação, ao lado do CNAE Autorizado, os campos Item LC 116 e Código NBS ganham uma busca instantânea por código ou descrição (ex.: digita "refrigeração" ou "14.01" e aparece 14.01.01 — Manutenção de máquinas/aparelhos | NBS: 120018100 | cClassTrib: 000001). Ao clicar, preenche Item LC 116, NBS, CST, cClassTrib e Redução LC 214 (%) automaticamente.

	2. Cadastre um procedimento de saúde (ex.: ODO-01, LC 116 04.12, CST 200, cClassTrib 200029, Redução LC 214 60.00%).
	3. Teste os botões Editar e Excluir na grade.

Passo 5 — Ordem de Serviço / Atendimento Multi-Ramo + Emissão Fiscal (XML & PDF)

• Onde acessar: Menu Retaguarda -> Módulo Contábil & Fiscal -> 🛠️ Ordem de Serviço & NFS-e.
• O que testar:
	1. Modo Oficina (OFICINA_OS): Clique em + Novo Registro, inclua 1 Peça do estoque e 1 Serviço, salve e clique em 💳 Concluir & Emitir Fiscal.
		• Confira se o sistema baixa o estoque da peça, gera a NFC-e/NF-e de peças e gera a NFS-e de serviços.
	2. Download & Impressão Oficial: Na OS faturada, teste os 3 botões:
		• 🖨️ Cupom 80mm (comprovante térmico)
		• 📄 DANFSE A4 (PDF) (abre o PDF oficial com quadros de ISS + IBS/CBS LC 214/2025)
		• 📥 XML NFS-e (baixa o arquivo NFSe_....xml assinado)
	3. Modo Saúde (SERVICOS_SAUDE): Volte nos Dados do Emitente, troque o Ramo para Saúde / Odontologia / Clínica, salve e abra novamente a tela de OS:
		• Confirme se os rótulos mudaram para Paciente, Especialidade / Dente, Queixa Principal e Evolução Clínica, e se a opção de Peças ficou oculta.
		• Fature o procedimento ODO-01 (com 60% de redução) e confira no DANFSE A4 (PDF) se o IBS/CBS foi calculado com a redução de 60%.

Passo 6 — Sincronização Offline-First (SQLite ↔ MySQL)

• Onde testar: Clique no botão 🔄 Sincronizar na tela de OS (ou 🔄 Sincronizar Bancos no menu).
• O que validar: Confira no banco MySQL da retaguarda se os registros criados nas tabelas servico, parametro_nfse_municipio, nfse, ordem_servico e ordem_servico_item foram replicados sem duplicidade.
