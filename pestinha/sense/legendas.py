"""Transcrição local opcional do áudio de saída para legendas curtas."""

import queue
import threading

import numpy as np
from PySide6.QtCore import QThread, Signal

from . import ouvir

TAXA = ouvir.TAXA
JANELA_S = 4
RMS_MIN = 0.002
FILA_MAX = 128


class TranscritorLocal(QThread):
    """Transcreve blocos em memória; não grava nem envia áudio para fora do computador."""

    texto = Signal(str)
    estado = Signal(str)
    erro = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._fila = queue.Queue(maxsize=FILA_MAX)
        self._ativo = threading.Event()

    def ativar(self, ligado):
        if ligado:
            self._ativo.set()
            return
        self._ativo.clear()
        while True:
            try:
                self._fila.get_nowait()
            except queue.Empty:
                break

    def receber(self, bloco):
        if not self._ativo.is_set() or self.isInterruptionRequested():
            return
        dados = np.asarray(bloco, dtype=np.float32).reshape(-1).copy()
        if not dados.size:
            return
        try:
            self._fila.put_nowait(dados)
        except queue.Full:
            # Evita que uma síntese lenta transforme a legenda em atraso crescente.
            try:
                self._fila.get_nowait()
                self._fila.put_nowait(dados)
            except queue.Empty:
                pass

    def run(self):
        blocos = []
        total = 0
        alvo = TAXA * JANELA_S
        while not self.isInterruptionRequested():
            if not self._ativo.is_set():
                blocos.clear()
                total = 0
                self.msleep(100)
                continue
            try:
                dados = self._fila.get(timeout=0.2)
            except queue.Empty:
                continue
            if not self._ativo.is_set():
                continue
            blocos.append(dados)
            total += dados.size
            if total < alvo:
                continue
            audio = np.concatenate(blocos)
            blocos.clear()
            total = 0
            if float(np.sqrt(np.mean(audio * audio))) < RMS_MIN:
                continue
            self.estado.emit("transcrevendo")
            try:
                frase = ouvir.transcrever(audio)
            except Exception as error:
                self.erro.emit(str(error)[:180] or type(error).__name__)
                self.estado.emit("ouvindo")
                continue
            if frase and self._ativo.is_set() and not self.isInterruptionRequested():
                self.texto.emit(str(frase)[:240])
            self.estado.emit("ouvindo")
