# 2026-12-21 — Ilha em repouso vira só o orbe (J3)

- Em repouso (sem chat aberto, sem balão, sem música, sem microfone/escuta ativos), a pílula
  colapsa para só o orbe redondo (~64 px) depois de ~8 s parada.
- O atraso é configurável por `estado.ilha_repouso_ms` (desligável com `ilha_repouso: false`).
- Atividade real acorda a ilha: balão novo, card de mídia aparecendo, abrir o chat, trocar de
  modo, escuta/microfone. Leituras rotineiras de mídia NÃO contam como atividade (não expulsam
  nem rearmam o repouso) — correção de "flap" encontrada na verificação.
- Hover: `pointerenter` no núcleo cancela o timer e traz a mini-faixa de volta; `pointerleave`
  rearma. Antes, passar o mouse rearmava o repouso em 60 ms com o cursor ainda em cima.
- `window.nucleoDebug.repouso` expõe `ativo()/fila()/entrar()/sair()` para testes e capturas.
- Teste novo: `test_ilha_em_repouso_colapsa_para_so_o_orbe` — mede a classe, a largura e o orbe
  com repouso estável (avisos do narrador podem acordar a ilha no meio do polling).
