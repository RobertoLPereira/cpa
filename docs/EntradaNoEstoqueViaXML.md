## O que deve ser gravado na entrada via XML:

1. Arquivo XML original e protocolo

• **XML completo autorizado**: guardar o arquivo .xml íntegro e assinado, com o protocolo de autorização da SEFAZ (é o documento fiscal válido perante o Fisco).
• **Chave de acesso (44 dígitos)**: chave única para consulta, cruzamento e rastreabilidade.
• **Dados de identificação e datas**: modelo (ex.: 55), série, número da nota, natureza da operação, data/hora de emissão, data de entrada/saída e data efetiva da entrada no estoque.
• **Manifestação do destinatário**: registro do evento (ex.: ciência ou confirmação da operação) e data/protocolo, quando aplicável.

2. **Dados do emitente e do destinatário**

• Emitente (fornecedor): CNPJ, inscrição estadual (IE), razão social/nome, UF e endereço.
• Destinatário: CNPJ/IE da empresa que recebeu a mercadoria.
## Item de atenção:
3. **Itens da nota e conversão para o estoque**

Para cada produto (det/prod), vale gravar tanto o que veio na nota quanto como entrou no sistema:
• Identificação na NF-e: número do item (nItem), código do produto no fornecedor (cProd), descrição, NCM, CEST, CFOP da nota e códigos de barras (cEAN e cEANTrib).
• Unidades e quantidades: unidade comercial (uCom), quantidade comercial (qCom), valor unitário (vUnCom), unidade tributável (uTrib), quantidade tributável (qTrib) e valor unitário tributável (vUnTrib).
• Vínculo e conversão no sistema: ID do produto interno, fator de conversão aplicado, quantidade convertida que entrou no estoque e custo unitário/médio apurado na entrada.

4. Impostos e totais (por item e da nota)

• Tributos de cada item: CST/CSOSN e valores/bases/alíquotas de ICMS, ICMS-ST (incluindo base retida/ST quando houver), IPI, PIS e COFINS — além de campos da reforma tributária (IBS/CBS), quando presentes no XML.
• Despesas acessórias no item e no total: frete (vFrete), seguro (vSeg), desconto (vDesc), outras despesas (vOutro), valor total dos produtos (vProd) e valor total da NF-e (vNF).

5. Cobrança, transporte e rastreabilidade

• Financeiro / duplicatas: número, vencimento e valor das parcelas/duplicatas (cobr/dup), quando houver integração com contas a pagar.
• Transporte: modalidade do frete (modFrete), dados do transportador e volumes, se relevante para frete/auditoria.
• Auditoria interna: usuário que lançou, data/hora da gravação e status da entrada (rascunho, conferida, lançada ou cancelada).
