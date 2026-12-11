"""Controles rápidos: volume geral, mudo, brilho (notebooks) e atalhos para as Configurações."""

import subprocess
import sys

ATALHOS = {
    "wifi": "ms-settings:network-wifi", "bluetooth": "ms-settings:bluetooth",
    "luz_noturna": "ms-settings:nightlight", "tela": "ms-settings:display", "som": "ms-settings:sound",
    "foco": "ms-settings:focus", "energia": "ms-settings:powersleep", "projetar": "ms-settings:project",
}
SEM_JANELA = 0x08000000


def _endpoint():
    from pycaw.pycaw import AudioUtilities
    alto = AudioUtilities.GetSpeakers()
    volume = getattr(alto, "EndpointVolume", None)
    if volume is not None:
        return volume
    from ctypes import POINTER, cast
    from comtypes import CLSCTX_ALL
    from pycaw.pycaw import IAudioEndpointVolume
    return cast(alto.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None), POINTER(IAudioEndpointVolume))


def ler_volume():
    if sys.platform != "win32":
        return None
    try:
        ep = _endpoint()
        return {"volume": round(float(ep.GetMasterVolumeLevelScalar()), 3), "mudo": bool(ep.GetMute())}
    except Exception:
        return None


def ajustar_volume(valor=None, mudo=None):
    if sys.platform != "win32":
        return False
    try:
        ep = _endpoint()
        if valor is not None:
            ep.SetMasterVolumeLevelScalar(min(1.0, max(0.0, float(valor))), None)
        if mudo is not None:
            ep.SetMute(bool(mudo), None)
        return True
    except Exception:
        return False


def _powershell(comando):
    return subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", comando],
                          capture_output=True, text=True, timeout=8, creationflags=SEM_JANELA)


def ler_brilho():
    if sys.platform != "win32":
        return None
    try:
        saida = _powershell("(Get-CimInstance -Namespace root/WMI -ClassName WmiMonitorBrightness "
                            "-ErrorAction Stop | Select-Object -First 1).CurrentBrightness")
        texto = saida.stdout.strip()
        return int(texto) if texto.isdigit() else None
    except Exception:
        return None


def ajustar_brilho(valor):
    if sys.platform != "win32":
        return False
    try:
        valor = int(min(100, max(0, int(valor))))
        saida = _powershell("(Get-CimInstance -Namespace root/WMI -ClassName WmiMonitorBrightnessMethods "
                            f"-ErrorAction Stop | Select-Object -First 1) | Invoke-CimMethod -MethodName WmiSetBrightness "
                            f"-Arguments @{{Timeout=1; Brightness={valor}}}")
        return saida.returncode == 0
    except Exception:
        return False
