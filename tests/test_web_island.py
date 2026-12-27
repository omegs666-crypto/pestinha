"""Ilha em WebEngine: análise do áudio, ponte com ações permitidas, persistência e página local."""
import json
import os
import re
import sys
import time
from pathlib import Path
from types import SimpleNamespace

# GPU desta máquina derruba o contexto do WebEngine em testes ("Context lost"): força software.
os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS", "--disable-gpu --disable-gpu-compositing")

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import numpy as np  # noqa: E402
import pytest  # noqa: E402
from PySide6.QtCore import QEventLoop, QThread, QTimer  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from pestinha.automacao.apps import Apps  # noqa: E402
from pestinha.automacao.catalogo import criar_automacao  # noqa: E402
from pestinha.grafos.persona import criar_persona  # noqa: E402
from pestinha.sense import falar as falar_mod  # noqa: E402
from pestinha.sense.audio import BANDAS, TAXA, analisar  # noqa: E402
from pestinha.ui import web_island  # noqa: E402
from pestinha.ui import web_bridge as web_bridge_mod  # noqa: E402
from pestinha.ui.web_bridge import Ponte  # noqa: E402

WEB_DIR = ROOT / "pestinha" / "ui" / "web"


class FakeApp:
    def __init__(self, memoria):
        self.perms = {"voz": False, "travessuras": False, "ilha_web": True}
        self.paused = False
        self.nome = "Teste"
        self.paths = SimpleNamespace(memory=memoria)
        self.chamadas = []
        self.floats = SimpleNamespace(toggle=lambda chave: self.chamadas.append(chave))
        self.persona = criar_persona(memoria / "persona_grafo.json", memoria / "reacoes.json",
                                     lambda cfg, ctx: None, lambda ms, fn: None, lambda evento="manual", texto="": {})
        self.persona.carregar()
        self.automacao = criar_automacao(memoria / "automacao.json", lambda cfg, ctx: None,
                                         lambda ms, fn: None, lambda evento="manual", texto="": {})
        self.automacao.carregar()
        self.grafos = {"persona": self.persona, "automacao": self.automacao}
        self.automacao_apps = Apps(memoria / "apps.json")
        self.automacao_apps.carregar()
        self.testes = []

    def testar_grafo(self, tipo, evento, texto=""):
        self.testes.append((tipo, evento, texto))

    def toggle_pause(self):
        self.paused = not self.paused

    def apply_perms(self, mudancas):
        self.perms.update(mudancas)


def _qt():
    return QApplication.instance() or QApplication([])


def test_espectro_coloca_o_tom_na_banda_certa():
    t = np.arange(4096) / TAXA
    bandas = analisar(np.sin(2 * np.pi * 1000 * t), TAXA, BANDAS)["bandas"]
    assert len(bandas) == BANDAS
    pico = int(np.argmax(bandas))
    bordas = np.geomspace(40.0, min(16_000.0, TAXA / 2), BANDAS + 1)
    assert bordas[pico] <= 1000 <= bordas[pico + 1] * 1.01
    assert all(0.0 <= v <= 1.0 for v in bandas)


def test_espectro_com_silencio_e_entrada_invalida_devolve_zeros():
    casos = [[], [0.0] * 10, [float("nan")] * 200, np.zeros((4, 4)), None, "abc"]
    for caso in casos:
        resultado = analisar(caso)
        assert resultado["bandas"] == [0.0] * BANDAS
        assert resultado["rms"] == 0.0 and resultado["pico"] == 0.0


def test_acoes_seguem_a_lista_permitida(tmp_path):
    _qt()
    app = FakeApp(tmp_path)
    ponte = Ponte(app)
    ponte.acao("pausa", True)
    assert app.paused
    ponte.acao("concentracion", True)          # já pausado: não alterna de novo
    assert app.paused
    ponte.acao("concentracion", False)
    assert not app.paused
    ponte.acao("voz", False)
    assert app.perms["voz"] is True
    ponte.acao("avion", True)
    assert ponte.offline
    ponte.acao("executar_qualquer_coisa", True)  # fora da lista: ignorado
    ponte.painel("neural")
    ponte.painel("../../etc")                  # fora da lista: ignorado
    assert app.chamadas == ["neural"]
    ponte.shutdown()


def test_chat_respeita_modo_aviao_e_recusa_mensagens_malformadas(tmp_path):
    _qt()
    ponte = Ponte(FakeApp(tmp_path))
    erros, fins = [], []
    ponte.erro.connect(erros.append)
    ponte.chat_fim.connect(lambda: fins.append(True))
    ponte.acao("avion", True)
    ponte.enviar_chat("qualquer", json.dumps([{"role": "user", "content": "oi"}]))
    assert erros == ["Modo avião ativo: o chat local está desligado."] and fins == [True]
    ponte.acao("avion", False)
    ponte.enviar_chat("qualquer", "{não é json")
    assert erros[-1] == "Mensagem inválida." and len(fins) == 2
    ponte.shutdown()


def test_voz_do_llm_sem_modelo_usa_voz_do_sistema(tmp_path, monkeypatch):
    _qt()
    monkeypatch.setattr(falar_mod, "pronto", lambda *a, **k: False)   # simula máquina sem o Kokoro baixado
    ponte = Ponte(FakeApp(tmp_path))
    faladas = []
    monkeypatch.setattr(ponte._voz, "speak", faladas.append)
    ponte.falar_resposta("", "resposta curta")
    assert faladas == ["resposta curta"]
    ponte._voz_do_sistema("falha")
    assert faladas == ["resposta curta", "resposta curta"]
    ponte.shutdown()


def test_shutdown_espera_worker_qthread_ativo(tmp_path):
    _qt()

    class Worker(QThread):
        def run(self):
            while not self.isInterruptionRequested():
                self.msleep(5)

    ponte = Ponte(FakeApp(tmp_path))
    worker = Worker()
    ponte._baixador_tts = worker
    worker.start()
    ponte.shutdown()
    assert not worker.isRunning()


def test_persistencia_aceita_so_json_valido_e_nomes_conhecidos(tmp_path):
    _qt()
    app = FakeApp(tmp_path)
    ponte = Ponte(app)
    ponte.salvar("layout", '{"ok": 1}')
    assert json.loads((tmp_path / "web_layout.json").read_text(encoding="utf-8")) == {"ok": 1}
    ponte.salvar("layout", "isto não é json")
    assert ponte.carregar("layout") == '{"ok": 1}'
    ponte.salvar("outro_arquivo", "{}")
    assert not (tmp_path / "web_outro_arquivo.json").exists()
    assert ponte.carregar("outro_arquivo") == ""
    ponte.shutdown()


def test_estado_normaliza_dados_corrompidos(tmp_path):
    _qt()
    app = FakeApp(tmp_path)
    app.drives = SimpleNamespace(energy="sem número", stimulation=2.5)
    app.protest = None
    app.pet_state = SimpleNamespace(emotion=None, tone=None)
    dados = Ponte(app).snapshot()
    assert dados["energia"] == 0
    assert dados["estimulacao"] == 100
    assert dados["insatisfacao"] == 0
    assert dados["atividade"] == 0
    assert isinstance(dados["logs"], list)


def test_grafo_da_memoria_monta_nos_e_arestas(tmp_path):
    """A aba Cérebro recebe o mapa da memória: episódio ligado a ação, emoção e contexto."""
    _qt()
    app = FakeApp(tmp_path)
    app.memory = SimpleNamespace(
        recent=[{"id": "1", "quando": "2026-11-16T10:00:00", "contexto": "WORK|feliz",
                 "acao": "bilhete", "resultado": "aceitou", "valencia": 0.7}],
        table={"WORK|feliz": {"bilhete": [3, 0.5]}})
    app.conditioning = SimpleNamespace(V={"PRESS": 0.9})
    app.drives = SimpleNamespace(energy=0.6, stimulation=0.3, contact=0.2)
    app.pet_state = SimpleNamespace(emotion="feliz")
    dados = json.loads(Ponte(app).grafo())
    tipos = {n["tipo"] for n in dados["nos"]}
    assert {"pet", "emocao", "acao", "contexto", "episodio", "drive", "pista"} <= tipos
    assert any(a["de"].startswith("ep:") for a in dados["arestas"])
    assert any(a.get("valencia") == pytest.approx(0.7) for a in dados["arestas"])


def test_grafo_sem_memoria_nao_quebra(tmp_path):
    """Sem memória ainda, o grafo mostra só o pet no centro — nunca erro."""
    _qt()
    dados = json.loads(Ponte(FakeApp(tmp_path)).grafo())
    assert dados["nos"] and dados["nos"][0]["tipo"] == "pet"


def test_chat_com_mente_injeta_persona_do_jorge(tmp_path):
    """Com a mente ligada, o chat recebe o system do Jorge na frente do histórico."""
    _qt()
    app = FakeApp(tmp_path)
    app.perms["mente_llm"] = True
    app.mente = {"nome": "Jorge", "persona": "coach confiante e útil"}
    ponte = Ponte(app)
    capturado = {}
    ponte._ollama.chat_stream_async = lambda m, msgs: capturado.update(msgs=msgs)
    ponte.enviar_chat("modelo", json.dumps([{"role": "user", "content": "oi"}]))
    assert capturado["msgs"][0]["role"] == "system"
    assert "Jorge" in capturado["msgs"][0]["content"]
    assert capturado["msgs"][1]["role"] == "user"


def test_chat_sem_mente_nao_injeta_system(tmp_path):
    """Toggle desligado = chat cru, sem persona injetada."""
    _qt()
    app = FakeApp(tmp_path)
    app.perms["mente_llm"] = False
    app.mente = {"nome": "Jorge", "persona": "x"}
    ponte = Ponte(app)
    capturado = {}
    ponte._ollama.chat_stream_async = lambda m, msgs: capturado.update(msgs=msgs)
    ponte.enviar_chat("modelo", json.dumps([{"role": "user", "content": "oi"}]))
    assert capturado["msgs"][0]["role"] == "user"


def test_pagina_nao_carrega_recursos_externos():
    """Privacidade: nada de fontes, scripts ou imagens vindos da internet."""
    proibido = re.compile(r"""(src|href)\s*=\s*["']https?://|@import\s+(url\()?["']?https?://|fetch\(\s*["']https?://""")
    arquivos = [p for p in WEB_DIR.rglob("*") if p.suffix in {".html", ".css", ".js"}]
    assert arquivos
    achados = [str(p.relative_to(WEB_DIR)) for p in arquivos if proibido.search(p.read_text(encoding="utf-8"))]
    assert achados == []


def test_nucleo_nao_tem_sombra_preta_externa():
    css = (WEB_DIR / "ilha.css").read_text(encoding="utf-8")
    nucleo = re.search(r"\.nucleo\s*\{([^}]+)\}", css, re.S)
    sombra = re.search(r"box-shadow:\s*([^;]+);", nucleo.group(1), re.S).group(1)
    assert sombra.count("inset") == 2
    assert "rgba(0, 0, 0" not in sombra


