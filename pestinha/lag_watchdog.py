"""Vigia de travadas da interface.

Um QTimer na thread da GUI marca um pulso a cada 50 ms; uma thread à parte confere se o pulso
atrasou. Se a GUI ficar parada além do limite, a pilha da thread principal é copiada NO MOMENTO
da travada (é ela que mostra quem bloqueou) e gravada no log quando a GUI volta, junto com a
duração. Custo: um timer de 50 ms e uma thread dormindo.
"""
import sys
import threading
import time
import traceback

from PySide6.QtCore import QTimer

from .log import log

PULSO_MS = 50
LIMITE_MS = 200


class LagWatchdog:
    def __init__(self, limite_ms=LIMITE_MS):
        self.limite = limite_ms / 1000
        self._gui_id = threading.get_ident()
        self._ultimo = time.monotonic()
        self._parar = threading.Event()
        self._thread = None
        self._timer = QTimer()
        self._timer.setInterval(PULSO_MS)
        self._timer.timeout.connect(self._pulso)

    def _pulso(self):
        self._ultimo = time.monotonic()

    def iniciar(self):
        self._ultimo = time.monotonic()
        self._timer.start()
        self._thread = threading.Thread(target=self._vigiar, daemon=True, name="pestinha-lag-watchdog")
        self._thread.start()

    def parar(self):
        self._parar.set()
        self._timer.stop()

    def _pilha_da_gui(self):
        quadro = sys._current_frames().get(self._gui_id)
        if quadro is None:
            return ""
        return "".join(traceback.format_stack(quadro, limit=14)).rstrip()

    def _vigiar(self):
        inicio = pilha = None
        while not self._parar.wait(.025):
            atraso = time.monotonic() - self._ultimo
            if atraso > self.limite:
                if inicio is None:                      # primeira detecção: guarda a pilha de quem bloqueou
                    inicio, pilha = self._ultimo, self._pilha_da_gui()
            elif inicio is not None:                    # a GUI voltou: registra a travada inteira
                log(f"[lag] interface travada {int((time.monotonic() - inicio) * 1000)} ms em:\n{pilha}")
                inicio = pilha = None
