# Dormir/acordar, interrupção de resposta e microfone mais vivo

- `sense/comando_voz.py`:
  - `DESCANSO`/`eh_descanso` ganham frases de "parar de ouvir": "para de ouvir",
    "para de escutar", "vai dormir", "cala a boca", "fica quieto", "silêncio" etc.
  - `eh_acordar(texto)` (novo): só "acorda", "acorda jorge", "bom dia" e
    "pode acordar" tiram o Núcleo do modo dormir.
  - `eh_ruido(texto)` (novo): filtra transcrições-fantasma de respiração e
    créditos automáticos ("hmm", "obrigado.", "legendas", "amara.org", textos
    de 1–2 letras). Confirmações como "sim" continuam valendo.
- `sense/ouvir.py` `EscutaContinua`: novo sinal `nivel` (float) emitido a cada
  bloco de áudio, igual ao `Ouvinte` — a escuta sempre ligada agora move a onda.
- `ui/web_bridge.py`:
  - `_ouvir_fala`: estado `_dormindo` ignora conversa ambiente até "Ok Núcleo,
    acorda"; `eh_ruido` filtra fala-fantasma antes da janela de conversa;
    "Ok Núcleo" no meio da resposta para a fala (`parar_audio` +
    `_ollama_voz.cancel_chat`) e executa o pedido novo (barge-in).
  - `_perguntar_jorge`: com `provedor_llm = openrouter` e chave salva, a
    resposta de voz roda na nuvem (`mind/nuvem.chat`, thread "jorge-nuvem") e
    chega pelo sinal `nuvem_voz_pronta` → `_voz_nuvem_recebida`; sem chave,
    segue no Ollama local. Conserta a lentidão/resposta ruim no modo nuvem, que
    antes ainda usava o modelo local.
  - `PERGUNTA_TELA`: pede análise "com calma" da captura (o que a pessoa parece
    estar fazendo, textos, botões) — pensamento na hora de ver a tela.
- `ui/web/ilha.js`: `voz_nivel` também move as barras `#nucleo-ondas` sob o
  núcleo (ganho 160, apagadas quando o volume é quase zero).
- `tests/test_dormir_interromper.py` (novo, 8 testes): frases de dormir/acordar,
  filtro de ruído, dormir ignora ambiente, barge-in, resposta pela nuvem
  (rede simulada) e sinal `nivel` da escuta contínua.
- `tests/test_jorge_voz.py`: dublê `Falsa` da escuta ganha `nivel`.
- Config: `openrouter_visao = nvidia/nemotron-3.5-super-vl:free` (visão com
  raciocínio, grátis); conversa segue em `qwen/qwen3-next-80b-a3b-instruct:free`.
- Suítes de voz, comando e dormir passam (59 testes).
