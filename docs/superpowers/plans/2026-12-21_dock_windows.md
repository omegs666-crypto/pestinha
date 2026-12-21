# Dock do Windows — Implementation Plan

> **For agentic workers:** implementar task a task (TDD). Steps com checkbox.

**Goal:** Barra de apps estilo macOS/Linux para o Windows: fixados + janelas abertas, clique
abre/foca, zoom no hover, 3 posições, widgets e opt-in que esconde a taskbar.

**Spec:** `docs/superpowers/specs/2026-12-21_dock_windows.md` (ler junto).

**Architecture:** `WebDock` = QWidget+QWebEngineView separado carregando `web/dock.html` com
`DockPonte` própria via QWebChannel (padrão idêntico ao `WebIlha`/`Ponte` — `registerObject`
+ `setWebChannel`, `web_island.py:96-101`). Coleta de janelas em `sense/janelas.py` (reusa
`plataforma.janelas_visiveis`). Taskbar via `plataforma.windows`.

**Tech:** PySide6, win32gui/win32con/win32process, ctypes (SHGetFileInfo/ExtractIconEx), QTimer.

## Global Constraints
- Nunca `WS_EX` sem NOACTIVATE: o dock não pode roubar foco (`plataforma.sem_foco_nativo`).
- Listas no Hub usam `.escolha`/`escolhaMenu`; nunca `<select>` nativo.
- Toda mudança ganha nota em `CHANGELOG_NOTAS/*.md`. Nunca commitar `NUL`. Sem push.
- Segurança do taskbar-hide: restaurar SEMPRE (shutdown/closeEvent/desligar flag).
- Ícones: data-URL PNG via QImage (padrão de `_foto_do_contato`); fallback = inicial colorida.

## Ordem de execução: 1 → 2 → 3 → 4 → 5 → 6

### Task 1: `sense/janelas.py` — coleta para o dock

**Files:** Create `pestinha/sense/janelas.py`, `tests/test_janelas.py`

**Interfaces:**
- `listar_para_dock(excluir: set[int]) -> list[dict]` — `[{hwnd:int, titulo:str, nome:str, exe:str, icone:str|None, minimizada:bool}]`, ordem z.
- `icone_do_exe(caminho:str) -> str|None` — data-URL PNG 32 px.
- `focar_janela(hwnd:int) -> bool` — restaura se icônica + `SetForegroundWindow` com fallback.
- `abrir_app(caminho:str) -> bool` — `os.startfile`, False em falha.

- [ ] **Step 1: failing test** — `test_janelas.listar_para_dock` com `plataforma.janelas_visiveis` stubada (2 janelas) + `GetWindowText`/`GetWindowThreadProcessId`/`QueryFullProcessImageName` stubados → devolve 2 dicts com título/nome/exe; janela sem título usa nome do exe.
- [ ] **Step 2: run FAIL** (`ModuleNotFoundError`)
- [ ] **Step 3: implementar** `listar_para_dock` chamando `plataforma.janelas_visiveis(excluir)` e enriquecendo cada hwnd (título, pid→exe via `win32process`+`psutil.Process(pid).exe()` ou `QueryFullProcessImageName`, `IsIconic`). `icone_do_exe`: `win32gui.ExtractIconEx(caminho, 0)` → hIcon → `QImage`/`QPixmap.fromWinHICON` se disponível, senão `ctypes` SHGetFileInfo → PNG → `toDataURL` via QBuffer+base64 (ver `whatsapp._foto_do_contato`); falha → `None`.
- [ ] **Step 4: run PASS** + teste `focar_janela` stubado (IsIconic→ShowWindow(SW_RESTORE), SetForegroundWindow chamado; exceção → False).
- [ ] **Step 5: commit** `sense: window collection and icons for the dock`

### Task 2: `plataforma.windows` — esconder/restaurar taskbar

**Files:** Modify `pestinha/plataforma/windows.py`, `tests/test_dock.py` (create)