def test_factory_escolhe_webengine_ou_nativa(tmp_path, monkeypatch):
    _qt()
    app = FakeApp(tmp_path)
    if not web_island.WEB_OK:
        pytest.skip("PySide6-WebEngine não instalado")
    ilha = web_island.criar_ilha(app)
    assert isinstance(ilha, web_island.WebIlha)
    ilha.shutdown()
    ilha.close()
    app.perms["ilha_web"] = False
    monkeypatch.setattr(web_island, "Ilha", lambda a: ("nativa", a))
    assert web_island.criar_ilha(app) == ("nativa", app)


def test_pagina_carrega_com_tres_quadros_e_ponte(tmp_path):
    _qt()
    if not web_island.WEB_OK:
        pytest.skip("PySide6-WebEngine não instalado")
    ilha = web_island.WebIlha(FakeApp(tmp_path))
    ilha.show()
    laco = QEventLoop()
    ilha.view.loadFinished.connect(lambda _ok: laco.quit())
    QTimer.singleShot(15_000, laco.quit)
    laco.exec()
    resultado = {}
    laco2 = QEventLoop()

    def coletar(valor):
        resultado["v"] = valor
        laco2.quit()

    ilha.view.page().runJavaScript("document.querySelectorAll('iframe').length + ':' + typeof QWebChannel", coletar)
    QTimer.singleShot(5_000, laco2.quit)
    laco2.exec()
    assert resultado.get("v") == "3:function"
    ilha.shutdown()
    ilha.close()


def test_salvar_grafo_avisa_as_outras_telas_com_a_origem(tmp_path):
    _qt()
    ponte = Ponte(FakeApp(tmp_path))
    recebidos = []
    ponte.grafo_mudou.connect(lambda *dados: recebidos.append(dados))
    ponte.salvar_grafo("persona", "tela-1", json.dumps({"ativo": True, "nos": [], "arestas": []}))
    assert recebidos[0][0] == "persona" and recebidos[0][1] == "tela-1"
    assert json.loads(recebidos[0][2])["ativo"] is True
    ponte.salvar_grafo("persona", "tela-1", "isto não é json")
    ponte.salvar("automacao", json.dumps({"ativo": False, "nos": [], "arestas": []}))
    assert len(recebidos) == 2 and recebidos[1][0] == "automacao" and recebidos[1][1] == ""
    ponte.shutdown()


@pytest.mark.skipif(not web_island.WEB_OK, reason="PySide6-WebEngine não instalado")
def test_modo_automacoes_abre_o_editor_local_e_testa(tmp_path):
    _qt()
    app = FakeApp(tmp_path)
    ilha = web_island.WebIlha(app)
    carga = QEventLoop()
    ilha.view.loadFinished.connect(lambda _ok: carga.quit())
    QTimer.singleShot(15_000, carga.quit)
    ilha.show()
    carga.exec()
    assert _js_pagina(ilha, "document.querySelector('[data-fluxo=\"automacao\"]').click(); true") is True
    espera = QEventLoop()
    QTimer.singleShot(2000, espera.quit)
    espera.exec()
    estado = _js_pagina(ilha, """(() => {
      const f = document.querySelector('[data-quadro="automacao"]');
      const nos = f.contentDocument ? f.contentDocument.querySelectorAll('.node').length : -1;
      return String(!f.hidden) + ':' + f.getAttribute('src').includes('tipo=automacao') + ':' + nos;
    })()""")
    assert estado == "true:true:8"
    assert _js_pagina(ilha, """document.querySelector('[data-quadro="automacao"]').contentDocument
      .querySelector('#testar').click(); true""") is True
    espera_teste = QEventLoop()
    QTimer.singleShot(400, espera_teste.quit)
    espera_teste.exec()
    assert app.testes == [("automacao", "manual", "")]
    ilha.shutdown()
    ilha.close()


def test_posicao_da_pilula_fica_dentro_da_tela():
    from PySide6.QtCore import QRect
    tela = QRect(0, 0, 1920, 1080)
    w, h = 1040, 620
    regiao = QRect(*web_island.REGIAO_INICIAL)            # pílula fechada: (330, 0, 380, 52)
    assert web_island.limitar_posicao(800, 0, tela, w, h, regiao) == (800, 0)
    x, y = web_island.limitar_posicao(-5000, -300, tela, w, h, regiao)
    assert x + regiao.left() == 0 and y == 0              # região encostada na borda esquerda
    x, y = web_island.limitar_posicao(9000, 5000, tela, w, h, regiao)
    assert x + regiao.right() == 1919 and y + regiao.bottom() == 1079
    x, y = web_island.limitar_posicao(1520, 529, tela, w, h, regiao)
    assert 0 <= x + regiao.left() and x + regiao.right() <= 1919


def test_posicao_limita_regiao_larga_do_balao():
    """O balão do narrador alarga a pílula (~940 px): a região inteira fica na tela, não só 380 px."""
    from PySide6.QtCore import QRect
    tela = QRect(0, 0, 1920, 1080)
    w, h = 1040, 620
    regiao = QRect(32, 0, 976, 88)                        # máscara real medida com balão ativo
    x, y = web_island.limitar_posicao(1520, 529, tela, w, h, regiao)
    assert x + regiao.right() == 1919 and x + regiao.left() >= 0


@pytest.mark.skipif(not web_island.WEB_OK, reason="sem QtWebEngine")
def test_posicao_salva_mantem_o_tamanho_cheio_da_janela(tmp_path):
    """Com posição salva a janela só era movida e ficava com 100x30 do Qt: a pílula aparecia cortada."""
    QApplication.instance() or QApplication([])
    (tmp_path / web_island.ARQUIVO_POSICAO).write_text(json.dumps({"x": 600, "y": 300}), encoding="utf-8")
    ilha = web_island.WebIlha(FakeApp(tmp_path))
    assert (ilha.width(), ilha.height()) == web_island.JANELA
    ilha.close()


def test_posicao_topo_centraliza_colada_no_topo():
    from PySide6.QtCore import QRect
    tela = QRect(0, 0, 1920, 1080)
    assert web_island.posicao_topo(tela, 1040) == (440, 0)
    assert web_island.posicao_topo(QRect(1920, 30, 1920, 1080), 1040) == (1920 + 440, 30)


@pytest.mark.skipif(not web_island.WEB_OK, reason="sem QtWebEngine")
def test_pilula_comeca_no_topo_e_desgruda_e_encaixa(tmp_path):
    """Encostada no topo: só sai ao ser puxada para baixo; soltando perto da borda, volta a encostar."""
    QApplication.instance() or QApplication([])
    ilha = web_island.WebIlha(FakeApp(tmp_path))
    assert ilha.modo == "topo" and ilha.y() == 0
    ilha.mover_por(30, 0)                          # encostada: desliza na horizontal, sem sair da borda
    assert ilha.modo == "topo" and ilha.y() == 0
    ilha.mover_por(0, 300)                         # dy real = página já se acha livre: o Python desgruda junto
    assert ilha.modo == "livre" and ilha.y() == 300
    ilha.mover_por(0, -100)
    assert ilha.y() == 200
    ilha.move(ilha.x(), 10)                        # soltou colada na borda de cima
    ilha.ao_soltar()
    assert ilha.modo == "topo" and ilha.y() == 0
    assert json.loads((tmp_path / web_island.ARQUIVO_POSICAO).read_text(encoding="utf-8"))["modo"] == "topo"
    ilha.desgrudar()
    ilha.move(ilha.x(), 400)
    ilha.ao_soltar()
    assert ilha.modo == "livre"                    # longe do topo: fica onde foi solta
    ilha.close()


@pytest.mark.skipif(not web_island.WEB_OK, reason="sem QtWebEngine")
@pytest.mark.skipif(not web_island.WEB_OK, reason="sem QtWebEngine")
def test_ao_soltar_reemite_modo_e_desgrudar_livre_idempotente(tmp_path):
    """Dessincronia página↔Python: soltar reemite o modo do Python; desgrudar já-livre também."""
    QApplication.instance() or QApplication([])
    ilha = web_island.WebIlha(FakeApp(tmp_path))
    ilha.desgrudar()                                  # livre, no ar
    ilha.move(ilha.x(), 400)
    ilha.ao_soltar()
    assert ilha.modo == "livre"
    vistos = []
    ilha.ponte.modo_mudou.connect(vistos.append)
    ilha.ao_soltar()                                  # ainda livre: reemite "livre" para a página
    ilha.desgrudar()                                  # já livre: também reemite
    assert vistos == ["livre", "livre"]
    ilha.close()


def test_desgrudar_do_rodape_preserva_posicao_visivel_apos_regiao_mudar(tmp_path):
    """A região livre pode chegar antes do callback de desgrudar; a cápsula não deve saltar ao meio."""
    QApplication.instance() or QApplication([])
    ilha = web_island.WebIlha(FakeApp(tmp_path))
    ilha._encaixar_rodape(ilha.screen().availableGeometry())
    antes = ilha.y() + ilha.height() - web_island.RODAPE_ALTURA - web_island.RODAPE_RECUO

    # Simula a página enviando a região do modo livre antes do slot de desgrudar.
    ilha.aplicar_regiao(378, 4, 284, 44)
    ilha.desgrudar()
    depois = ilha.y() + web_island.TOPO_LIVRE

    assert depois == antes
    ilha.close()


@pytest.mark.skipif(not web_island.WEB_OK, reason="sem QtWebEngine")
def test_posicao_salva_livre_volta_livre_e_topo_volta_centralizada(tmp_path):
    QApplication.instance() or QApplication([])
    (tmp_path / web_island.ARQUIVO_POSICAO).write_text(json.dumps({"x": 600, "y": 300, "modo": "livre"}), encoding="utf-8")
    ilha = web_island.WebIlha(FakeApp(tmp_path))
    assert ilha.modo == "livre" and (ilha.x(), ilha.y()) != (440, 0)
    ilha.close()
    (tmp_path / web_island.ARQUIVO_POSICAO).write_text(json.dumps({"x": 600, "y": 300, "modo": "topo"}), encoding="utf-8")
    ilha = web_island.WebIlha(FakeApp(tmp_path))
    assert ilha.modo == "topo" and ilha.y() == 0
    ilha.close()


def test_ponte_entrega_aparencia_do_pet_e_formas_dos_olhos(tmp_path):
    from pestinha.core.emotion import EYE_SHAPES
    _qt()
    dados = json.loads(Ponte(FakeApp(tmp_path)).aparencia_pet())
    assert dados["olhos"] == EYE_SHAPES
    assert set(dados["cores"]) == {"moldura", "casca", "tela", "olho", "brilho"}
    assert dados["acessorios"] == {}


def test_snapshot_traz_a_emocao_como_chave(tmp_path):
    _qt()
    app = FakeApp(tmp_path)
    app.pet_state = SimpleNamespace(emotion="feliz", tone=SimpleNamespace(r={}))
    assert Ponte(app).snapshot()["emocao_chave"] == "feliz"


def test_snapshot_traz_o_carinho_do_pet(tmp_path):
    """O mascote precisa saber quando o pet está com os olhinhos fechados de carinho."""
    _qt()
    app = FakeApp(tmp_path)
    app.pet_state = SimpleNamespace(emotion="contente", tone=None, feliz_fechado=lambda: True)
    assert Ponte(app).snapshot()["carinho"] is True
    app.pet_state = SimpleNamespace(emotion="observando", tone=None)
    assert Ponte(app).snapshot()["carinho"] is False


