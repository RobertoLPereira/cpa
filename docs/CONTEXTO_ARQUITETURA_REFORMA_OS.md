# CONTEXTO TÉCNICO & ARQUITETURA — PDV/RETAGUARDA REFORMA TRIBUTÁRIA & ORDEM DE SERVIÇO

## 1. Diretrizes Gerais do Projeto
- **Stack:** Python (FastAPI + SQLModel + lxml + signxml + ReportLab) | Bancos híbridos (SQLite offline-first + MySQL central) | Frontend Vanilla JS modular (`retaguarda/*.js`, `ui/*.js`).
- **Regra de Entrega de Código:** Enviar arquivos maiores divididos em blocos curtos (**máximo ~85–95 linhas por bloco**) para evitar cortes/quebras de indentação no canvas.
- **Princípio Zero Hardcode:** Nenhuma alíquota, data de vigência, URL de webservice, código de serviço, fator de redução ou parâmetro de ramo de atividade deve ficar chumbado no código. Tudo deve ser dirigido por tabelas de apoio com CRUD na retaguarda.

---

## 2. O que Já Foi Implementado e Validado

### A. Motor de Precificação & Auditoria Reforma Tributária (LC 214/2025)
- **Models & Seed (`backend/models/precificacao_rt_models.py`):**
  - `VigenciaTributariaRT`: `id`, `data_inicio`, `data_fim`, `tributo` (`IBS_ESTADUAL`, `IBS_MUNICIPAL`, `CBS`, `IBS_PLENO`, `ICMS_REDUZIDO`, `PIS_COFINS`, `IPI`, `IS`), `aliquota_base`, `fator_reducao`, `tipo_incidencia` (`POR_DENTRO`, `POR_FORA_BASE_IBSCBS`, `POR_FORA_FINAL`, `CUSTO_ENTRADA`), `compensavel_legado`.
  - `RegraCreditoRegime`: `id`, `regime_tributario_id` (`1`=SN, `2`=Presumido, `3`=Lucro Real), `tributo`, `gera_credito_entrada`, `recolhe_por_fora_saida`.
- **Service (`backend/services/precificacao_service.py`):**
  - `auditar_nota_fornecedor()`: Valida a base limpa (`vProd + Frete + Outros - Desc - ICMS - PIS - COFINS`) e detecta sobrepreço quando o fornecedor calcula IBS/CBS "por dentro".
  - `apurar_custo_liquido_entrada()`: Expurga créditos conforme regime e vigência. Trava crédito de IBS/CBS em 2026 (`compensavel_legado == True`) e bloqueia crédito/débito de ICMS quando há `ICMS-ST > 0` (simétrico entre Metodologia Antiga e Reforma).
  - `calcular_preco_reforma_tributaria()`: Markup divisor para legados remanescentes + Imposto Seletivo (`IS`) integrando a base do IBS/CBS (`vBC = Preço Base + IS`) + multiplicador IBS/CBS por fora (considerando `pRedAliq`).
- **Router & Frontend:**
  - `backend/apis/retaguarda/precificacao_router.py` (`/api/v1/retaguarda/precificacao`).
  - `retaguarda/precificacao-rt.js`: Simulador comparativo (Antigo vs. Reforma), leitor de XML NF-e, modal sobreposto no cadastro de produtos (`abrirModalProduto`) e abas de Vigências/Regras.
  - `backend/apis/importa_nfe_router.py` + `retaguarda/importa-nfe.js`: Integrados ao motor dinâmico com inputs `Desp. Operac. (%)` e `Margem Lucro (%)` + exibição de alertas de auditoria.

