# Faixa de escuta visível na ilha + visão da tela local primeiro

Causa raiz da "animação que nunca aparecia": as barras `#nucleo-ondas` ficavam em `bottom:-20px`
dentro de `.nucleo` (46 px, `overflow:hidden`), ou seja, eram cortadas. E o estado "ouvindo" só ligava
depois do "Ok Núcleo" ser transcrito, nunca enquanto você falava.

- `ilha.css`/`index.html`: `#nucleo-ondas` agora cobre a barra da ilha (`inset:0`, 21 barras, fundo
  escuro) e a borda do corpo acende em ciano (`.nucleo.ouvindo`). Cache `2026-12-20-escuta`.
- `ilha.js`: `voz_nivel` liga a faixa na hora que o microfone passa de um limiar adaptativo
  (3x o ruído de fundo, mínimo .02) e a mantém 0,9 s após o silêncio; ignora o microfone enquanto o
  próprio Jorge fala. As barras formam um histórico de volume (onda rolando). O orbe/mascote também
  entram no humor "escuta".
- Visão da tela (`web_bridge._ver_tela`): ordem agora é qwen3-vl LOCAL (Ollama) primeiro, nuvem como
  reserva (`openrouter_visao` e `google/gemma-4-26b-a4b-it:free`). Motivo medido: os modelos grátis
  da nuvem devolviam 422 (filtro de conteúdo da Nvidia), 503 e 429 (limite do Google).
- `sense/tela.py`: `reduzir_imagem` (JPEG até 1280 px, ~90 KB em vez de vários MB); Ollama recebe
  `keep_alive: 10m` (o modelo fica carregado e a 2ª pergunta responde em ~14 s, não 50 s).
- `mind/nuvem.py`: `visao` detecta JPEG/PNG.
- Testes novos: faixa dentro da ilha, fallback local->nuvem, `reduzir_imagem`.
