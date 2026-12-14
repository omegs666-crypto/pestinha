# Escuta contínua: "Ok Jorge" sem apertar botão

## O que mudou
- Nova escuta contínua (`EscutaContinua`, em `pestinha/sense/ouvir.py`): o microfone fica aberto,
  detecta cada fala com o mesmo detector do botão e só transcreve. A transcrição só segue para o
  Pestinha se a frase começar com "Ok Jorge". O áudio fica só na memória.
- A escuta pausa enquanto o botão de voz está em uso e volta quando ele termina.
- Nova permissão `escuta_jorge` (padrão: ligada), com interruptor no Hub, no grupo Jorge:
  "Ouvir 'Ok Jorge' o tempo todo".
- A frase captada pela escuta passa pela mesma trilha da voz: comandos viram nós no fluxo, perguntas
  vão ao Jorge, e a resposta é falada.

## Detalhes técnicos
- `pestinha/config.py`: `escuta_jorge` nos padrões.
- `pestinha/ui/web_bridge.py`: `_sincronizar_escuta` (liga/desliga conforme a permissão, o modelo de
  voz e o botão), `_ativacao_voz`, e a escuta encerrada no `shutdown`.
- `pestinha/ui/web/hub.js`: interruptor no grupo Jorge.
- Testes: `tests/test_jorge_voz.py` (permissão, pausa e disparo da ativação).

## Privacidade
- A escuta é ligada por padrão, como você pediu. O interruptor no Hub desliga.
- Nenhum áudio é gravado em disco; a transcrição é local (Parakeet).
