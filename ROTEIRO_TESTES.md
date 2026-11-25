# Roteiro Completo de Testes — Sistema PDV & Retaguarda Fiscal (v2.0)

> **Preparação Antes dos Testes:**
> 1. Abra o DevTools (**F12 → Application → Service Workers**) e confirme que a versão mais recente do `sw.js` está ativa.
> 2. Permita pop-ups para `http://localhost` no navegador (necessário para abrir as janelas de impressão térmica 80mm).

---

## Módulo 1: Tela de Login, Ajuda e Seleção de Terminal
- [ ] **1.1. Carga Dinâmica de Terminais:** Na tela de login, verifique se o seletor exibe os caixas reais configurados indicando o status atual (`ABERTO` ou `Fechado`) e a `Série` ativa no banco (ex: `Caixa 01 (Fechado • Série 9)`).
- [ ] **1.2. Central de Ajuda Interativa:** Clique em **`❓ Manual e Atalhos do Sistema (Ajuda)`** na tela de login.
  - Navegue pelas 4 abas (*Atalhos F1..F12*, *Abertura e Fechamento*, *Preço Zerado e Caderneta*, *Reforma 2026*).
  - Pesquise termos na barra de busca (ex: `sangria`, `caderneta`, `IBS`) e feche com **ESC**.
- [ ] **1.3. Autenticação:** Faça login com um operador válido e confirme o carregamento do terminal e série corretos.

---

## Módulo 2: Controle de Turnos (Abertura, Movimentações e Fechamento às Cegas)
- [ ] **2.1. Bloqueio de Venda com Caixa Fechado:** Com o turno fechado, tente bipar um item ou clicar em **Iniciar Venda**.
  - *Resultado esperado:* O sistema alerta que o caixa está fechado e solicita o **Fundo de Troco** para abrir.
- [ ] **2.2. Abertura de Caixa (`[F7] -> [F5]`):** Informe um fundo de troco (ex: `R$ 100,00`).
  - *Resultado esperado:* Grava na tabela `caixa` com `status = 'ABERTO'` e altera o botão `[F5]` para **`[F5] FECHAR CAIXA`** (fundo vermelho suave).
- [ ] **2.3. Suprimento (`[F7] -> [F1]`) e Sangria (`[F7] -> [F2]`):**
  - Registre um suprimento (`R$ 50,00`) e uma sangria (`R$ 20,00`). Valide a solicitação de senha de gerente para operadores comuns.
- [ ] **2.4. Leitura X (`[F7] -> [F6]`):** Emita a Leitura X e confira o resumo parcial impresso na bobina.
- [ ] **2.5. Fechamento às Cegas (`[F7] -> [F5] FECHAR CAIXA`):**
  - Informe os valores contados fisicamente nas 6 modalidades (*Dinheiro, Fiado/Caderneta, Maquininha, Cheques, PIX, Outros*) sem ver o saldo esperado previamente.
  - *Resultado esperado:* Atualiza `status = 'FECHADO'`, grava `valor_fechamento` e `diferenca`, abre a janela de impressão do **Cupom de Fechamento 80mm** e restaura o botão `[F5]` para **`[F5] ABRE CAIXA`**.

---

## Módulo 3: Operações de Venda e Impressão Térmica no PDV
- [ ] **3.1. Atalhos de Cupom (`F1`, `F2`, `F4`, `F5`, `F6`, `F11`, `F12`):**
  - Teste busca de produtos (**`F1`**), quantidade fracionada (**`F2`**), CPF/CNPJ (**`F4`**), cancelamento de item (**`F5`**), cancelamento de venda (**`F6`**), desconto com senha gerente (**`F11`**) e acréscimo antes do 1º item (**`F12`**).
- [ ] **3.2. Produto com Preço Zerado (`0,00`):**
  - Bipe um produto com preço `0,00`. Confirme que **não** abre modal: o cursor vai direto para o campo **Preço Unitário** (destaque âmbar), formata centavos enquanto digita e, ao pressionar **ENTER**, lança o item e atualiza o cadastro em segundo plano.
- [ ] **3.3. Emissão Fiscal NFC-e (`[F8]` — Dinheiro / PIX / Cartão):**
  - Finalize uma venda à vista (testando troco no Dinheiro).
  - *Resultado esperado:* SEFAZ retorna **`cStat 100 (AUTORIZADA)`**, baixa o XML, abre a impressão térmica **DANFE NFC-e 80mm com QR Code** e decrementa o estoque.
