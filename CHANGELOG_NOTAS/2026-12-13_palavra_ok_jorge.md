# Palavra de ativação "Ok Jorge" (primeiro passo do agente de voz)

## O que mudou
- Nova função `extrair_comando` (`pestinha/sense/comando_voz.py`): a frase que começa com
  "Ok Jorge" (sem acento, pontuação ou caixa) vira o comando; sem a palavra, não vira nada.
- Nova origem de gatilho nas Automações (Fluxos): **"Comando \"Ok Jorge\""**, com o evento `comando`.
  Assim você cria um fluxo, filtra pelo que vem depois da palavra e libera ou bloqueia no diagrama.
- As automações de voz que já existiam (evento `voz`) não mudam.

## Detalhes técnicos
- `pestinha/ui/web_bridge.py`: `_voz_para_automacao` continua disparando `voz` e, quando a frase
  começa com a palavra, também dispara `comando` com o texto que vem depois.
- `pestinha/automacao/catalogo.py`: `GATILHOS` ganha `comando`.
- `tests/test_comando_voz.py`: testes da extração, do catálogo e do disparo pela ponte.
