# Confirmação de ações sensíveis por botão no balão

- Ações sensíveis (fechar app) mostram no balão dois botões: Confirmar e Cancelar.
- `Ponte.confirmar_voz(sim)`: Confirmar executa a ação pendente (cria o nó, se faltar); Cancelar descarta.
- A confirmação por voz continua valendo ("Ok Jorge, confirma").
- Testes: `tests/test_jorge_voz.py` (confirmação por botão; botões presentes na ilha).
