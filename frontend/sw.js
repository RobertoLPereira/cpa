const CACHE_NAME = "pdv-modular-v1";
const CACHE_PREFIX = 'pdv-modular-';

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys().then((cacheNames) => {
      return Promise.all(
        cacheNames
          .filter((name) => name.startsWith(CACHE_PREFIX) && name !== CACHE_NAME)
          .map((name) => caches.delete(name))
      );
    })
  );
});

// Adicionamos o icon.png na listade recursos locais que o navegador vai guardar em cache
const ASSETS_TO_CACHE = [
    "./",
    "./index.html",
    "./auth_retaguarda.js",
    "./nfe_400.jpg",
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
    "./js/operacoes/venda.js",
    "./js/operacoes/gaveta.js",
    "./js/retaguarda/produtos.js",
    "./js/retaguarda/importa-nfe.js",
    "./js/retaguarda/usuarios.js",
    "./js/retaguarda/regras-ncm.js",
    "./js/retaguarda/posicao-caixa.js",
    "./js/retaguarda/crud-caixa.js",
    "./js/retaguarda/caderneta-contador.js",
    "./js/ui/ajuda-sistema.js",
    "./js/ui/danfe-nfce.js",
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
    "./js/retaguarda/emissor-nfe-saida.j",
    "./js/retaguarda/relatorio-notas.js",
    "./js/retaguarda/pacote-contador.js",
    "./js/retaguarda/danfe-a4.js",
    "./js/retaguarda/entradaEstoque/importa-nfe_compra.js",
    ".js/retaguarda/entradaEstoque/importa-nfe-detalhe.js",
    ".js/retaguarda/implantacaoSistema/assistente-implantacao.js",
    ".js/retaguarda/contas_pagar/contas-pagar.js",
    ".js/retaguarda/inventariocbs/inventario-cbs-detalhe.js",
    ".js/retaguarda/inventariocbs/inventario-cbs.js",
    ".js/retaguarda/sped_fiscal/sped-fiscal.js",
    ".js/retaguarda/pardigital/pardigital.js",
    "manifest.json",
    "icone.svg"
];

// Instalação do PWA: Armazena a interface de forma estável
self.addEventListener("install", (e) => {
    e.waitUntil(
        caches.open(CACHE_NAME).then((cache) => {
            console.log("[PWA Cache] Armazenando interface local para contingência.");
            return cache.addAll(ASSETS_TO_CACHE);
        })
    );
});

// Ativação do PWA: Limpa caches antigos do terminal automaticamente
self.addEventListener("activate", (e) => {
    e.waitUntil(
        caches.keys().then((keys) => {
            return Promise.all(
                keys.map((key) => {
                    if (key !== CACHE_NAME) {
                        return caches.delete(key);
                    }
                })
            );
        })
    );
});

// Interceptação de Requisições: Serve os arquivos visuais locais instantaneamente
self.addEventListener("fetch", (e) => {
    // Permite que chamadas para a API local passem direto sem validação de cache
    if (e.request.url.includes("/api/v1/")) {
        return;
    }
    
    e.respondWith(
        caches.match(e.request).then((cachedResponse) => {
            return cachedResponse || fetch(e.request);
        })
    );
});
