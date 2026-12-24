# Hub: hero por aba + ícones coloridos no menu

## O que mudou
- Banner hero agora mostra o título e o subtítulo do grupo ativo (o mesmo
  `g.sub` que já aparecia no cabeçalho) — antes repetia "Olá!" em todas as abas.
- `pintarLateral`: cada grupo ganha um chip quadrado arredondado (22px) com cor
  própria (a mesma do fantasma do grupo) e glifo SVG stroke 1.8 — personas,
  nota musical, pílula, dock, fantasma (Jorge), abas, alvo (Núcleo), relógio,
  mais (Outras), grade (Páginas).
- `hub.css`: `.hub-ico` + alinhamento do botão (ícone, nome, contagem à direita).

Verificado ao vivo: aba Música mostra título/sub correto, brilho verde no
banner, fantasma verde, 10 chips renderizados.
