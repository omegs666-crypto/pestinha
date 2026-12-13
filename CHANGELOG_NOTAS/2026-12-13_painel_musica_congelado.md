# Painel do Spotify congelado ao tocar

## Problema
- Com a faixa tocando, o painel da música ficava parado: o tempo não andava e a ilha não recebia
  novas leituras do Windows. Com a faixa pausada, funcionava.

## Causa
- Ao começar a tocar, o Pestinha inicia a captura de áudio (WASAPI loopback, para a animação).
- Os sinais dessa captura (`niveis`, `conectado`, `erro`) estavam ligados a métodos do `Ponte`,
  que é registrado no QWebChannel. Os métodos não tinham `@Slot`, e a partir daí a página deixava
  de receber qualquer sinal Python→JavaScript (mídia, estado do pet, etc.).
- Medido no WebEngine: depois de iniciar a captura, um sinal de estado não chegava mais ao JS;
  com os mesmos sinais ligados por lambda, ou com os métodos decorados, a página continuava atualizando.

## Mudanças
- `pestinha/ui/web_bridge.py`: `_captura_conectada_slot`, `_captura_erro` e `_niveis_captura`
  recebem `@Slot`, como os demais slots do Ponte.
- `tests/test_hub_musica.py`: teste que inicia a captura e confirma que um sinal de estado ainda
  chega à página. Sem a correção, o teste falha.