- [ ] **3.4. Venda na Caderneta / Fiado (`[F8]` -> `05 - Caderneta / Fiado`):**
  - Finalize uma venda escolhendo **`05 - Caderneta / Fiado`**.
  - *Resultado esperado:* Exige CPF/CNPJ e Nome do cliente, grava com `status_sefaz = 'CADERNETA'` (**sem** enviar à SEFAZ na hora), baixa estoque e imprime o vale de assinatura na bobina.
- [ ] **3.5. Reimpressão e Contingência (`[F7] -> [F3]`):**
  - Filtre por *Todas*, *Autorizadas* e *Pendentes*; valide a visualização na bobina, download do XML e impressão do DANFE 80mm.
## Módulo 4: Cadastros Base da Retaguarda
- [ ] **4.1. Dados do Emitente (`• Dados do Emitente`):**
  - Abra a tela, confira se os dados da empresa, regime tributário (`CRT`) e `CSC ID / CSC Token` carregam corretamente.
  - Altere um campo (ex: telefone ou nome fantasia), salve e confirme a replicação no SQLite e no MySQL.
- [ ] **4.2. Produtos, Importação XML e Usuários:**
  - Valide consulta/edição de produto, importação de XML de compra e cadastro/permissão de operadores.

---

## Módulo 5: Movimentações Fiscais e Cancelamento SEFAZ
- [ ] **5.1. Cancelamento de NF-e / NFC-e (`• Cancelamento NF-e/NFC-e` — Evento `110111`):**
  - **Atenção aos Prazos Legais SEFAZ:**
    - **NFC-e (Modelo `65`):** Até **30 minutos** após a autorização (`cStat 100`).
    - **NF-e (Modelo `55`):** Até **24 horas** após a autorização (sem circulação da mercadoria).
  - **Teste Positivo (Dentro do Prazo):** Emita uma NFC-e no PDV, abra **Cancelamento NF-e/NFC-e**, informe justificativa com no mínimo 15 caracteres e envie.
    - *Resultado esperado:* SEFAZ retorna **`cStat 135` (Evento registrado e vinculado)**, a nota muda para `CANCELADA` e o estoque dos itens é estornado automaticamente (tanto local quanto no MySQL central).
  - **Teste Negativo (Fora do Prazo):** Tente cancelar uma nota autorizada há mais de 30 minutos (NFC-e).
    - *Resultado esperado:* SEFAZ bloqueia com rejeição de prazo expirado (`cStat 501` / `220`).

---

## Módulo 6: Relatórios Gerenciais e Ciclo Financeiro da Caderneta
- [ ] **6.1. Posição de Caixa (`• Posição Caixa`):**
  - Filtre por data e status (*Todos / Abertos / Fechados*), confira os 5 cards de resumo e clique em **`🖨️ Cupom`** em um turno fechado para validar a reimpressão 80mm.
- [ ] **6.2. Movimento no Período (`• Movimento no Período`):**
  - Filtre o período, confira os totais por modalidade de pagamento, o somatório informativo de `IBS + CBS` e exporte o **CSV**.
- [ ] **6.3. Fechamento Mensal Caderneta -> Contador (`• Fechamento Caderneta (Contador)`):**
  - Consolide o período, valide o agrupamento de itens e tributos por cliente, baixe a **Planilha Contador (CSV)** e teste o botão **`✔ Marcar como Faturado (Contador)`** (`status_sefaz = 'CADERNETA_FATURADA'`).
- [ ] **6.4. Recebimentos de Caderneta & Contas a Receber (`• Recebimentos Caderneta (Período)`):**
  - **Aba 1 (Saldos em Aberto):** Confira o saldo devedor de cada cliente (*Total Comprado - Total Pago*). Clique em **`💰 Receber / Baixar`**, registre um pagamento parcial ou total (ex: em Dinheiro ou PIX) e valide a impressão do **Recibo 80mm** e a redução imediata do saldo devedor.
  - **Aba 2 (Relatório no Período):** Filtre por data e forma de pagamento e reimprima o recibo.

---

## Módulo 7: Administração, Cronograma 2026–2033 e Contingência Offline
- [ ] **7.1. Numeração NF-e/NFC-e (`• Numeração NF-e/NFC-e`):**
  - Crie ou edite uma série (ex: `Série 9` em `2 - Homologação`), faça Logoff/Login no PDV e confirme que a nova venda assume a série e o próximo número configurado.
