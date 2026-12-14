# Modo Jorge: na conversa, o persona verde some e só o amarelo fica

- `Ponte.modo_jorge` (sinal) fica ativo enquanto há conversa por voz: sessão de tarefa, janela de conversa,
  "Ok Jorge" armado, resposta pendente ou fala do Jorge. Emitido só quando muda.
- Na página, `.nucleo.modo-jorge` esconde o pet verde (`#mascote`) e acorda o Jorge amarelo.
- O Jorge amarelo entra com uma animação de escala ao ativar o modo. As animações de estado do Coucou
  (pensando, escutando) ainda não foram feitas: fica para depois, como combinado.
- Testes: `tests/test_jorge_voz.py` (ativo só na conversa, emissão na mudança, CSS e JS do modo).
