# 2026-11-30 — Impulsos forçados no Monitor neural

## Mudanças

- Novo módulo `pestinha/core/impulsos.py`: um impulso força um canal sensorial do cérebro por 1,5 s,
  com intensidade máxima. Ele é somado ao sinal real e nunca reduz um sinal mais forte.
- `pestinha/app.py`: `forcar_impulso(canal)` envia o impulso ao cérebro do pet e guarda o registro
  dos últimos 30 envios. Cutucada e carinho também disparam a reação do Persona, pelo mesmo caminho
  das ações reais.
- `pestinha/ui/monitor.py`:
  - botões Cutucada, Carinho, Novidade, Arremesso, Tédio e Solidão, que enviam o impulso ao clicar;
  - linha com os três últimos impulsos enviados;
  - os disparos ganham cauda que apaga aos poucos, para parecer um sinal viajando.

## Ainda não feito

- O Laboratório MLP continua como item separado no menu. A recomendação era tirá-lo da tela
  principal ou mantê-lo como aba de estudo; aguarda sua decisão.
- O registro de reações mostra só os três últimos impulsos. Um histórico completo, com a emoção
  resultante e a reação do Persona, ainda não existe.

## Testes

- `tests/test_impulsos.py`: 4 casos.
- Suíte completa: 588 aprovados, 5 ignorados.
- Ao rodar `test_impulsos`, `test_lab_mlp` e `test_web_island` juntos, o processo encerrou com falha
  de segmentação; cada um passa sozinho e a suíte completa passou. A causa ainda não foi investigada.
