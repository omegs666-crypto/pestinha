# 2026-12-21 — Dock do Windows (H1–H5, fase 1)

## O que mudou

Nova faixa de apps estilo macOS/Linux, ligando pelo Hub (grupo "Dock"):

- **`pestinha/sense/janelas.py`** (novo): `listar_para_dock` devolve janelas
  abertas com título, exe, ícone (data-URL via `QFileIconProvider`) e flag de
  minimizada; `janelas_visiveis` ganhou `incluir_iconizadas` para o dock listar
  janelas minimizadas. `focar_janela` restaura+traz à frente; `abrir_app` abre
  fixados. Toda falha degrada para `None`/`False`.
- **`pestinha/ui/dock_bridge.py`** (novo): `DockPonte` — sinais `apps`/`widgets`,
  slots `focar`, `abrir_app`, `fixar`, `desafixar`, `definir` (whitelist
  posição/taskbar/zoom/widgets), `redimensionar`. Poll 1,5 s; emite só quando a
  lista muda. `dock_fixados` é JSON em perms.
- **`pestinha/ui/web_dock.py`** + **`web/dock.{html,js,css}`** (novos): janela
  `QWebEngineView` fina, sem moldura, `StaysOnTop`, `NOACTIVATE` (não rouba
  foco). 3 posições: rodapé centralizado (acompanha o nº de ícones via
  `redimensionar_pedido`), rodapé largura inteira, lateral direita. Ícones com
  bolha-inicial quando o exe não tem ícone; ponto sob janelas abertas;
  minimizadas mais transparentes. Zoom macOS por transform gaussiano (sem
  reflow). Menu direito: Fixar/Desafixar. Widgets: hora, data, mídia (lida do
  snapshot que a Ponte da ilha já mantém — sem segunda sessão de leitura).
- **`plataforma/windows.py`** (H4): `esconder_taskbar`/`restaurar_taskbar`/
  `taskbar_oculta` via `Shell_TrayWnd`+`Shell_SecondaryTrayWnd` `ShowWindow`;
  idempotente; re-exportado por `plataforma` com no-op fora do Windows.
- **`hub.js`**: grupo "Dock" — toggle principal, `.escolha` de posição (Design
  System, sem `<select>`), zoom, widgets, opt-in esconder-taskbar (com aviso) e
  lista de fixados com remover.
- **`web_bridge.py`**: `HUB_CHAVES` + `hub_definir` (whitelist de posição,
  JSON seguro para fixados) + `dock_*` no estado emitido.
- **`sessao.py`/`app.py`/`config.py`**: `DEFAULT_PERMISSIONS` com os defaults
  (`dock_ativo` desligado). `_sincronizar_dock` cria/destrói a WebDock em
  `apply_perms`; taskbar só fica escondida com dock ativo + opt-in e é sempre
  restaurada — inclusive em `quit()`.

## Decisões

- Janela separada da ilha (a ilha fica no topo; juntar as duas exigiria uma
  área transparente gigante na janela fixa dela).
- `esconder_taskbar` usa `SW_HIDE` na janela da taskbar — reversível e sem
  mexer em AppBar/autohide do shell.
- Sem efeitos na taskbar quando o dock está desligado.

## Verificação

- `tests/test_janelas.py` (6) + `tests/test_dock.py` (12): coleta, ícone,
  foco, taskbar idempotente, ponte (fixados/whitelist/widgets), página
  WebEngine (render + clique + contexto) e wiring do mixin.
- Suíte completa roda em CI local; `node --check`, `py_compile` ok.
- Não testado: zoom/drag com mouse físico, ícone de exe real na sua máquina,
  comportamento com a taskbar real escondida (opt-in).
