
Roteiro Completo de Implantação e Teste Realista (Dia a Dia de Loja) — PDV Híbrido

Este guia consolida a instalação, a configuração de rede/ambiente e um roteiro prático de ponta a ponta simulando um dia inteiro de operação real (Retaguarda + Múltiplos Caixas + Contingência Offline + Fechamento).

Parte 1: Preparação e Implantação (Servidor + Terminais)


1. Como Baixar a Última Versão pelo GitHub Actions

1. Acesse seu repositório no GitHub e clique na aba Actions.
2. Clique no título do último workflow concluído com sucesso (ícone verde) em Gerar EXE Windows.
3. Role a página até o final na seção Artifacts e clique em PDV_CPA_Server-Windows para baixar o .zip.
4. Extraia o conteúdo (PDV_CPA_Server.exe e a pasta _internal/).

2. Estrutura de Pastas em Cada Máquina

Mantenha esta estrutura na pasta onde o sistema será instalado:

C:\PDV_CPA\
├── PDV_CPA_Server.exe          # Executável principal (--noconsole)
├── _internal/                  # Dependências, templates fiscais e frontend
├── .env                        # Configurações individuais deste terminal
├── digital/
│   └── certificado.pfx         # Certificado Digital A1
├── frontend/
│   └── ...                     # Todas as pastas internas do frontend do projeto
└── database/
    └── pdvcpa.db               # Banco SQLite local (criado automaticamente)


Atualização de versão futura: Encerre o servidor pela tela (Retaguarda → ⏻ Encerrar Servidor PDV), substitua apenas PDV_CPA_Server.exe e a pasta _internal/, mantendo intactos .env, database/ e digital/. O [AUTO-MIGRATE] atualizará tabelas e colunas novas sozinho na abertura.

3. Arquivo .env Padrão para os Terminais de Caixa

Configure o IP fixo do computador onde está o MySQL 8.0 (ex.: 192.168.1.100):
env
DB_MODE=hybrid
ENVIRONMENT=production
DEBUG=False

# Conexão com o Servidor Central MySQL (usar %40 no lugar de @ na senha)
DATABASE_URL_MYSQL=mysql+pymysql://Roberto:rlp562%40@192.168.1.100:3306/pdvcpa

# Banco Local SQLite (relativo à pasta do executável)
SQLITE_SUBDIR=database
DATABSE_LOCAL=pdvcpa.db

# Servidor Web Local do Terminal
SERVIDOR_LOCAL=http://localhost
PORTA_LOCAL=8000

# Certificado Digital A1
CERTIFICADO_PASTA=digital
CERTIFICADO_PFX=certificado.pfx
CERTIFICADO_SENHA=sua_senha_pfx

# Parâmetros Operacionais e Testes
CNPJ_NOSSA_LOJA=12345678901234
TOTAL_CAIXAS_LOJA=4 #Não está mais sendo usado
FORCAR_CONTINGENCIA=False
tempoEsperaAssincrono=180000
SYNC_ENTRADAS_AUTO=False #Se colocar True. O sistema ficará trabalhando offline gerando # contigencia


# Parte 2: Roteiro de Teste Realista (Simulação de 1 Dia de Operação)


*Etapa 1 — Primeira Abertura e Implantação Limpa (07:30)*

1. Simule um computador novo: Crie uma pasta vazia (ex.: C:\Teste_Caixa02), cole PDV_CPA_Server.exe, _internal/, .env e digital/certificado.pfx (sem criar a pasta database/).
2. Inicie o sistema: Dê dois cliques em PDV_CPA_Server.exe.
3. O que validar:
	• O navegador abre automaticamente na tela de login.
	• A pasta database/pdvcpa.db é criada sozinha.
	• Faça login no terminal RETAGUARDA com usuário de perfil SUPORTE ou GERENTE.
	• Abra Retaguarda → 🔐 Parâmetro Digital e confirme se o idtoken, csc (Homologação), csc_prod (Produção) e verproc foram baixados automaticamente do MySQL central.
	• Abra Retaguarda → Numeração NF-e / NFC-e e confirme se as séries dos terminais (CAIXA-01, CAIXA-02...) e o ultimo_nnf estão alinhados com o MySQL.

*Etapa 2 — Entrada de Mercadoria pelo Gerente na Retaguarda (08:00)*

1. Logado na Retaguarda, acesse o módulo de Entrada de NF-e (XML de Compra) ou Cadastro de Produtos.
2. Importe um XML de fornecedor (ou cadastre um produto novo com código de barras, NCM, preço de venda e tributação IBS/CBS, e altere o preço de um item já existente).
3. O que validar:
	• O produto novo e o preço alterado são gravados no SQLite da Retaguarda e sobem para o MySQL Central.

*Etapa 3 — Abertura de Turno e Atualização no Caixa (08:15)*

