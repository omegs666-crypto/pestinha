# Confirmações ricas (foto) + Ilha que não estica — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Completar os itens I2, I4, I5 e J1–J3 do backlog `docs/POSSIVEIS_ATUALIZACOES.md`: foto do contato no card/lista de confirmação, confirmar por voz opt-in, e o balão da ilha crescendo como card acima da pílula em vez de esticá-la.

**Architecture:** Desktop transport (`sense/whatsapp.py`) extrai o avatar recortando a região da foto na linha da conversa via `QScreen.grabWindow` (mesmo mecanismo de `sense/tela.py`); o payload da prévia/lista ganha `foto` como data-URL PNG. A ilha renderiza o card acima da pílula em overlay, sem alargar o `#nucleo`. Confirmar por voz fica atrás de permissão opt-in `whatsapp_confirmar_voz` (padrão desligado — hoje só o clique envia).

**Tech Stack:** PySide6/QtWebEngine (UIA via `comtypes` no transporte Desktop), JavaScript puro na ilha, pytest.

**Spec:** `docs/POSSIVEIS_ATUALIZACOES.md` seções I (I2, I4, I5) e J (J1, J2, J3); changelog `CHANGELOG_NOTAS/2026-12-20_card_confirmacao_whatsapp.md` descreve o card já entregue (I1+I3).

## Global Constraints

- Envio só com confirmação explícita; `confirmar_voz` valida `_whatsapp_pendente` e expiração de 120 s — nenhuma tarefa pode contornar isso.
- Falha ao obter foto NUNCA pode quebrar a prévia: foto é cosmético, fallback é a inicial colorida já existente.
- Design System: nada de `<select>` nativo; botões/listas seguem `.escolha`/tokens (`--verde`, `--fio`, `--a1`).
- Sem `git push` sem pedido explícito; `NUL` nunca entra em commit.
- Regra de arquitetura: `sense` não importa `mind` (há violação pré-existente em `tela.py:210` — ver Task 6).

## Review Focus

- Janela do WhatsApp minimizada/oculta durante o crop: `grabWindow` precisa da janela visível; a preparação já traz o WhatsApp à frente, então o crop deve ocorrer ANTES de `_devolver_tela`.
- Foto retangular mal-cortada em DPI > 100%: usar o retângulo UIA em pixels físicos e testar com fator de escala.
- Data-URL grande em `chat_voz`: avatar ~44 px ⇒ PNG de poucos KB; limitar o crop ao quadrado do avatar, nunca à linha inteira.
- Card "resolvido" com foto: clicar em card antigo continua inerte (já coberto); foto não pode reativar.
- Voz "sim" durante prévia com `whatsapp_confirmar_voz` desligado: deve seguir o comportamento atual (aviso de que não há o que confirmar por voz / ignorar), nunca enviar.

---

### Task 1: Foto do contato no card de confirmação (I2, transporte Desktop)

**Files:**
- Modify: `pestinha/sense/whatsapp.py`
- Modify: `pestinha/ui/web_bridge.py`
- Modify: `pestinha/ui/web/ilha.js` (`adicionarConfirmacaoWhatsapp`)
- Modify: `pestinha/ui/web/ilha.css`
- Test: `tests/test_whatsapp.py`, `tests/test_web_island.py`

**Interfaces:**
- Produces: `preparar()` retorna `resultado["foto"]` → `None` ou data-URL `"data:image/png;base64,…"`. `whatsapp_confirma` ganha campo `"foto"`. `_linhas_conversa()` já retorna `(titulo, elemento)` — a foto usa o retângulo do elemento da linha.

