"""Dock do Windows — taskbar, ponte e janela."""
from types import SimpleNamespace

import pytest

from pestinha.plataforma import windows as win_mod


@pytest.fixture
def taskbar_stub(monkeypatch):
    chamadas = {"find": [], "show": []}
    monkeypatch.setattr(
        win_mod.win32gui, "FindWindow",
        lambda cls, title: {"Shell_TrayWnd": 101, "Shell_SecondaryTrayWnd": 202}.get(cls, 0))
    monkeypatch.setattr(
        win_mod.win32gui, "ShowWindow",
        lambda hwnd, cmd: chamadas["show"].append((hwnd, cmd)))
    win_mod._taskbar_oculta = False
    return chamadas


def test_esconder_taskbar_esconde_as_duas(taskbar_stub):
    assert win_mod.esconder_taskbar() is True
    assert (101, win_mod.win32con.SW_HIDE) in taskbar_stub["show"]
    assert (202, win_mod.win32con.SW_HIDE) in taskbar_stub["show"]
    assert win_mod.taskbar_oculta() is True


def test_restaurar_taskbar_volta_e_e_idempotente(taskbar_stub):
    win_mod.esconder_taskbar()
    taskbar_stub["show"].clear()
    assert win_mod.restaurar_taskbar() is True
    assert (101, win_mod.win32con.SW_SHOW) in taskbar_stub["show"]
    assert win_mod.taskbar_oculta() is False
    # restaurar de novo não repete ShowWindow nem quebra
    taskbar_stub["show"].clear()
    win_mod.restaurar_taskbar()
    assert taskbar_stub["show"] == []


def test_esconder_sem_tray_achada_devolve_false(monkeypatch):
    monkeypatch.setattr(win_mod.win32gui, "FindWindow", lambda c, t: 0)
    monkeypatch.setattr(win_mod.win32gui, "ShowWindow", lambda h, c: None)
    win_mod._taskbar_oculta = False
    assert win_mod.esconder_taskbar() is False
    assert win_mod.taskbar_oculta() is False


# ---------------------------------------------------------------- DockPonte

import json

from pestinha.ui.dock_bridge import DockPonte


class _AppFalso:
    def __init__(self):
        self.perms = {
            "dock_fixados": json.dumps([{"caminho": r"C:\Apps\notepad.exe", "nome": "Notas"}]),
            "dock_posicao": "rodape",
            "dock_esconder_taskbar": False,
            "dock_zoom": True,
            "dock_widgets": True,
        }
        self.applied = []

    def apply_perms(self, new):
        self.perms.update(new)
        self.applied.append(dict(new))


def _ponte(app, monkeypatch, tmp_path):
    import pestinha.ui.dock_bridge as mod
    monkeypatch.setattr(
        mod.janelas, "listar_para_dock",
        lambda excluir: [{"hwnd": 5, "titulo": "Doc", "nome": "Doc",
                          "exe": r"C:\Apps\doc.exe", "icone": None, "minimizada": False}])
    monkeypatch.setattr(mod.janelas, "icone_do_exe", lambda c: "data:image/png;base64,i")
    return DockPonte(app)


def test_coletar_apps_traz_fixados_e_janelas(monkeypatch, tmp_path):
    app = _AppFalso()
    ponte = _ponte(app, monkeypatch, tmp_path)
    dados = ponte._coletar_apps()
    assert dados["fixados"] == [{
        "caminho": r"C:\Apps\notepad.exe", "nome": "Notas",
        "icone": "data:image/png;base64,i"}]
    assert dados["janelas"][0]["hwnd"] == 5


def test_fixar_e_desafixar_mutam_perms_sem_duplicata(monkeypatch, tmp_path):
    app = _AppFalso()
    ponte = _ponte(app, monkeypatch, tmp_path)
    ponte.fixar(r"C:\Apps\doc.exe", "Doc")
    fixados = json.loads(app.perms["dock_fixados"])
    assert {f["caminho"] for f in fixados} == {r"C:\Apps\notepad.exe", r"C:\Apps\doc.exe"}
    ponte.fixar(r"C:\Apps\doc.exe", "Doc")          # duplicata não entra
    assert len(json.loads(app.perms["dock_fixados"])) == 2
    ponte.desafixar(r"C:\Apps\notepad.exe")
    assert [f["caminho"] for f in json.loads(app.perms["dock_fixados"])] == [r"C:\Apps\doc.exe"]


