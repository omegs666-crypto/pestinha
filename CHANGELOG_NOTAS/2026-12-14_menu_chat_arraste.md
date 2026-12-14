# Menu ⋮ do chat não abria no app

- O ⋮ do cabeçalho do chat é um `<summary>`. A ilha inicia um gesto de arrastar em qualquer aperto
  que não esteja na lista `SEM_ARRASTE`, e capturava o ponteiro; o clique então não chegava ao ⋮.
- `summary` e `details` entraram na lista. Teste: `tests/test_jorge_voz.py::test_summary_do_menu_nao_inicia_arraste_da_ilha`.
