# Abrir a ilha a 3 fps — mola virou transform

## Causa
A mola física de abrir/fechar (`passoMola`) escrevia `width`/`height`/`border-radius`
no `#nucleo` a cada requestAnimationFrame: layout + repaint da página inteira ~60x/s
durante a subida. Com qualquer carga na máquina cada quadro custava centenas de ms —
a abertura de ~0,7 s virava ~10 s em câmera lenta a 3 fps.

## Correção
- `moverPara` aplica o tamanho final em um único layout e anima só
  `transform: scale()` via Web Animations (trabalho do compositor, sem layout por quadro).
  transformOrigin acompanha a âncora (base no rodapé, topo nas demais posições) e a
  escala compõe o `translateX(-50%)` de centralização.
- Removidos `passoMola`, `MOLA_ABRIR`, `CURVA_FECHAR`, `bezier`, `tween` e os campos
  de velocidade da `mola` (nada mais os usava).
- Região clicável cobre o maior retângulo durante a animação e encolhe ao terminar,
  como antes.
- `web_island.py`: `_tela_salva` — a ilha volta para o monitor em que estava ao salvar
  (antes sempre voltava para o principal). Se o monitor foi desligado, cai no principal.

## Testes
- tests/test_web_island.py: 77 passaram, 1 skip.
