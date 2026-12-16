# Mesma intenção usa um nó só no fluxo

- Frases diferentes com a mesma ação ("pausa a música", "toca música", "para a música") não criam mais um nó
  novo a cada vez: a ação já existente é executada direto (só quando o diagrama está ligado).
- Teste: `tests/test_jorge_voz.py::test_frases_diferentes_da_mesma_intencao_usam_um_no_so`.
