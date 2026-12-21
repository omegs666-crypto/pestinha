# Dock do Windows — barra de apps estilo macOS/Linux

## Goal
Uma barra/dock de aplicativos para o Windows com visual do Pestinha: apps fixados + janelas
abertas, clique para abrir/focar, zoom ao passar o mouse, três posições, widgets (relógio,
mídia) e opção de esconder a taskbar nativa. Tudo opt-in — o dock nasce desligado.

## User flow
1. O usuário liga o dock no Hub (grupo "Dock" novo ou toggle). Uma faixa de vidro aparece na
   posição escolhida: rodapé centralizado (macOS), rodapé largura cheia (taskbar) ou lateral
   esquerda (GNOME/Ubuntu).
2. A faixa mostra, em ordem: apps fixados → separador → janelas abertas → widgets (relógio
   à direita/embaixo + mídia tocando).
3. Clique num fixado abre o app (`os.startfile` no caminho gravado). Clique numa janela aberta
   traz ela à frente (`SetForegroundWindow` + restaurar se minimizada).
4. Ícone sob o cursor cresce ~35% com falloff nos vizinhos (efeito dock); tooltip mostra
   título da janela / nome do app.
5. Menu direito num ícone de janela aberta: "Fixar no dock". Num fixado: "Desafixar". A lista
   `dock_fixados` mora em perms (`[{nome, caminho}]`) e é gerida também pelo Hub.
6. Opt-in "Esconder barra do Windows": oculta a taskbar enquanto o dock está ativo e SEMPRE
   restaura ao desligar o dock, ao mudar de posição ou ao app fechar (`closeEvent`/`atexit`).

## Architecture
- `pestinha/ui/dock.py` — `WebDock(QWidget + QWebEngineView)`: janela fina sem moldura,
  `WA_TranslucentBackground`, always-on-top, `sem_foco_nativo` (não rouba foco ao clicar).
  Posiciona-se por `dock_posicao` em perms: `rodape`, `rodape-cheio`, `lateral`.
- `pestinha/ui/web/dock.html` + `dock.js` + `dock.css` — página da faixa: `.faixa-dock` de
  vidro (tokens do Design System), ícones 44 px, `.sep` entre fixados/janelas/widgets.
- Ponte: `DockPonte(QObject)` em `pestinha/ui/dock_bridge.py` — canal próprio na página,
  não divide o `Ponte` da ilha. Sinais: `apps` (lista fixados+abertas com ícone data-URL),
  `widgets` (hora/data, mídia). Slots: `focar(hwnd)`, `abrir_app(caminho)`, `fixar(caminho,nome)`,
  `desafixar(caminho)`, `definir(chave,valor)` para posição/toggles.
- `pestinha/sense/janelas.py` — coleta em QThread/QTimer (~1,5 s): une `janelas_visiveis`
  (hwnd+rect+max) com `GetWindowText`, `GetWindowThreadProcessId` → caminho do exe
  (`QueryFullProcessImageName`), e ícone via `ExtractIconEx`/`SHGetFileInfo` → PNG data-URL
  (`QImage.save` PNG → base64, mesmo padrão da foto do WhatsApp).
- `pestinha/plataforma/windows.py` — `esconder_taskbar(ligar)` via `SHAppBarMessage`
  (ABM_SETSTATE/ABS_AUTOHIDE ou localizar `Shell_TrayWnd` + `ShowWindow(SW_HIDE)`);
  `restaurar_taskbar()` simétrico. Auto-hide do Windows é mais seguro que SW_HIDE: preferir
  `AppBarData` toggle; fallback SW_HIDE se indisponível.
- Ícones: cache por caminho de exe; fallback = inicial do nome em bolha colorida (padrão do
  avatar do WhatsApp).

## Constraints and non-goals
- Nunca roubar foco nem ativar a própria janela do dock (`WS_EX_NOACTIVATE`, como a ilha).
- Esconder a taskbar é opt-in, reversível a qualquer momento e restaurado no crash path
  (restaurar em `closeEvent`, `shutdown` e `atexit`). Se a restauração falhar, avisar o usuário.
- Não interceptar/atuar sobre a taskbar além de ocultá-la; sem injeção no Explorer.
- Presets "Vidro claro/Apple/Mini/Ilha" (H2) e cantos ativos (H6) ficam fora desta fase.
- A ilha do Pestinha não muda: o dock é uma janela separada; podem conviver.
- `setMask`-like region: a janela é uma faixa simples (não precisa de máscara complexa —
  retângulo já basta; o "rodapé centralizado" é uma janela larga só onde a faixa está).
- Sem `shell` injetado no código de teste: testes não abrem nem focam janelas reais.

## Acceptance
- Ligando o dock no Hub, a faixa aparece na posição escolhida com ícones dos apps fixados e
  das janelas abertas (lista refresca ~1,5 s, sem piscar).
- `focar(hwnd)` restaura janela minimizada e a traz à frente; `abrir_app` inicia o exe.
- Fixar/desafixar persiste em `dock_fixados` e reflete na faixa e no Hub.
- Zoom: ícone sob cursor ~60 px, vizinhos interpolando; sem reflow de layout (só transform).
- Widgets mostram hora/data e a faixa de mídia ativa (mesma fonte `ponte.midia` da ilha —
  duplicar leitura simples no `DockPonte`, sem acoplar).
- Esconder/restaurar taskbar coberto por teste com `AppBarData`/`ShowWindow` stubados:
  desligar o dock sempre restaura, inclusive no `shutdown`.
- Taskbar do Windows permanece visível enquanto o opt-in estiver desligado (padrão).