**Interfaces:**
- `esconder_taskbar() -> bool` — acha `Shell_TrayWnd` (+`Shell_SecondaryTrayWnd`) e `ShowWindow(SW_HIDE)`; guarda estado.
- `restaurar_taskbar() -> bool` — `ShowWindow(SW_SHOW)`; idempotente.
- `taskbar_oculta() -> bool`.

- [ ] **Step 1: failing test** — `esconder_taskbar` stubando `FindWindow`/`ShowWindow`: chama SW_HIDE em cada tray; `taskbar_oculta()` True; `restaurar_taskbar` chama SW_SHOW e volta False.
- [ ] **Step 2: run FAIL**
- [ ] **Step 3: implementar** com `ctypes.windll.user32` + `win32gui.FindWindow("Shell_TrayWnd", None)`; idempotente via flag de módulo.
- [ ] **Step 4: run PASS** — inclui `restaurar_taskbar` chamado 2× não quebra.
- [ ] **Step 5: commit** `platform: hide/restore Windows taskbar for the dock`

### Task 3: `DockPonte` — ponte do dock

**Files:** Create `pestinha/ui/dock_bridge.py`, Modify `tests/test_dock.py`

**Interfaces:**
- `class DockPonte(QObject)` — sinais `apps(str)`, `widgets(str)`; slots `@Slot(int) focar(hwnd)`, `@Slot(str) abrir_app(caminho)`, `@Slot(str,str) fixar(caminho,nome)`, `@Slot(str) desafixar(caminho)`, `@Slot(str,str) definir(chave,valor)` (chaves: `dock_posicao`, `dock_esconder_taskbar`, `dock_zoom`, `dock_widgets`), `@Slot(int,int) redimensionar(w,h)`.
- `iniciar()` liga timer 1500 ms → emite `apps` só quando a lista muda; `shutdown()`.
- Consumes: `janelas.listar_para_dock`, `janelas.focar_janela`, `janelas.abrir_app`; `app.perms["dock_fixados"]`, `app.apply_perms`, `plataforma.esconder_taskbar`.
- Payload `apps`: `{"fixados":[{caminho,nome,icone}], "janelas":[{hwnd,titulo,nome,exe,icone,minimizada}]}`.
- Payload `widgets`: `{"hora":"HH:MM","data":"dd/mm","midia":{"titulo","artista","tocando"}|null}` (hora via `QTime`; mídia via `LeitorMidia` reusado de `web_bridge` se `app.ilha.ponte` tiver, senão `None`).

- [ ] **Step 1: failing test** — ponte com app fake (`perms["dock_fixados"]=[{caminho:"C:/a.exe",nome:"A"}]`): `definir("dock_posicao","lateral")` aplica perms; `fixar`/`desafixar` mutam a lista; emissão de `apps` traz fixados+janelas stubs.
- [ ] **Step 2: run FAIL**
- [ ] **Step 3: implementar** — `fixar` evita duplicata por `caminho`; `definir` whitelista as 4 chaves; `dock_esconder_taskbar` liga/desliga chamando plataforma na hora.
- [ ] **Step 4: run PASS**
- [ ] **Step 5: commit** `dock bridge: pinned apps, open windows, widgets, settings`

### Task 4: `WebDock` + página web

**Files:** Create `pestinha/ui/web_dock.py`, `pestinha/ui/web/dock.html`, `dock.js`, `dock.css`

**Interfaces:**
- `class WebDock(QWidget)` — `ponte:DockPonte`, `view:QWebEngineView`, `shutdown()`. Geometria por `perms["dock_posicao"]`: `rodape` (faixa centrada ~largura do conteúdo, 72 px altura, 12 px do fundo), `rodape-cheio` (largura total, 48 px), `lateral` (72 px largura, altura ~conteúdo, 12 px da borda). `redimensionar` da ponte ajusta a janela (faixa centralizada acompanha o número de ícones).
- `dock.html`: `#faixa` com `#fixados`, `.sep`, `#janelas`, `#widgets` (`#wd-hora`, `#wd-data`, `#wd-midia`). `qwebchannel.js` local (mesmo include do index.html).
- `dock.js`: `ponte.apps` → renderiza ícones (`img` data-URL ou bolha-inicial), tooltip=titulo; click → `ponte.focar(hwnd)` ou `ponte.abrir_app(caminho)`; `contextmenu` → menu `#ctx` (Fixar/Desafixar) → `ponte.fixar/desafixar`. Zoom: `mousemove` na faixa → `transform: scale()` com falloff gaussiano (alvo ~1,35 nos ícones sob cursor) — só transform, sem reflow. `ponte.redimensionar(w,h)` após render.
- `dock.css`: vidro `rgba(14,16,24,.72)` + `backdrop-filter: blur(18px)`, `border-radius: 22px`, ícone 44 px, `.min` reduzido — seguir tokens de `ilha.css` (`--bg`, `--fio`, `--texto`).

