# 2026-12-21 — Revisão geral: lentidão e bugs das últimas entregas

Auditoria das mudanças recentes (J3 repouso, confirmação WhatsApp, dock) contra os 17 pontos
do `REVISAO_TEMP_claude.md`, mais medição real da lentidão do Hub.

## Lentidão — causas medidas (não suposições)

Medido com `long-animation-frame` + `document.getAnimations()` numa ilha WebEngine com
`--disable-gpu` (que é como o app roda agora):

| Causa | Efeito medido | Correção |
|---|---|---|
| `.aura` com `respirar` infinito (máscara `xor` + gradiente cônico, ~1000×600 px) | com a ilha aberta no Hub: dezenas de quadros de 55–130 ms, ~52 fps | aura estática (`opacity .8`); pulso só em `alerta` e `ouvindo` |
| `aplicarEstado` reaplicava tudo a cada 500 ms (ficha, mídia, letras com `scrollIntoView` suave, controles) | trabalho de DOM contínuo, pior com Spotify tocando | portão por assinatura: sem mudança, só o gráfico anda |
| `aplicarAparencia` chamava `pintarMidia` em todo tick | idem | só quando `ilha_midia` muda |
| `setInterval(pintarProgressoMidia, 200)` com a ilha recolhida | 5 escritas de DOM/s num cartão invisível | só com a ilha aberta (ou arrastando o seek) |
| `backdrop-filter` no `dock.css` | raster caro e inútil em janela transparente | removido |

Resultado (Hub aberto): **60 fps, 0 quadros acima de 40 ms, pior quadro 33 ms** (antes ~52 fps e
pior quadro 133 ms). Home, música, painel, grade, fluxos e cérebro: 60 fps. CPU em repouso do
renderer ~0,15 núcleo/s (era >1 antes do `--disable-gpu`).

## Bugs corrigidos

- **Dock: largura desfeita** — `_sincronizar_dock` chamava `reposicionar()` a cada `apply_perms`
  (qualquer toggle do Hub), e isso recolocava a janela em 560 px, desfazendo a largura que a
  página tinha pedido. Agora só reposiciona quando posição ou área útil mudam e reemite para a
  página recalcular.
- **Dock: taskbar presa após travamento** — `restaurar_taskbar` retornava cedo por flag só em
  memória; um crash deixava a barra escondida para sempre. Agora há marcador
  `memory/taskbar_escondida.flag` (restauração forçada no próximo início) e `atexit`
  (registrado uma única vez).
- **Dock: psutil por janela a cada 1,5 s** — dono do `hwnd` agora fica em cache (com poda).
- **WhatsApp: foto em tela com escala** — o UIA devolve pixels físicos e `grabWindow` espera
  lógicos; em 125%/150% o recorte saía deslocado. `_recorte_avatar` converte por `dpr`.
- **WhatsApp: expiração perdida** — `QTimer` grosso pode disparar até ~5% antes; o handler
  comparava `monotonic() >= expira`, falhava e nunca reagendava (a prévia ficava "viva" no estado
  sem aviso, embora o envio continuasse bloqueado por `confirmar_voz`). Agora reagenda o resto.

## Verificado e sem bug (pontos do MD)

- 5 digitação real: foco verificado antes, texto relido depois, nunca envia Enter.
- 7 `whatsapp_voz_confirma`: coerção booleana igual à dos demais.
- 12 `fixar`/`desafixar` dentro do slot: `apply_perms` não destrói a ponte (só `dock_ativo` faz).
- 13 ilha nativa sem `ponte`: cadeia de `getattr` devolve `midia=None`.
- 15 muitas janelas: faixa com scroll horizontal sem barra visível.
- 16 `winId()` no `__init__` cria o handle nativo (igual ao `WebIlha`).
- 17 Hub × menu direito: o Hub relê `dock_fixados` a cada estado (≤500 ms de janela de corrida).

## Testes

`test_dock.py` (+5: taskbar forçada, atexit único, marcador sobrevive ao crash, largura não
desfeita, cache de exe), `test_whatsapp.py` (+2: recorte por dpr, timer adiantado).