def test_gesto_do_mascote_entra_pelos_mesmos_caminhos_do_pet(tmp_path):
    """Cutucada, carinho e carinho instantâneo no mascote chamam as ações do pet."""
    _qt()
    app = FakeApp(tmp_path)
    app.on_poke = lambda: app.chamadas.append("cutucada")
    app.menu_caress = lambda: app.chamadas.append("carinho")
    app.on_double_click = lambda: app.chamadas.append("carinho_forte")
    ponte = Ponte(app)
    ponte.mascote_interacao("cutucada")
    ponte.mascote_interacao("carinho")
    ponte.mascote_interacao("carinho_forte")
    ponte.mascote_interacao("desconhecida")
    assert app.chamadas == ["cutucada", "carinho", "carinho_forte"]
    ponte.shutdown()


def test_mascote_liberar_chama_a_saida_do_pet(tmp_path):
    """Arrastar o mascote para fora da ilha chama liberar_da_ilha no app."""
    _qt()
    app = FakeApp(tmp_path)
    app.liberar_da_ilha = lambda: app.chamadas.append("saiu")
    ponte = Ponte(app)
    ponte.mascote_liberar()
    assert app.chamadas == ["saiu"]
    ponte.shutdown()


def test_snapshot_traz_o_modo_um_persona_so(tmp_path):
    """O mascote fica visivelmente dormindo dentro da ilha, mesmo com energia cheia."""
    _qt()
    app = FakeApp(tmp_path)
    app.perms.update({"ilha": True, "ilha_solo": True})
    app._solo_livre = False
    app.drives = SimpleNamespace(energy=1.0)
    app.pet_state = SimpleNamespace(emotion="feliz", tone=SimpleNamespace(r={}))
    estado = Ponte(app).snapshot()
    assert estado["solo"] is True and estado["solo_livre"] is False
    assert estado["emocao"] == "DORMINDO"
    assert estado["emocao_chave"] == "dormindo"

    app._solo_livre = True
    fora = Ponte(app).snapshot()
    assert fora["solo_livre"] is True
    assert fora["emocao_chave"] == "feliz"


def test_acao_solo_alterna_a_permissao(tmp_path):
    _qt()
    app = FakeApp(tmp_path)
    app.perms["ilha_solo"] = False
    ponte = Ponte(app)
    ponte.acao("solo", True)
    assert app.perms["ilha_solo"] is True
    ponte.shutdown()


def test_midia_comando_so_aceita_teclas_da_lista(tmp_path, monkeypatch):
    """O cartão de música só manda teclas de mídia conhecidas; qualquer outro nome é ignorado."""
    _qt()
    from pestinha.automacao import midia

    class SinalFalso:
        def connect(self, callback):
            self.callback = callback

        def emit(self, *args):
            self.callback(*args)

    class ComandoFalso:
        def __init__(self, _comando, _parent, _preferido=None):
            self.resultado = SinalFalso()
            self.finished = SinalFalso()

        def start(self):
            self.resultado.emit(None)
            self.finished.emit()

        def isRunning(self):
            return False

        def wait(self, _timeout):
            return True

    enviados = []
    monkeypatch.setattr(midia, "executar", enviados.append)
    monkeypatch.setattr(web_bridge_mod, "ComandoMidia", ComandoFalso)
    ponte = Ponte(FakeApp(tmp_path))
    ponte.midia_comando("tocar_pausar")
    ponte.midia_comando("apagar_tudo")
    ponte.midia_comando("mudo")
    assert enviados == ["tocar_pausar", "mudo"]
    ponte.shutdown()


def test_midia_so_avisa_a_pagina_quando_a_musica_muda(tmp_path):
    _qt()
    ponte = Ponte(FakeApp(tmp_path))
    recebidos = []
    ponte.midia.connect(recebidos.append)
    faixa = {"titulo": "Faixa", "artista": "A", "album": "", "tocando": True, "app": "Spotify.exe", "capa": ""}
    ponte._midia_lida(faixa)
    ponte._midia_lida(dict(faixa))      # mesma faixa: a página não recebe nada novo
    ponte._midia_lida(None)             # uma falha transitória preserva o último dado bom
    assert len(recebidos) == 1
    ponte._midia_lida(None)             # duas falhas seguidas limpam a sessão
    assert len(recebidos) == 2
    assert json.loads(recebidos[0])["titulo"] == "Faixa" and recebidos[1] == ""
    ponte.shutdown()


def test_aparencia_da_ilha_grava_o_valor_pedido(tmp_path):
    """Os interruptores de aparência gravam exatamente o estado que a página pediu."""
    _qt()
    app = FakeApp(tmp_path)
    ponte = Ponte(app)
    assert ponte.snapshot()["ilha_mascote"] is True            # padrão: tudo visível
    ponte.acao("ilha_relogio", False)
    assert app.perms["ilha_relogio"] is False
    assert ponte.snapshot()["ilha_relogio"] is False
    ponte.acao("ilha_relogio", True)
    assert app.perms["ilha_relogio"] is True
    ponte.acao("ilha_mascote", False)
    assert app.perms["ilha_mascote"] is False and ponte.snapshot()["ilha_mascote"] is False
    assert "ilha_legendas" not in ponte.snapshot()
    ponte.shutdown()


def test_aparencia_da_ilha_esta_nas_configuracoes():
    """Os três interruptores existem nos padrões e aparecem na tela de configurações do Qt."""
    from pestinha import config
    chaves = {"ilha_mascote", "ilha_relogio", "ilha_midia"}
    assert all(config.DEFAULT_PERMISSIONS[c] is True for c in chaves)
    listados = {chave for _, itens in config.PERMISSION_GROUPS for chave, *_ in itens}
    assert "ilha_legendas" not in listados


def test_player_midia_e_somente_spotify(tmp_path, monkeypatch):
    _qt()
    ponte = Ponte(FakeApp(tmp_path))
    leituras = []
    monkeypatch.setattr(ponte, "_pedir_midia", lambda: leituras.append(True))

    ponte.midia_selecionar("Google Chrome")
    assert ponte._midia_app_preferido is None and leituras == []
    ponte.midia_selecionar("Spotify")
    assert ponte._midia_app_preferido == "Spotify" and leituras == [True]
    resultados = []
    ponte.midia_volume_resultado.connect(lambda pedido, ok: resultados.append(ok))
    ponte.midia_volume("Google Chrome", .5, "1")
    assert resultados == [False]
    ponte.shutdown()


def test_letras_online_trazem_tempos_por_linha(tmp_path, monkeypatch):
    _qt()
    app = FakeApp(tmp_path)
    app.perms["letras_online"] = True
    ponte = Ponte(app)
    pedidos, emitidos = [], []
    monkeypatch.setattr(ponte, "_pedir_letras_online", lambda ident, dados: pedidos.append(ident))
    monkeypatch.setattr(ponte, "_iniciar_leitura_letras_spotify", lambda ident, tocando=True: None)
    monkeypatch.setattr(ponte, "_sincronizar_captura", lambda: None)
    ponte.midia.connect(lambda t: emitidos.append(json.loads(t) if t else None))
    faixa = {"app": "Spotify", "titulo": "勇者", "artista": "YOASOBI", "tocando": True, "duracao": 196}
    from pestinha.ui.web_bridge import _identidade_midia
    identidade = _identidade_midia(faixa)
    ponte._midia_lida(dict(faixa))
    assert pedidos == [identidade] and emitidos[-1]["letras_estado"] == "aguardando"
    ponte._letras_online_resultados.put((identidade, [(710, "まるで"), (3030, "終わり")]))
    ponte._reemitir_midia()
    ultimo = emitidos[-1]
    assert ultimo["letras"] == ["まるで", "終わり"] and ultimo["letras_tempos"] == [710, 3030]
    assert ultimo["letras_fonte"] == "lrclib"
    ponte._letras_online_resultados.put(("Spotify|Outra|X", [(1, "velha")]))
    ponte._reemitir_midia()
    assert emitidos[-1]["letras"] == ["まるで", "終わり"]           # resultado de outra faixa é ignorado
    ponte.shutdown()


def test_letra_da_tela_do_spotify_vence_o_lrclib_e_o_lrclib_fica_de_reserva(tmp_path, monkeypatch):
    _qt()
    app = FakeApp(tmp_path)
    app.perms["letras_online"] = True
    ponte = Ponte(app)
    emitidos = []
    monkeypatch.setattr(ponte, "_pedir_letras_online", lambda ident, dados: None)
    monkeypatch.setattr(ponte, "_iniciar_leitura_letras_spotify", lambda ident, tocando=True: None)
    monkeypatch.setattr(ponte, "_sincronizar_captura", lambda: None)
    ponte.midia.connect(lambda t: emitidos.append(json.loads(t) if t else None))
    faixa = {"app": "Spotify", "titulo": "Faixa", "artista": "Artista", "tocando": True, "duracao": 200}
    from pestinha.ui.web_bridge import _identidade_midia
    identidade = _identidade_midia(faixa)
    ponte._midia_lida(dict(faixa))
    ponte._letras_online_resultados.put((identidade, [(1000, "versao lrclib"), (5000, "outra")]))
    ponte._letras_spotify_resultados.put((identidade, {
        "letras": ["linha do spotify", "segunda do spotify"], "letra_atual": 1, "letras_estado": "disponiveis"}))
    ponte._reemitir_midia()
    ultimo = emitidos[-1]
    assert ultimo["letras"] == ["linha do spotify", "segunda do spotify"]
    assert ultimo["letra_atual"] == 1 and ultimo["letras_fonte"] == "spotify"
    assert "letras_tempos" not in ultimo                          # a linha vem do destaque do Spotify
    ponte._letras_spotify_resultados.put((identidade, {"letras": [], "letra_atual": -1, "letras_estado": "sem_letra"}))
    ponte._reemitir_midia()
    assert emitidos[-1]["letras_fonte"] == "lrclib"               # tela de letras fechada: LRCLIB de reserva
    assert ponte._timer_letras_spotify.isActive()                 # tocando: a linha é relida a cada segundo
    ponte._midia_lida({**faixa, "tocando": False})
    assert not ponte._timer_letras_spotify.isActive()
    ponte.shutdown()