- [ ] **7.2. Cronograma Reforma Tributária 2026–2033 (`• Cronograma Reforma (2026–2033)`):**
  - Abra a grade anual (2026 a 2033), verifique o destaque no ano vigente e teste a edição das alíquotas de referência (`IBS UF`, `IBS Mun`, `CBS`, `Redução ICMS` e flag `Soma no Total vNF`).
- [ ] **7.3. CRUD de Turnos de Caixa (`• Cadastro / Turnos de Caixa`):**
  - Teste inclusão/edição manual e confirme o bloqueio de exclusão para turnos com status `ABERTO`.
- [ ] **7.4. Resiliência Offline (SQLite ↔ MySQL):**
  - Pare o serviço MySQL, faça uma abertura de caixa e uma venda no PDV (`sincronizado = 0`).
  - Religue o MySQL, execute uma nova operação e confirme que clientes, notas, baixas/estornos de estoque, recebimentos e turnos de caixa sobem automaticamente para o MySQL central (`sincronizado = 1`).

---

## 7. Checklist Oficial de Implantação em Novo Cliente (Go-Live)

Siga esta ordem rigorosa ao instalar o sistema em uma nova loja para garantir conformidade com a SEFAZ e a Reforma Tributária (LC 214/2025):

### Etapa 1: Infraestrutura e Credenciais Fiscais
- [ ] **1.1. Banco de Dados e `.env`:** Configurar conexão MySQL central e SQLite local (`database_unificado.py`), quantidade de caixas (`TOTAL_CAIXAS_LOJA`) e caminho/senha do Certificado Digital A1 (`CERTIFICADO_PFX` / `CERTIFICADO_SENHA`).
- [ ] **1.2. Dados do Emitente (`Retaguarda → Dados do Emitente`):**
  - Preencher CNPJ, Razão Social, Inscrição Estadual (IE), Endereço completo com Código IBGE do Município (`cMun`) e Regime Tributário (`CRT`: `1 = Simples Nacional` ou `3 = Regime Normal`).
  - Cadastrar o **ID Token CSC** e o **CSC Token** da SEFAZ estadual para geração válida do QR Code da NFC-e.
- [ ] **1.3. Numeração e Ambiente (`Retaguarda → Numeração NF-e/NFC-e`):**
  - Configurar os terminais (`CAIXA-01`, `CAIXA-02`...), modelos (`65` NFC-e / `55` NF-e), séries e iniciar sempre em **`2 - Homologação`** para validação inicial.

### Etapa 2: Carga e Saneamento Fiscal do Cadastro de Produtos
- [ ] **2.1. Carga Inicial de Mercadorias:** Importar os XMLs de compras do cliente (`Retaguarda → Importar XML Compra`) ou migrar a base legada para a tabela `produto`.
- [ ] **2.2. Auditoria e Normalização em Lote (`Retaguarda → Saneamento Fiscal (Implantação)`):**
  - Executar a auditoria para detectar cadastros mal formatados herdados de sistemas antigos:
    1. Corrigir códigos de barras internos ou dígitos verificadores inválidos para **`SEM GTIN`** (evita rejeição `cStat 611`).
    2. Alinhar `CST/CSOSN` e `CFOP` ao `CRT` do emitente (`102`/`500` para Simples Nacional; `00`/`60` para Regime Normal).
    3. Enquadrar automaticamente todos os produtos nas regras da **Reforma Tributária (`LC 214/2025`)**, preenchendo `CST` (`000`/`200`), `cClassTrib` e reduções de alíquota por NCM.
  - Revisar manualmente os itens apontados com **NCM inválido ou genérico** (`00000000`, `99999999`, menos de 8 dígitos).

### Etapa 3: Homologação Assistida e Virada para Produção
- [ ] **3.1. Teste Ponta a Ponta em Homologação (`tpAmb = 2`):**
  - Abrir turno de caixa (`[F7] -> [F5]`), testar venda com preço zerado, emitir uma NFC-e teste (`cStat 100`), validar impressão térmica 80mm com QR Code, testar cancelamento dentro de 30 minutos (`cStat 135`) e fechar o turno às cegas.
- [ ] **3.2. Virada para Produção (`tpAmb = 1`):**
  - Na tela **Numeração NF-e/NFC-e**, ajustar a **Série oficial de Produção**, informar o **Último Nº Emitido** no sistema anterior do cliente (para manter a sequência fiscal sem salto/duplicidade) e alterar o ambiente para **`1 - Produção`**.
  - Realizar Logoff (`[F10]`) e Login nos terminais PDV para carregar a série e o ambiente de produção.
