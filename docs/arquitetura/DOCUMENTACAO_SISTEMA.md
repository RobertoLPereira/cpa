# Documentação Técnica — Sistema PDV & Retaguarda Fiscal (Reforma Tributária 2026)

## 1. Visão Geral e Arquitetura
Sistema de Frente de Caixa (PDV) e Retaguarda Administrativa desenvolvido com foco em operação resiliente (Online/Offline), emissão fiscal (NF-e Modelo 55 e NFC-e Modelo 65) e adequação às regras da Reforma Tributária (LC 214/2025 — IBS/CBS).

- **Backend:** Python 3 + FastAPI + SQLModel + SQLAlchemy + Uvicorn.
- **Frontend:** HTML5, CSS3, JavaScript ES Modules (Vanilla) + Service Worker (PWA).
- **Persistência Híbrida (Offline-First):**
  - **SQLite Local:** Operação contínua no PDV mesmo sem internet (`sincronizado = 0`).
  - **MySQL Central:** Sincronização automática em segundo plano (`BackgroundTasks`) via `sync_service.py` sempre que o servidor central estiver acessível.

---

## 2. Estrutura de Diretórios

```text
D:\cpa\
├── backend\
│   ├── apis\
│   │   ├── caixa\
│   │   │   ├── __init__.py
│   │   │   ├── notas_routes.py     # Reimpressão, detalhes e transmissão SEFAZ
│   │   │   ├── sync_service.py     # Sincronização SQLite -> MySQL
│   │   │   ├── turno_routes.py     # Suprimento, Sangria, Leitura X, Turnos e CRUD Caixa
│   │   │   └── vendas_routes.py    # Cálculo de cupom, fechamento de venda e Caderneta
│   │   ├── caixa_routes.py         # Roteador agregador (/api/v1/caixa)
│   │   ├── caixa_service.py        # Motor fiscal, cálculos IBS/CBS e gravação de venda
│   │   └── mysql\orm\              # Conexão dupla (SQLite/MySQL) e configurações (.env)
│   ├── models\
│   │   └── model_unificado.py      # Modelos SQLModel e Schemas Pydantic
│   └── suporte\
│       ├── assinador_sefaz.py      # Assinatura XML-DSig e geração de QR Code NFC-e
│       ├── gerador_xml.py          # Montagem do XML layout 4.00 (com grupos IBSCBS)
│       ├── pdv_emissor.py          # Orquestrador de emissão e contingência offline
│       └── transmissor_sefaz.py    # Comunicação SOAP 1.2 mTLS (Certificado A1)
└── frontend\ (ou pasta web servida)
    ├── index.html
    ├── auth_retaguarda.js          # Tela de login, Ajuda e Drawer lateral da Retaguarda
    ├── sw.js                       # Cache PWA (atualizar CACHE_NAME a cada deploy)
    └── js\
        ├── main.js                 # Orquestrador de eventos e atalhos F1..F12
        ├── state.js                # Estado global do PDV e formatadores
        ├── api.js                  # Cliente HTTP centralizado
        ├── operacoes\
        │   ├── venda.js            # Fluxo de venda, desconto, acréscimo e preço zerado
        │   └── gaveta.js           # Abertura/Fechamento às cegas, Suprimento, Sangria, Leitura X
        ├── ui\
        │   ├── ajuda-sistema.js    # Manual interativo acessível na tela de Login
        │   ├── bobina.js           # Renderização do cupom térmico e alertas visuais
        │   ├── modal-busca.js      # Pesquisa rápida de produtos [F1]
        │   ├── modal-pagamento.js  # Fechamento de venda [F8], troco e Caderneta (tPag 05)
        │   ├── modal-reimp.js      # Reimpressão e retransmissão [F7 -> F3]
        │   └── modal-universal.js  # Modal genérico de entrada de dados e senha gerente
        └── retaguarda\
            ├── caderneta-contador.js # Consolidação mensal e exportação CSV para contador
            ├── crud-caixa.js         # Manutenção administrativa da tabela caixa
            ├── importa-nfe.js        # Importação de XML de compra
            ├── posicao-caixa.js      # Painel gerencial de turnos e diferenças de caixa
            ├── produtos.js           # Cadastro de produtos e tributação
            └── usuarios.js           # Gestão de operadores e permissões
```

---