def test_cartao_midia_tem_letras_spotify_volume_e_fundo_por_capa():
    html = (WEB_DIR / "index.html").read_text(encoding="utf-8")
    css = (WEB_DIR / "ilha.css").read_text(encoding="utf-8")
    js = (WEB_DIR / "ilha.js").read_text(encoding="utf-8")
    cartao = html.split('<article class="card c-foco">', 1)[0]
    assert 'data-acao="ilha_legendas"' not in html
    assert 'id="midia-volume"' in html and 'id="midia-letra-modal"' in html
    assert 'id="midia-app"' in html and "Google Chrome" not in js
    assert 'id="midia-letra-online"' in html and "letras_tempos" in js and "indiceLetra" in js
    assert "ilha_legendas" not in js and "Parakeet" not in cartao
    assert "TranscritorLocal" not in (ROOT / "pestinha" / "ui" / "web_bridge.py").read_text(encoding="utf-8")
    assert "def transcrever" in (ROOT / "pestinha" / "sense" / "ouvir.py").read_text(encoding="utf-8")
    assert "--midia-cor-a" in css and "--midia-cor-b" in css
    assert "getImageData" in js and "aplicarPaletaCapa" in js
    assert 'id="midia-seek"' in html and "midia_buscar(segundos" in js
    assert "midia_seek_resultado" in js and "pintarProgressoMidia" in js
    assert ".midia-progresso { margin-top: auto" in css
    assert "width: 16px; height: 16px" in css and "font-size: 12px" in css
    assert "midia_volume" in js and "atualizarLetras" in js


def test_progresso_midia_nao_reinicia_com_atualizacao_de_metadados():
    js = (WEB_DIR / "ilha.js").read_text(encoding="utf-8")
    bloco = js.split("function aoMidia(texto) {", 1)[1].split("function pintarMidia()", 1)[0]
    assert "const posicaoMudou" in bloco and "const estadoMudou" in bloco
    assert "if (faixaMudou || !anterior || estadoMudou || posicaoMudou) midiaAtualizadaEm = agora;" in bloco
    assert "midiaAtualizadaEm = performance.now();" not in bloco


def test_faixa_aparece_no_balao_da_ilha_e_volta_apos_os_comentarios():
    js = (WEB_DIR / "ilha.js").read_text(encoding="utf-8")
    css = (WEB_DIR / "ilha.css").read_text(encoding="utf-8")
    html = (WEB_DIR / "index.html").read_text(encoding="utf-8")
    assert "atualizarBalaoMidia(midiaAtual)" in js
    assert "balao.classList.add('ativo', 'midia')" in js
    assert "if (!item) { balaoOcupado = false; mostrarMidiaNoBalao(); agendarRepouso(); return; }" in js
    assert "texto: [titulo, artista].filter(Boolean).join(' · ').slice(0, 150)" in js
    assert "m.letras[indice]" in js and "indiceLetra(m)" in js and "balao-letra" in html
    assert "sincronizarPersonasMusica(!!(musicaNoBalao && musicaNoBalao.tocando))" in js
    assert ".nucleo.midia-ativa #mascote" in css and ".nucleo.midia-ativa #jorge-slot-ilha" in css
    assert "personas-pulam-somem" in css and "personas-ocultas" in css
    assert "balao-vibra" in html and "barra.style.setProperty('--nivel'" in js
    assert ".balao.midia .origem" in css


def test_midia_tocando_ativa_loopback_somente_para_animacao(tmp_path, monkeypatch):
    _qt()
    ponte = Ponte(FakeApp(tmp_path))
    sincronizacoes = []
    niveis = []
    ponte.niveis.connect(niveis.append)
    monkeypatch.setattr(ponte, "_sincronizar_captura", lambda: sincronizacoes.append(True))
    ponte._midia_lida({"titulo": "Faixa", "tocando": True})
    assert ponte._midia_visualizando is True
    ponte._niveis_captura({"rms": 0.2})
    assert len(niveis) == 1
    ponte._midia_lida({"titulo": "Faixa", "tocando": False})
    assert ponte._midia_visualizando is False
    ponte._niveis_captura({"rms": 0.2})
    assert len(niveis) == 1
    assert sincronizacoes == [True, True]
    ponte.shutdown()


def test_parada_do_loopback_nao_bloqueia_a_ponte(tmp_path):
    class Sinal:
        def __init__(self):
            self.callback = None

        def connect(self, callback):
            self.callback = callback

        def emit(self):
            self.callback()

    class CapturaFalsa:
        def __init__(self):
            self.finished = Sinal()
            self.running = True
            self.interrompida = False

        def isRunning(self):
            return self.running

        def requestInterruption(self):
            self.interrompida = True

        def wait(self, *_):
            raise AssertionError("a parada de mídia não deve esperar no thread da interface")

    _qt()
    ponte = Ponte(FakeApp(tmp_path))
    captura = CapturaFalsa()
    captura.finished.connect(lambda: ponte._captura_finalizada(captura))
    ponte._captura = captura
    ponte._midia_visualizando = True
    ponte._midia_visualizando = False

    ponte._sincronizar_captura()

    assert captura.interrompida
    assert ponte._captura is None
    assert captura in ponte._capturas_parando
    captura.running = False
    captura.finished.emit()
    assert not ponte._capturas_parando
    ponte.shutdown()


def test_niveis_do_loopback_sao_limitados_a_15hz(tmp_path, monkeypatch):
    _qt()
    ponte = Ponte(FakeApp(tmp_path))
    ponte._midia_visualizando = True
    niveis = []
    ponte.niveis.connect(niveis.append)
    tempos = iter((10.0, 10.02, 10.08))
    with monkeypatch.context() as contexto:
        contexto.setattr(web_bridge_mod.time, "monotonic", lambda: next(tempos))
        for _ in range(3):
            ponte._niveis_captura({"rms": .2})
    assert len(niveis) == 2
    ponte.shutdown()


def test_personas_da_ilha_somem_so_enquanto_a_midia_toca():
    js = (WEB_DIR / "ilha.js").read_text(encoding="utf-8")
    css = (WEB_DIR / "ilha.css").read_text(encoding="utf-8")
    bloco = js.split("function sincronizarPersonasMusica(tocando) {", 1)[1].split("function atualizarBalaoMidia", 1)[0]
    assert "if (ativa === jaAtiva) return;" in bloco
    assert "nucleo.classList.add('midia-ativa')" in bloco
    assert "nucleo.classList.remove('midia-ativa', 'personas-ocultas')" in bloco
    assert ".nucleo.personas-ocultas #mascote" in css
    assert "#chat-jorge-slot" not in css


def test_letras_atrasadas_de_outra_faixa_sao_descartadas(tmp_path):
    _qt()
    ponte = Ponte(FakeApp(tmp_path))
    atual = "Spotify|Faixa nova|Artista"
    ponte._midia_identidade = atual
    ponte._letras_spotify_resultados.put(("Spotify|Faixa antiga|Artista", {
        "letras": ["letra antiga"], "letra_atual": 0, "letras_estado": "disponiveis",
    }))
    ponte._coletar_letras_spotify()
    assert ponte._letras_spotify_cache is None
    ponte._letras_spotify_resultados.put((atual, {
        "letras": ["letra nova"], "letra_atual": 0, "letras_estado": "disponiveis",
    }))
    ponte._coletar_letras_spotify()
    assert ponte._letras_spotify_cache["letras"] == ["letra nova"]
    ponte.shutdown()


def test_linha_do_tempo_midia_formata_progresso_e_clampa_busca():
    from datetime import timedelta
    from types import SimpleNamespace
    from pestinha.sense.midia_sessao import montar, normalizar_linha_do_tempo, ticks_para_posicao

    timeline = SimpleNamespace(
        start_time=timedelta(seconds=10),
        end_time=timedelta(seconds=265),
        position=timedelta(seconds=94),
        min_seek_time=timedelta(seconds=10),
        max_seek_time=timedelta(seconds=265),
    )
    assert normalizar_linha_do_tempo(timeline) == (84.0, 255.0)
    assert ticks_para_posicao(timeline, 84) == 94 * 10_000_000
    assert ticks_para_posicao(timeline, 999) == 265 * 10_000_000
    dados = montar("Faixa", "Artista", "", 4, None, "Spotify", timeline, True)
    assert dados["posicao"] == 84.0 and dados["duracao"] == 255.0 and dados["seekavel"]
    assert normalizar_linha_do_tempo(None) == (0.0, 0.0)


def test_posicao_tocando_soma_o_tempo_desde_a_ultima_atualizacao_do_player():
    from datetime import datetime, timedelta, timezone
    from types import SimpleNamespace
    from pestinha.sense.midia_sessao import normalizar_linha_do_tempo

    agora = datetime(2026, 12, 13, 12, 0, 0, tzinfo=timezone.utc)
    timeline = SimpleNamespace(start_time=timedelta(0), end_time=timedelta(seconds=200),
                               position=timedelta(seconds=40), last_updated_time=agora - timedelta(seconds=7))
    assert normalizar_linha_do_tempo(timeline, tocando=True, agora=agora) == (47.0, 200.0)
    assert normalizar_linha_do_tempo(timeline, tocando=False, agora=agora) == (40.0, 200.0)   # pausado não anda
    timeline.last_updated_time = agora - timedelta(seconds=500)
    assert normalizar_linha_do_tempo(timeline, tocando=True, agora=agora) == (200.0, 200.0)  # nunca passa do fim


@pytest.mark.skipif(not web_island.WEB_OK, reason="PySide6-WebEngine não instalado")
def test_navegacao_tem_hub_direto_e_inicio_leve(tmp_path):
    """O antigo menu separado some; suas páginas são acessadas pelo Hub (janela própria)."""
    from tests.test_hub_musica import _esperar_hub, _js_hub
    _qt()
    ilha = web_island.WebIlha(FakeApp(tmp_path))
    ilha.show()
    codigo = """(() => {
        const abas = [...document.querySelectorAll('.dock button[data-vista]')].map(b => b.dataset.vista);
        const inicio = [...document.querySelectorAll('.vista[data-vista="home"] .card')].map(c => c.className.split(' ').pop());
        const monitor = [...document.querySelectorAll('.cp-painel[data-aba="monitor"] .card')].map(c => c.className.split(' ').pop());
        const temSegundaio = !!document.querySelector('.vista[data-vista="segundaio"]');
        return JSON.stringify({ abas, inicio, monitor, temSegundaio });
    })()"""
    dados = json.loads(_js(ilha, codigo))
    assert dados["abas"] == ["home", "chat", "hub"]
    assert dados["inicio"] == ["c-pet", "c-midia", "c-foco", "c-bryan", "c-gravador", "c-fluxos", "c-jorge"]
    assert set(dados["monitor"]) == {"c-som", "c-neural", "c-narrador"}
    assert dados["temSegundaio"] is False
    # o Hub abre como janela separada; as páginas ficam no grupo "Páginas"
    _js_pagina(ilha, "document.querySelector('.dock button[data-vista=\"hub\"]').click(); 1")
    vista_hub = _esperar_hub(ilha)
    _js_hub(vista_hub, """[...document.querySelectorAll('#hub-lateral button')]
        .find(b => b.textContent.includes('Funções')).click(); 1""")
    espera = QEventLoop()
    QTimer.singleShot(400, espera.quit)
    espera.exec()
    assert _js_hub(vista_hub, "document.querySelectorAll('.hub-page-card').length") >= 19
    ilha.shutdown()
    ilha.close()


def test_limpar_tela_pede_o_recolhimento_e_a_opcao_ocultar_alterna(tmp_path):
    _qt()
    app = FakeApp(tmp_path)
    ponte = Ponte(app)
    pedidos = []
    ponte.ocultar.connect(lambda: pedidos.append(True))
    ponte.acao("limpar_tela", True)
    assert pedidos == [True]
    assert ponte.snapshot()["ilha_ocultar_sozinha"] is True          # padrão: ocultar sozinha ligado
    ponte.acao("ilha_ocultar_sozinha", False)
    assert app.perms["ilha_ocultar_sozinha"] is False and ponte.snapshot()["ilha_ocultar_sozinha"] is False
    ponte.shutdown()


