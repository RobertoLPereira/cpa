const CACHE_NAME = "pdv-modular-v71";
const CACHE_PREFIX = "pdv-modular-";

const ASSETS_TO_CACHE = [
  "./",
  "./index.html",
  "./auth_retaguarda.js",
  "./nfe_400.jpg",
  "./manifest.json",
  "./icone.svg",
  "./css/temas.css",
  "./css/base.css",
  "./css/layout.css",
  "./css/modais.css",
  "./js/ui/validadores.js",
  "./js/main.js",
  "./js/state.js",
  "./js/ncm-setores.js",
  "./js/api.js",
  "./js/ui/bobina.js",
  "./js/ui/danfe-nfce.js",
  "./js/ui/modal-universal.js",
  "./js/ui/modal-busca.js",
  "./js/ui/modal-pagamento.js",
  "./js/ui/modal-reimp.js",
  "./js/ui/ajuda-sistema.js",
  "./js/ui/menu-retaguarda.js",
  "./js/operacoes/venda.js",
  "./js/operacoes/gaveta.js",
  "./js/retaguarda/produtos.js",
  "./js/retaguarda/importa-nfe.js",
  "./js/retaguarda/usuarios.js",
  "./js/retaguarda/regras-ncm.js",
  "./js/retaguarda/posicao-caixa.js",
  "./js/retaguarda/crud-caixa.js",
  "./js/retaguarda/caderneta-contador.js",
  "./js/retaguarda/cronograma-reforma.js",
  "./js/retaguarda/cancelamento-nfe.js",
  "./js/retaguarda/emitente.js",
  "./js/retaguarda/numeracao-nfe-lista.js",
  "./js/retaguarda/numeracao-nfe.js",
  "./js/retaguarda/movimento-periodo.js",
  "./js/retaguarda/recebimentos-periodo.js",
  "./js/retaguarda/saneamento-fiscal.js",
  "./js/retaguarda/ncm-tipi-setores.js",
  "./js/retaguarda/base-ncm-admin.js",
  "./js/retaguarda/malha-compras.js",
  "./js/retaguarda/simulador-cotacao.js",
  "./js/retaguarda/radar-compras.js",
  "./js/retaguarda/naturezas-fiscais.js",
  "./js/retaguarda/emissor-nfe-saida.js",
  "./js/retaguarda/relatorio-notas.js",
  "./js/retaguarda/pacote-contador.js",
  "./js/retaguarda/danfe-a4.js",
  "./js/retaguarda/entradaEstoque/importa-nfe_compra.js",
  "./js/retaguarda/entradaEstoque/importa-nfe-detalhe.js",
  "./js/retaguarda/implantacaoSistema/assistente-implantacao.js",
  "./js/retaguarda/contas_pagar/contas-pagar.js",
  "./js/retaguarda/inventariocbs/inventario-cbs-detalhe.js",
  "./js/retaguarda/inventariocbs/inventario-cbs.js",
  "./js/retaguarda/sped_fiscal/sped-fiscal.js",
  "./js/retaguarda/pardigital/pardigital.js",
  "./js/retaguarda/precificacao/precificacao-rt.js",
  "./js/retaguarda/precificacao/precificacao-rt-cadastros.js",
  "./js/retaguarda/servico/ordem-servico.js",
  "./js/retaguarda/servico/catalogo-servicos.js",
  "./js/retaguarda/servico/parametros-nfse.js",
  "./js/ui/destinatario/crud-destinatario.js",
];

self.addEventListener("install", (e) => {
  self.skipWaiting();
  e.waitUntil(
    caches.open(CACHE_NAME).then((cache) => {
      console.log("[PWA Cache] Armazenando interface local v2.");
      return cache.addAll(ASSETS_TO_CACHE);
    })
  );
});

self.addEventListener("activate", (e) => {
  e.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(
        keys
          .filter((key) => key.startsWith(CACHE_PREFIX) && key !== CACHE_NAME)
          .map((key) => caches.delete(key))
      )
    )
  );
  self.clients.claim();
});

self.addEventListener("fetch", (e) => {
  if (e.request.url.includes("/api/v1/")) return;
  e.respondWith(
    caches.match(e.request).then((cachedResponse) => cachedResponse || fetch(e.request))
  );
});
