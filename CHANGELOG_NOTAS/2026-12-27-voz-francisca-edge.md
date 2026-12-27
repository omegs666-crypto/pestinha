# Voz do Núcleo: Francisca (Edge TTS pt-BR)

## Motivação
A voz feminina do pacote Kokoro (pf_dora) soa com sotaque espanhol. A Francisca
(`pt-BR-FranciscaNeural`, Edge TTS/Microsoft) é pt-BR nativo e natural — a mesma
base usada pela voz do projeto Ultrón.

## O que mudou
- `pestinha/sense/falar.py`: `EDGE_VOZES` (francisca/antonio), `edge_disponivel()`,
  `motor_pronto(escolha)`, `sintetizar_edge()` (Edge TTS → MP3 → WAV via soundfile)
  e `sintetizar_escolha()` — voz Edge sem internet cai para o Kokoro. `Sintetizador`
  aceita a escolha em texto (sid inteiro continua valendo).
- `pestinha/ui/web_bridge.py`: `_falar_fixa` usa `motor_pronto(genero)` (Edge não
  exige o pacote Kokoro); `estado_voz_tts` expõe `"edge"`; voz do Telegram também
  segue a voz escolhida.
- `index.html` + `ilha.js`: terceiro botão "Francisca" no controle segmentado da
  ficha (tooltip "precisa de internet"); botões desabilitam por motor (Kokoro sem
  pacote / Edge sem lib); aviso de download do Kokoro só aparece quando a voz
  escolhida precisa dele.
- `requirements.txt`: `edge-tts>=7.2.8`, `soundfile>=0.14.0`.

## Fallbacks
Edge TTS falha (sem net) → Kokoro → voz do sistema (System.Speech/Maria).

## Verificação
- `test_falar.py` 8/8 (4 novos: despacho Edge, fallback, não-vazamento, motor_pronto).
- `test_web_island.py` atualizado (botões masc/fem/francisca).
- Prova real: `sintetizar_escolha('...', 'francisca')` gerou WAV de ~95 KB no Python do app.