def test_config_tem_a_opcao_ocultar_sozinha_nas_configuracoes():
    from pestinha import config
    assert config.DEFAULT_PERMISSIONS["ilha_ocultar_sozinha"] is True
    listados = {chave for _, itens in config.PERMISSION_GROUPS for chave, *_ in itens}
    assert "ilha_ocultar_sozinha" in listados


@pytest.mark.skipif(not web_island.WEB_OK, reason="PySide6-WebEngine não instalado")
def test_limpar_tela_recolhe_a_ilha_para_o_rodape(tmp_path):
    """A janela vira a faixa do rodapé (modo 'rodape') e a página tem o botão Limpar tela."""
    _qt()
    ilha = web_island.WebIlha(FakeApp(tmp_path))
    ilha.show()
    tem_botao = _js(ilha, "document.querySelector('#limpar-tela') !== null")
    assert tem_botao is True
    ilha.recolher_para_rodape()
    assert ilha.modo == "rodape" and ilha.ponte.modo == "rodape"
    ilha.shutdown()
    ilha.close()


@pytest.mark.skipif(not web_island.WEB_OK, reason="PySide6-WebEngine não instalado")
def test_botao_limpar_tela_fecha_o_painel_e_recolhe_de_verdade(tmp_path):
    """Clicar em Limpar tela com a ilha aberta fecha o painel na página e leva a janela para o rodapé."""
    _qt()
    ilha = web_island.WebIlha(FakeApp(tmp_path))
    ilha.show()
    _js(ilha, "nucleoDebug.abrir(true); document.querySelector('#limpar-tela').click(); 1")
    espera = QEventLoop()
    QTimer.singleShot(800, espera.quit)
    espera.exec()
    classes = _js_pagina(ilha, "document.querySelector('#nucleo').className")
    assert "rodape" in classes and "aberto" not in classes
    assert ilha.modo == "rodape"
    ilha.shutdown()
    ilha.close()


@pytest.mark.skipif(not web_island.WEB_OK, reason="PySide6-WebEngine não instalado")
def test_entrada_do_chat_com_botao_enviar_e_cabecalho_em_menu(tmp_path):
    """Enter ou o botão ↑ enviam; o microfone fica dentro do campo e as opções ficam no menu ⋮."""
    _qt()
    ilha = web_island.WebIlha(FakeApp(tmp_path))
    ilha.show()
    codigo = """(() => {
        const comp = document.querySelector('.composer');
        return JSON.stringify({
            enviar: document.querySelector('#enviar') !== null,
            microfone: comp.querySelector('#ouvir svg') !== null,
            onda: comp.querySelectorAll('.onda i').length,
            menu: document.querySelector('details.menu-chat') !== null,
            atualizar_no_menu: document.querySelector('details.menu-chat #atualizar') !== null,
            sons_marcados: document.querySelector('#sons-chat').checked,
            exportar: document.querySelector('#chat-exportar') !== null,
            limpar: document.querySelector('#chat-limpar') !== null,
        });
    })()"""
    dados = json.loads(_js(ilha, codigo))
    assert dados["enviar"] is True and dados["microfone"] is True and dados["onda"] == 11
    assert dados["menu"] is True and dados["atualizar_no_menu"] is True
    assert dados["sons_marcados"] is True and dados["exportar"] and dados["limpar"]
    ilha.shutdown()
    ilha.close()


@pytest.mark.skipif(not web_island.WEB_OK, reason="PySide6-WebEngine não instalado")
def test_chat_limpo_mantem_um_so_fantasma_e_estado_vazio_util(tmp_path):
    """O chat usa o fantasma do cabeçalho uma vez só e orienta no primeiro uso."""
    _qt()
    ilha = web_island.WebIlha(FakeApp(tmp_path))
    ilha.show()
    dados = json.loads(_js(ilha, """(() => {
        nucleoDebug.abrir(true);
        nucleoDebug.mostrarVista('chat');
        const mensagens = document.querySelector('#mensagens');
        return JSON.stringify({
            fantasmaCabecalho: document.querySelectorAll('#chat-jorge-slot #jorge-ilha').length,
            fantasmaDuplicadoFicha: document.querySelector('#ficha-avatar') !== null,
            vazio: getComputedStyle(mensagens, '::before').content,
            fichaAntiga: document.querySelector('.cp-painel[data-aba="chat"] #chat-ficha') !== null,
            largura: Math.round(document.querySelector('#nucleo').getBoundingClientRect().width),
            altura: Math.round(document.querySelector('#nucleo').getBoundingClientRect().height),
            mensagensAltura: Math.round(mensagens.getBoundingClientRect().height),
        });
    })()"""))
    assert dados["fantasmaCabecalho"] == 1
    assert dados["fantasmaDuplicadoFicha"] is False
    assert dados["vazio"] not in ("none", "normal", '""')
    assert dados["fichaAntiga"] is False
    assert dados["largura"] == 800 and dados["altura"] == 460
    assert dados["mensagensAltura"] > 120
    ilha.shutdown()
    ilha.close()


@pytest.mark.skipif(not web_island.WEB_OK, reason="PySide6-WebEngine não instalado")
def test_chat_estilo_mochi_rail_e_sugestoes_com_mascotes(tmp_path):
    """O chat segue a referência: rail com relógio/clipboard/notas, header avatar+nome e chips pequenos."""
    _qt()
    ilha = web_island.WebIlha(FakeApp(tmp_path))
    ilha.show()
    dados = json.loads(_js(ilha, """(() => {
        nucleoDebug.abrir(true);
        nucleoDebug.mostrarVista('chat');
        const painel = document.querySelector('.cp-painel[data-aba="chat"]');
        return JSON.stringify({
            cards: [...painel.querySelectorAll('[data-chat-card]')].map(e => e.dataset.chatCard),
            identidade: !!painel.querySelector('.chat-id .chat-sub #ficha-status'),
            avatarGrande: getComputedStyle(painel.querySelector('.slot-chat')).width,
            rotuloAtalhos: !!painel.querySelector('.chat-sugestoes small'),
            prompts: [...painel.querySelectorAll('.chat-prompt')].map(b => ({
                texto: b.querySelector('.chat-prompt-label')?.textContent.trim(),
                pedido: b.dataset.prompt,
                canvas: !!b.querySelector('canvas'),
            })),
            linkNotas: !!painel.querySelector('[data-chat-aba="notas"]'),
        });
    })()"""))
    assert dados["cards"] == ["relogio", "clipboard", "notas"]
    assert dados["identidade"] and int(float(dados["avatarGrande"].replace("px", ""))) >= 48
    assert dados["rotuloAtalhos"] is False
    assert len(dados["prompts"]) == 4
    assert all(p["texto"] and p["pedido"] and p["canvas"] for p in dados["prompts"])
    assert dados["linkNotas"]
    _js(ilha, "document.querySelector('[data-chat-aba=\"notas\"]').click(); 1")
    assert _js(ilha, "window.nucleoCompacta.aba()") == "notas"
    ilha.shutdown()
    ilha.close()


@pytest.mark.skipif(not web_island.WEB_OK, reason="PySide6-WebEngine não instalado")
def test_voz_segmentada_e_escolha_de_modelo_no_menu(tmp_path):
    """A voz do Jorge é um controle segmentado (Masculina/Feminina/Francisca) e o modelo pode ser trocado no menu."""
    _qt()
    ilha = web_island.WebIlha(FakeApp(tmp_path))
    ilha.show()
    codigo = """(() => {
        const botoes = [...document.querySelectorAll('.seg-voz [data-genero]')].map(b => b.dataset.genero);
        const sel = document.querySelector('#ficha-tts');
        const modeloBotao = document.querySelector('#modelo-atual');
        return JSON.stringify({ botoes, selOculto: sel.hidden, modeloHabilitado: !modeloBotao.disabled });
    })()"""
    dados = json.loads(_js(ilha, codigo))
    assert dados == {"botoes": ["masculina", "feminina", "francisca"], "selOculto": True, "modeloHabilitado": True}
    ilha.shutdown()
    ilha.close()


def test_falar_resposta_usa_a_voz_do_modelo_antes_do_kokoro(tmp_path, monkeypatch):
    """A resposta é falada pelo modelo (lfm3) primeiro; o texto lido é limitado para não virar minutos de áudio."""
    _qt()
    ponte = Ponte(FakeApp(tmp_path))
    chamadas = []
    monkeypatch.setattr(ponte._ollama, "speak_async", lambda m, t, c=(): chamadas.append(("modelo", m, t)))
    monkeypatch.setattr(ponte, "_falar_fixa", lambda t: chamadas.append(("kokoro", t)) or True)
    ponte.falar_resposta("lfm3-omni:latest", "x" * 2000)
    assert chamadas == [("modelo", "lfm3-omni:latest", "x" * web_bridge_mod.VOZ_MAX_CHARS)]
    ponte.shutdown()


def test_parar_audio_corta_a_voz_do_modelo_e_do_sistema(tmp_path, monkeypatch):
    _qt()
    ponte = Ponte(FakeApp(tmp_path))
    cancelados = []
    monkeypatch.setattr(ponte._ollama, "cancel_speech", lambda: cancelados.append("modelo"))
    monkeypatch.setattr(ponte._voz, "cancel", lambda: cancelados.append("sistema"))
    ponte.parar_audio()
    assert cancelados == ["modelo", "sistema"]
    ponte.shutdown()


@pytest.mark.skipif(not web_island.WEB_OK, reason="PySide6-WebEngine não instalado")
def test_um_so_jorge_que_viaja_da_ilha_para_o_chat(tmp_path):
    """Há um único indicador do Jorge; ele vai para o cabeçalho do chat ao abrir e volta para a ilha ao sair."""
    _qt()
    ilha = web_island.WebIlha(FakeApp(tmp_path))
    ilha.show()
    codigo = """(() => {
        const indicadores = document.querySelectorAll('#jorge-ilha, #jorgito').length;
        nucleoDebug.abrir(true);
        nucleoDebug.mostrarVista('chat');
        const noChat = document.querySelector('#chat-jorge-slot > #jorge-ilha') !== null;
        window.nucleoCompacta.mostrarAba('musica');
        const naIlha = document.querySelector('#jorge-slot-ilha > #jorge-ilha') !== null;
        return JSON.stringify({ indicadores, noChat, naIlha });
    })()"""
    dados = json.loads(_js(ilha, codigo))
    assert dados == {"indicadores": 1, "noChat": True, "naIlha": True}
    ilha.shutdown()
    ilha.close()


def _js(ilha, codigo):
    """Roda JS na página da ilha e devolve o resultado (espera o carregamento antes)."""
    laco = QEventLoop()
    ilha.view.loadFinished.connect(lambda _ok: laco.quit())
    QTimer.singleShot(15_000, laco.quit)
    laco.exec()
    resultado = {}
    laco2 = QEventLoop()

    def coletar(valor):
        resultado["v"] = valor
        laco2.quit()

    ilha.view.page().runJavaScript(codigo, coletar)
    QTimer.singleShot(5_000, laco2.quit)
    laco2.exec()
    return resultado.get("v")