- [ ] **Step 1: failing test WebEngine** (`tests/test_dock.py`): `WebDock(FakeApp)` → `ilha.view`-style eval: emit `apps` com 1 fixado + 1 janela → DOM tem 2 `.icone-dock`; click no fixado chama `abrir_app`; `contextmenu` na janela abre `#ctx`.
- [ ] **Step 2: run FAIL**
- [ ] **Step 3: implementar** widget+página.
- [ ] **Step 4: run PASS** + `node --check dock.js`
- [ ] **Step 5: commit** `dock: WebDock window, strip page, zoom, pin menu`

### Task 5: Hub — grupo Dock

**Files:** Modify `pestinha/ui/web/hub.js`, `pestinha/ui/web/index.html` (se houver seção), `pestinha/ui/web_bridge.py` (`HUB_CHAVES`, `hub_definir`, `_emitir_estado`)

- Chaves: `dock_ativo` (bool), `dock_posicao` ("rodape"|"rodape-cheio"|"lateral"), `dock_esconder_taskbar` (bool), `dock_zoom` (bool, default True), `dock_widgets` (bool, default True), `dock_fixados` (json list — já mexida pela DockPonte).
- Grupo "Dock" no Hub: toggle principal, `.escolha` de posição, checkbox esconder-taskbar, lista de fixados com remover.

- [ ] **Step 1: failing test** — `hub_definir("dock_ativo","1")` aplica perm e emite estado com `dock_ativo:true`.
- [ ] **Step 2: run FAIL**
- [ ] **Step 3: implementar** (whitelists em `hub_definir` no estilo `whatsapp_transporte`).
- [ ] **Step 4: run PASS**
- [ ] **Step 5: commit** `hub: Dock group — toggle, position, hide-taskbar opt-in`

### Task 6: App wiring + lifecycle

**Files:** Modify `pestinha/app.py`, `pestinha/config.py` (DEFAULT_PERMISSIONS)

- `DEFAULT_PERMISSIONS` += `dock_ativo:False, dock_posicao:"rodape", dock_esconder_taskbar:False, dock_zoom:True, dock_widgets:True, dock_fixados:"[]"`.
- `PestinhaApp`: `self.dock` criado quando `perms["dock_ativo"]` após `criar_ilha`; `apply_perms` reage a `dock_ativo` (cria/destrói); `shutdown()` → `dock.shutdown()` + `plataforma.restaurar_taskbar()`; `atexit` igual.

- [ ] **Step 1: failing test** — app fake com `dock_ativo` cria `self.dock`; desligar destrói e chama `restaurar_taskbar`.
- [ ] **Step 2: run FAIL**
- [ ] **Step 3: implementar**
- [ ] **Step 4: run PASS** + suíte completa `pytest -q` (regressão).
- [ ] **Step 5: commit** + changelog + reiniciar app.

## Review Focus
- `focar_janela` falha silenciosa comum do `SetForegroundWindow` — teste cobre o fallback (attach thread input ou `ShowWindow` antes).
- `redimensionar` pode estourar a tela com muitos ícones — clamp na geometria (largura ≤ workarea-40).
- Ícone de exe sem ícone embutido → `icone_do_exe` `None` → bolha-inicial (não `img` quebrada).
- `dock_fixados` com caminho inexistente → `abrir_app` False + aviso (não crash).
- Desligar `dock_ativo` com taskbar escondida → restaura ANTES de destruir.