- [ ] **Step 1: failing test** — `preparar` chama `_foto_do_contato(elemento_linha)` e devolve `foto` no resultado `pronto`; UIA falsa devolve `foto is None` sem quebrar:
```python
def test_previa_inclui_foto_quando_a_linha_entrega_recorte(monkeypatch):
    ui = UIWhatsappFalsa()
    monkeypatch.setattr(whatsapp, "_foto_do_contato", lambda el: "data:image/png;base64,XX")
    assert whatsapp.preparar("Ana", "Oi", ui=ui)["foto"] == "data:image/png;base64,XX"
    monkeypatch.setattr(whatsapp, "_foto_do_contato", lambda el: None)
    assert whatsapp.preparar("Ana", "Oi", ui=ui)["foto"] is None
```

- [ ] **Step 2: run, verify FAIL** (`KeyError: 'foto'` ou ausência do helper)

- [ ] **Step 3: implementar** `def _foto_do_contato(elemento) -> str | None` em `whatsapp.py`:
  recorta do retângulo da linha o quadrado do avatar (margem esquerda ~12 px, lado ~40 px, centrado na altura da linha) via `QApplication.primaryScreen().grabWindow(0, x, y, w, h)` (padrão de `tela.py:178`), converte para PNG `QBuffer`+base64 data-URL; retorna `None` em qualquer exceção/retângulo vazio. Chamar em `preparar` depois de `selecionar_contato` confirmar o contato, ANTES de `_devolver_tela`. Guardar `resultado["foto"]`.

- [ ] **Step 4: run, verify PASS**

- [ ] **Step 5: failing test** — ponte repassa `foto` no payload: `chats[-1]["whatsapp_confirma"]["foto"]` presente; e WebEngine: `adicionarConfirmacaoWhatsapp` mostra `<img class="whatsapp-previa-foto">` quando `foto` é data-URL e a `.whatsapp-previa-inicial` quando ausente.

- [ ] **Step 6: run, verify FAIL**

- [ ] **Step 7: implementar** — em `_whatsapp_preparado`, incluir `"foto": resultado.get("foto")` no dict `whatsapp_confirma`; em `adicionarConfirmacaoWhatsapp`, se `previa.foto` começar com `data:image/`, criar `img` (src = data-URL, alt = "") no lugar do span de inicial; CSS `.whatsapp-previa-foto { width:34px; height:34px; border-radius:50%; object-fit:cover; }`.

- [ ] **Step 8: run, verify PASS** + `node --check ilha.js`

- [ ] **Step 9: commit** `whatsapp contact photo in confirmation card`

### Task 2: Foto nas opções de contato ambíguo (I4)

**Files:**
- Modify: `pestinha/sense/whatsapp.py` (`_resultados_busca`/`_linhas_conversa` path)
- Modify: `pestinha/ui/web_bridge.py` (`_whatsapp_preparado`, branch `ambiguo`)
- Modify: `pestinha/ui/web/ilha.js` (`adicionarOpcoesWhatsapp`)
- Modify: `pestinha/ui/web/ilha.css`
- Test: `tests/test_whatsapp.py`, `tests/test_web_island.py`

**Interfaces:**
- Consumes: `_foto_do_contato` da Task 1; `whatsapp_opcoes`/`whatsapp_token` já emitidos.
- Produces: `resultado["fotos"]` → dict `{nome_opcao: data-URL|None}`; `chat_voz` ganha `whatsapp_fotos`.

- [ ] **Step 1: failing test** — `preparar` ambíguo devolve `fotos` dict alinhado às `opcoes`:
```python
def test_ambiguo_inclui_mapa_de_fotos_das_opcoes(monkeypatch):
    monkeypatch.setattr(whatsapp, "_foto_do_contato", lambda el: "data:image/png;base64,AA")
    ui = UIWhatsappFalsa()  # contém "Gabriel Bispo"; pedir "gabriel" com 2 linhas no fake
    r = whatsapp.preparar("Ana", "Oi", ui=ui)  # ajustar fake para gerar ambiguidade
    assert set(r.get("fotos", {})) == set(r["opcoes"])
```

- [ ] **Step 2: run, verify FAIL**

