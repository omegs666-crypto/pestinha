# Fechar a ilha sem esticar o conteúdo

## Problema
Ao fechar, o corpo ia direto ao tamanho pequeno e a animação ampliava de ~8x até 1x
(`scale(de/alvo) -> 1`), esticando o orbe/barra na tela.

## Correção (`ilha.js`, `moverPara`)
Fechar espelha abrir: o corpo permanece no tamanho grande e ENCOLHE por
`transform: scale(1) -> scale(alvo/de)` (compositor, sem layout por quadro); ao
terminar aplica o tamanho real e solta a animação no mesmo instante. Abrir segue igual.
