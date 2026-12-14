# Passos combinados, print e funções do Hub por voz

- Comando com dois passos ("pausa a música e abre o calendário") vira duas ações, na ordem falada.
- "Tira um print" salva a tela em Imagens/Pestinha (ação `capturar_tela` do catálogo).
- "Liga/desliga as travessuras" (também letras, escuta e cartão de música) grava a permissão (ação `hub_alternar`).
- Testes: `tests/test_jorge_voz.py` (passos, print e Hub por voz).
