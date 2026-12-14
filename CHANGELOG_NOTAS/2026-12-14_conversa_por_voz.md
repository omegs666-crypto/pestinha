# Conversa por voz com o Jorge

- **Conversa:** depois de uma resposta, você segue falando sem "Ok Jorge" por `CONVERSA_S` (120 s). O Jorge
  lembra das últimas 8 trocas (`HISTORICO_VOZ`).
- **Sessão de tarefa:** frases que começam com verbo de tarefa ("analise", "resuma", "revise", "organize", "leia")
  deixam o Jorge em sessão: ele segue ouvindo, sem janela de tempo, até "Ok Jorge, pode dormir" (ou "pode
  descansar", "tchau", "encerra"). Pedir isso apaga o histórico.
- **Não responder a si mesmo:** enquanto o Jorge fala, a escuta sem palavra é ignorada (`_falando_ate`).
- Testes: `tests/test_jorge_voz.py` (conversa, histórico, sessão, pode dormir, eco).