### B. Módulo de Ordem de Serviço (Peças + Serviços) & NFS-e
- **Models & Seed (`backend/models/ordem_servico_models.py`):**
  - `Servico`: `id`, `codigo`, `descricao`, `item_lc116`, `cnae`, `valor_unitario`, `aliquota_iss`, `iss_retido`, `ibscbs_cst`, `ibscbs_cclasstrib`, `ibscbs_pred`, `ibs_pibsuf`, `ibs_pibsmun`, `cbs_pcbs`, `ativo`.
  - `Nfse`: Documento fiscal de serviço (`numero_nfse`, `codigo_verificacao`, `competencia`, `cmun_prestacao`, `xmun_prestacao`, `uf_prestacao`, `item_lc116`, `cnae`, `discriminacao`, `v_servicos`, `v_deducoes`, `v_bc_iss`, `aliq_iss`, `v_iss`, `iss_retido`, `v_liquido`, `v_bc_ibscbs`, `v_ibs`, `v_cbs`, `xml_nfse`).
  - `OrdemServico` e `OrdemServicoItem`: Orçamento/Pedido híbrido (`PECA` vinculada a `Produto` + `SERVICO` vinculado a `Servico`), com vínculos fiscais `nfe_pecas_id` (Mod. 55 ou 65) e `nfse_id`.
- **Router & Frontend:**
  - `backend/apis/retaguarda/ordem_servico_router.py` (`/api/v1/retaguarda/os`): CRUD de Serviços, CRUD de OS, faturamento desmembrado (baixa estoque de peças + gera `Nfe` Mod. 55/65 + chama `emitir_nota()` usando `CERTIFICADO_PASTA`/`CERTIFICADO_PFX`/`CERTIFICADO_SENHA` do `.env` + gera `Nfse` + PDF DANFE 80mm).
  - `retaguarda/servico/ordem-servico.js`: Tela única de OS com busca híbrida, modal de pagamento (`tpag` + Mod. 55/65), impressão térmica 80mm (`DANFSE + OS`) e catálogo de serviços.

---

## 3. Próximas Tarefas (Foco da Nova Conversa — Zero Hardcode + Multi-Ramo)

1. **Ajuste de CSS & Novos Campos no Cadastro do Emitente (`emitente.js` + model `Emitente`):**
   - Corrigir grid da Seção 1 para não cortar o `<select>` de `Regime Tributário (CRT)`.
   - Adicionar campos configuráveis por empresa: `im` (Inscrição Municipal), `ramo_atividade` (`COMERCIO` | `OFICINA_OS` | `SERVICOS_SAUDE`), `despesas_operacionais_padrao_pct`, `margem_lucro_padrao_pct`.
2. **Completar CRUDs de Todas as Tabelas Variáveis (Backend + Frontend):**
   - **`ParametroNfseMunicipio` (Nova tabela):** Configurar por município/provedor (`cmun`, `municipio`, `uf`, `provedor_nfse` [`NACIONAL` | `ABRASF` | `IPM`], `url_homologacao`, `url_producao`, `serie_rps`, `ultimo_rps`, `aliquota_iss_padrao`, `reter_irrf_pct`, `reter_csrf_pct`) para eliminar hardcode de Florianópolis/SC e permitir emissão NFS-e em qualquer município/ramo (incluindo Saúde/Dentistas).
   - **`RegraCreditoRegime` (`precificacao_router.py` + `precificacao-rt.js`):** Liberar `POST`/`PUT`/`DELETE` e checkboxes editáveis na UI.
   - **`VigenciaTributariaRT` (`precificacao-rt.js`):** Adicionar formulário/botão `+ Nova Vigência` e botão `Excluir` na aba de vigências.
   - **`Servico` (`ordem_servico_router.py` + `ordem-servico.js`):** Incluir campos de Reforma Tributária (`ibscbs_cst`, `ibscbs_cclasstrib`, `ibscbs_pred` ex: 60% Saúde, `iss_retido`) no formulário de cadastro, além de edição (`PUT`) e exclusão lógica (`DELETE`). Aplicar `ibscbs_pred` no cálculo de `_gerar_nfse_servicos`.
   - **`RegraIbscbsNcm`:** Criar CRUD administrativo na retaguarda para manutenção das regras por NCM/Anexo da LC 214/2025.
3. **Adaptação Multi-Ramo na Tela de OS (`ordem-servico.js`):**
   - Ler `ramo_atividade` do Emitente para adaptar rótulos (ex: Paciente/Procedimento/Dente-Face quando `SERVICOS_SAUDE` ou Equipamento/Defeito quando `OFICINA_OS`) e ocultar emissão de NF-e de peças quando for clínica/prestador puro.
