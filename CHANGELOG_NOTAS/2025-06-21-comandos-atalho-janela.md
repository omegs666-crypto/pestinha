# Comandos determinísticos: aperta / foca / monitor / fechar / minimiza

- **"aperta ctrl z / alt tab / enter / seta direita / shift f10"** → mapeia nomes falados
  (control/controle/windows etc.) para `tela.teclas()`; teclas proibidas (alt+f4 etc.)
  continuam bloqueadas na whitelist, o executor recusa com fala.
- **"foca o chrome" / "vai pro discord"** → procura janelas do desktop por título ou
  nome de processo (score por título > palavras > processo) e chama
  `tela.trazer_para_frente`; ignora janelas do próprio app.
- **"joga essa janela pro outro monitor"** → `win+shift+esquerda/direita`
  ("…pro monitor da esquerda" respeita o lado).
- **"fecha essa janela"** → `WM_CLOSE` na janela em primeiro plano; ação sensível
  (pede confirmação) e recusa fechar janela do próprio Núcleo.
- **"minimiza tudo" / "mostra a área de trabalho"** → `win+d`.
- "digita X **e aperta enter**" já funciona via `passos_voz` (dois passos encadeados).
- Nada disso passa por modelo de IA: resposta instantânea, auditoria registrada.
- Testes: `tests/test_teclas_voz.py` (7 novos); suíte 1122 testes.
