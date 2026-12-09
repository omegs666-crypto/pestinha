# Ilha sem personas e atualização estável do Spotify

## Alterações

- Mascote e slot do Jorge ficam ocultos permanentemente na barra flutuante; a transferência do Jorge para o cabeçalho do chat continua funcionando.
- A leitura GSMTC do player e a leitura UI Automation das letras agora são independentes. Uma chamada lenta do Spotify não mantém `LeitorMidia` ocupado e não congela o fluxo de metadados.
- A UI Automation roda em uma thread daemon dedicada, inicializa COM no próprio thread, consulta com intervalo mínimo de 5 segundos e associa cada resultado ao app/faixa/artista que o solicitou. Resultados atrasados de outra faixa são descartados.
- A leitura de sessão GSMTC tem timeout de 2,5 s, menor que o intervalo de polling de 3 s, para o próximo ciclo poder tentar novamente.
- Uma falha isolada de leitura preserva o último estado bom; duas falhas consecutivas limpam a sessão, evitando piscar por um timeout transitório.
- A letra aparece como “Lendo letras…” enquanto a consulta está pendente; o painel não reutiliza a linha de uma faixa anterior.

## Arquivos

- `pestinha/ui/web/ilha.css`: oculta mascote/Jorge apenas na barra da ilha, preservando o Jorge no chat.
- `pestinha/ui/web/index.html`: invalida o cache visual.
- `pestinha/ui/web/ilha.js`: mostra o estado pendente das letras.
- `pestinha/ui/web_bridge.py`: separa thread de letras, valida identidade e trata falhas transitórias da sessão.
- `pestinha/sense/midia_sessao.py`: aplica timeout à leitura WinRT e mantém a thread principal de mídia leve.
- `tests/test_midia_sessao.py` e `tests/test_web_island.py`: cobrem timeout, falha transitória e descarte de resultado atrasado.
- `CHANGELOG.md`: registra a alteração.