def test_definir_whitelist_posicao_e_taskbar(monkeypatch, tmp_path):
    app = _AppFalso()
    ponte = _ponte(app, monkeypatch, tmp_path)
    escondidas = []
    import pestinha.ui.dock_bridge as mod
    monkeypatch.setattr(mod.plataforma, "esconder_taskbar", lambda: escondidas.append(1) or True)
    monkeypatch.setattr(mod.plataforma, "restaurar_taskbar", lambda: escondidas.append(-1) or True)

    ponte.definir("dock_posicao", "lateral")
    assert app.perms["dock_posicao"] == "lateral"
    ponte.definir("dock_posicao", "banana")        # inválida cai no default
    assert app.perms["dock_posicao"] == "rodape"
    ponte.definir("dock_esconder_taskbar", "1")
    assert app.perms["dock_esconder_taskbar"] is True
    assert escondidas == [1]
    ponte.definir("dock_esconder_taskbar", "0")
    assert escondidas == [1, -1]
    ponte.definir("whatsapp_transporte", "web")    # fora da whitelist: não aplica
    assert "whatsapp_transporte" not in app.perms


def test_widgets_hora_data_e_midia(monkeypatch, tmp_path):
    app = _AppFalso()
    ponte = _ponte(app, monkeypatch, tmp_path)
    dados = ponte._coletar_widgets()
    assert dados["hora"].count(":") == 1
    assert dados["data"].count("/") == 1
    assert dados["midia"] is None

    app.ilha = SimpleNamespace(
        ponte=SimpleNamespace(_midia_dados={"app": "Spotify", "titulo": "T",
                                            "artista": "A", "tocando": True}))
    dados = ponte._coletar_widgets()
    assert dados["midia"]["titulo"] == "T"
    assert dados["midia"]["tocando"] is True


# ------------------------------------------------------------- WebDock

import time as _time

from PySide6.QtCore import QEventLoop, QTimer
from PySide6.QtWidgets import QApplication

from pestinha.ui import web_dock as dock_mod
from pestinha.ui import dock_bridge as bmod


def _qt():
    return QApplication.instance() or QApplication([])


def _js_dock(dock, codigo, espera_ms=3000):
    coletar = {}
    prazo = _time.monotonic() + espera_ms / 1000
    while _time.monotonic() < prazo:
        laco = QEventLoop()
        QTimer.singleShot(50, laco.quit)
        dock.view.page().runJavaScript(
            codigo, lambda v: (coletar.setdefault("v", v), laco.quit()))
        laco.exec()
        if coletar.get("v") not in (None, ""):
            return coletar["v"]
    return coletar.get("v")


def _dock_falso(monkeypatch):
    aberturas, focos = [], []
    monkeypatch.setattr(
        bmod.janelas, "listar_para_dock",
        lambda excluir: [{"hwnd": 5, "titulo": "Doc", "nome": "Doc",
                          "exe": r"C:\Apps\doc.exe", "icone": None,
                          "minimizada": True}])
    monkeypatch.setattr(bmod.janelas, "icone_do_exe", lambda c: None)
    monkeypatch.setattr(bmod.janelas, "focar_janela",
                        lambda hwnd: focos.append(hwnd) or True)
    monkeypatch.setattr(bmod.janelas, "abrir_app",
                        lambda c: aberturas.append(c) or True)
    perms = {"dock_fixados": json.dumps(
                 [{"caminho": r"C:\Apps\notepad.exe", "nome": "Notas"}]),
             "dock_posicao": "rodape", "dock_zoom": False,
             "dock_widgets": True, "dock_esconder_taskbar": False}
    app = SimpleNamespace(perms=perms, ilha=None,
                          apply_perms=lambda d: perms.update(d))
    return app, aberturas, focos


def _carregar(dock):
    laco = QEventLoop()
    dock.view.loadFinished.connect(lambda _ok: laco.quit())
    QTimer.singleShot(4000, laco.quit)
    laco.exec()
    _js_dock(dock, "window.dockPronto === true ? 'ok' : ''")


def test_dock_renderiza_fixados_e_janelas(monkeypatch, tmp_path):
    _qt()
    app, _aberturas, _focos = _dock_falso(monkeypatch)
    dock = dock_mod.WebDock(app)
    _carregar(dock)
    dock.ponte._poll()
    total = _js_dock(
        dock, "document.querySelectorAll('.icone-dock').length")
    assert int(total) == 2                       # 1 fixado + 1 janela aberta
    minim = _js_dock(
        dock, "document.querySelectorAll('.icone-dock.minimizada').length")
    assert int(minim) == 1
    dock.shutdown()


