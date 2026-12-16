# Escolha de ação pelo modelo local (estilo JARVIS/MUSE)

- Pedido de ação que o Núcleo não reconhece vai ao modelo local em segundo plano, com o catálogo de funções.
  O modelo responde em JSON com uma ação permitida (música, abrir/fechar app, print, Hub) ou `null`.
- Só ações da lista permitida, com argumentos válidos, são executadas. Fechar app pede confirmação no balão.
- Se o modelo não escolher nada, o pedido é anotado e o Núcleo avisa.
- Arquivos: `pestinha/sense/intencao.py` (prompt e validação), ponte em `web_bridge.py`.
- Testes: `tests/test_intencao_modelo.py`.