## 3. Principais Tabelas do Banco de Dados
- **`emitente`:** Dados fiscais da loja (CNPJ, IE, CRT, endereço, `csc_id`, `csc_token`).
- **`produto`:** Cadastro de mercadorias, estoque, fator de conversão (`-CX`/`-CD`), tributação ICMS/PIS/COFINS e alíquotas IBS/CBS.
- **`nfe`, `nfe_item`, `nfe_item_imposto`, `nfe_pagamento`:** Cabeçalho, itens, impostos detalhados e formas de pagamento das vendas (incluindo status `CADERNETA` e `CADERNETA_FATURADA`).
- **`nfe_numeracao`:** Controle sequencial de numeração por modelo (`55`/`65`), série e ambiente (`tpAmb`).
- **`caixa`:** Controle de turnos (`ABERTO`/`FECHADO`), fundo de troco (`valor_abertura`), sangrias, suprimentos, apuração às cegas (`valor_fechamento`) e quebra (`diferenca`).
- **`suprimento` / `sangria`:** Movimentações avulsas de numerário autorizadas por supervisor.
- **`usuarios`:** Operadores do PDV e usuários da Retaguarda com controle de grupo e permissões.
## 4. Regras de Negócio e Fluxos Operacionais

### 4.1 Controle de Turnos (Abertura e Fechamento às Cegas)
- **Bloqueio de Venda sem Turno:** O PDV verifica a tabela `caixa` antes de iniciar qualquer venda. Se não houver registro com `status = 'ABERTO'` para o terminal, exige a abertura.
- **Abertura (`[F7] -> [F5] Abre Caixa`):** Registra o fundo de troco (`valor_abertura`) e altera dinamicamente o botão para **`[F5] Fechar Caixa`**.
- **Fechamento às Cegas (`[F7] -> [F5] Fechar Caixa`):** O operador informa os valores contados fisicamente por modalidade (*Dinheiro, Fiado/Caderneta, Maquininha Crédito/Débito, Cheques, PIX, Outros*) sem visualizar o esperado previamente. O sistema confronta `Total Informado - (Abertura + Vendas + Suprimentos - Sangrias)`, grava a `diferenca` e imprime o comprovante na bobina.

### 4.2 Produto com Preço Zerado no Cadastro
- Ao bipar um item cujo preço seja `<= 0,00`, o sistema **não** abre modais bloqueantes.
- O campo `#txt-preco-unit` recebe destaque visual sutil (âmbar suave), foco automático e máscara de moeda em tempo real.
- Ao confirmar com **ENTER**, o item entra no cupom com `preco_incluido_manualmente = True`, a venda é recalculada e uma tarefa em segundo plano (`BackgroundTasks`) atualiza o cadastro do produto no SQLite e no MySQL.

### 4.3 Venda na Caderneta (Fiado com Faturamento Mensal pelo Contador)
- No pagamento (`[F8]`), ao escolher **`05 - Caderneta / Fiado`**, o PDV exige CPF/CNPJ e Nome do cliente.
- A venda baixa estoque, contabiliza no turno do caixa e imprime comprovante para assinatura na bobina, mas **não transmite à SEFAZ na hora** (`status_sefaz = 'CADERNETA'`).
- Na Retaguarda (**Relatórios -> Fechamento Caderneta**), o gestor consolida o período por cliente, exporta a planilha **CSV (UTF-8 BOM)** com todos os dados fiscais (NCM, CFOP, CST, ICMS, PIS, COFINS, IBS/CBS) para o contador emitir a NF-e consolidada e baixa o lote como `CADERNETA_FATURADA`.

### 4.4 Regras Fiscais — Reforma Tributária 2026 (LC 214/2025)
- **Base de Cálculo IBS/CBS:** Deduz tributos "por dentro" (`vProd - ICMS - PIS - COFINS`).
- **Enquadramento por NCM:** Aplica reduções dos anexos da LC 214/2025 (`regras_ibscbs_ncm`) ou alíquotas padrão de teste 2026 (`IBS UF 0,10%` + `CBS 0,90%`).
- **Total da Nota (`vNF`):** Conforme Art. 348 §1º, IBS e CBS são destacados de forma informativa e **não somam** ao total cobrado do consumidor em 2026.

---

## 5. Mapa de Endpoints Principais (`/api/v1/caixa`)
- `POST /calcular-cupom`: Simula itens, calcula tributos e atualiza preços zerados em background.
- `POST /finalizar-venda`: Grava venda, baixa estoque, transmite à SEFAZ (ou grava `CADERNETA`) e sincroniza.
- `GET /turno/status/{numero_caixa}` | `POST /turno/abrir` | `POST /turno/fechar-cego`: Gestão completa de turnos.
- `POST /suprimento` | `POST /sangria` | `GET /leitura-x`: Movimentações de gaveta e relatório parcial.
- `GET /retaguarda/posicao-caixas` | `GET|POST|PUT|DELETE /crud`: Monitoramento e manutenção administrativa de caixas.
- `GET /retaguarda/caderneta-contador` | `POST /retaguarda/caderneta-contador/baixar`: Consolidação e baixa mensal da caderneta.
- `GET /notas-reimpressao` | `GET /notas/{id}/detalhes-reimpressao` | `POST /notas/{id}/transmitir`: Reimpressão e contingência.

