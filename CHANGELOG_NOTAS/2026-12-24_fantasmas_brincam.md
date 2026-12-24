# Fantasmas do Hub: rosto consertado + brincadeiras

## Correções
- Olhos/boca "sumidos": os canvases têm 96px de backing mas o desenho usava
  w/h=48 — o fantasma ocupava 1/4 da área e os olhos viravam pontos de ~1px.
  Agora `desenhar` recebe `cv.width/cv.height` reais (o mesmo no logo do menu).
- `fantasma.js`: `lookX/lookY` NaN/Infinito (rect zerado em mousemove) não
  envenenam mais a posição dos olhos para sempre — guard com isFinite + reset.
- Sorrisinho de descanso nos estados idle/listening/thinking (some dormindo e
  no erro), como no Coucou.

## Animações novas (hub.html)
- Brincadeira a cada ~3-7s: dois fantasmas se encaram (olhar mútuo), um fala
  (boca animada), o outro pensa, os dois correm um pro outro e se EMPURRAM —
  deslocamento horizontal por mola própria + squash de colisão.
- Clique em qualquer fantasma: "amasso" individual mantido.
