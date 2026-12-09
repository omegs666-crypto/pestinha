# Ajuste visual da barra de mídia

## O que mudou

- A barra de progresso usa o espaço livre entre as informações da faixa e os controles, aproximando-se do layout de referência.
- O marcador ficou maior e os tempos atual/total passaram de 9 px para 12 px.
- A posição apresentada continua ligada ao tempo real informado pelo player; nenhum deslocamento visual simula uma busca.

## Validação

- Regressão da estrutura da barra, centralização, tamanho do marcador e legibilidade dos tempos.
- Testes da ilha, verificação da sintaxe JavaScript, Pyflakes e `git diff --check`.
