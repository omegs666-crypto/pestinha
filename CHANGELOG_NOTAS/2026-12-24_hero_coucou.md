# Hero do Hub: port do hero.ts do Coucou

## Arquitetura (dois canvas sobrepostos + rAF compartilhado)
- `hero-back`: fundo #020203, gradiente linear no canto + radial que "respira"
  (sin t*0.9) na cor do grupo ativo, e ~40 partículas que sobem devagar,
  cintilam por fase e FOEM do cursor (empurrão até 140px, brilho até 200px).
- `hero-troupe`: o elenco (trio creme/cor-do-grupo/rosa em tamanhos 66/52/44)
  ANDANDO no chão do banner: alvos aleatórios com pausa, quica a cada passo,
  pulos balísticos (hopV -900dt) com squash ao pousar, sombra elíptica no chão,
  eventos aleatórios (pulo grande, "fala" com boca, aceno, pensar), olhos que
  seguem o cursor sobre a faixa ou a direção da caminhada. Clique perto = slap
  + pulo de susto. Trocar de grupo = todos pulam comemorando + cor nova.
- Um rAF só desenha fundo, elenco e logo; para quando a janela fica oculta.
- `hub.css`: hero com canvases absolutos, texto por cima (só o CTA clicável),
  altura 168px.

Verificado ao vivo: partículas cintilando, fantasmas em posições diferentes
entre frames (andaram), sombras no chão, rosto nítido.
