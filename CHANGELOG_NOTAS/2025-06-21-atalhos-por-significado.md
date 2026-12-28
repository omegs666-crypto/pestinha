# Mais atalhos por significado + variações dos comandos de janela

- Atalhos ditos por significado, sem decorar combo: **desfaz/refaz, copia/cola/recorta,
  salva, seleciona tudo, apaga tudo** (ctrl+a + delete em sequência), **troca/alterna de
  janela** (alt+tab), **pula pro fim/início** (ctrl+end/home).
- Abas: **fecha/reabre/próxima/anterior/nova aba**, **nova janela** (ctrl+n).
- **Zoom**: aumenta/diminui/normal (teclas "igual" e "menos" entraram na whitelist,
  VK_OEM_PLUS/MINUS).
- Snap: **divide/encaixa/joga a janela pra esquerda/direita** (win+seta),
  **maximiza** (win+cima), **minimiza essa janela/restaura** (win+baixo).
- **"clica aí"** → clique esquerdo onde o cursor já está (`tela.clicar_aqui()`).
- Variações: monitor aceita "**mova essa tela** para o outro monitor" e "passa";
  focar aceita "**muda/alterna/troca** pro X"; "fecha essa **tela**".
- Reuso: "trava o pc" já existia (bloquear); volume/brilho/música/print já existiam
  (`_acao_controle`, `musica`, `capturar_tela`) — "printa"/"screenshot" agora caem no
  mesmo caminho.
- win+l/win+r/alt+f4/shift+delete continuam proibidos — não passam por voz.
- Testes: +6 em `test_teclas_voz.py` (13 no arquivo); sequência dupla testa ordem real.
