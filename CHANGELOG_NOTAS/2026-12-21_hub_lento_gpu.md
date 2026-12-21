# 2026-12-21 — Hub/ilha lenta: GPU sem contexto + throttle em repouso

## Sintoma

Hub (e a ilha toda) muito lagado. Medição: o processo renderer do
`QtWebEngineProcess` gastava **mais de 1 núcleo de CPU continuamente**,
parado e sem ninguém interagindo.

## Causa

A GPU desta máquina derruba o contexto do WebEngine ("Context lost during
MakeCurrent" — o mesmo que já derrubava testes no meio da suíte). Com o
contexto caindo, o renderer passa a rasterizar em software e/ou entra em
loop de re-inicialização — canvases animados da ilha (orbe, mascote, ondas)
a 30–60 fps viram CPU constante. O Hub fica no mesmo renderer: thread
ocupada = interação travando.

## O que mudou

- **`main.py`**: `QTWEBENGINE_CHROMIUM_FLAGS=--disable-gpu` antes do Qt —
  mesmo flag que os testes WebEngine já usavam nesta máquina. Caminho
  determinístico, sem churn de contexto. `PESTINHA_GPU=1` no ambiente
  reativa a GPU se precisar.
- **`ilha.js`**: em repouso (`emRepouso`), os dois loops de desenho (orbe +
  mascote, que nem aparece) caem de 30 → 8 fps.

## Medição

- Antes: renderer ~1,07 CPU/s contínuo.
- Depois: ~0,4–0,6 CPU/s — ainda acima do ideal porque o canvas anima
  sempre e o narrador acorda o repouso a cada aviso (~10 s). Ganho real:
  sem picos de churn; a interação deixa de congelar.

## Não é causa

O dock **não** era o problema — `permissions.json` sem nenhuma chave
`dock_*`: nunca foi ligado e o poll só roda com dock ativo.
