# Padrão de Desenvolvimento & Criação de Novas Funcionalidades (PDV CPA)

Este documento estabelece o fluxo obrigatório para criar, integrar e validar qualquer nova funcionalidade no sistema, garantindo compatibilidade com a arquitetura híbrida (**FastAPI + SQLModel + MySQL Central + SQLite Offline + Vanilla JS ES Modules**).

---

## Princípios Arquiteturais Inegociáveis

1. **Modularidade Estrita (< 200 linhas por arquivo)**:
   * Nenhum arquivo `.py` ou `.js` deve crescer de forma monolítica. Divida responsabilidades entre: **Model**, **Parser/Helper**, **Service**, **Router** e **Frontend (Tela + Lista/Modal)**.
2. **Zero Hardcode**:
   * Parâmetros de loja, caminhos de banco, margens, senhas iniciais e flags de comportamento devem residir exclusivamente no `.env` e serem lidos via `backend/apis/mysql/orm/config.py` (`settings`).
   * No frontend, use `window.API_URL` (derivado dinamicamente de `window.location.origin`) e `getTerminal()` / `getOperador()` do `state.js`.
3. **Banco Híbrido (MySQL + SQLite) & UUIDs**:
   * Tabelas que trafegam entre servidor central e terminais PDV devem usar **UUID (`max_length=36`)** como chave primária e a flag `sincronizado: int = Field(default=0, index=True)`.
   * Campos de data/hora em strings ISO devem usar `agora_iso()` (`-03:00`); campos `datetime` do SQLAlchemy devem usar `agora_dt()` (respeitando `tzinfo` ou `NaiveDatetime` conforme a definição do modelo).

---

## Roteiro em 7 Passos para uma Nova Funcionalidade

### Passo 1: Modelagem de Dados (`backend/models/model_unificado.py`)
1. Defina a nova classe herdando de `SQLModel, table=True` no `model_unificado.py`.
2. Use `Numeric(15, 2)` para valores monetários, `Numeric(15, 4)` para quantidades/fatores e `Numeric(15, 6)` (ou `10`) para custos unitários.
3. Para textos extensos (como XMLs completos), use `Column(Text().with_variant(LONGTEXT, "mysql"))` para não estourar o limite de 64 KB do `TEXT` no MySQL.
4. **Registro no Startup**: Adicione a tabela na lista `tabelas_oficiais` dentro de `inicializar_bancos()` em `backend/apis/mysql/orm/database_unificado.py`.

### Passo 2: Camada de Serviço (`backend/service/<modulo>_service.py`)
1. Isole toda a regra de negócio e cálculos em uma classe de serviço pura, recebendo `session: Session` no `__init__`.
2. Nunca misture regras de negócio complexas diretamente dentro dos endpoints FastAPI.
3. Garanta operações atômicas usando `session.flush()` para obter IDs intermediários e `session.commit()` apenas ao final da transação.

### Passo 3: Endpoints REST (`backend/apis/retaguarda/<modulo>_router.py`)
1. Crie um `APIRouter` dedicado com prefixo claro (ex.: `prefix="/retaguarda/<modulo>"`).
2. Injete a sessão do banco via `session: Session = Depends(get_session)`.
3. Trate exceções de negócio retornando `HTTPException(status_code=400, detail="...")` com mensagens claras para o usuário e `session.rollback()` em caso de falha.
4. Registre o router no `backend/apis/main.py` com `app.include_router(..., prefix="/api/v1")`.

### Passo 4: Sincronização MySQL ↔ SQLite (`backend/service/sync_*.py`)
1. Se a funcionalidade altera dados consumidos pelo frente de caixa (produtos, estoque, séries, usuários, clientes), inclua as tabelas no serviço de sincronização respeitando a **ordem de Foreign Keys** (Pais antes dos Filhos).
2. Ao editar ou excluir registros no MySQL via Retaguarda, marque `sincronizado = 0` (ou replique a exclusão no SQLite local) para evitar divergência no modo offline.

### Passo 5: Interface Retaguarda (`frontend/js/retaguarda/<modulo>/`)
1. Crie o módulo ES em Vanilla JS exportando a função principal `abrir<Modulo>()` e expondo os métodos no namespace global `window.ret<Modulo> = { abrir: ... }`.
2. Renderize o HTML dentro de `#view-modulo-retaguarda` utilizando as classes padrão do sistema (`.bevel-panel`, `.btn-pdv`, `.tabela-produtos`).
3. Se a tela tiver modal de detalhes ou sub-rotinas extensas, separe em um segundo arquivo (`<modulo>-detalhe.js` ou `<modulo>-lista.js`).
• Validação no Cliente (window.Validadores): Toda tela com campos de data deve utilizar window.Validadores.validarData(this, ...) no onblur e submit para formatar DD/MM/AAAA, bloquear datas incoerentes (ex.: validade anterior à emissão/alteração) e converter via dataBrParaIso() antes de enviar à API.

### Passo 6: Registro no Menu e Carregamento (`main.js` e `auth_retaguarda.js`)
1. Importe o novo módulo JS no `frontend/js/main.js`:
   ```javascript
   import "./retaguarda/<modulo>/<arquivo>.js";
   ```
2. Adicione o item de acesso no menu lateral dentro de `injetarDrawerRetaguarda()` no `frontend/auth_retaguarda.js`, apontando `onclick="window.ret<Modulo>.abrir()"`.

### Passo 7: Documentação, Ajuda & Checklist de Implantação
1. **Manual Embutido (`frontend/js/ui/ajuda-sistema.js`)**: Adicione um tópico no array `TOPICOS_AJUDA` explicando o objetivo da funcionalidade, regras fiscais e atalhos.
2. **Assistente de Implantação (`backend/apis/retaguarda/implantacao_router.py`)**: Se a funcionalidade exigir configuração obrigatória antes da operação da loja, adicione a verificação no checklist do Assistente de Implantação e no `docs/IMPLANTACAO.md`.
3. **Teste de Banco Limpo (Clean Install)**: Sempre valide a funcionalidade apagando o banco de teste e subindo o sistema do zero para garantir que nenhum dado semente (*seed*) ou tabela ficou de fora.
