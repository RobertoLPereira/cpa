
Guia de Implantação e Manutenção — PDV Híbrido (SQLite + MySQL)


1. Arquitetura do Sistema Híbrido

• Banco Principal do PDV (Offline-First): Todos os terminais de caixa operam exclusivamente sobre o banco local SQLite (pdvcpa.db). Isso garante velocidade máxima na venda e independência total de internet ou rede local.
• Banco Central da Retaguarda (Sync): Quando DB_MODE=hybrid e a rede está acessível (mysql_online()), o sistema sincroniza vendas, movimentações de caixa e recebimentos com o servidor MySQL 8.0 em segundo plano.
• Resolução Dinâmica de Caminhos (APP_ROOT): O sistema não utiliza caminhos fixos (C:\ ou D:\). Ele descobre automaticamente a pasta onde o executável (PDV_CPA_Server.exe) está instalado — funcionando de forma idêntica no Windows e no Linux.
• Arquivos Auxiliares do SQLite (-wal e -shm): O banco local opera em modo PRAGMA journal_mode=WAL para evitar travamentos (database is locked) entre a venda e a sincronização. Nunca apague pdvcpa.db-wal ou pdvcpa.db-shm com o sistema aberto; antes de fazer backup manual, feche o executável.

2. Estrutura de Pastas na Máquina do Cliente

Ao instalar em qualquer computador ou terminal de caixa, mantenha exatamente esta estrutura (o diretório database/ será criado sozinho na primeira execução):

**SVG do diagrama*
Pasta_Instalacao_PDV/
├── PDV_CPA_Server.exe          # Executável principal
├── _internal/                  # Dependências e frontend empacotados
├── .env                        # Configurações individuais deste terminal
├── digital/
│   └── certificado.pfx         # Certificado Digital A1 (ou na raiz)
├── frontend/
│   └── css                     # Estilo, fácil configuração das cores 
│   ├── data                    # Área destinada a arquivos .json para uso do sistema
│   ├── js                      # Organização dos códigos fontes do frontend pwa
│   ├── ui                      # Scripts com objetivo de visualização no frontend
└── database/
│   └── pdvcpa.db               # Banco SQLite local (gerado automaticamente)
└── digital                     # pasta para abrigar o arquivo .pfx do certificado A1
└── tipiIbpt                    # Arquivos pdf e xls/csv para apoio à classificação de ncm
3. Configuração do .env nos Terminais de Caixa

Em cada terminal (CAIXA-01, CAIXA-02, etc.), deixe o arquivo .env solto ao lado do .exe apontando DATABASE_URL_MYSQL para o IP Fixo do servidor central:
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

# Parâmetros Fiscais e Operacionais
CNPJ_NOSSA_LOJA=03540677000100
TOTAL_CAIXAS_LOJA=5
ALIQUOTA_BASE_IBS=0.01
ALIQUOTA_BASE_CBS=0.09
MARGEM_LUCRO_PADRAO=1.20
Use o código com cuidado.

4. Preparação do Servidor Central (MySQL 8.0)

1. Fixar IPv4 do Servidor: Configure um IP fixo na placa de rede do computador servidor (ex.: 192.168.1.100).
2. Liberar Acesso Remoto do Usuário no MySQL:sql
CREATE USER IF NOT EXISTS 'Roberto'@'%' IDENTIFIED BY 'rlp562@';
GRANT ALL PRIVILEGES ON pdvcpa.* TO 'Roberto'@'%';
FLUSH PRIVILEGES;
Use o código com cuidado.
3. Liberar Porta 3306 no Firewall do Windows (PowerShell como Administrador):powershell
New-NetFirewallRule -DisplayName "MySQL 8.0 PDV Rede Local" -Direction Inbound -Protocol TCP -LocalPort 3306 -Action Allow
Use o código com cuidado.

5. Regras Fiscais Multi-Caixa e Multi-Ambiente

• Credenciais QR Code (pardigital): O idtoken, o csc (Homologação, tpAmb=2), o csc_prod (Produção, tpAmb=1) e o verproc são lidos da tabela pardigital conforme o ambiente selecionado no login.
• Numeração Fiscal (nfe_numeracao):
	• Cadastre linhas separadas para 1 - Produção e 2 - Homologação para cada terminal.
	• Utilize uma série exclusiva por caixa (ex.: Caixa 01 = Série 1, Caixa 02 = Série 2) para evitar duplicidade (cStat 204) na SEFAZ.
	• Na inicialização e antes de cada venda, o sistema sincroniza automaticamente o maior ultimo_nnf entre o SQLite local e o MySQL central.
• Contingência Offline (tpEmis = 9) — Prazo de 24h:
	• NFC-e emitidas sem internet têm prazo legal de até 24 horas para transmissão (após 24h retornam cStat 150 — fora do prazo).
	• O worker automático (contingencia_worker.py) verifica a cada 3 minutos em segundo plano se há notas em CONTINGENCIA e transmite automaticamente assim que a conexão voltar.

6. Build e Atualização de Versão (PyInstaller)


Gerar o Executável de Produção (--noconsole)

Ative o ambiente virtual (.venv\Scripts\activate) e execute na raiz do projeto:
cmd
python -m PyInstaller --clean --noconfirm --onedir --noconsole --name "PDV_CPA_Server" --paths="." ^
  --add-data "frontend;frontend" ^
  --collect-data="signxml" ^
  --collect-data="certifi" ^
  --collect-submodules="reportlab" ^
  --collect-submodules="pydantic_settings" ^
  --hidden-import="uvicorn.logging" ^
  --hidden-import="uvicorn.loops" ^
  --hidden-import="uvicorn.loops.auto" ^
  --hidden-import="uvicorn.protocols" ^
  --hidden-import="uvicorn.protocols.http" ^
  --hidden-import="uvicorn.protocols.http.auto" ^
  --hidden-import="uvicorn.lifespan" ^
  --hidden-import="uvicorn.lifespan.on" ^
  --hidden-import="pymysql" ^
  --hidden-import="cryptography" ^
  --hidden-import="lxml.etree" ^
  --hidden-import="lxml._elementpath" ^
  --hidden-import="sqlite3" ^
  --hidden-import="sqlmodel" ^
  run_server.py
Use o código com cuidado.

Como Atualizar um Cliente Já Instalado

1. Encerre o PDV_CPA_Server.exe na máquina do cliente.
2. Substitua tanto o arquivo PDV_CPA_Server.exe quanto a pasta _internal/ inteira pelos novos arquivos gerados em dist\PDV_CPA_Server\.
3. Preserve intactos o arquivo .env, a pasta database/ e a pasta digital/.
4. Ao abrir o novo executável, tabelas ou colunas novas (como pardigital) serão criadas automaticamente sem apagar os dados existentes.