# Ferramentas de tela — teclas, rolar e apontar

Inspirado nos utensílios de controle de tela do OpenUltron. O Núcleo ganha três
maneiras novas de mexer na janela ativa, e o clique antigo ficou mais capaz.

## Novas funções em `sense/tela.py`

- **`teclas(sequencia)`** — pressiona combinações na janela em foco via
  `keybd_event`: `enter`, `esc`, `tab`, setas, `pageup/pagedown`, `home/end`,
  `f1-f12`, letras/dígitos soltos e combos como `ctrl+c`, `ctrl+z`, `alt+tab`.
  Whitelist estrita: tecla desconhecida ou sequência sem tecla de toque recusa.
  Combos perigosos nunca saem (`alt+f4`, `win+l`, `win+r`, `shift+delete`,
  `ctrl+alt+delete/del`, `alt+delete`).
- **`rolar(hwnd, direcao)`** — tenta o ScrollPattern do UIA no primeiro controle
  verticalmente rolável; se a janela não expõe o padrão, cai num `pagedown/pageup`
  real.
- **`apontar(hwnd, nome)`** — clique do mouse real (`SetCursorPos`+`mouse_event`)
  no centro do elemento achado por nome. Cobre links, ícones e desenhos que não
  implementam InvokePattern.

## `clicar` com fallback

`tela.clicar` continua invocando pelo UIA quando o padrão existe; quando a janela
não oferece InvokePattern (ou a chamada falha), cai automaticamente no clique
real de `apontar` — o agente não precisa saber qual caminho funcionou.

## Ferramentas do agente

- `tela_teclas` — nível `pergunta_uma_vez`
- `tela_rolar` — nível `livre`
- `tela_apontar` — nível `sempre` (mouse real pode clicar em qualquer coisa)

Dispatch no bloco de tela de `web_bridge._executar_cfg_plano` e descrições no
catálogo `automacao/funcoes.py`.

## Testes

`tests/test_tela_ferramentas.py` — 7 testes com dublês injetáveis
(`_pressionar`, `_scroll`, `_teclas_f`, `_mouse`): whitelist/blocklist de
teclas, scroll→fallback, apontar com retângulo do elemento, e clicar→apontar.
