"""Controles de música e volume pelas teclas de mídia nativas do Windows.

Funcionam com qualquer player (Spotify, navegador, Groove...). Só os comandos listados em TECLAS existem.
"""

import ctypes
import sys

TECLAS = {"tocar_pausar": 0xB3, "proxima": 0xB0, "anterior": 0xB1,
          "volume_mais": 0xAF, "volume_menos": 0xAE, "mudo": 0xAD}
COMANDOS = [{"id": "tocar_pausar", "nome": "Tocar / pausar"}, {"id": "proxima", "nome": "Próxima faixa"},
            {"id": "anterior", "nome": "Faixa anterior"}, {"id": "volume_mais", "nome": "Volume +"},
            {"id": "volume_menos", "nome": "Volume −"}, {"id": "mudo", "nome": "Mudo"}]
KEYEVENTF_KEYUP = 0x0002


def executar(comando):
    """Aperta e solta a tecla de mídia. Devolve False para comando fora da lista ou fora do Windows."""
    tecla = TECLAS.get(comando)
    if tecla is None or sys.platform != "win32":
        return False
    user32 = ctypes.windll.user32
    user32.keybd_event(tecla, 0, 0, 0)
    user32.keybd_event(tecla, 0, KEYEVENTF_KEYUP, 0)
    return True
