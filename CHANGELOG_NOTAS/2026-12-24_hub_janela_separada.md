# Hub como janela separada (estilo Coucou: ilha + Hub)

## O que mudou
- `web/hub.html` (novo): página própria do Hub — mesma ponte (`QWebChannel`),
  CSS `ilha.css`+`hub.css` e o `hub.js` intacto. Os ganchos que na ilha vinham do
  `ilha.js` viram pedidos à ponte (`abrir_vista`, `pedir_aba`, `hub_definir`).
- `web_bridge.py`: sinal `hub_pedido` + slots `abrir_hub()` (a página pede o Hub),
  `abrir_vista(v)` (a janela pede vista na ilha) e `pedir_aba(a)` (aba da compacta).
- `web_island.py`: `abrir_hub()` cria/abre `QMainWindow` 820x540 com hub.html na
  mesma ponte; conectada ao `hub_pedido`.
- `ilha.js`: `mostrarVista('hub')` com ponte ativa → `ponte.abrir_hub()` (a vista
  interna vira fallback se a ponte ainda não subiu). Novo `window.nucleoIlha.abrirVista`
  para a janela do Hub abrir vistas na ilha.

Verificado ao vivo: clicar no Hub abre a janela separada renderizando grupos e
cartões com dados reais da mesma ponte.
