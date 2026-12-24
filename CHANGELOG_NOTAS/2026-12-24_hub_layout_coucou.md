# Hub com layout estilo Coucou

## O que mudou
- `hub.html`: estrutura nova — menu lateral com logo (mini-fantasma + "Núcleo"),
  campo "Buscar ajustes" que filtra os grupos, e banner hero com saudação,
  descrição, botão "Abrir o chat com o Jorge" e um trio de fantasmas animados
  (creme, laranja, rosa; o do meio assume a cor do grupo ativo).
- `hub.css`: bloco "Janela do Hub (layout Coucou)" escopado em
  `body > .pagina-hub` — não vaza para a ilha. Fundo #0b0b0d, lateral #0f0f12,
  itens arredondados com contagem discreta, hero com gradiente escuro→âmbar,
  lista com espaçamento generoso.
- `web_island.py`: janela do Hub 940×580 (antes 820×540) para acomodar o banner.
- `tests/test_animacao_escuta.py`: marcadores do fantasma agora buscados em
  `fantasma.js` (renderer compartilhado desde a extração).

Verificado ao vivo via debug port: menu + busca + 10 grupos, hero com 3
fantasmas, fantasma do meio verde ao abrir o grupo Música, 19 cartões em Páginas.
