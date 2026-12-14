# Personalidade do Jorge também na voz

- A personalidade da mente (`pets/<pet>/persona_mente.txt`) é a única instrução de estilo do Jorge.
  O chat e as respostas por voz usam a mesma função, `_sistema_mente`, então a pessoa é a mesma.
- Respostas por voz agora pedem português do Brasil e no máximo duas frases curtas, sem markdown.
- Testes: `tests/test_jorge_voz.py::test_resposta_por_voz_usa_a_mesma_personalidade_do_chat`.
