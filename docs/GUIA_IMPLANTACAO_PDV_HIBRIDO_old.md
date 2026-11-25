# Guia de Implantação e Manutenção — Sistema Híbrido PDV (SQLite + MySQL)

Este documento reúne a arquitetura de configuração, as regras de inicialização de banco, o empacotamento do executável (`.exe`) e os passos de rede/firewall para implantação em múltiplos terminais de caixa.

---

## 1. Arquitetura Híbrida e Regras de Negócio

* **Banco Local Principal (SQLite):** Cada terminal de caixa opera sempre lendo e gravando primeiro no SQLite local (`pdvcpa.db`), garantindo funcionamento 100% offline sem travamentos por oscilação de rede.
* **Banco Central / Retaguarda (MySQL 8.0):** Usado exclusivamente no modo `hybrid` ou `mysql` para sincronização de vendas, movimentações de caixa e atualização de cadastros.
* **Zero Caminhos Fixos (Multiplataforma):** Nenhum caminho absoluto (`C:\`, `D:\` ou `/opt/`) deve ser gravado no código ou no `.env`. O sistema resolve a raiz dinamicamente:
  * **Em produção (`.exe` / binário):** Pasta onde o executável está salvo (`Path(sys.executable).resolve().parent`).
  * **Em desenvolvimento (`.py`):** Sobe os diretórios a partir do `config.py` até localizar o arquivo `.env`.
* **Preservação de Dados na Inicialização (`inicializar_bancos`):**
  * **Instalação Nova** (SQLite sem tabelas): Cria todas as tabelas oficiais e executa os *seeds* iniciais.
  * **Instalação Existente** (SQLite já possui tabelas): Preserva todos os dados, ignora os *seeds* e cria apenas eventuais tabelas novas que ainda não existam no banco (ex.: `pardigital`).

---

## 2. Estrutura de Pastas na Máquina do Cliente

Ao instalar o sistema em qualquer terminal ou servidor, mantenha os arquivos externos soltos na mesma pasta do executável (nunca embutidos dentro do `.exe`):

```text
Pasta_De_Instalacao/          <-- APP_ROOT (detectado automaticamente)
├── PDV_CPA_Server.exe        <-- Executável gerado pelo PyInstaller
├── .env                      <-- Configurações individuais deste terminal
├── certificado.pfx           <-- Certificado digital A1 (ou dentro de ./digital/)
├── _internal/                <-- Dependências internas geradas pelo --onedir
└── database/                 <-- Criada automaticamente na 1ª execução
    └── pdvcpa.db             <-- Banco local principal do PDV
```

---

## 3. Configuração do `.env` por Ambiente

### No Servidor / Retaguarda (MySQL Local)
```env
DB_MODE=hybrid
ENVIRONMENT=production
DEBUG=False

# Conexão MySQL (use %40 no lugar de @ caso a senha possua arroba)
DATABASE_URL_MYSQL=mysql+pymysql://Roberto:rlp562%40@localhost:3306/pdvcpa

# Banco Local SQLite (relativo à pasta do executável)
SQLITE_PATH=database
DATABSE_LOCAL=pdvcpa.db

# Certificado Digital (apenas o nome do arquivo)
CERTIFICADO_PFX=certificado.pfx
CERTIFICADO_SENHA=1234
```

### Nos Terminais de Caixa (`CAIXA-01`, `CAIXA-02`, etc.)
Altere apenas o `localhost` para o **IP Fixo** do servidor na rede local:

```env
DB_MODE=hybrid
ENVIRONMENT=production
DEBUG=False

# Aponta para o IP fixo do Servidor MySQL na rede local
DATABASE_URL_MYSQL=mysql+pymysql://Roberto:rlp562%40@192.168.1.100:3306/pdvcpa

# Cada caixa mantém seu próprio SQLite local
SQLITE_PATH=database
DATABSE_LOCAL=pdvcpa.db

CERTIFICADO_PFX=certificado.pfx
CERTIFICADO_SENHA=1234
```

---

## 4. Configuração do Servidor MySQL 8.0 para Rede Local

### Passo 1 — Conferir `my.ini` (Windows)
* Local padrão: `C:\ProgramData\MySQL\MySQL Server 8.0\my.ini`
* Garantir que `port=3306` esteja ativo, `# skip-networking` esteja comentado e **não** exista `bind-address=127.0.0.1` (no MySQL 8.0, a ausência de `bind-address` já libera conexões em todas as interfaces de rede).
* Manter `lower_case_table_names=1` para compatibilidade de nomes de tabelas entre Windows e Linux.

### Passo 2 — Liberar Usuário Remoto no MySQL
Execute no MySQL Workbench ou terminal `mysql -u root -p` no computador servidor:

```sql
CREATE USER IF NOT EXISTS 'PdvCpa'@'%' IDENTIFIED BY 'rlp562@';
GRANT ALL PRIVILEGES ON pdvcpa.* TO 'PdvCpa'@'%';
FLUSH PRIVILEGES;
```

### Passo 3 — Liberar Porta `3306` no Firewall do Windows (Servidor)
Execute no **PowerShell como Administrador**:

```powershell
New-NetFirewallRule -DisplayName "MySQL 8.0 PDV Rede Local" -Direction Inbound -Protocol TCP -LocalPort 3306 -Action Allow
```
*(No Linux com UFW, utilize: `sudo ufw allow 3306/tcp`).*

### Passo 4 — Fixar IPv4 do Servidor
Configure um **IP Fixo** nas propriedades da placa de rede do servidor (ex.: `192.168.1.100`) para evitar que o endereço mude quando o roteador reiniciar.

---

## 5. Como Gerar o Executável (`.exe`) com PyInstaller

Abra o terminal na raiz do projeto (`D:\cpa`), ative o ambiente virtual e execute `python -m PyInstaller`:

### Windows (CMD)
```cmd
.venv\Scripts\activate

python -m PyInstaller --noconfirm --onedir --console --name "PDV_CPA_Server" --paths="." ^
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
```

### Observações do Build
* **Avisos Ignoráveis:** Os avisos `WARNING: Hidden import "pysqlite2" / "MySQLdb" / "psycopg2" not found!` são normais (o sistema utiliza `sqlite3` e `pymysql`).
* **Pós-Build:** Após gerar `dist\PDV_CPA_Server\`, copie o `.env` e o `certificado.pfx` para dentro dessa pasta antes de testar ou distribuir.

---

## 6. Regras para Manutenção Futura no Código

1. **Nunca usar caminhos fixos:** Sempre importar `from backend.config.config import settings` e usar `settings.sqlite_file_path`, `settings.sqlite_url` ou `settings.certificado_path`.
2. **Sessões de Banco:**
   * Rotas e serviços do PDV devem usar `Depends(get_session)` (aponta sempre para o SQLite local).
   * Rotinas de sincronização devem testar `mysql_online()` e usar `get_mysql_session()`.
3. **Prioridade do `.env`:** Manter `settings_customise_sources` no `config.py` colocando `dotenv_settings` antes de `env_settings` para que variáveis antigas do Windows não sobrescrevam o `.env` do executável.
4. **Operação Multi-Caixa:**
   * Configurar **séries diferentes** (`serie65`) na tabela `nfe_numeracao` para cada terminal de caixa (ex.: Caixa 1 = Série `1`, Caixa 2 = Série `2`) para evitar duplicidade de numeração na SEFAZ.
   * Ao sincronizar tabelas com `id` numérico (`caixa`, `sangria`, `suprimento`) para o MySQL central, inserir sem forçar o `id` local para evitar colisão de chave primária entre terminais.
