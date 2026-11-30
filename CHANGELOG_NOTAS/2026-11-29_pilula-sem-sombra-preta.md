# 2026-11-29 — Pílula sem sombra preta

## O que mudou

- Removida a sombra externa preta forte da pílula (`0 18px 42px ...`), que
  criava a mancha escura ao redor/abaixo da ilha e podia ser cortada pela
  região de janela mascarada.
- Mantida a profundidade com três camadas internas sutis: contorno de vidro,
  reflexo superior e tonalidade ciano inferior. A aura colorida existente
  permanece; não foi alterado nenhum comportamento de animação.
- Atualizado o cache-buster do CSS para o WebEngine carregar o estilo novo.
- Adicionado teste para impedir a volta de sombra externa preta no núcleo.

## Arquivos

- `pestinha/ui/web/ilha.css`
- `pestinha/ui/web/index.html`
- `tests/test_web_island.py`