---
## 6. Malha de preço fiscal

1. Identifique a causa da divergência

• Aumento no custo do fornecedor: O valor unitário do produto veio mais caro na nota, derrubando a sua margem de lucro abaixo do limite permitido.
• Impostos e despesas acessórias: Frete, IPI, ICMS-ST ou DIFAL somados ao custo na entrada elevaram o preço final do item.
• Erro de fator de conversão: A nota veio em "Caixa" (CX) e o sistema deu entrada como "Unidade" (UN), distorcendo o custo unitário e disparando a malha.

2. Como liberar a nota (Ações no ERP)

• Recalcular o preço de venda: Na tela de formação de preços ou conferência da entrada, aplique o markup ou a margem padrão sobre o novo custo para atualizar o valor na gôndola/sistema.
• Aprovar com senha de supervisor: Caso decida manter o preço de venda atual (absorvendo a redução de margem por estratégia comercial), solicite a liberação da malha via senha gerencial.
• Corrigir o cadastro da entrada: Se o problema foi conversão de embalagem (ex: 1 caixa com 12 unidades), ajuste o fator de multiplicação antes de concluir a entrada.

3. Extração e Cálculo do Custo Líquido (Regra Reforma Tributária)
• Apure o Custo Líquido Efetivo: Subtraia do valor do item os tributos recuperáveis (crédito financeiro de IBS e CBS destacados na nota, além de ICMS/PIS/COFINS residuais durante a transição) e some os custos não recuperáveis (frete, seguro, despesas acessórias e Imposto Seletivo, se houver).
• Considere o Regime do Fornecedor: Se o fornecedor for do Simples Nacional (recolhimento padrão via DAS), o crédito aproveitável de IBS/CBS será menor do que de um fornecedor do Regime Regular — o que encarece o seu custo líquido real.

4. Nova Fórmula de Formação de Preço (Cálculo "Por Fora")

Diferente do modelo antigo (onde o imposto era calculado "por dentro"), o IBS e a CBS são somados ao final sobre o preço líquido desejado. O motor do seu PDV deve seguir esta estrutura:
 **1. Preço de Venda Líquido (Base):**
\(\text{Preço Líquido}=\frac{\text{Custo\ Líquido Unitário}}{1-(\%\text{Despesas\ Variáveis}+\%\text{Margem\ Lucro\ Desejada})}\)
(Nota: durante o período de transição de 2027 a 2032, se houver incidência residual de ICMS/ISS "por dentro", o percentual deles ainda entra no divisor acima).
**2. Preço Final ao Consumidor (Gôndola/PDV):**
\(\text{Preço Final}=\text{Preço Líquido}\times (1+\%\text{IBS}+\%\text{CBS})\)

**3. Algoritmo da Malha (Conferência Histórica Produto × Fornecedor)**

Antes de gravar a entrada no estoque, sua rotina deve consultar a última entrada válida (SELECT ... ORDER BY data_entrada DESC LIMIT 1) filtrando por ID_PRODUTO e CNPJ_FORNECEDOR.

**Regras de Bloqueio e Alerta (Gatilhos):**

• Variação de Custo Líquido: Comparar Custo_Liquido_Atual vs. Custo_Liquido_Anterior. Se ultrapassar a tolerância parametrizada (ex: > 3%), disparar alerta de reajuste real.
• Erosão de Margem: Simular a venda com o Preco_Venda_Atual do PDV frente ao novo custo e às novas alíquotas de saída. Se a margem cair abaixo do piso cadastrado, travar a nota na malha.
• Perda de Crédito Tributário: Comparar Credito_IBS_CBS_Atual vs. Anterior. Se o fornecedor reduziu o repasse de crédito (mudança de regime ou classificação fiscal cClassTrib), alertar o comprador mesmo que o preço bruto da nota pareça igual.


**4. Painel de Decisão para Próximas Compras (KPIs na Tela)**

Para ajudar na negociação com fornecedores, exiba um resumo comparativo na tela de conferência da nota:

