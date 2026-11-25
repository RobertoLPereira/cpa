
## 1. Na Barra Inferior (Acima dos Botões F1–F10): Indicador da Natureza da Venda

Logo ao lado de Documento: Não informado, adicione uma etiqueta discreta mostrando a operação ativa e um atalho (ex: [F3] Natureza: VENDA NORMAL):
• Padrão (Verde/Neutro): Operação: VENDA NORMAL (Art. 4º)
• Venda Funcionário / Sócio (Amarelo/Laranja): Operação: VENDA FUNCIONÁRIO (Art. 5º - Base Mercado)
	• Como funciona: O operador pressiona F3 (ou escolhe no [F7] Menu), seleciona "Venda Funcionário / Sócio" (pode pedir senha de supervisor). O caixa cobra o preço com desconto no total, mas envia natureza_codigo: "VENDA_FUNC" para o backend calcular IBS/CBS sobre o valor cheio de tabela.
• Transferência / Doação / Amostra (Azul): Muda a etiqueta para TRANSFERÊNCIA (Art. 6º) ou AMOSTRA GRÁTIS (Art. 6º), alertando visualmente o operador de que aquela operação não é uma venda comum.

## 2. No Lançamento do Item: Prefixo Rápido ou Atalho para "Item Bonificado" (Art. 5º)

Para a regra da bonificação vinculada na mesma nota de venda (onde o brinde sai junto com os itens comprados e não paga IBS/CBS), o operador não pode perder tempo abrindo telas complexas:
• Atalho de Teclado / Prefixo no Campo Cód. EAN / Produto:
	• Se o operador digitar * antes do código de barras (ex: *7891234567890) ou pressionar um atalho como [Ctrl+B] / opção no [F7] Menu, o item entra no carrinho marcado com eh_bonificacao: true.
• Destaque Visual na Bobina (Direita):
	• Na listagem da bobina à direita, o item aparece com valor 0,00 e a tag [BONIF. ART. 5º] logo abaixo da descrição, deixando claro para o cliente e para o caixa que aquele item é bonificado na venda.

## 3. Regra Automática no Cadastro do Produto (Imunidade — Arts. 8º e 9º)

• Para itens imunes (como livros, jornais ou periódicos), o operador de caixa não precisa apertar nada.
• Como o ibscbs_cst e o ibscbs_cclasstrib de imunidade já estão gravados no cadastro do Produto, o backend aplica automaticamente a imunidade ao bipar o código de barras.

Resumo do Fluxo no Teclado do PDV


Situação (LC 214/2025)	Ação do Operador na Tela	Sinalização Visual no PDV
Venda Comum (Art. 4º)	Nenhuma (padrão ao abrir venda)	Operação: VENDA NORMAL
Brinde / Bonificação (Art. 5º)	Digita * + código de barras (ou Ctrl+B)	Tag [BONIF. ART. 5º] na bobina
Venda Funcionário (Art. 5º)	Pressiona [F3] (ou via [F7] Menu)	Faixa amarela VENDA FUNCIONÁRIO
Transferência / Amostra (Art. 6º)	Seleciona via [F3] / [F7] Menu (Emissão NF-e Mod. 55)	Faixa azul TRANSFERÊNCIA / AMOSTRA

## 4 Mapa de Arquivos Envolvidos (Ordem Segura de Execução)


Etapa 1: Camada de Dados (model_unificado.py — Sem impacto no fluxo atual)

• O que muda: Apenas a adição de dois campos opcionais com valor padrão nos schemas Pydantic de entrada:
	• eh_bonificacao: bool = False em ItemCarrinhoInput
	• natureza_codigo: str = "VENDA" em FinalizarVendaInput
• Segurança: Como ambos têm valor padrão (False e "VENDA"), nenhuma chamada atual da API quebra.

Etapa 2: Serviço Fiscal Isolado (natureza_fiscal_service.py — Já criado)

• O que muda: Nada nos arquivos existentes ainda. Esse módulo fica pronto como uma "calculadora isolada" que recebe o item + natureza e devolve NfeItemImposto.

