# Grade de wallpapers sobreposta (vista compacta)

## Problema
Na aba Wallpapers do painel compacto, os tiles ficavam uns por cima dos outros:
as linhas do `display:grid` tinham ~3.5px porque este WebEngine ignora a altura
dos itens no cálculo das linhas (mesmo com aspect-ratio e espaçadores).

## Correção
`.cp-wall-grade` virou `display:flex; flex-wrap:wrap` — a linha do flex acompanha
a altura real do item. `.cp-wall` tem `flex: 0 0 calc(25% - 4.5px)` (4 por linha)
+ `aspect-ratio: 16/9`. Verificado medindo rects reais: passo de linha 63px,
sem sobreposição.
