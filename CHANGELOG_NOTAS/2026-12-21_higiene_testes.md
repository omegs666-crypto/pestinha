# 2026-12-21 — Higiene: três falhas pré-existentes da suíte

- `test_camadas_so_importam_de_baixo`: `sense/tela.py` importava `OLLAMA_HOST` de `mind`.
  A constante moveu para `pestinha/config.py` (módulo compartilhado); `mind/ollama_local.py`
  re-exporta para manter os imports existentes.
- `test_nenhum_texto_visivel_chama_o_pet_de_bryan`: a descrição visível da função "personas"
  citava "Bryan". O nome do pet vem do `pets/<pet>.json`; a string agora é "Pet e Jorge".
- `test_grade_termina_arrasto_quando_o_soltar_se_perde` (flake): abria a grade por um botão
  que não existe mais e assumia iframe pronto em 1500 ms. Agora abre por
  `nucleoDebug.abrir/mostrarVista` e aguarda o iframe `parrilla` carregar de verdade.
- `QTWEBENGINE_CHROMIUM_FLAGS=--disable-gpu` nos testes WebEngine: a GPU desta máquina
  derruba o contexto ("Context lost") no meio da suíte.
