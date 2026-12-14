# "Ok Jorge" no microfone real: ajustes depois do teste de voz

Teste com o microfone real mostrou que a escuta ouvia "Ok, Jorge" mas não executava. Causas e correções:
- **Palavra em duas falas** ("Ok Jorge" e depois o comando): agora "Ok Jorge" sozinho arma o Pestinha por 8 s
  e o próximo comando é executado (`ARMADO_S`).
- **"Okay, Jorge"** é aceito como variante de "Ok, Jorge".
- **"pause", "para" e "parar"** entram nos comandos de música.
- **Apóstrofo** é removido antes de comparar ("m'usica" vira "musica").
- A escuta contínua agora emite cada fala transcrita (`fala`); a ponte decide se é para o Jorge.
  Só a fala com a palavra, ou a seguinte enquanto o Pestinha está armado, dispara automações de voz.

Testes: `tests/test_jorge_voz.py` (reconhecimento real, armar e comando seguinte, fala sem palavra).