def _js_pagina(ilha, codigo):
    """Executa JavaScript numa página já carregada, sem aguardar outro loadFinished."""
    resultado = {}
    laco = QEventLoop()

    def coletar(valor):
        resultado["v"] = valor
        laco.quit()

    ilha.view.page().runJavaScript(codigo, coletar)
    QTimer.singleShot(5_000, laco.quit)
    laco.exec()
    return resultado.get("v")


@pytest.mark.skipif(not web_island.WEB_OK, reason="PySide6-WebEngine não instalado")
def test_inicio_abre_na_compacta_e_a_grade_antiga_ficou_aposentada(tmp_path):
    """A ilha grande foi aposentada: abrir mostra a compacta; a grade da home não é mais exibida."""
    _qt()
    ilha = web_island.WebIlha(FakeApp(tmp_path))
    ilha.show()
    _js(ilha, "window.nucleoDebug.abrir(true); 1")
    espera_abertura = QEventLoop()
    QTimer.singleShot(650, espera_abertura.quit)
    espera_abertura.exec()
    codigo = """(() => {
        const home = document.querySelector('section.vista[data-vista="home"]');
        nucleoDebug.mostrarVista('home');   // rota legada: cai na compacta
        return JSON.stringify({
            vista: document.querySelector('#nucleo').dataset.vista,
            homeOculta: home ? !home.classList.contains('ativa') : true,
            abas: document.querySelectorAll('.cp-abas button[data-aba]').length,
            abaAtiva: window.nucleoCompacta.aba(),
        });
    })()"""
    dados = json.loads(_js_pagina(ilha, codigo))
    assert dados["vista"] == "compacto" and dados["homeOculta"] and dados["abas"] == 21
    # os atalhos agora são as abas da compacta: clicar numa troca o painel
    dados2 = json.loads(_js_pagina(ilha, """JSON.stringify((() => {
        document.querySelector('.cp-abas button[data-aba="musica"]').click();
        return { aba: window.nucleoCompacta.aba(),
                 visivel: !document.querySelector('.cp-painel[data-aba="musica"]').hidden };
    })())"""))
    assert dados2 == {"aba": "musica", "visivel": True}
    ilha.shutdown()
    ilha.close()


@pytest.mark.skipif(not web_island.WEB_OK, reason="PySide6-WebEngine não instalado")
def test_animacao_de_desgrude_nao_excede_a_regiao_da_capsula(tmp_path):
    """A animação não pode crescer além da máscara nativa e cortar a ponta durante o primeiro movimento."""
    _qt()
    ilha = web_island.WebIlha(FakeApp(tmp_path))
    ilha.show()
    codigo = """(() => {
        const keyframes = [...document.styleSheets].flatMap(sheet => {
            try { return [...sheet.cssRules]; } catch (_) { return []; }
        }).find(rule => rule.type === CSSRule.KEYFRAMES_RULE && rule.name === 'soltar');
        const escalas = [...keyframes.cssRules]
            .map(rule => parseFloat(rule.style.getPropertyValue('scale')))
            .filter(Number.isFinite);
        const nucleo = document.querySelector('#nucleo');
        nucleo.classList.add('soltando');
        return JSON.stringify({ escalas, timing: getComputedStyle(nucleo).animationTimingFunction });
    })()"""
    dados = json.loads(_js(ilha, codigo))
    assert max(dados["escalas"]) <= 1
    assert dados["timing"] == "ease-out"
    ilha.shutdown()
    ilha.close()


@pytest.mark.skipif(not web_island.WEB_OK, reason="PySide6-WebEngine não instalado")
@pytest.mark.skip(reason="o pet saiu da ilha: agora fica animado nos cartões do Início")
def test_mascote_compacto_tem_margem_para_maos_sem_sair_da_capsula(tmp_path):
    """O canvas reserva espaço para braços e mãos, mas permanece dentro da faixa compacta."""
    _qt()
    ilha = web_island.WebIlha(FakeApp(tmp_path))
    ilha.show()
    codigo = """(() => {
        const c = document.querySelector('#mascote');
        const r = c.getBoundingClientRect(), n = document.querySelector('#nucleo').getBoundingClientRect();
        const v = document.documentElement;
        return JSON.stringify({ buffer: c.height, esperado: Math.round(50 * (window.devicePixelRatio || 1)),
            altura: getComputedStyle(c).height, mascoteDentro: r.bottom <= n.bottom,
            capsulaDentro: n.left >= 0 && n.top >= 0 && n.right <= v.clientWidth && n.bottom <= v.clientHeight,
            regiao: { x: n.left, y: n.top, w: n.width, h: n.height } });
    })()"""
    dimensoes = json.loads(_js(ilha, codigo))
    assert dimensoes == {"buffer": dimensoes["esperado"], "esperado": dimensoes["esperado"],
                         "altura": "34px", "mascoteDentro": True, "capsulaDentro": True,
                         "regiao": {"x": 380, "y": 6, "w": 280, "h": 40}}
    from PySide6.QtCore import QRect
    espera_regiao = QEventLoop()
    QTimer.singleShot(100, espera_regiao.quit)
    espera_regiao.exec()
    assert ilha._regiao.contains(QRect(380, 6, 280, 40))
    ilha.shutdown()
    ilha.close()


@pytest.mark.skipif(not web_island.WEB_OK, reason="PySide6-WebEngine não instalado")
def test_clique_em_botao_toca_o_blip(tmp_path):
    """Cada clique em botão, cartão, orbe ou mascote gera o blip de clique (síntese Web Audio, sem arquivo de som)."""
    _qt()
    ilha = web_island.WebIlha(FakeApp(tmp_path))
    ilha.show()
    codigo = """(() => {
        window.__sons = 0;
        const iniciar = OscillatorNode.prototype.start;
        OscillatorNode.prototype.start = function (...a) { window.__sons++; return iniciar.apply(this, a); };
        document.querySelector('button[data-vista="som"]').click();
        document.querySelector('#mascote').click();
        document.querySelector('#gv-marcar') && document.querySelector('#gv-marcar').click();
        return String(window.__sons);
    })()"""
    assert _js(ilha, codigo) == "3"
    ilha.shutdown()
    ilha.close()


@pytest.mark.skipif(not web_island.WEB_OK, reason="PySide6-WebEngine não instalado")
def test_grade_termina_arrasto_quando_o_soltar_se_perde(tmp_path):
    """Se o botão é solto fora da janela, o próximo movimento sem botão encerra o arrasto (sem encaixe preso)."""
    _qt()
    ilha = web_island.WebIlha(FakeApp(tmp_path))
    ilha.show()
    _js(ilha, "window.nucleoDebug.abrir(true); window.nucleoDebug.mostrarVista('grade'); 1")
    for _ in range(25):                                        # o iframe da grade carrega sob demanda
        espera = QEventLoop()
        QTimer.singleShot(400, espera.quit)
        espera.exec()
        if _js_pagina(ilha, """(() => { const f = document.querySelector('iframe[data-quadro="parrilla"]');
            return !!(f && f.src && f.contentDocument && f.contentDocument.querySelector('.pa-caja')); })()"""):
            break
    codigo = """(() => {
        const d = document.querySelector('iframe[data-quadro="parrilla"]').contentDocument;
        const cab = d.querySelector('.pa-w .pa-cab'), r = cab.getBoundingClientRect();
        cab.dispatchEvent(new PointerEvent('pointerdown', { clientX: r.left + 20, clientY: r.top + 10, bubbles: true, button: 0, pointerId: 1, pointerType: 'mouse', isPrimary: true }));
        d.dispatchEvent(new PointerEvent('pointermove', { clientX: r.left + 80, clientY: r.top + 40, buttons: 1, bubbles: true, pointerId: 1, pointerType: 'mouse', isPrimary: true }));
        const preso = d.querySelector('.pa-caja').classList.contains('is-arrastra');
        d.dispatchEvent(new PointerEvent('pointermove', { clientX: r.left + 90, clientY: r.top + 40, buttons: 0, bubbles: true, pointerId: 1, pointerType: 'mouse', isPrimary: true }));
        return preso + ':' + d.querySelector('.pa-caja').classList.contains('is-arrastra');
    })()"""
    assert _js(ilha, codigo) == "true:false"
    ilha.shutdown()
    ilha.close()


@pytest.mark.skipif(not web_island.WEB_OK, reason="PySide6-WebEngine não instalado")
def test_menu_do_chat_troca_o_provedor_glm_openrouter_ollama(tmp_path):
    """O menu ⋮ do chat tem seletor próprio (.escolha) de provedor e grava a escolha pela ponte."""
    _qt()
    app = FakeApp(tmp_path)
    app.perms["provedor_llm"] = "glm"
    ilha = web_island.WebIlha(app)
    ilha.show()
    codigo = """(() => {
        const botao = document.querySelector('#provedor-atual');
        const lista = document.querySelector('#provedor-lista');
        const inicial = botao.textContent;
        botao.click();
        const aberta = !lista.hidden;
        const itens = [...lista.querySelectorAll('li')].map(li => li.dataset.valor);
        lista.querySelector('li[data-valor="openrouter"]').click();
        const depois = botao.textContent;
        const modeloOllamaOculto = document.querySelector('#escolha').hidden;
        const nativos = document.querySelectorAll('#menu-chat select:not([hidden])').length;
        return JSON.stringify({inicial, aberta, itens, depois, modeloOllamaOculto, nativos});
    })()"""
    dados = json.loads(_js(ilha, codigo))
    assert dados["itens"] == ["glm", "openrouter", "nvidia", "devin", "ollama"]
    assert dados["aberta"] is True and "GLM" in dados["inicial"]
    assert "OpenRouter" in dados["depois"] and dados["modeloOllamaOculto"] is True
    assert dados["nativos"] == 0
    assert app.perms["provedor_llm"] == "openrouter"
    ilha.shutdown()
    ilha.close()


