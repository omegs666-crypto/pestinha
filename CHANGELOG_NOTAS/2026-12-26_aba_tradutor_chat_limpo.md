# 2026-12-26 — Aba Tradutor + chat estilo Mochi

## Aba Tradutor (tradução rápida)

- Nova aba na ilha compacta, ícone de idiomas na faixa (ao lado da Busca).
- `automacao/apis_externas.py`: nova função `traduzir(texto, destino, origem="Autodetect")`
  usando a API pública MyMemory (sem chave; a API rejeita `auto`, precisa ser
  `Autodetect` — confirmado com chamada real). O texto passa por
  `mind.segredos.limpar` antes de sair do PC — senhas/chaves coladas viram
  `[segredo removido]`. Nove idiomas: pt, en, es, fr, de, it, ja, ko, zh.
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
  pelo chat também; dispatch em `_apis_agente`. Descrição em `funcoes.py`.

## Chat no estilo da referência (Mochi)

- Header redesenhado: avatar grande do fantasma (52×56) + nome "Núcleo" +
  subtítulo "modelo · status" (`.chat-id`/`.chat-sub`), menu ⋮ alinhado à direita,
  sem linha divisória embaixo do header.
- Chips de sugestão pequenos e centralizados (28px, canvas 16px, labels 10px) —
  como as pílulas "Resumir tela / Minhas notas" da referência. Sem rótulo ATALHOS.
- Rail de contexto mantida à direita com os 3 cards (relógio analógico,
  Área de transferência, Notas rápidas) — cards mais planos, sem sombra pesada.
- Bolha do usuário mais leviana: `color-mix(a1 15%)` + borda de acento, em
  vez do gradiente ciano→violeta sólido.
- `ilha.js`: `atividade()` e `atualizarFicha()` com guardas (`if (el)`).

## Testes

- `tests/test_tradutor_aba.py` (novo, 8 testes): traduzir com `_buscar` falso,
  scrub de segredos, vazio não sai pra rede, erro vira mensagem amigável,
  slot da ponte emite `tradutor_pronto`, registro em todos os lugares
  (ABAS_COMPACTA/index/hub/compacta.js), ferramenta do agente e header Mochi.
- `test_web_island.py`: `test_chat_estilo_mochi_rail_e_sugestoes_com_mascotes`
  verifica rail com 3 cards, header `.chat-sub`, avatar ≥48px e chips com fantasmas.
- Contagens de abas 20→21 atualizadas (`test_compacta`, `test_web_island`,
  `test_hub_musica`).
- Cache-busters `?v=2026-12-26-tradutor` em compacta.css/js, hub.js e ilha.js.
