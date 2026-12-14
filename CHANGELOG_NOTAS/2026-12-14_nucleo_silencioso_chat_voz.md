# Núcleo sem comentários automáticos; falas de voz vão para o chat

- Saíram os comentários que apareciam sem interação: o insight do Ollama (a cada 2 min), a fala gerada
  automaticamente (a cada 75 s) e as observações locais do narrador. O narrador responde quando você pede.
- Continuam os avisos úteis: "estou escutando", avisos de música e respostas do Jorge.
- `Ponte.chat_voz`: cada pergunta e cada resposta da conversa por voz entra no chat como mensagem, sem botão.
- Testes: `tests/test_jorge_voz.py` (chat recebe as falas; comentários automáticos desligados).