- [ ] **Step 3: implementar** — no resultado `ambiguo`, mapear cada opção ao seu elemento de linha (reusar `dict(_linhas_conversa())`) e preencher `fotos`; opção sem elemento ⇒ `None`. Na ponte, emitir `whatsapp_fotos` junto a `whatsapp_opcoes`. Em `adicionarOpcoesWhatsapp`, aceitar `fotos` opcional e trocar a inicial por `img.whatsapp-opcao-foto` quando houver data-URL.

- [ ] **Step 4: run, verify PASS** + WebEngine: lista com `whatsapp_fotos` renderiza img, sem `fotos` mantém iniciais.

- [ ] **Step 5: commit** `contact photos in ambiguous contact list`

### Task 3: Balão acima da pílula, ilha com largura fixa (J1+J2)

**Files:**
- Modify: `pestinha/ui/web/ilha.css`
- Modify: `pestinha/ui/web/ilha.js` (posicionamento do `#balao`, se necessário)
- Modify: `pestinha/ui/web/index.html` (mover `#balao` para overlay, se necessário)
- Test: `tests/test_web_island.py`

**Interfaces:**
- Consumes: `#balao`, `#balao-txt`, `#balao-confirma`, `filarBalao`/`proximoBalao` existentes.
- Produces: mesmo contrato de ids — testes existentes (`test_balao_de_confirmacao_fica_ate_o_usuario_clicar`, `test_botoes_de_confirmacao_estao_na_ilha`) devem continuar verdes.

- [ ] **Step 1: failing test** — WebEngine: com aviso de texto longo (~200 chars) ativo, `getBoundingClientRect().width` de `#nucleo` não ultrapassa a largura de repouso + 24 px, e o `#balao` renderiza como card acima da pílula:
```python
dados = json.loads(_js_pagina(ilha, """(() => {
    const n = document.querySelector('#nucleo').getBoundingClientRect();
    const b = document.querySelector('#balao').getBoundingClientRect();
    return JSON.stringify({largura: n.width, balaoAcima: b.bottom <= n.top + 2});
})()"""))
assert dados["largura"] <= LARGURA_REPOUSO + 24 and dados["balaoAcima"]
```

- [ ] **Step 2: run, verify FAIL** (hoje o balão estica a pílula em linha)

- [ ] **Step 3: implementar** — `#balao` sai do fluxo flex: `position: absolute; bottom: 100%; left: 50%; transform: translateX(-50%); width: min(320px, 86vw)` com `white-space: normal`, sombra e `border-radius` de card; `#nucleo` ganha `position: relative`. Manter `.ativo` controlando opacidade/pointer-events (não mais `max-width` inline). `.balao-letra`/`.balao-vibra` seguem dentro do card.

- [ ] **Step 4: run, verify PASS** + rerun `test_balao_de_confirmacao_fica_ate_o_usuario_clicar` e `test_botoes_de_confirmacao_estao_na_ilha`.

- [ ] **Step 5: commit** `island balloon floats above pill instead of stretching it`

### Task 4: Orbe mínimo em repouso (J3)

**Files:**
- Modify: `pestinha/ui/web/ilha.css`, `pestinha/ui/web/index.html`/`ilha.js` se o orbe ainda não for standalone
- Test: `tests/test_web_island.py`

- [ ] **Step 1: failing test** — sem balão ativo e chat fechado, a pílula colapsa para ~40–48 px de largura (só o orbe/olho visível).
- [ ] **Step 2: run, verify FAIL**
- [ ] **Step 3: implementar** — estado `repouso` no `#nucleo`: esconder controles laterais, manter orbe + onda de áudio; expandir no hover/clique (reusar a máquina de estados `aberto`/compacto existente).
- [ ] **Step 4: run, verify PASS**
- [ ] **Step 5: commit** `idle island collapses to the orb`

### Task 5: Confirmar por voz (I5, opt-in)

