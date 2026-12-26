# 2026-12-26 — Aba Tradutor + chat limpo

## Aba Tradutor (tradução rápida)

- Nova aba na ilha compacta, ícone de idiomas na faixa (ao lado da Busca).
- `automacao/apis_externas.py`: nova função `traduzir(texto, destino, origem="Autodetect")`
  usando a API pública MyMemory (sem chave). O texto passa por `mind.segredos.limpar`
  antes de sair do PC — senhas/chaves coladas viram `[segredo removido]`.
  Nove idiomas no seletor: pt, en, es, fr, de, it, ja, ko, zh. `IDIOMAS` exportado.
- `compacta_bridge.py`: signal `tradutor_pronto` + slot `traduzir_aba(texto, destino)`
  que roda em thread (`_thread`) e devolve JSON — a ilha nunca congela esperando a rede.
- `index.html`: botão `data-aba="tradutor"` na faixa + painel com `textarea`,
  seletor `.escolha` (nunca `<select>` nativo, regra do design system), saída
  e botão Copiar. Enter traduz, Shift+Enter quebra linha.
- `ilha.js`: `TAM_ABA.tradutor` (560×340); `'tradutor'` em `ABAS_VISTA` para
  `mostrarVista('tradutor')` rotear para a aba.
- `hub.js`: entrada em `ABAS` (toggle no grupo "Abas da compacta") e em
  `PAGINAS` (atalho no Início). `web_bridge.py`: `'tradutor'` em
  `ABAS_COMPACTA` e `ATALHOS_INICIO`.
- Ferramenta do agente `traduzir` no `MAPA_ACOES` (livre) — o Núcleo traduz
  pelo chat também; dispatch em `_apis_agente`. Descrição em `funcoes.py`
  (`traduzir` + `tradutor`).

## Chat limpo (sem caixas)

- Removido o `<aside class="chat-rail">` inteiro (cards de relógio, clipboard
  e notas + rodapé com contador). A conversa ocupa a largura toda.
- Removido o rótulo "ATALHOS" das sugestões; os 4 chips com fantasmas
  ocupam a linha inteira.
- CSS morto da rail/cards/relógio removido do `compacta.css`; media queries
  simplificadas.
- Bolha do usuário mais leviana: `color-mix(a1 15%)` + borda de acento, em
  vez do gradiente ciano→violeta sólido.
- `ilha.js`: `atividade()` e `atualizarFicha()` escrevem em `#chat-activity` /
  `#chat-msg-count` só se existirem (guardas) — os IDs saíram do HTML.
- `compacta.js`: funções mortas `mostrarClipboardChat`/`mostrarNotasChat`/
  `carregarResumoChat` removidas junto com as chamadas.

## Testes

- `tests/test_tradutor_aba.py` (novo, 8 testes): traduzir com `_buscar` falso,
  scrub de segredos, vazio não sai pra rede, erro vira mensagem amigável,
  slot da ponte emite `tradutor_pronto`, registro em todos os lugares
  (ABAS_COMPACTA/index/hub/compacta.js), ferramenta do agente e chat sem rail.
- `test_web_island.py`: `test_chat_tem_cards_uteis...` reescrito como
  `test_chat_limpo_sem_rail_e_sugestoes_com_mascotes`.
- Contagens de abas 20→21 atualizadas (`test_compacta`, `test_web_island`,
  `test_hub_musica`).
- Cache-busters `?v=2026-12-26-tradutor` em compacta.css/js, hub.js e ilha.js.
