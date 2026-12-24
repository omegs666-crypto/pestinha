# Fechar a ilha sem esticar o conteúdo

## Problema
Ao fechar, o corpo ia direto ao tamanho pequeno e a animação ampliava de ~8x até 1x
(`scale(de/alvo) -> 1`), esticando o orbe/barra na tela.

## Correção (`ilha.js`, `moverPara`)
Fechar espelha abrir: o corpo permanece no tamanho grande e ENCOLHE por
`transform: scale(1) -> scale(alvo/de)` (compositor, sem layout por quadro); ao
terminar aplica o tamanho real e solta a animação no mesmo instante. Abrir segue igual.

## Revisão: recorte em vez de escala
Escalar deformava o conteúdo (orbe achatado, ombros do notch gigantes). Agora
`moverPara` anima `clip-path: inset(... round r)`: o corpo fica no maior dos dois
tamanhos e só o recorte vai de um formato ao outro; ao fim aplica o tamanho real.
Conteúdo nunca é esticado. Ombros somem durante o movimento (classe `animando`).
Verificado com capturas reais da janela (abrir e fechar).

## Conteúdo "quebrando para a direita" ao fechar (vista compacta)
`compacta.css` condicionava o layout da vista compacta (corpo sem dock, left:12px)
a `.nucleo.aberto[data-vista="compacto"]`. Ao fechar, `.aberto` sai na hora e o
corpo voltava a `left:72px` e o dock reaparecia, deslocando o conteúdo ~46px para
a direita durante o recorte. Seletores de `.dock`/`.corpo` agora não dependem de `.aberto`.

## Ombros do notch não somem mais ao minimizar
Antes eles eram escondidos (`animando`) durante o movimento. Agora, em topo/rodapé,
o `clip-path` é um `path()` com a silhueta inteira (pílula + ombros côncavos) e os
`::before/::after` animam `translateX` (via `pseudoElement`) acompanhando as laterais.
Verificado com capturas reais do fechamento.