**Files:**
- Modify: `pestinha/config.py` (perm `whatsapp_confirmar_voz`, default `False`)
- Modify: `pestinha/ui/web_bridge.py` (`_executar_comando_voz`, ramo `eh_confirmacao`)
- Modify: `pestinha/ui/web/hub.js` + `index.html` (toggle no Hub, bloco do WhatsApp)
- Test: `tests/test_whatsapp.py`

**Interfaces:**
- Consumes: `eh_confirmacao`, `confirmar_voz`, `_whatsapp_pendente` existentes; padrão de perms do app.

- [ ] **Step 1: failing test** — com perm desligada (default), falar "sim" durante prévia não envia; com perm ligada, envia:
```python
app.perms["whatsapp_confirmar_voz"] = False
ponte._executar_comando_voz("sim")
assert envios == [] and ponte._whatsapp_pendente is not None
app.perms["whatsapp_confirmar_voz"] = True
ponte._executar_comando_voz("sim")
assert _esperar(lambda: envios == [("Ana Silva", "oi")])
```

- [ ] **Step 2: run, verify FAIL**
- [ ] **Step 3: implementar** — no ramo `eh_confirmacao` dentro de `_whatsapp_pendente`, só chamar `confirmar_voz(True)` se `app.perms.get("whatsapp_confirmar_voz")`; senão aviso "Confirmar por voz está desligado — use o botão no chat." Toggle "Confirmar envio por voz" no Hub junto ao bloco de transporte.
- [ ] **Step 4: run, verify PASS**
- [ ] **Step 5: commit** `opt-in voice confirmation for WhatsApp send`

### Task 6: Higiene — falhas pré-existentes da suíte

**Files:**
- Modify: `pestinha/sense/tela.py` (linha ~210, import `sense→mind`)
- Modify: arquivo/teste do pet "Bryan" conforme o teste exigir
- Test: `tests/` (os 3 testes hoje vermelhos)

- [ ] **Step 1** — rodar `pytest tests/test_camadas* tests/ -k "camadas or bryan" -x` e ler a regra violada.
- [ ] **Step 2** — corrigir a violação em `tela.py` (mover a dependência para a camada certa ou injetar) com teste verde.
- [ ] **Step 3** — ajustar o texto visível legado "Bryan" no código (o teste proíbe o nome) ou atualizar o teste se a regra mudou de intenção.
- [ ] **Step 4** — rodar a suíte completa; documentar no changelog o que restar flaky (GPU/WebEngine).
- [ ] **Step 5: commit** `fix preexisting architecture and legacy-name test failures`

### Task 7: WhatsApp Web — validação em DOM real (depende do usuário)

- [ ] **Step 1** — usuário pareia via QR (menu ⋮ → Conectar WhatsApp Web…).
- [ ] **Step 2** — rodar sonda de leitura (sem enviar): `sessao.page.runJavaScript` inspecionando se os seletores de busca/lista/compositor batem no DOM real; ajustar `whatsapp_web.py` onde divergir.
- [ ] **Step 3** — preparar prévia real (sem confirmar); conferir contato/texto; cancelar.
- [ ] **Step 4** — só depois do usuário aprovar: envio real para contato de teste combinado.
- [ ] **Step 5: commit** `whatsapp web live selectors verified`

## Fora deste plano (próximas ondas)

- **H. Dock do Windows** — subprojeto próprio; merece spec + plano separados (é o maior item do backlog).
- **J4. Ilha vertical** — dock lateral é um layout novo; fica para depois de J1–J3 validados.
- **G. Integrações** (Gmail/agenda/etc.) e seções A–F antigas — prioridades menores.
- **Foto no transporte Web** — extrair `img` do DOM da linha via JS; fazer depois da validação real da Task 7.
- **Push** — branch está 6 commits à frente de `origin/whatsapp-confirmado`; subir só quando o usuário pedir.
