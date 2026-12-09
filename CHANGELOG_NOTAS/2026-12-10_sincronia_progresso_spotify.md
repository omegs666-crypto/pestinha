# Sincronia do progresso do Spotify

## Problema

O cartão reiniciava a contagem interpolada em toda atualização recebida. Alterações de letra, volume ou capa podiam reancorar o relógio mesmo quando o Windows repetia a mesma posição da faixa, fazendo o progresso exibido ficar para trás do Spotify.

## Correção

- O relógio do progresso agora é reancorado apenas quando a faixa muda, o estado tocar/pausar muda ou a posição reportada pelo Windows avança/muda de forma relevante.
- Atualizações de letras, volume, capa e outros metadados preservam a interpolação já em curso.
- A posição continua limitada à duração e pausada quando a sessão informa reprodução pausada.
- O cache visual do JavaScript foi invalidado.

## Validação

- Regressão em `tests/test_web_island.py` verifica que a função `aoMidia` não zera o relógio em atualizações de metadados.
- Validar com Spotify em reprodução real continua recomendado para confirmar o estado publicado pelo Windows Media Session no computador.
