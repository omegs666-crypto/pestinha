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
