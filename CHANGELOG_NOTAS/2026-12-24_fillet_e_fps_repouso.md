# Fillet do notch + fps do repouso

## Repouso "poucos frames"
- Causa: cap de 8 fps no orbe/fantasma em repouso, herdado da era --disable-gpu.
  Com a GPU de volta, o canvas pequeno roda liso a 30 fps — cap removido (fpsOcioso=30).
- O mascote segue a 8 fps em repouso (não aparece no repouso mesmo).

## Fillet (cantos superiores côncavos, estilo notch do MacBook)
- `.nucleo.topo`: mask com 4 camadas — dois recortes radiais de --fillet (13 px) nos
  cantos de cima + faixa central + corpo. Efeito: o canto superior "derrete" na borda.
- Só no modo topo; livre/rodapé sem mask. A região clicável cobre os cantos (2 px de
  folga), então clicar no recorte côncavo ainda acerta a ilha — aceitável e documentado.

## Testes
- node --check ok; index.html: ilha.css?v=2026-12-24-fillet + ilha.js?v=2026-12-24-fillet.
