# Pedidos que o Núcleo não sabe fazer viram registro; ações ficam em auditoria

- Pedido que começa com verbo de ação ("envia", "cria", "faz"...) e não é ação conhecida vira um registro
  (`_pedidos_nao_atendidos`) e o Núcleo avisa que anotou; não vai para a conversa.
- Cada ação executada (voz ou chat) fica em `_auditoria` (ação, detalhe, resultado, hora) e vai ao log.
- Correção: "para" no meio de uma frase ("para a Ana") não é mais lido como comando de música.
- Testes: `tests/test_jorge_voz.py` (registro de pedido não atendido, auditoria).
