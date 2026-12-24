# Fantasma compartilhado + fantasma animado no Hub (estilo Coucou)

## O que mudou
- `web/fantasma.js` (novo): `window.criarFantasma()` — o renderer Coucou que
  estava preso dentro do `ilha.js`. Novo param `cor` tinge o corpo (gradiente),
  novo `impulso()` dá o "amasso" (squish) de mola.
- `ilha.js`: a função local virou um shim que delega ao compartilhado — ilha e
  chat seguem iguais.
- `hub.html`: fantasma de 56px no cabeçalho do Hub. Cor por grupo (personas
  lilás, música verde, ilha azul, dock laranja, jorge âmbar, abas turquesa,
  núcleo rosa, histórico cinza, outras menta, páginas creme). Trocar de grupo =
  troca de cor + quica + fala breve; o olhar segue o mouse; clicar amassa e fala.
- `hub.js`: a troca de grupo dispara `hubFantasma.escolher(id)`.
- `index.html`: carrega `fantasma.js` antes do `ilha.js`.

Verificado ao vivo: janela do Hub renderiza o fantasma verde no grupo Música e a
ilha mantém o fantasma (`window.criarFantasma` ativo nas duas páginas).
