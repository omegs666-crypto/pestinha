"""Vigia de travadas: registra no log o que bloqueou a thread da interface."""
import time

from PySide6.QtCore import QEventLoop, QTimer
from PySide6.QtWidgets import QApplication

from pestinha import lag_watchdog


def _qt():
    return QApplication.instance() or QApplication([])


def _bloqueio_lento_de_teste():
    time.sleep(.5)


def test_travada_da_interface_e_registrada_com_a_pilha_de_quem_bloqueou(monkeypatch):
    _qt()
    linhas = []
    monkeypatch.setattr(lag_watchdog, "log", lambda *partes: linhas.append(" ".join(str(p) for p in partes)))
    vigia = lag_watchdog.LagWatchdog(limite_ms=150)
    vigia.iniciar()
    laco = QEventLoop()
    QTimer.singleShot(200, _bloqueio_lento_de_teste)
    QTimer.singleShot(1200, laco.quit)
    laco.exec()
    vigia.parar()
    assert any("[lag]" in l and "_bloqueio_lento_de_teste" in l for l in linhas), linhas


def test_sem_travada_nada_e_registrado(monkeypatch):
    _qt()
    linhas = []
    monkeypatch.setattr(lag_watchdog, "log", lambda *partes: linhas.append(" ".join(str(p) for p in partes)))
    vigia = lag_watchdog.LagWatchdog(limite_ms=150)
    vigia.iniciar()
    laco = QEventLoop()
    QTimer.singleShot(600, laco.quit)
    laco.exec()
    vigia.parar()
    assert linhas == []