def test_dock_clique_abre_fixado_e_foca_janela(monkeypatch, tmp_path):
    _qt()
    app, aberturas, focos = _dock_falso(monkeypatch)
    dock = dock_mod.WebDock(app)
    _carregar(dock)
    dock.ponte._poll()
    _js_dock(dock, "document.querySelectorAll('.icone-dock').length")
    dock.view.page().runJavaScript(
        "document.querySelector('.icone-dock[data-caminho]').click()",
        lambda _v: None)
    laco = QEventLoop()
    QTimer.singleShot(300, laco.quit)
    laco.exec()
    assert aberturas == [r"C:\Apps\notepad.exe"]
    dock.view.page().runJavaScript(
        "document.querySelector('.icone-dock[data-hwnd]').click()",
        lambda _v: None)
    QTimer.singleShot(300, laco.quit)
    laco.exec()
    assert focos == [5]
    dock.shutdown()


# ------------------------------------------------------- Hub (web_bridge)

from pestinha.ui.web_bridge import Ponte


def test_hub_definir_dock_chaves(monkeypatch, tmp_path):
    _qt()
    perms = {}
    app = SimpleNamespace(
        perms=perms,
        apply_perms=lambda d: perms.update(d),
        paused=False,
        floats=SimpleNamespace(toggle=lambda c: None),
        persona=None, automacao=None, grafos={}, automacao_apps=None,
        nome="T", paths=SimpleNamespace(memory=tmp_path), drives=None,
        pet_state=None, protest=None)
    ponte = Ponte(app)
    estados = []
    ponte.estado.connect(estados.append)

    ponte.hub_definir("dock_ativo", "1")
    assert perms["dock_ativo"] is True
    ponte.hub_definir("dock_posicao", "lateral")
    assert perms["dock_posicao"] == "lateral"
    ponte.hub_definir("dock_posicao", "banana")
    assert perms["dock_posicao"] == "rodape"
    ponte.hub_definir("dock_fixados", "lixo-não-json")   # inválido: vira lista vazia segura
    assert perms["dock_fixados"] == "[]"
    ponte.hub_definir("dock_esconder_taskbar", "1")
    assert perms["dock_esconder_taskbar"] is True
    assert estados and "dock_ativo" in json.loads(estados[-1])
    assert json.loads(estados[-1])["dock_ativo"] is True
    ponte.shutdown()


# ------------------------------------------------------ app wiring (sessão)

from pestinha.controle.sessao import SessaoMixin
import pestinha.controle.sessao as sessao_mod


def _app_dock(monkeypatch, dock_ativo=False, esconder=False):
    criados, destruidos = [], []
    restauradas = []

    class DockFalso:
        def __init__(self, app):
            self.app = app
            self.ponte = SimpleNamespace(iniciar=lambda: None)
            criados.append(self)

        def show(self):
            pass

        def shutdown(self):
            destruidos.append(self)

        def reposicionar(self):
            pass

    import pestinha.ui.web_dock as wd
    monkeypatch.setattr(wd, "WebDock", DockFalso, raising=False)
    monkeypatch.setattr(sessao_mod.plataforma, "restaurar_taskbar",
                        lambda forcar=False: restauradas.append(forcar) or True)
    monkeypatch.setattr(sessao_mod.plataforma, "esconder_taskbar", lambda: True)
    app = SimpleNamespace(
        perms={"dock_ativo": dock_ativo, "dock_esconder_taskbar": esconder},
        dock=None, _marcador_taskbar=lambda: None)
    return app, criados, destruidos, restauradas


def test_sincronizar_dock_cria_e_destroi(monkeypatch):
    app, criados, destruidos, restauradas = _app_dock(monkeypatch)
    SessaoMixin._sincronizar_dock(app)
    assert criados == [] and app.dock is None      # desligado: nada cria

    app.perms["dock_ativo"] = True
    SessaoMixin._sincronizar_dock(app)
    assert len(criados) == 1 and app.dock is criados[0]

    app.perms["dock_ativo"] = False
    SessaoMixin._sincronizar_dock(app)
    assert destruidos == criados and app.dock is None
    assert restauradas                             # desligar sempre restaura taskbar