1. Abra o sistema como operador do grupo CAIXA selecionando CAIXA-01 • HOMOLOG (ou PROD conforme o teste).
2. O que validar no cabeçalho:
	• O banner exibe corretamente HOMOLOGAÇÃO (ou PRODUÇÃO).
	• O status da SEFAZ consulta a internet e muda para 107 - Serviço em Operação (verde).
3. Abrir Turno: Pressione [F7] → [F5] Abre Caixa, informe o fundo de troco (ex.: R$ 150,00) e confirme.
4. Sincronização Imediata no Balcão: Pressione [F7] → [F9] Sincronizar Cadastros.
	• Confirme a mensagem informando que o produto cadastrado pelo gerente na Etapa 2 foi baixado.
	• Bipe ou pesquise o produto recém-cadastrado na tela de venda para confirmar o preço novo.

*Etapa 4 — Vendas Normais, Sangria e Caderneta (09:00 – 12:00)*

1. Venda 1 (Consumidor Não Identificado — Dinheiro com Troco):
	• Passe 2 itens, pressione [F8] para finalizar, informe pagamento em Dinheiro maior que o total e emita a NFC-e.
	• Validar: Cupom 80mm gerado com Status: AUTORIZADA, protocolo SEFAZ, QR Code válido e destaque de IBS/CBS no rodapé.
2. Venda 2 (Cliente Identificado + Venda a Prazo / Caderneta):
	• Informe o CPF/CNPJ de um cliente, passe 1 item e finalize na modalidade Caderneta / Crediário.
	• Validar: Saldo devedor registrado para o cliente e nota autorizada.
3. Movimentação de Gaveta (Sangria):
	• Pressione [F7] → Sangria, retire R$ 50,00 com justificativa "Retirada para cofre".
	• Validar: Registro gravado localmente e replicado para o MySQL central sem conflito de ID.

*Etapa 5 — Simulação de Queda de Internet / Contingência Offline (14:00)*

1. Ativar Contingência Forçada:
	• Abra o arquivo .env da pasta do caixa e altere para FORCAR_CONTINGENCIA=True.
	• Na tela do sistema, clique em ↻ Reiniciar Servidor (no submenu [F7] ou no menu da Retaguarda) e aguarde 3 segundos para recarregar.
2. Realizar 2 Vendas Offline:
	• Passe produtos e finalize duas vendas normalmente ([F8]).
	• Validar no DANFE 80mm:
		• A chave de acesso apresenta o dígito 9 (tpEmis = 9) na posição 35.
		• O cupom imprime o aviso EMITIDA EM CONTINGÊNCIA — Pendente de autorização.
		• O QR Code contém os 7 parâmetros offline (chNFe|2|tpAmb|dia|vNF|digVal|idCSC|hash).
	• Validar no Relatório de Notas: As 2 notas aparecem com status CONTINGENCIA.

*Etapa 6 — Retorno da Internet e Transmissão Automática (15:30)*

1. Desativar Contingência Forçada:
	• Edite o .env para FORCAR_CONTINGENCIA=False e clique em ↻ Reiniciar Servidor.
2. Validar Retransmissão:
	• Aguarde o ciclo automático do worker em segundo plano (ou acesse Retaguarda → Relatório de Notas e clique em Reenviar em uma delas).
	• Validar: Ambas as notas mudam de CONTINGENCIA para AUTORIZADA, recebem o protocolo da SEFAZ (cStat 100) e o contador de notas pendentes vai a 0.

*Etapa 7 — Cancelamento de Nota e Recebimento de Caderneta (17:00)*

1. Recebimento de Caderneta:
	• Acesse Retaguarda → Recebimentos / Caderneta, localize o cliente da Etapa 4 e dê baixa parcial ou total no saldo.
	• Validar: Baixa registrada e sincronizada com o MySQL.
2. Cancelamento de NFC-e (dentro de 30 min):
	• Acesse Retaguarda → Cancelamento de NF-e, selecione uma das notas autorizadas, informe uma justificativa com mais de 15 caracteres (ex.: "Cancelamento por erro de digitacao no teste") e confirme.
	• Validar: Retorno cStat 135 (Evento registrado), status alterado para CANCELADA e estoque do produto estornado automaticamente no SQLite e no MySQL.

*Etapa 8 — Fechamento Cego de Caixa e Conferência Gerencial (18:30)*

1. No Terminal de Caixa:
	• Pressione [F7] → confirme que o botão mudou dinamicamente para [F5] FECHAR CAIXA.
	• Informe os valores contados na gaveta (Dinheiro, PIX, Cartão) e confirme o Fechamento às Cegas.
2. Na Retaguarda (Visão do Gerente):
	• Acesse Posição de Caixas e Movimento por Período.
	• Validar: O turno aparece como FECHADO, consolidando fundo inicial (R$ 150,00), vendas por forma de pagamento, sangria (-R$ 50,00), diferença de caixa apurada e total de impostos IBS/CBS do dia.
3. Encerramento do Expediente:
	• Clique em ⏻ Encerrar Servidor PDV para finalizar o processo limpo (consolidando o arquivo .db-wal dentro do pdvcpa.db).