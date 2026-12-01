# 2026-12-01 — Arquitetura da vista da rede (sem desenho)

## Mudanças
- Novo `pestinha/ui/rede_vista.py` com a classe `Vista`, que guarda:
  - **Expandir:** `alternar_expansao` guarda o tamanho normal e devolve o tamanho expandido (até 1500×900, dentro da tela).
  - **Zoom:** `ampliar` escala entre 0,5 e 3,0 e mantém parado o ponto sob o cursor. Caixas e conexões passam pela mesma conversão (`para_tela`/`caixa_tela`).
  - **Mover livre:** `mover` altera a posição de um nó em coordenadas de mundo; `conexao` recalcula a curva a partir dos nós atuais, então a linha acompanha o nó.
- Novo `tests/test_rede_vista.py` com 8 casos (expansão, zoom, limites, conexão que segue o nó).

## Não incluído
- Nenhuma mudança em `monitor.py` ou em qualquer tela. A ligação ao desenho e aos eventos do mouse fica para a próxima etapa.