@pytest.mark.skipif(not web_island.WEB_OK, reason="PySide6-WebEngine não instalado")
def test_hub_mostra_campos_do_glm_free_sem_vazar_a_chave(tmp_path):
    """Hub > IAs e modelos: GLM Free tem chave em campo de senha, modelo em .escolha e nenhum <select> nativo."""
    from tests.test_hub_musica import _esperar_hub, _js_hub
    _qt()
    app = FakeApp(tmp_path)
    app.perms.update({"provedor_llm": "glm", "glm_api_key": "zai-segredo-do-teste", "glm_modelo": "glm-4.7-flash"})
    ilha = web_island.WebIlha(app)
    ilha.show()
    _js(ilha, "document.querySelector('#mascote').click(); 1")
    _js_pagina(ilha, "document.querySelector('.dock button[data-vista=\"hub\"]').click(); 1")
    vista_hub = _esperar_hub(ilha)
    espera = QEventLoop()
    QTimer.singleShot(600, espera.quit)
    espera.exec()
    codigo = """(() => {
        const botao = [...document.querySelectorAll('#hub-lateral button')].find(b => b.textContent.startsWith('IAs'));
        botao.click();
        const pagina = document.querySelector('#hub-lista');
        const senha = pagina.querySelector('input[type=password]');
        return JSON.stringify({
            texto: pagina.innerText,
            senha: !!senha, senhaVazia: senha ? senha.value === '' : null,
            senhaPH: senha ? senha.placeholder : null,
            nativos: pagina.querySelectorAll('select').length,
            menus: pagina.querySelectorAll('.escolha-botao').length,
            html: document.documentElement.innerHTML.includes('zai-segredo-do-teste'),
        });
    })()"""
    dados = json.loads(_js_hub(vista_hub, codigo))
    assert "Z.ai (GLM)" in dados["texto"] and dados["senhaPH"] == "Chave salva neste PC"
    assert "GLM-4.7-Flash" in dados["texto"] or "glm-4.7-flash" in dados["texto"]
    assert dados["senha"] and dados["senhaVazia"] and dados["nativos"] == 0 and dados["menus"] >= 2
    assert dados["html"] is False
    ilha.shutdown()
    ilha.close()


@pytest.mark.skipif(not web_island.WEB_OK, reason="PySide6-WebEngine não instalado")
def test_balao_de_confirmacao_fica_ate_o_usuario_clicar(tmp_path):
    """A prévia do WhatsApp não pode sumir sozinha do balão; Cancelar avisa o núcleo."""
    _qt()
    ilha = web_island.WebIlha(FakeApp(tmp_path))
    ilha.show()
    _js(ilha, "1")
    avisos = []
    ilha.ponte.aviso.connect(lambda s: avisos.append(json.loads(s)))
    ilha.ponte._whatsapp_pendente = {"contato": "Amiguitos", "mensagem": "oi",
                                   "expira": time.monotonic() + 90}
    ilha.ponte.aviso.emit(json.dumps({"texto": "Confira no chat. Destinatário: Amiguitos. Clique em Confirmar.",
                                    "origem": "jorge", "tom": "calmo", "confirmar": True}))
    espera = QEventLoop()
    QTimer.singleShot(4500, espera.quit)
    espera.exec()                                            # 4,5 s: o balão antigo já teria sumido
    codigo = """(() => {
        const balao = document.querySelector('#balao');
        return JSON.stringify({ativo: balao.classList.contains('ativo'),
            botoes: !document.querySelector('#balao-confirma').hidden,
            texto: document.querySelector('#balao-txt').textContent});
    })()"""
    dados = json.loads(_js_pagina(ilha, codigo))
    assert dados["ativo"] and dados["botoes"] and "Amiguitos" in dados["texto"]
    # aviso comum enfileirado não pode esconder os botões nem trocar o balão pendente
    ilha.ponte.aviso.emit(json.dumps({"texto": "Notícia qualquer.", "origem": "sistema", "tom": "calmo"}))
    espera = QEventLoop()
    QTimer.singleShot(700, espera.quit)
    espera.exec()
    dados = json.loads(_js_pagina(ilha, codigo))
    assert dados["botoes"] and "Amiguitos" in dados["texto"]
    _js_pagina(ilha, "document.querySelector('#confirma-nao').click(); 1")
    espera = QEventLoop()
    QTimer.singleShot(700, espera.quit)
    espera.exec()
    assert any("cancelad" in a["texto"].lower() for a in avisos)
    ilha.shutdown()
    ilha.close()


@pytest.mark.skipif(not web_island.WEB_OK, reason="PySide6-WebEngine não instalado")
def test_balao_flutua_como_card_sem_esticar_a_pilula(tmp_path):
    """Com aviso longo a pílula mantém a largura compacta; o balão vira card colado fora dela."""
    _qt()
    ilha = web_island.WebIlha(FakeApp(tmp_path))
    ilha.show()
    _js(ilha, "1")
    texto = "Notícia longa: " + "o Pestinha continua contando detalhes " * 6
    ilha.ponte.aviso.emit(json.dumps({"texto": texto, "origem": "sistema", "tom": "calmo"}))
    espera = QEventLoop()
    QTimer.singleShot(900, espera.quit)
    espera.exec()
    codigo = """(() => {
        const n = document.querySelector('#nucleo').getBoundingClientRect();
        const b = document.querySelector('#balao').getBoundingClientRect();
        return JSON.stringify({nucleoW: n.width,
            fora: !(b.top >= n.top && b.bottom <= n.bottom && b.left >= n.left && b.right <= n.right),
            colado: Math.abs(b.top - n.bottom) < 30 || Math.abs(n.top - b.bottom) < 30});
    })()"""
    dados = json.loads(_js_pagina(ilha, codigo))
    assert dados["nucleoW"] <= 290                      # pílula compacta não estica mais
    assert dados["fora"] and dados["colado"]            # card flutuando fora da pílula
    assert ilha._regiao.height() > 60                   # a área clicável cobre o card, não só a cápsula
    ilha.shutdown()
    ilha.close()


@pytest.mark.skipif(not web_island.WEB_OK, reason="PySide6-WebEngine não instalado")
def test_card_confirmacao_whatsapp_mostra_contato_mensagem_e_botoes_grandes(tmp_path):
    """A prévia vira card com nome, balão da mensagem e botões grandes; Não cancela no núcleo."""
    _qt()
    ilha = web_island.WebIlha(FakeApp(tmp_path))
    ilha.show()
    _js(ilha, "1")
    avisos = []
    ilha.ponte.aviso.connect(lambda s: avisos.append(json.loads(s)))
    ilha.ponte._whatsapp_pendente = {"contato": "Amiguitos", "mensagem": "oi tudo bem",
                                   "transporte": "desktop", "expira": time.monotonic() + 90}
    ilha.ponte.chat_voz.emit(json.dumps({
        "role": "assistant", "texto": "Enviar pelo WhatsApp?",
        "whatsapp_confirma": {"contato": "Amiguitos", "mensagem": "oi tudo bem"}}, ensure_ascii=False))
    espera = QEventLoop()
    QTimer.singleShot(600, espera.quit)
    espera.exec()
    codigo = """(() => {
        const card = document.querySelector('.whatsapp-previa');
        if (!card) return JSON.stringify({card: false});
        return JSON.stringify({card: true,
            nome: card.querySelector('.whatsapp-previa-nome')?.textContent,
            msg: card.querySelector('.whatsapp-previa-msg')?.textContent,
            nao: card.querySelector('.wp-nao')?.textContent,
            sim: card.querySelector('.wp-sim')?.textContent});
    })()"""
    dados = json.loads(_js_pagina(ilha, codigo))
    assert dados["card"] and dados["nome"] == "Amiguitos" and dados["msg"] == "oi tudo bem"
    assert dados["nao"] == "Não" and dados["sim"] == "Sim, manda!"
    _js_pagina(ilha, "document.querySelector('.wp-nao').click(); 1")
    espera = QEventLoop()
    QTimer.singleShot(700, espera.quit)
    espera.exec()
    assert any("cancelad" in a["texto"].lower() for a in avisos)
    # um card já resolvido não dispara outra confirmação nem envio
    antes = len(avisos)
    _js_pagina(ilha, "document.querySelector('.wp-sim').click(); 1")
    espera = QEventLoop()
    QTimer.singleShot(500, espera.quit)
    espera.exec()
    assert len(avisos) == antes
    ilha.shutdown()
    ilha.close()


@pytest.mark.skipif(not web_island.WEB_OK, reason="PySide6-WebEngine não instalado")
def test_ilha_em_repouso_colapsa_para_so_o_orbe(tmp_path):
    """Parada e fechada, a pílula encolhe para o orbe; passar o mouse traz a mini-faixa de volta."""
    _qt()
    ilha = web_island.WebIlha(FakeApp(tmp_path))
    ilha.show()
    _js(ilha, "1")
    ilha.ponte.estado.emit(json.dumps({"ilha_repouso_ms": 60}))          # acelera o repouso só no teste
    ilha.ponte.aviso.emit(json.dumps({"texto": "Oi.", "origem": "sistema", "tom": "calmo"}))
    # poll: sinais reais (narrador, mídia, humor) podem acordar a ilha — o repouso precisa ser estável
    # #mascote e #jorge-slot-ilha não moram mais no núcleo (foram para o Hub): sobra só o orbe
    codigo = """(() => {
        const n = document.querySelector('#nucleo');
        return JSON.stringify({
            repouso: window.nucleoDebug.repouso.ativo() && n.classList.contains('repouso'),
            w: Math.round(n.getBoundingClientRect().width),
            orbe: getComputedStyle(document.querySelector('#orbe')).display !== 'none'});
    })()"""
    dados = None
    estavel = 0
    for _ in range(75):
        espera = QEventLoop()
        QTimer.singleShot(400, espera.quit)
        espera.exec()
        dados = json.loads(_js_pagina(ilha, codigo))
        if dados["repouso"] and dados["w"] <= 90 and dados["orbe"]:
            estavel += 1
            if estavel >= 3:
                break
        else:
            estavel = 0
    assert dados and estavel >= 3, f"repouso não ficou estável: {dados}"
    _js_pagina(ilha, "document.querySelector('#nucleo').dispatchEvent(new PointerEvent('pointerenter')); 1")
    espera = QEventLoop()
    QTimer.singleShot(1200, espera.quit)
    espera.exec()
    dados = json.loads(_js_pagina(ilha, codigo))
    assert not dados["repouso"] and dados["w"] > 200 and dados["orbe"]
    ilha.shutdown()
    ilha.close()


@pytest.mark.skipif(not web_island.WEB_OK, reason="PySide6-WebEngine não instalado")
def test_card_e_opcoes_mostram_foto_quando_a_previa_traz_data_url(tmp_path):
    """Com `foto`/`whatsapp_fotos` em data-URL, o card e as opções mostram <img>; sem, a inicial."""
    _qt()
    ilha = web_island.WebIlha(FakeApp(tmp_path))
    ilha.show()
    _js(ilha, "1")
    ilha.ponte.chat_voz.emit(json.dumps({
        "role": "assistant", "texto": "Enviar?",
        "whatsapp_confirma": {"contato": "Ana", "mensagem": "oi",
                              "foto": "data:image/png;base64,AA"}}, ensure_ascii=False))
    ilha.ponte.chat_voz.emit(json.dumps({
        "role": "assistant", "texto": "Qual?",
        "whatsapp_opcoes": ["Gabriel Bispo", "Gabriel Lima"], "whatsapp_token": 1,
        "whatsapp_fotos": {"Gabriel Bispo": "data:image/png;base64,BB"}}, ensure_ascii=False))
    espera = QEventLoop()
    QTimer.singleShot(600, espera.quit)
    espera.exec()
    dados = json.loads(_js_pagina(ilha, """(() => JSON.stringify({
        cardImg: !!document.querySelector('.whatsapp-previa img.whatsapp-previa-foto'),
        cardInicial: !!document.querySelector('.whatsapp-previa .whatsapp-previa-inicial'),
        opcImg: !!document.querySelector('.whatsapp-opcao img.whatsapp-opcao-foto'),
        opcIniciais: document.querySelectorAll('.whatsapp-opcao .whatsapp-opcao-inicial').length,
    }))()"""))
    assert dados["cardImg"] and not dados["cardInicial"]
    assert dados["opcImg"] and dados["opcIniciais"] == 1     # a opção sem foto cai na inicial
    ilha.shutdown()
    ilha.close()


