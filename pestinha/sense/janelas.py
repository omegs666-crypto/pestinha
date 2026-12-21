"""Coleta de janelas e ícones para o dock (H1).

listar_para_dock devolve o que a faixa precisa renderizar: título, exe, ícone
em data-URL e se a janela está minimizada. focar_janela/abrir_app são as ações
dos cliques do dock. Nada aqui levanta erro para o chamador — falha vira
None/False e a página cai no desenho de inicial.
"""
import base64
import os

from .. import plataforma
from ..log import log

try:
    import win32api
    import win32con
    import win32gui
    import win32process
except ImportError:                    # não-Windows / teste parcial
    win32api = win32con = win32gui = win32process = None

SW_RESTORE = 9


def _titulo(hwnd):
    try:
        return win32gui.GetWindowText(hwnd) or ""
    except Exception:
        return ""


def _iconizada(hwnd):
    try:
        return bool(win32gui.IsIconic(hwnd))
    except Exception:
        return False


def _exe_do_hwnd(hwnd):
    """Caminho do processo dono da janela; None quando não dá para ler."""
    try:
        _, pid = win32gui.GetWindowThreadProcessId(hwnd)
        try:
            import psutil
            return psutil.Process(pid).exe()
        except Exception:
            pass
        handle = win32api.OpenProcess(
            win32con.PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
        try:
            return win32process.QueryFullProcessImageName(handle)
        finally:
            try:
                win32api.CloseHandle(handle)
            except Exception:
                pass
    except Exception:
        return None


def _nome_do_exe(caminho):
    base = os.path.basename(caminho or "")
    return os.path.splitext(base)[0] or base


_cache_icones = {}
_CACHE_MAX = 64


def icone_do_exe(caminho):
    """Ícone 32px do executável como data-URL PNG; None quando não dá.

    O resultado (inclusive a falha) fica em cache por caminho — a leitura do
    shell é cara para repetir a cada poll do dock."""
    if not caminho or not os.path.exists(caminho):
        return None
    if caminho in _cache_icones:
        return _cache_icones[caminho]
    icone = _ler_icone(caminho)
    if len(_cache_icones) >= _CACHE_MAX:
        _cache_icones.clear()
    _cache_icones[caminho] = icone
    return icone


def _ler_icone(caminho):
    try:
        from PySide6.QtCore import QBuffer, QFileInfo, QIODevice
        from PySide6.QtWidgets import QFileIconProvider
        pixmap = QFileIconProvider().icon(QFileInfo(caminho)).pixmap(32, 32)
        if pixmap.isNull():
            return None
        imagem = pixmap.toImage()
        buffer = QBuffer()
        buffer.open(QIODevice.OpenModeFlag.WriteOnly)
        if not imagem.save(buffer, "PNG"):
            return None
        return "data:image/png;base64," + base64.b64encode(
            bytes(buffer.data())).decode("ascii")
    except Exception:
        return None


_cache_exe = {}


def listar_para_dock(excluir):
    """Janelas abertas em ordem de z para o dock; inclui minimizadas."""
    apps = []
    try:
        janelas = plataforma.janelas_visiveis(
            excluir, incluir_iconizadas=True)
    except TypeError:                    # backend sem o parâmetro novo
        janelas = plataforma.janelas_visiveis(excluir)
    except Exception as error:
        log(f"[dock] não deu para listar janelas: {error}")
        return apps
    vivos = {hwnd for hwnd, _r, _m in janelas}
    for velho in [h for h in _cache_exe if h not in vivos]:
        del _cache_exe[velho]
    for hwnd, _rect, _max in janelas:
        titulo = _titulo(hwnd)
        if hwnd not in _cache_exe:      # o dono da janela não muda: evita psutil a cada poll
            _cache_exe[hwnd] = _exe_do_hwnd(hwnd)
        exe = _cache_exe[hwnd]
        nome = titulo.strip() or _nome_do_exe(exe)
        if not nome:
            continue
        apps.append({
            "hwnd": hwnd,
            "titulo": titulo,
            "nome": nome,
            "exe": exe,
            "icone": icone_do_exe(exe),
            "minimizada": _iconizada(hwnd),
        })
    return apps


def focar_janela(hwnd):
    """Restaura (se minimizada) e traz a janela para a frente."""
    try:
        if _iconizada(hwnd):
            win32gui.ShowWindow(hwnd, SW_RESTORE)
        win32gui.SetForegroundWindow(hwnd)
        return True
    except Exception as error:
        log(f"[dock] focar janela {hwnd} falhou: {error}")
        return False


def abrir_app(caminho):
    """Abre um app fixado do dock. Falha vira False, nunca erro."""
    try:
        if not caminho or not os.path.exists(caminho):
            return False
        os.startfile(caminho)
        return True
    except Exception as error:
        log(f"[dock] abrir {caminho} falhou: {error}")
        return False