Etapa 3: Serviço de Gravação da Venda (caixa_service.py — Ponto central do Backend)

• Arquivos: backend/apis/caixa_service.py (onde ficam simular_item_cupom e gravar_venda_fiscal).
• O que muda:
	• Em simular_item_cupom: se item.eh_bonificacao == True, zera o valor cobrado no cupom mas marca a flag eh_bonificacao: True no dicionário retornado.
	• Em gravar_venda_fiscal: ao gravar cada NfeItem e NfeItemImposto, usa calcular_imposto_ibscbs_item conforme dados.natureza_codigo (VENDA, VENDA_FUNC, TRANSF, AMOSTRA) e item.eh_bonificacao.
• Segurança: Enquanto o frontend enviar o padrão (VENDA e eh_bonificacao=False), o cálculo matemático permanece idêntico ao atual.

Etapa 4: Interface do Frente de Caixa (frontend — Último passo)

• Arquivos: O HTML/JS da tela do caixa (onde estão os eventos de teclado F1..F12 e a montagem do carrinho).
• O que muda:
	• Leitura do prefixo * no campo Cód. EAN / Produto para marcar eh_bonificacao: true no item.
	• Atalho [F3] (ou item no [F7] Menu) para alternar a natureza_codigo da venda (VENDA / VENDA_FUNC / TRANSF / AMOSTRA) e exibir a faixa indicadora na barra

## Encaixe Limpo no [F7] Menu e na Tela Principal:


1. Frente de Caixa (NFC-e Modelo 65) — Operações de Balcão

O caixa trabalha apenas com três estados possíveis, mantendo a agilidade da leitura por código de barras:
• Estado Padrão (VENDA — Art. 4º): Fluxo normal que já existe hoje.
• Bonificação na Mesma Venda (Art. 5º):
	• Regra de Negócio: Só pode existir se houver pelo menos 1 item pago na mesma nota (se o cupom tiver apenas itens bonificados, deixa de ser bonificação vinculada à venda e passa a ser doação).
	• Fluxo do Operador: Bipa todos os itens normalmente → acessa a opção no menu ([F7] → [F8]) → escolhe "Marcar Item como Bonificação" → digita o número do item na bobina (ex: 002) → supervisor autoriza.
	• Efeito Fiscal & Visual: O item ganha a tag [BONIF. ART. 5º], valor R$ 0,00 no total a pagar, baixa o estoque normalmente e recebe o CST/cClassTrib de bonificação não tributada.
• Venda para Funcionário / Sócio (VENDA_FUNC — Art. 5º):
	• Regra de Negócio: Permite aplicar desconto especial ou vender a preço de custo para colaboradores/sócios, mas o imposto incide sobre o valor cheio de tabela (vuncom).
	• Fluxo do Operador: Acessa ([F7] → [F8]) → escolhe "Venda Funcionário / Sócio" → supervisor autoriza → informa o CPF do funcionário ([F4]) e aplica o desconto ([F11] ou preço especial).
	• Efeito Fiscal & Visual: A barra inferior exibe o aviso Operação: VENDA FUNCIONÁRIO (Art. 5º - Base Mercado); o cliente paga o valor com desconto, mas o XML calcula IBS/CBS sobre o preço original de prateleira.

2. Retaguarda (NF-e Modelo 55) — Saídas Especiais

Fica isolada em um módulo próprio da Retaguarda ("Emissão de NF-e de Saída / Outras Operações"), onde o usuário seleciona o Destinatário (com endereço completo, obrigatório no Modelo 55) e uma das naturezas:
• Transferência entre Estabelecimentos (TRANSF — Art. 6º): CFOP 5152 / 6152, não incidência de IBS/CBS.
• Remessa de Amostra Grátis (AMOSTRA — Art. 6º): CFOP 5911 / 6911, não incidência de IBS/CBS.
• Doação (DOACAO — Art. 5º): CFOP 5910 / 6910, exigindo marcar se é para Parte Relacionada (tributa IBS/CBS sobre valor de mercado) ou Terceiro / Entidade (conforme enquadramento configurado pelo contador).