def test_sincronizar_dock_esconde_taskbar_so_com_dock(monkeypatch):
    escondidas = []
    app, criados, destruidos, restauradas = _app_dock(
        monkeypatch, dock_ativo=True, esconder=True)
    import pestinha.controle.sessao as sm
    monkeypatch.setattr(sm.plataforma, "esconder_taskbar",
                        lambda: escondidas.append(1) or True)
    SessaoMixin._sincronizar_dock(app)
    assert escondidas == [1]

    # opt-in sem dock ativo NÃO esconde a taskbar
    escondidas.clear()
    app.perms["dock_ativo"] = False
    SessaoMixin._sincronizar_dock(app)
    assert escondidas == [] and restauradas



# ------------------------------------------------- revisão: regressões do dock

def test_restaurar_taskbar_forcado_recupera_barra_de_execucao_anterior(taskbar_stub):
    win_mod._taskbar_oculta = False          # processo novo: flag em memória zerada
    taskbar_stub["show"].clear()
    assert win_mod.restaurar_taskbar() is True
    assert taskbar_stub["show"] == []        # sem prova de que escondemos: não mexe
    win_mod.restaurar_taskbar(forcar=True)
    assert (101, win_mod.win32con.SW_SHOW) in taskbar_stub["show"]


def test_esconder_registra_atexit_uma_vez(taskbar_stub, monkeypatch):
    registros = []
    monkeypatch.setattr(win_mod.atexit, "register", lambda fn: registros.append(fn))
    win_mod._taskbar_oculta = False
    win_mod.esconder_taskbar()
    win_mod.esconder_taskbar()
    assert registros == [win_mod.restaurar_taskbar]


def test_marcador_de_taskbar_sobrevive_e_restaura_no_proximo_inicio(monkeypatch, tmp_path):
    app, criados, destruidos, restauradas = _app_dock(monkeypatch, dock_ativo=True, esconder=True)
    app.paths = SimpleNamespace(memory=tmp_path)
    app._marcador_taskbar = lambda: SessaoMixin._marcador_taskbar(app)
    monkeypatch.setattr(sessao_mod.plataforma, "esconder_taskbar", lambda: True)
    SessaoMixin._sincronizar_dock(app)
    assert (tmp_path / "taskbar_escondida.flag").exists()

    # "travou": app novo, dock desligado, marcador ainda no disco -> restauração forçada
    app2, _c, _d, restauradas2 = _app_dock(monkeypatch, dock_ativo=False)
    app2.paths = SimpleNamespace(memory=tmp_path)
    app2._marcador_taskbar = lambda: SessaoMixin._marcador_taskbar(app2)
    SessaoMixin._sincronizar_dock(app2)
    assert restauradas2 == [True]
    assert not (tmp_path / "taskbar_escondida.flag").exists()


def test_reposicionar_nao_desfaz_a_largura_pedida_pela_pagina(monkeypatch):
    _qt()
    app, _a, _f = _dock_falso(monkeypatch)
    dock = dock_mod.WebDock(app)
    _carregar(dock)
    dock._redimensionar(300, 60)
    largura = dock.width()
    app.perms["voz"] = True                  # qualquer apply_perms chama reposicionar
    dock.reposicionar()
    assert dock.width() == largura
    app.perms["dock_posicao"] = "rodape-cheio"
    dock.reposicionar()
    assert dock.width() != largura           # posição mudou: aí sim reposiciona
    dock.shutdown()


def test_listar_para_dock_nao_repete_psutil_por_poll(monkeypatch):
    from pestinha.sense import janelas as j
    chamadas = []
    monkeypatch.setattr(j.plataforma, "janelas_visiveis",
                        lambda excluir, escala=1.0, incluir_iconizadas=False: [(7, (0, 0, 9, 9), False)])
    monkeypatch.setattr(j, "_titulo", lambda h: "T")
    monkeypatch.setattr(j, "_iconizada", lambda h: False)
    monkeypatch.setattr(j, "icone_do_exe", lambda c: None)
    monkeypatch.setattr(j, "_exe_do_hwnd", lambda h: chamadas.append(h) or r"C:.exe")
    j._cache_exe.clear()
    j.listar_para_dock(set())
    j.listar_para_dock(set())
    assert chamadas == [7]                   # dono da janela lido uma vez só
