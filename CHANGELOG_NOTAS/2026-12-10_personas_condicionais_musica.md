# Personas condicionais durante reprodução de mídia

## Correção

- O mascote e Jorge ficam visíveis normalmente na ilha quando não há mídia tocando.
- Ao começar uma reprodução de mídia, os dois fazem um pequeno salto e desaparecem; após a animação, deixam de ocupar espaço na cápsula.
- Ao pausar/parar ou perder a sessão de reprodução, reaparecem com uma animação curta.
- O modo acompanha o estado `tocando` da sessão de mídia, não o estado de leitura de letras.
- O Jorge transferido para o cabeçalho do chat não é ocultado pelo seletor da ilha.

## Arquivos

- `pestinha/ui/web/ilha.css`: animações de saída/retorno e ocultação após a saída.
- `pestinha/ui/web/ilha.js`: transições de estado para reprodução, pausa e parada.
- `pestinha/ui/web/index.html`: invalidação do cache dos recursos.
- `tests/test_web_island.py`: regressão para o comportamento condicional.
- `CHANGELOG.md`: registro da correção.
