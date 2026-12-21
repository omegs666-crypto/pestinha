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
