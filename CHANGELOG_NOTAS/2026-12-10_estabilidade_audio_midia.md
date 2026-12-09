# Estabilidade da tela de mídia

## Causa identificada

Ao a sessão de mídia parar, `_midia_lida` atualizava o estado no thread da interface. `_sincronizar_captura` pedia interrupção à captura loopback e chamava `QThread.wait()` nesse mesmo thread. O `wait()` ficava aguardando o `soundcard.record()` retornar, podendo congelar a ilha durante a pausa/parada. Além disso, os níveis de áudio chegavam à página em todos os quadros capturados, gerando atualizações desnecessárias no WebEngine.

## Correção

- A interrupção da captura loopback agora é assíncrona; a interface não espera o worker terminar.
- Enquanto uma captura anterior está encerrando, uma nova só é iniciada após o sinal `finished`, evitando capturas concorrentes.
- Ao fechar a ilha, o estado de mídia é limpo e os workers em encerramento são aguardados no fluxo de shutdown.
- Os eventos de nível enviados à página são limitados a 15 por segundo; a análise de áudio e as animações continuam funcionando.

## Validação

- `tests/test_web_island.py`: 61 passaram, incluindo testes que garantem que parar a captura não chama `wait()` no fluxo interativo e que a emissão de níveis respeita o limite de 15 Hz.
- Suíte completa: 626 passaram, 5 foram ignorados e 1 teste de geometria do WebEngine falhou; o módulo da ilha passou isoladamente, mas ainda não confirmei a causa da falha na suíte completa.
- `node --check`, Pyflakes, compilação Python e `git diff --check` passaram.
- Não foi feito teste de reprodução real do Spotify.