Indicador	Última Compra	Nota Atual	Impacto / Ação Sugerida
Valor Unitário Bruto	R$ 100,00	R$ 102,00	Aumento nominal de +2,0%
Crédito Tributário (IBS/CBS)	R$ 18,00	R$ 12,00	Alerta: Perda de R$ 6,00 em crédito fiscal
Custo Líquido Real	R$ 82,00	R$ 90,00	Aumento real de +9,75% (base para negociação)
Preço Sugerido (Nova Regra)	R$ 135,00	R$ 148,17	Necessário reajustar gôndola ou negociar bonificação
Impacto no Caixa (Split Payment)	—	R$ 28,15	Valor retido automaticamente na liquidação da venda


## 7. Cálculo do Custo Líquido e Formação de Preço

O cálculo varia conforme o regime tributário da loja (destinatário 03540677000100). Simulando uma margem líquida desejada de 30% e despesas variáveis de 5%:

Etapa do Cálculo	Loja no Lucro Real (Crédito Integral)	Loja no Simples Nacional (Sem Crédito de ICMS/PIS/COFINS)
Custo Bruto Unitário	R$ 152,96	R$ 152,96
(-) Créditos Recuperáveis / UN	- R$ 32,01 (ICMS + PIS + COFINS + IBS + CBS)	- R$ 1,20 (Apenas IBS + CBS, se optar por regime regular de IVA)
(=) Custo Líquido Real / UN	R$ 120,95	R$ 151,75
Preço Líquido Base (Custo ÷ 0,65)	R$ 186,08	R$ 233,47
(+) IBS + CBS Saída (1,0% teste 2026)	+ R$ 1,86	+ R$ 2,33
(=) Preço Final Sugerido (PDV)	R$ 187,94	R$ 235,80

(Nota: Como a embalagem é de 10KG (FRUTAS CRISTALIZADAS 10KG SICOLA) e a unidade da nota é UN, se o seu cliente vende fracionado por quilo no PDV, o sistema deve aplicar o fator de conversão ÷ 10 antes de sugerir o preço de gôndola: R$ 18,79/kg no Lucro Real ou R$ 23,58/kg no Simples).

## 8. Regra da Malha de Auditoria (Comparativo Produto × Fornecedor)

Ao gravar essa entrada no banco, sua rotina deve salvar um snapshot dos indicadores e compará-los com a última entrada registrada para CNPJ = 81611931001019 e EAN = 7896798110006:
**1. Malha de Despesas Acessórias (Frete + Outros):**
	• Nesta nota, o frete (R$ 15,60) e outras despesas (R$ 2,99) adicionaram +2,49% ao custo do produto (R$ 3,72 por caixa de 10kg).
	• Regra: Se (vFrete + vOutro) / vProd subir em relação à compra anterior, disparar alerta de encarecimento logístico.
**2. Malha de Diferimento / Crédito Fiscal (CST 51 e cClassTrib):**
	• O fornecedor aplicou diferimento parcial de ICMS (29,4118%). Se na nota anterior o diferimento era maior (ou menor), o crédito de ICMS muda mesmo com o preço de tabela congelado.
	• Da mesma forma, valide se o cClassTrib (000001) e os valores de <vIBS> e <vCBS> mantiveram a proporção esperada.
**3. Malha de Preço de Venda (Trava de Gôndola):**
	• O sistema pega o Preco_Venda_Atual cadastrado no PDV, desconta o IBS/CBS de saída (1% em 2026, subindo gradualmente a partir de 2027) e confronta com o novo Custo_Liquido_Unitario (R$ 120,95 ou R$ 151,75).
	• Se a margem resultante for menor que a margem mínima do grupo/NCM (20060000), o sistema bloqueia a efetivação da nota até que o usuário aprove o novo preço sugerido ou autorize a venda com margem reduzida.

## 9. Guia Rápido de Manutenção e Deploy
1. **Atualização de Arquivos Frontend (PWA):** Sempre que alterar qualquer arquivo `.js`, `.css` ou `.html`, incremente a constante `CACHE_NAME` no `sw.js` (ex: `cpa-pdv-cache-v4`) e faça *Unregister* do Service Worker em **F12 → Application → Service Workers** nos terminais.
2. **Certificado Digital A1:** Configurar `CERTIFICADO_PFX` e `CERTIFICADO_SENHA` no `.env` do backend.
3. **Série de Homologação vs. Produção:** Recomenda-se utilizar uma série exclusiva de homologação (ex: `serie = 9` ou `900`) para testes em `tpAmb = 2`, preservando a sequência oficial da `serie = 1` em produção.

## Rotas para gerar a venda
 **Backend**
  - vendas_routes.py -> gravar_venda_fiscal(session, dados, itens_calc) -> emitir_nota(...) (em backend/suporte/pdv_emissor.py) -> gerar_qrcode_nfce(...).