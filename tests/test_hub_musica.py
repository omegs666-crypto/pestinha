"""Hub da ilha, modo música automático, letra expandida e análise de imagens pelo Jorge."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import pytest  # noqa: E402
from PySide6.QtCore import QEventLoop, QTimer  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from pestinha.mind.ollama_local import normalize_messages  # noqa: E402
from pestinha.ui import web_island  # noqa: E402
from pestinha.ui.web_bridge import ATALHOS_INICIO, ABAS_COMPACTA, HUB_CHAVES, Ponte  # noqa: E402

WEB = ROOT / "pestinha" / "ui" / "web"


def _qt():
    return QApplication.instance() or QApplication([])


def _js_hub(vista, codigo):
    """Roda JS na página da janela do Hub (o vista é o QWebEngineView central)."""
    resultado = {}
    laco = QEventLoop()

    def coletar(valor):
        resultado["v"] = valor
        laco.quit()

    vista.page().runJavaScript(codigo, coletar)
    QTimer.singleShot(5_000, laco.quit)
    laco.exec()
    return resultado.get("v")


def _esperar_hub(ilha):
    """Aguarda a janela do Hub abrir, carregar a página e renderizar os itens."""
    janela = None
    for _ in range(50):
        janela = ilha._janelas.get("hub")
        if janela is not None:
            break
        espera = QEventLoop()
        QTimer.singleShot(100, espera.quit)
        espera.exec()
    assert janela is not None, "janela do Hub não abriu"
    vista = janela.centralWidget()
    laco = QEventLoop()
    vista.loadFinished.connect(lambda _ok: laco.quit())
    QTimer.singleShot(15_000, laco.quit)
    laco.exec()
    for _ in range(80):
        if _js_hub(vista, "document.querySelectorAll('aside button').length"):
            break
        espera = QEventLoop()
        QTimer.singleShot(100, espera.quit)
        espera.exec()
    assert _js_hub(vista, "document.querySelectorAll('aside button').length"), "menu do Hub vazio"
    return vista


def test_normalize_messages_so_mantem_imagens_validas_do_usuario():
    msgs = normalize_messages([
        {"role": "user", "content": "veja", "images": ["aaaa", "", 7, "bbbb"]},
        {"role": "assistant", "content": "ok", "images": ["x"]},
    ])
    assert msgs[0]["images"] == ["aaaa", "bbbb"]
    assert "images" not in msgs[1]


def test_hub_so_altera_chaves_permitidas(tmp_path, monkeypatch):
    from tests.test_web_island import FakeApp
    _qt()
    app = FakeApp(tmp_path)
    ponte = Ponte(app)
    reemitidas = []
    monkeypatch.setattr(ponte, "_reemitir_midia", lambda: reemitidas.append(True))
    ponte.hub_definir("ilha_estilo", "compacta")
    assert app.perms["ilha_estilo"] == "compacta"
    ponte.hub_definir("jorge_visao", "false")
    assert app.perms["jorge_visao"] is False
    ponte.hub_definir("ilha_estilo", "classica")
    assert app.perms["ilha_estilo"] == "compacta"              # o estilo clássico não volta mais
    ponte.hub_definir("compacta_abas", "tempo,musica,inventado")
    assert app.perms["compacta_abas"] == "musica,tempo"          # ordem fixa e só abas conhecidas
    ponte.hub_definir("home_atalhos", "monitor,calendario,inventado")
    assert app.perms["home_atalhos"] == "monitor,calendario"
    assert ponte.snapshot()["home_atalhos"] == ["monitor", "calendario"]
    ponte.hub_definir("letras_online", "true")
    assert app.perms["letras_online"] is True and reemitidas == [True]
    ponte.hub_definir("executar_algo", "true")                   # fora da lista: ignorado
    assert "executar_algo" not in app.perms
    assert {"ilha_musica_auto", "letras_online", "jorge_visao"} <= HUB_CHAVES
    assert len(ABAS_COMPACTA) == 20   # as 13 funções + chat + 6 painéis que vieram das vistas grandes
    assert {"monitor", "calendario", "tarefas"} <= set(ATALHOS_INICIO)
    assert "home_atalhos" in HUB_CHAVES
    ponte.shutdown()


@pytest.mark.skipif(not web_island.WEB_OK, reason="sem QtWebEngine")
def test_clique_no_interruptor_do_hub_aplica_a_permissao_e_atualiza_estado(tmp_path):
    from tests.test_web_island import FakeApp, _js, _js_pagina
    _qt()
    app = FakeApp(tmp_path)
    app.perms["ilha_musica_auto"] = True
    ilha = web_island.WebIlha(app)
    ilha.ponte._pedir_midia = lambda: None
    ilha.ponte._timer_midia.stop()
    ilha.show()
    _js(ilha, "1")
    _js_pagina(ilha, "document.querySelector('.dock button[data-vista=\"hub\"]').click()")
    vista_hub = _esperar_hub(ilha)
    imediato = _js_hub(vista_hub, """(() => {
      [...document.querySelectorAll('aside button')].find(b => b.textContent.includes('Música')).click();
      [...document.querySelectorAll('.hub-item')].find(b => b.textContent.includes('Modo música automático'))
        .querySelector('.hub-chave').click();
      const item = [...document.querySelectorAll('.hub-item')].find(b => b.textContent.includes('Modo música automático'));
      return item.querySelector('.hub-chave').getAttribute('aria-checked');
    })()""")
    assert imediato == "false"   # resposta visual imediata, sem esperar o próximo snapshot
    espera = QEventLoop()
    QTimer.singleShot(250, espera.quit)
    espera.exec()
    estado_ui = _js_hub(vista_hub, """(() => {
      const item = [...document.querySelectorAll('.hub-item')].find(b => b.textContent.includes('Modo música automático'));
      return item.querySelector('.hub-chave').getAttribute('aria-checked');
    })()""")
    assert app.perms["ilha_musica_auto"] is False
    assert estado_ui == "false"
    ilha.close()


@pytest.mark.skipif(not web_island.WEB_OK, reason="sem QtWebEngine")
def test_abe_bryan_i_jorge_u_hubu_prikazuju_opcije_persona(tmp_path):
    """Dve nove abe u Hubu: Bryan (pet) i Jorge (mente), sa svim njihovim opcijama."""
    from tests.test_web_island import FakeApp, _js, _js_pagina
    _qt()
    app = FakeApp(tmp_path)
    ilha = web_island.WebIlha(app)
    ilha.ponte._pedir_midia = lambda: None
    ilha.ponte._timer_midia.stop()
    ilha.show()
    _js(ilha, "1")
    _js_pagina(ilha, "document.querySelector('.dock button[data-vista=\"hub\"]').click()")
    vista_hub = _esperar_hub(ilha)
    bryan = _js_hub(vista_hub, """(() => {
      [...document.querySelectorAll('aside button')].find(b => b.textContent.includes('Bryan')).click();
      return [...document.querySelectorAll('.hub-item')].map(i => i.textContent).join(' ');
    })()""")
    for tekst in ("Bolinha", "Fogos", "Falar em voz alta", "Pausar", "Modo teste", "Segundo c"):
        assert tekst in bryan, tekst
    jorge = _js_hub(vista_hub, """(() => {
      [...document.querySelectorAll('aside button')].find(b => b.textContent.includes('Jorge')).click();
      return [...document.querySelectorAll('.hub-item')].map(i => i.textContent).join(' ');
    })()""")
    for tekst in ("Ok Nucleo", "Analisar", "Narrador", "avião", "arquivos", "Responde pela IA"):
        assert tekst in jorge, tekst
    # toggle iz Bryan abe stvarno menja permisiju
    _js_hub(vista_hub, """(() => {
      [...document.querySelectorAll('aside button')].find(b => b.textContent.includes('Bryan')).click();
      const item = [...document.querySelectorAll('.hub-item')].find(b => b.textContent.includes('Bolinha'));
      item.querySelector('.hub-chave').click(); 1;
    })()""")
    espera = QEventLoop()
    QTimer.singleShot(250, espera.quit)
    espera.exec()
    assert app.perms["bolinha"] is False
    ilha.close()


@pytest.mark.skipif(not web_island.WEB_OK, reason="sem QtWebEngine")
def test_ilha_e_sempre_compacta_mesmo_com_perm_classica(tmp_path):
    """A ilha grande foi aposentada: qualquer rota cai na compacta, mesmo com 'classica' salva."""
    from tests.test_web_island import FakeApp, _js, _js_pagina
    _qt()
    app = FakeApp(tmp_path)
    app.perms["ilha_estilo"] = "classica"
    ilha = web_island.WebIlha(app)
    ilha.ponte._pedir_midia = lambda: None
    ilha.ponte._timer_midia.stop()
    ilha.show()
    _js(ilha, "1")
    for _ in range(30):
        if _js_pagina(ilha, "window.nucleoDebug.pontePronta()"):
            break
        espera_canal = QEventLoop()
        QTimer.singleShot(100, espera_canal.quit)
        espera_canal.exec()
    ilha.ponte._emitir_estado()
    espera_estado = QEventLoop()
    QTimer.singleShot(150, espera_estado.quit)
    espera_estado.exec()
    dados = json.loads(_js_pagina(ilha, """(() => {
      window.nucleoDebug.abrir(true);
      window.nucleoDebug.mostrarVista('home');
      return JSON.stringify({
        vista: document.querySelector('#nucleo').dataset.vista,
        estilo: document.querySelector('#nucleo').classList.contains('estilo-compacta'),
        largura: document.querySelector('#nucleo').getBoundingClientRect().width,
      });
    })()"""))
    assert dados["vista"] == "compacto" and dados["estilo"] is True and dados["largura"] <= 460
    ilha.close()


def test_jorge_nao_recebe_imagens_quando_a_visao_esta_desligada(tmp_path, monkeypatch):
    from tests.test_web_island import FakeApp
    _qt()
    app = FakeApp(tmp_path)
    app.perms["jorge_visao"] = False
    ponte = Ponte(app)
    recebidas = []
    monkeypatch.setattr(ponte._ollama, "chat_stream_async", lambda m, msgs: recebidas.append(msgs))
    ponte.enviar_chat("modelo", json.dumps([{"role": "user", "content": "oi", "images": ["abc"]}]))
    assert recebidas and all("images" not in m for m in recebidas[0])
    app.perms["jorge_visao"] = True
    ponte.enviar_chat("modelo", json.dumps([{"role": "user", "content": "oi", "images": ["abc"]}]))
    assert recebidas[-1][-1]["images"] == ["abc"]
    ponte.shutdown()


def test_jorge_e_visao_estao_no_hub_e_no_estado(tmp_path):
    from tests.test_web_island import FakeApp
    _qt()
    app = FakeApp(tmp_path)
    app.perms["compacta_abas"] = ",".join(ABAS_COMPACTA)     # o app real carrega este padrão de DEFAULT_PERMISSIONS
    ponte = Ponte(app)
    dados = ponte.snapshot(logs=False)
    assert dados["jorge_visao"] is True and dados["ilha_musica_auto"] is True
    assert dados["compacta_abas"] == list(ABAS_COMPACTA)
    ponte.shutdown()


def test_musica_entra_no_modo_automatico_e_volta_quando_para(tmp_path, monkeypatch):
    from tests.test_web_island import FakeApp
    _qt()
    ponte = Ponte(FakeApp(tmp_path))
    monkeypatch.setattr(ponte, "_sincronizar_captura", lambda: None)
    monkeypatch.setattr(ponte, "_iniciar_leitura_letras_spotify", lambda _i, _tocando=True: None)
    ponte._midia_lida({"app": "Spotify", "titulo": "Faixa", "artista": "A", "tocando": True})
    assert ponte._midia_visualizando is True
    ponte.shutdown()


def test_js_do_modo_musica_hub_e_anexos_estao_ligados():
    js = (WEB / "ilha.js").read_text(encoding="utf-8")
    hub = (WEB / "hub.js").read_text(encoding="utf-8")
    html = (WEB / "index.html").read_text(encoding="utf-8")
    assert "function sincronizarModoMusica()" in js and "TAM.mini_musica" in js
    assert "if (valor && musicaTocandoFlag && estado.ilha_musica_auto !== false" in js
    assert "function pintarMusica()" in js and "posicaoMidiaAgora(m)" in js
    assert "hub_definir" in hub and "valorNovo" in hub and "role', 'switch'" in hub
    assert 'data-vista="musica"' in html and 'data-vista="hub"' in html and 'id="mus-letra-lista"' in html
    assert 'id="anexar"' in html and 'id="arquivo-imagem"' in html
    assert "reduzirImagem" in js and "images: imagens" in js
    assert "vista_mudou" in js and "hub.js" in html


@pytest.mark.skipif(not web_island.WEB_OK, reason="sem QtWebEngine")
def test_cápsula_vira_cartao_da_musica_e_o_painel_mostra_a_letra(tmp_path):
    from tests.test_web_island import FakeApp, _js, _js_pagina
    _qt()
    ilha = web_island.WebIlha(FakeApp(tmp_path))
    ilha.ponte._pedir_midia = lambda: None           # sem a sessão real do Windows: o teste controla a faixa
    ilha.ponte._timer_midia.stop()
    ilha.show()
    _js(ilha, "1")
    faixa = {"titulo": "Faixa", "artista": "Artista", "app": "Spotify", "tocando": True, "posicao": 10,
             "duracao": 200, "seekavel": True, "letras": ["um", "dois", "tres"], "letras_tempos": [0, 5000, 9000],
             "letra_atual": -1, "letras_estado": "disponiveis", "letras_fonte": "lrclib", "capa": ""}
    ilha.ponte.midia.emit(json.dumps(faixa))
    espera = QEventLoop()
    QTimer.singleShot(700, espera.quit)
    espera.exec()
    cabe = json.loads(_js_pagina(ilha, """JSON.stringify({
        largura: document.querySelector('#nucleo').getBoundingClientRect().width,
        modo: document.querySelector('#nucleo').classList.contains('midia-ativa'),
        nota: getComputedStyle(document.querySelector('#balao'), '::before').content })"""))
    assert cabe["modo"] and cabe["largura"] < 420
    _js_pagina(ilha, "window.nucleoDebug.abrir(true); 1")
    _js_pagina(ilha, "document.querySelector('#mus-exp').click(); 1")
    espera2 = QEventLoop()
    QTimer.singleShot(900, espera2.quit)
    espera2.exec()
    painel = json.loads(_js_pagina(ilha, """JSON.stringify({
        vista: document.querySelector('#nucleo').dataset.vista,
        letra: document.querySelectorAll('#mus-letra-lista p').length,
        largura: document.querySelector('#nucleo').getBoundingClientRect().width })"""))
    assert painel["vista"] == "musica" and painel["letra"] == 3 and painel["largura"] > 600
    ilha.close()


def test_chat_mora_na_compacta(tmp_path):
    """mostrarVista('chat') abre a compacta na aba do chat (mais larga), sem vista clássica."""
    from tests.test_web_island import FakeApp, _js, _js_pagina
    _qt()
    app = FakeApp(tmp_path)
    ilha = web_island.WebIlha(app)
    ilha.ponte._pedir_midia = lambda: None
    ilha.ponte._timer_midia.stop()
    ilha.show()
    _js(ilha, "1")
    for _ in range(30):
        if _js_pagina(ilha, "window.nucleoDebug.pontePronta()"):
            break
        espera = QEventLoop()
        QTimer.singleShot(100, espera.quit)
        espera.exec()
    ilha.ponte._emitir_estado()

    _js_pagina(ilha, "window.nucleoDebug.abrir(true); window.nucleoDebug.mostrarVista('home')")
    dados = json.loads(_js_pagina(ilha, """(() => {
      window.nucleoDebug.mostrarVista('chat');
      const painel = document.querySelector('.cp-painel[data-aba="chat"]');
      return JSON.stringify({
        vista: document.querySelector('#nucleo').dataset.vista,
        painelVisivel: !!painel && !painel.hidden,
        mensagensDentro: !!painel && !!painel.querySelector('#mensagens'),
        semSecaoChat: !document.querySelector('section.vista[data-vista="chat"]'),
      });
    })()"""))
    assert dados["vista"] == "compacto" and dados["painelVisivel"] and dados["mensagensDentro"]
    assert dados["semSecaoChat"]
    espera = QEventLoop()
    QTimer.singleShot(800, espera.quit)
    espera.exec()
    largura = _js_pagina(ilha, "Math.round(document.querySelector('#nucleo').getBoundingClientRect().width)")
    assert largura == 800   # aba do chat usa o tamanho próprio, mais largo que o mini
    ilha.close()


def test_captura_de_audio_nao_para_o_canal_da_musica(tmp_path, monkeypatch):
    # sinais da captura ligados a métodos do Ponte (registrado no QWebChannel) faziam a página
    # parar de receber qualquer sinal Python→JS assim que a faixa começava a tocar
    import json
    import time
    from pestinha.sense import audio
    from tests.test_web_island import FakeApp, _js, _js_pagina
    _qt()
    monkeypatch.setattr(audio.CapturaLoopback, "_capturar",
                        lambda self: [time.sleep(0.05) for _ in iter(lambda: self.isInterruptionRequested(), True)])
    app = FakeApp(tmp_path)
    ilha = web_island.WebIlha(app)
    ilha.ponte._pedir_midia = lambda: None
    ilha.ponte._timer_midia.stop()
    ilha.show()
    _js(ilha, "1")
    for _ in range(30):
        if _js_pagina(ilha, "window.nucleoDebug.pontePronta()"):
            break
        espera = QEventLoop()
        QTimer.singleShot(100, espera.quit)
        espera.exec()
    ilha.ponte._emitir_estado = lambda *a, **k: None
    ilha.ponte._midia_visualizando = True
    ilha.ponte._sincronizar_captura()
    assert ilha.ponte._captura is not None
    ilha.ponte.estado.emit(json.dumps({"pet": "CANAL-OK", "emocao": "feliz", "energia": 50, "estimulacao": 50,
                                       "insatisfacao": 0, "carinho": 0, "voz": False, "offline": False, "logs": []}))
    espera = QEventLoop()
    QTimer.singleShot(400, espera.quit)
    espera.exec()
    assert _js_pagina(ilha, "document.querySelector('#pet-nome').textContent") == "CANAL-OK"
    ilha.ponte.shutdown()
    ilha.close()


def test_aba_personas_grava_pet_travessuras_e_inicio_do_windows(tmp_path, monkeypatch):
    from pestinha import config, plataforma
    from tests.test_web_island import FakeApp
    _qt()
    app = FakeApp(tmp_path)
    app.perms["pet"] = "bryan"
    ponte = Ponte(app)
    monkeypatch.setattr(config, "list_pets", lambda paths: ["bryan", "jorge"])
    monkeypatch.setattr(config, "load_pet", lambda paths, pet_id: {"nome": pet_id.title()})
    inicio = []
    monkeypatch.setattr(plataforma, "definir_inicio_com_sistema", lambda ligado: inicio.append(ligado) or True)
    ponte.hub_definir("pet", "jorge")
    ponte.hub_definir("pet", "inventado")                 # fora da lista de personagens: ignorado
    ponte.hub_definir("travessuras", "true")
    ponte.hub_definir("memes", "false")
    ponte.hub_definir("inicio_windows", "true")
    assert app.perms["pet"] == "jorge"
    assert app.perms["travessuras"] is True and app.perms["memes"] is False
    assert inicio == [True] and "inicio_windows" not in app.perms
    estado = ponte.snapshot()
    assert estado["pet_escolhido"] == "jorge" and {"id": "jorge", "nome": "Jorge"} in estado["pets"]
    assert estado["travessuras"] is True and estado["memes"] is False and estado["inicio_windows"] in (True, False)
    ponte.shutdown()


def test_abas_bryan_e_jorge_no_hub_tem_as_opcoes_das_personas(tmp_path):
    """Cada persona tem aba própria no Hub; as opções da tela antiga + as escondidas do painel."""
    from pestinha.ui.web_bridge import HUB_CHAVES
    texto = (WEB / "hub.js").read_text(encoding="utf-8")
    assert "id: 'bryan'" in texto and "id: 'jorge'" in texto
    for chave in ("ativo", "inicio_windows", "pet", "travessuras", "memes", "fotos", "bilhetes",
                  "cutucar", "carinho", "arrastar", "pousar_janelas",
                  "bolinha", "fogos", "tela_cheia", "rotina", "segundo_celebro",
                  "voz", "ilha_solo", "pausado", "modo_teste", "mostrar_emocao"):
        assert f"chave: '{chave}'" in texto, chave
    for chave in ("pet_mente", "mente_llm", "ia_arquivos", "offline", "narrador",
                  "escuta_jorge", "jorge_visao"):
        assert f"chave: '{chave}'" in texto, chave
    assert {"ativo", "inicio_windows", "pet", "travessuras", "memes", "fotos", "bilhetes",
            "cutucar", "carinho", "arrastar", "pousar_janelas", "bolinha", "fogos",
            "tela_cheia", "rotina", "segundo_celebro", "voz", "voz_modo", "ilha_solo",
            "pausado", "modo_teste", "mostrar_emocao", "pet_mente", "mente_llm",
            "ia_arquivos", "offline", "narrador"} <= HUB_CHAVES


def test_hub_definir_personas_novas_chaves(tmp_path, monkeypatch):
    """As chaves novas das abas Bryan/Jorge chegam ao lugar certo (perm, runtime ou toggle)."""
    from pestinha import config
    from tests.test_web_island import FakeApp
    _qt()
    app = FakeApp(tmp_path)
    ponte = Ponte(app)
    monkeypatch.setattr(config, "list_pets", lambda paths: ["bryan", "jorge"])
    ponte.hub_definir("pet_mente", "bryan")
    assert app.perms["pet_mente"] == "bryan"
    ponte.hub_definir("pet_mente", "inventado")                     # fora da lista: ignorado
    assert app.perms["pet_mente"] == "bryan"
    ponte.hub_definir("voz_modo", "tts")
    assert app.perms["voz_modo"] == "tts"
    ponte.hub_definir("voz_modo", "inventado")                      # modo inválido: ignorado
    assert app.perms["voz_modo"] == "tts"
    ponte.hub_definir("pausado", "true")
    assert app.paused is True
    ponte.hub_definir("pausado", "true")                            # idempotente: não alterna de volta
    assert app.paused is True
    ponte.hub_definir("pausado", "false")
    assert app.paused is False
    ponte.hub_definir("offline", "true")
    assert ponte.offline is True
    ponte.hub_definir("narrador", "false")
    assert ponte.narrador_ligado is False
    ponte.hub_definir("bolinha", "false")
    assert app.perms["bolinha"] is False
    ponte.hub_definir("mente_llm", "false")
    assert app.perms["mente_llm"] is False
    est = ponte.snapshot()
    for campo in ("pet_mente", "voz_modo", "pausado", "offline", "narrador", "ilha_solo",
                  "bolinha", "fogos", "tela_cheia", "rotina", "segundo_celebro",
                  "modo_teste", "mostrar_emocao"):
        assert campo in est, campo
    ponte.shutdown()