@pytest.mark.skipif(not web_island.WEB_OK, reason="PySide6-WebEngine não instalado")
def test_whatsapp_web_usa_perfil_persistente_separado_e_view_oculta(tmp_path):
    from pestinha.sense.whatsapp_web import LOGIN_URL, WhatsAppWebSession

    _qt()
    ilha = web_island.WebIlha(FakeApp(tmp_path))
    sessao = WhatsAppWebSession(ilha, tmp_path / "whatsapp-web-profile")
    perfil = sessao.view.page().profile()
    assert LOGIN_URL == "https://web.whatsapp.com/"
    assert Path(perfil.persistentStoragePath()).resolve() == (tmp_path / "whatsapp-web-profile").resolve()
    assert Path(perfil.cachePath()).resolve() == (tmp_path / "whatsapp-web-profile" / "cache").resolve()
    assert perfil is not ilha.view.page().profile()
    assert not sessao.view.isVisible()
    sessao._carregou = True                  # abre o diálogo sem rede/QR nesta verificação
    sessao.connect_requested()
    _qt().processEvents()
    dialogo = sessao._dialog
    assert dialogo is not None and dialogo.isVisible()
    assert sessao.view.parentWidget() is dialogo
    dialogo.close()
    _qt().processEvents()
    assert sessao.view.parentWidget() is ilha and not sessao.view.isVisible()
    sessao.shutdown()
    ilha.shutdown()
    ilha.close()


def _wa_fixture_html(nomes):
    nomes_json = json.dumps(nomes, ensure_ascii=False)
    return f"""<!doctype html><html><body>
      <aside id="pane-side">
        <input type="search" role="searchbox" aria-label="Search input textbox">
        <div id="resultados"></div>
      </aside>
      <header><span title="" id="cabecalho"></span></header>
      <footer><div role="textbox" aria-label="Type a message" contenteditable="true"></div>
        <button aria-label="Send" id="send">Send</button></footer>
      <script>
        const nomes = {nomes_json};
        let clicks = 0, envios = 0;
        const busca = document.querySelector('[role=searchbox]');
        busca.addEventListener('input', () => {{
          const q = busca.value.toLowerCase();
          document.querySelector('#resultados').innerHTML = nomes
            .filter(n => n.toLowerCase().includes(q))
            .map(n => `<button role="listitem" class="contato"><span title="${{n}}">${{n}}</span></button>`).join('');
        }});
        document.querySelector('#resultados').addEventListener('click', e => {{
          const item = e.target.closest('.contato');
          if (!item) return;
          clicks++;
          const nome = item.querySelector('[title]').title;
          document.querySelector('#cabecalho').title = nome;
          document.querySelector('#cabecalho').textContent = nome;
        }});
        document.querySelector('#send').addEventListener('click', () => envios++);
        window.fixtureEstado = () => ({{
          clicks, envios,
          contato: document.querySelector('#cabecalho').title,
          texto: document.querySelector('footer [contenteditable=true]').innerText,
        }});
      </script>
    </body></html>"""


def _session_fixture(tmp_path, html):
    from pestinha.sense.whatsapp_web import WhatsAppWebSession

    _qt()
    ilha = web_island.WebIlha(FakeApp(tmp_path))
    sessao = WhatsAppWebSession(ilha, tmp_path / "fixture-profile")
    carregou = {}
    espera = QEventLoop()
    sessao.page.loadFinished.connect(lambda ok: (carregou.setdefault("ok", ok), espera.quit()))
    sessao.page.setHtml(html)
    QTimer.singleShot(8000, espera.quit)
    espera.exec()
    assert carregou.get("ok")
    sessao._origin_current = lambda: True    # fixture is local; production checks the real URL
    sessao._js_origin_guard = "true"         # bypass only the page-origin check for the local DOM fixture
    sessao.connect_requested = lambda: None  # nunca navega para WhatsApp real durante testes
    return ilha, sessao


def _wa_wait(callback_call, timeout=8000):
    resultado = {}
    espera = QEventLoop()

    def receber(valor):
        resultado["valor"] = valor
        espera.quit()

    callback_call(receber)
    if "valor" not in resultado:
        QTimer.singleShot(timeout, espera.quit)
        espera.exec()
    assert "valor" in resultado, "WhatsApp Web operation timed out"
    return resultado["valor"]


def _wa_fixture_state(sessao):
    resultado = {}
    espera = QEventLoop()
    sessao.page.runJavaScript("JSON.stringify(window.fixtureEstado())",
                              lambda valor: (resultado.setdefault("valor", valor), espera.quit()))
    QTimer.singleShot(3000, espera.quit)
    espera.exec()
    return json.loads(resultado["valor"])


@pytest.mark.skipif(not web_island.WEB_OK, reason="PySide6-WebEngine não instalado")
def test_whatsapp_web_prepara_contato_exato_sem_enviar(tmp_path):
    ilha, sessao = _session_fixture(tmp_path, _wa_fixture_html(["Ana Silva", "Ana Souza"]))
    resultado = _wa_wait(lambda cb: sessao.prepare("Ana Silva", "Oi 👋", cb))
    estado = _wa_fixture_state(sessao)
    assert resultado["status"] == "pronto"
    assert resultado["contato"] == "Ana Silva" and resultado["mensagem"] == "Oi 👋"
    assert estado == {"clicks": 1, "envios": 0, "contato": "Ana Silva", "texto": "Oi 👋"}
    sessao.shutdown()
    ilha.shutdown()
    ilha.close()


@pytest.mark.skipif(not web_island.WEB_OK, reason="PySide6-WebEngine não instalado")
def test_whatsapp_web_recusa_ambiguidade_e_sessao_nao_autenticada(tmp_path):
    ilha, sessao = _session_fixture(tmp_path, _wa_fixture_html(["Ana Silva", "Ana Souza"]))
    resultado = _wa_wait(lambda cb: sessao.prepare("Ana", "Oi", cb))
    estado = _wa_fixture_state(sessao)
    assert resultado["status"] == "ambiguo"
    assert resultado["opcoes"] == ["Ana Silva", "Ana Souza"]
    assert estado["clicks"] == 0 and estado["envios"] == 0 and estado["texto"] == ""
    sessao.shutdown()
    ilha.shutdown()
    ilha.close()

    ilha, sessao = _session_fixture(tmp_path / "nao-autenticada", "<html><body>QR</body></html>")
    resultado = _wa_wait(lambda cb: sessao.prepare("Ana", "Oi", cb))
    assert resultado["status"] == "nao_conectado"
    sessao.shutdown()
    ilha.shutdown()
    ilha.close()


@pytest.mark.skipif(not web_island.WEB_OK, reason="PySide6-WebEngine não instalado")
def test_whatsapp_web_revalida_destinatario_texto_e_so_envia_no_comando_explicito(tmp_path):
    ilha, sessao = _session_fixture(tmp_path, _wa_fixture_html(["Ana Silva", "Ana Souza"]))
    preparado = _wa_wait(lambda cb: sessao.prepare("Ana Silva", "Oi", cb))
    assert preparado["status"] == "pronto"
    _wa_wait(lambda cb: sessao.send("Ana Souza", "Oi", cb))
    assert _wa_fixture_state(sessao)["envios"] == 0
    _wa_wait(lambda cb: sessao.send("Ana Silva", "texto alterado", cb))
    assert _wa_fixture_state(sessao)["envios"] == 0
    enviado = _wa_wait(lambda cb: sessao.send("Ana Silva", "Oi", cb))
    assert enviado["status"] == "enviado"
    assert _wa_fixture_state(sessao)["envios"] == 1
    sessao.shutdown()
    ilha.shutdown()
    ilha.close()


@pytest.mark.skipif(not web_island.WEB_OK, reason="PySide6-WebEngine não instalado")
def test_whatsapp_web_falha_fechado_se_nao_consegue_digitar_no_compositor(tmp_path):
    ilha, sessao = _session_fixture(tmp_path, _wa_fixture_html(["Ana Silva"]))
    _js_pagina(ilha, "1")  # conserva uma página WebEngine ativa durante a preparação
    resultado = {}
    espera = QEventLoop()
    sessao.page.runJavaScript("document.execCommand = () => false", lambda _v: espera.quit())
    QTimer.singleShot(2000, espera.quit)
    espera.exec()
    resposta = _wa_wait(lambda cb: sessao.prepare("Ana Silva", "Oi", cb))
    estado = _wa_fixture_state(sessao)
    assert resposta["status"] == "rascunho_falhou"
    assert estado["envios"] == 0
    sessao.shutdown()
    ilha.shutdown()
    ilha.close()


@pytest.mark.skipif(not web_island.WEB_OK, reason="PySide6-WebEngine não instalado")
def test_menu_chat_seleciona_transporte_web_e_dispara_pareamento(tmp_path):
    _qt()
    app = FakeApp(tmp_path)
    app.perms["whatsapp_transporte"] = "desktop"
    ilha = web_island.WebIlha(app)
    ilha.show()
    pedidos = []
    ilha.ponte.whatsapp_web_conectar.connect(lambda: pedidos.append(True))
    codigo = """(() => {
      const botao = document.querySelector('#whatsapp-transporte-atual');
      const lista = document.querySelector('#whatsapp-transporte-lista');
      botao.click();
      const opcoes = [...lista.querySelectorAll('li')].map(li => li.dataset.valor);
      lista.querySelector('li[data-valor="web"]').click();
      document.querySelector('#whatsapp-web-conectar').click();
      return JSON.stringify({opcoes, atual: botao.textContent});
    })()"""
    dados = json.loads(_js(ilha, codigo))
    espera = QEventLoop()
    QTimer.singleShot(600, espera.quit)
    espera.exec()
    assert dados["opcoes"] == ["desktop", "web"]
    assert "Web" in dados["atual"] and app.perms["whatsapp_transporte"] == "web"
    assert pedidos == [True]
    ilha.shutdown()
    ilha.close()


@pytest.mark.skipif(not web_island.WEB_OK, reason="PySide6-WebEngine não instalado")
def test_whatsapp_web_sem_sessao_pede_qr_e_nao_cria_confirmacao(tmp_path):
    _qt()
    app = FakeApp(tmp_path)
    app.perms["whatsapp_transporte"] = "web"
    ilha = web_island.WebIlha(app)
    pedidos_qr, avisos = [], []
    ilha.whatsapp_web.connect_requested = lambda: pedidos_qr.append(True)
    ilha.ponte.aviso.connect(avisos.append)
    ilha.ponte._pedir_whatsapp({"contato": "Ana Silva", "mensagem": "Oi"})
    assert pedidos_qr == [True]
    assert ilha.ponte._whatsapp_pendente is None
    assert ilha.ponte._whatsapp_preparando is False
    assert avisos and "QR code" in avisos[-1]
    ilha.shutdown()
    ilha.close()
