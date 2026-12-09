"""Volume por sessão de áudio de aplicativo no Windows."""

import sys

APLICATIVOS = {
    "Spotify": {"spotify.exe"},
    "Google Chrome": {"chrome.exe"},
}


def _sessoes(app):
    if sys.platform != "win32" or app not in APLICATIVOS:
        return []
    from pycaw.pycaw import AudioUtilities

    correspondentes = []
    for sessao in AudioUtilities.GetAllSessions():
        try:
            processo = sessao.Process
            if processo and processo.name().casefold() in APLICATIVOS[app]:
                correspondentes.append(sessao)
        except Exception:
            continue
    return correspondentes


def ler_volume(app):
    """Lê uma sessão do player; None indica que o Windows não a publicou."""
    try:
        sessoes = _sessoes(app)
        if not sessoes:
            return None
        valor = float(sessoes[0].SimpleAudioVolume.GetMasterVolume())
        return min(1.0, max(0.0, valor))
    except Exception:
        return None


def ajustar_volume(app, valor):
    """Aplica o mesmo volume às sessões do processo do player, sem tocar no volume geral."""
    try:
        valor = float(valor)
        if not 0 <= valor <= 1:
            return False
        sessoes = _sessoes(app)
        if not sessoes:
            return False
        atualizadas = 0
        for sessao in sessoes:
            try:
                sessao.SimpleAudioVolume.SetMasterVolume(valor, None)
                atualizadas += 1
            except Exception:
                continue
        return atualizadas > 0
    except (TypeError, ValueError):
        return False
