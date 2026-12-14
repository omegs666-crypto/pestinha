# Pedido de silêncio digitado no chat

- A interface reconhece o pedido ("volte a dormir", "pode dormir", "tchau"...) antes de chamar o modelo,
  em mensagens de até 80 caracteres. Mostra "Tá bom, fico quieto." e chama `Ponte.dormir_chat()`.
- No Python, o mesmo pedido digitado também é tratado (limite de 80 caracteres), sem chamar o modelo.
