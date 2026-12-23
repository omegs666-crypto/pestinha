# Modo escuta só com "Ok Núcleo"

## Causa
`voz_nivel` (volume do microfone, ~15x/s) ligava `micFalaAte` → `micAtivo` com QUALQUER som
acima do limiar: orbe em modo escuta, faixa #nucleo-ondas animando, cor 'escuta' e repouso
bloqueado. Como a escuta contínua deixa o microfone sempre aberto, qualquer fala ou barulho
acendia a animação.

## Correção (ilha.js)
- Removidos `micAtivo`, `micFalaAte`, `ruidoMic`, `micTimer` e o bloco de detecção por
  volume em `voz_nivel` (o handler ainda alimenta as barras do compositor e do núcleo).
- `atualizarOuvindo` agora reflete só `ouvindoNucleo` (humor 'escutando' vindo do Python,
  ou seja, "Ok Núcleo" ouvido / voz armada).
- `humorAtual` e `entrarRepouso` sem `micAtivo`: a ilha pode repousar enquanto você fala
  normalmente, e a cor 'escuta' só aparece após a palavra de ativação.
- index.html: `ilha.js?v=2026-12-21-escuta-oknucleo` (cache-bust).

## Testes
- tests/test_animacao_escuta.py: asserção invertida (micFalaAte ausente; ouvindoNucleo +
  atualizarOuvindo presentes). 18 testes do arquivo de escuta visão/frases verdes.
