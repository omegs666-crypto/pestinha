# 2026-12-21 — Confirmar envio do WhatsApp por voz (opt-in, I5)

- Menu ⋮ do chat, bloco "Envio pelo WhatsApp": nova opção "Confirmar envio por voz (\"sim\")".
- Desligada (padrão): dizer "sim"/"confirma" com a prévia aberta não envia — só o clique em
  Confirmar, como antes.
- Ligada: "sim" na prévia equivale ao clique em Confirmar e dispara o envio; "cancela"/"não"
  continuam cancelando.
- Preferência salva em `whatsapp_voz_confirma` (perms) e emitida no `estado` da ponte; o
  checkbox acompanha mudanças externas.
- Teste novo: `test_confirmar_por_voz_eh_opt_in` — desligado não envia, ligado envia.
