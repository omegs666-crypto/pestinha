"""Música que está tocando no Windows: título, artista, capa e se está tocando.

Lê a sessão de mídia do sistema (GlobalSystemMediaTransportControls), a mesma que as teclas
de mídia usam: Spotify, navegador, Groove e outros players. Só leitura; os comandos
(tocar, pular, volume) continuam em automacao/midia.py.

A leitura roda numa QThread própria, para não travar a ilha. Fora do Windows, ou sem o
pacote pywinrt, `ler_midia` devolve None e a ilha esconde o cartão.
"""

import asyncio
import base64
import math
import sys

from PySide6.QtCore import QThread, Signal

from ..log import log

STATUS_TOCANDO = 4            # GlobalSystemMediaTransportControlsSessionPlaybackStatus.PLAYING
LIMITE_CAPA = 2_000_000       # bytes: capa maior que isso não vai para a página
MIDIA_MS = 3000               # intervalo entre leituras


def _segundos(tempo):
    """TimeSpan do WinRT para segundos; aceita valores ausentes sem quebrar o cartão."""
    if tempo is None:
        return 0.0
    if hasattr(tempo, "total_seconds"):
        return float(tempo.total_seconds())
    try:
        return float(tempo) / 10_000_000
    except (TypeError, ValueError):
        return 0.0


def normalizar_linha_do_tempo(timeline):
    """Retorna posição relativa e duração em segundos, ou zeros sem timeline válida."""
    if timeline is None:
        return 0.0, 0.0
    inicio = _segundos(getattr(timeline, "start_time", None))
    fim = _segundos(getattr(timeline, "end_time", None))
    posicao = _segundos(getattr(timeline, "position", None)) - inicio
    duracao = max(0.0, fim - inicio)
    if not math.isfinite(posicao) or not math.isfinite(duracao) or duracao <= 0:
        return 0.0, 0.0
    return round(min(duracao, max(0.0, posicao)), 3), round(duracao, 3)


def ticks_para_posicao(timeline, segundos):
    """Converte posição relativa em ticks de 100 ns e respeita os limites de busca do player."""
    if timeline is None:
        return None
    try:
        segundos = float(segundos)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(segundos):
        return None
    inicio = _segundos(getattr(timeline, "start_time", None))
    fim = _segundos(getattr(timeline, "end_time", None))
    minimo = _segundos(getattr(timeline, "min_seek_time", None))
    maximo = _segundos(getattr(timeline, "max_seek_time", None))
    if fim <= inicio:
        return None
    alvo = min(fim, max(inicio, inicio + segundos))
    if maximo > minimo:
        alvo = min(maximo, max(minimo, alvo))
    return round(alvo * 10_000_000)


def capa_data_url(capa):
    """Bytes da imagem → data URL para o <img> da ilha; sem capa, string vazia."""
    if not capa:
        return ""
    dados = bytes(capa)
    tipo = "image/jpeg" if dados[:3] == b"\xff\xd8\xff" else "image/png"
    return f"data:{tipo};base64,{base64.b64encode(dados).decode('ascii')}"


def nome_aplicativo(app):
    """Converte IDs de pacote do Windows em rótulos legíveis para o cartão."""
    valor = str(app or "").strip()[:80]
    identificador = valor.casefold()
    if "spotify" in identificador:
        return "Spotify"
    if "chrome" in identificador:
        return "Google Chrome"
    if "msedge" in identificador or "microsoft edge" in identificador:
        return "Microsoft Edge"
    if "firefox" in identificador:
        return "Firefox"
    if "vlc" in identificador:
        return "VLC"
    if "groove" in identificador:
        return "Groove Music"
    return valor


def montar(titulo, artista, album, status, capa, app, timeline=None, seekavel=False):
    """Dados brutos da sessão → o que a ilha mostra. Campos faltando viram texto vazio."""
    posicao, duracao = normalizar_linha_do_tempo(timeline)
    return {
        "titulo": str(titulo or "")[:200],
        "artista": str(artista or "")[:200],
        "album": str(album or "")[:200],
        "tocando": int(status or 0) == STATUS_TOCANDO,
        "app": nome_aplicativo(app),
        "capa": capa_data_url(capa if capa and len(capa) <= LIMITE_CAPA else None),
        "posicao": posicao,
        "duracao": duracao,
        "seekavel": bool(seekavel and duracao > 0),
    }


def _status_sessao(sessao):
    try:
        return int(sessao.get_playback_info().playback_status)
    except Exception:
        return None


def selecionar_sessao(sessoes, atual=None):
    """Prefere Spotify tocando; senão, sessão atual tocando, outra tocando e Spotify pausado."""
    lista = list(sessoes or [])
    if atual is not None and all(sessao is not atual for sessao in lista):
        lista.append(atual)
    entradas = [
        (sessao, _status_sessao(sessao), str(getattr(sessao, "source_app_user_model_id", "") or "").casefold())
        for sessao in lista
    ]
    spotify_tocando = next(
        (sessao for sessao, status, app in entradas if status == STATUS_TOCANDO and "spotify" in app), None)
    if spotify_tocando is not None:
        return spotify_tocando
    if atual is not None and _status_sessao(atual) == STATUS_TOCANDO:
        return atual
    outra_tocando = next((sessao for sessao, status, _app in entradas if status == STATUS_TOCANDO), None)
    if outra_tocando is not None:
        return outra_tocando
    spotify = next((sessao for sessao, _status, app in entradas if "spotify" in app), None)
    return spotify or atual or (lista[0] if lista else None)


async def _ler_sessao():
    from winrt.windows.media.control import GlobalSystemMediaTransportControlsSessionManager as Gerenciador
    from winrt.windows.storage.streams import Buffer, DataReader, InputStreamOptions

    gerenciador = await Gerenciador.request_async()
    atual = gerenciador.get_current_session()
    try:
        sessoes = gerenciador.get_sessions()
    except Exception:
        sessoes = [atual] if atual is not None else []
    sessao = selecionar_sessao(sessoes, atual)
    if sessao is None:
        return None
    propriedades = await sessao.try_get_media_properties_async()
    capa = None
    if propriedades.thumbnail is not None:
        fluxo = await propriedades.thumbnail.open_read_async()
        tamanho = int(fluxo.size)
        if 0 < tamanho <= LIMITE_CAPA:
            buffer = await fluxo.read_async(Buffer(tamanho), tamanho, InputStreamOptions.READ_AHEAD)
            dados = bytearray(buffer.length)
            DataReader.from_buffer(buffer).read_bytes(dados)
            capa = bytes(dados)
    info = sessao.get_playback_info()
    try:
        timeline = sessao.get_timeline_properties()
    except Exception:
        timeline = None
    controles = getattr(info, "controls", None)
    seekavel = bool(getattr(controles, "is_playback_position_enabled", False))
    return montar(propriedades.title, propriedades.artist, propriedades.album_title,
                  info.playback_status, capa, sessao.source_app_user_model_id, timeline, seekavel)


def ler_midia():
    """Estado atual da música no Windows, ou None (sem sessão, fora do Windows, sem pywinrt)."""
    if sys.platform != "win32":
        return None
    try:
        return asyncio.run(_ler_sessao())
    except ImportError:
        return None
    except Exception as erro:          # um player estranho não derruba a ilha
        log(f"[midia] não consegui ler a sessão: {erro}")
        return None


async def _buscar_posicao(segundos):
    from winrt.windows.media.control import GlobalSystemMediaTransportControlsSessionManager as Gerenciador

    gerenciador = await Gerenciador.request_async()
    atual = gerenciador.get_current_session()
    try:
        sessoes = gerenciador.get_sessions()
    except Exception:
        sessoes = [atual] if atual is not None else []
    sessao = selecionar_sessao(sessoes, atual)
    if sessao is None:
        return False
    info = sessao.get_playback_info()
    if not bool(getattr(getattr(info, "controls", None), "is_playback_position_enabled", False)):
        return False
    ticks = ticks_para_posicao(sessao.get_timeline_properties(), segundos)
    if ticks is None:
        return False
    return bool(await sessao.try_change_playback_position_async(ticks))


def buscar_posicao(segundos):
    """Tenta buscar na sessão atual; falha de forma segura se o player não aceitar."""
    if sys.platform != "win32":
        return False
    try:
        segundos = float(segundos)
        if not math.isfinite(segundos) or segundos < 0:
            return False
        return asyncio.run(_buscar_posicao(segundos))
    except Exception as erro:
        log(f"[midia] o player não aceitou a busca: {erro}")
        return False


async def _executar_comando_sessao(comando):
    from winrt.windows.media.control import GlobalSystemMediaTransportControlsSessionManager as Gerenciador

    gerenciador = await Gerenciador.request_async()
    atual = gerenciador.get_current_session()
    try:
        sessoes = gerenciador.get_sessions()
    except Exception:
        sessoes = [atual] if atual is not None else []
    sessao = selecionar_sessao(sessoes, atual)
    if sessao is None:
        return None
    metodo = {
        "tocar_pausar": "try_toggle_play_pause_async",
        "proxima": "try_skip_next_async",
        "anterior": "try_skip_previous_async",
    }.get(comando)
    operacao = getattr(sessao, metodo, None) if metodo else None
    if operacao is None:
        return None
    try:
        return bool(await operacao())
    except Exception as erro:
        log(f"[midia] o player não aceitou {comando}: {erro}")
        return False


def executar_comando_sessao(comando):
    """Envia transporte diretamente à sessão selecionada; None permite fallback global."""
    if sys.platform != "win32":
        return None
    try:
        return asyncio.run(_executar_comando_sessao(comando))
    except Exception as erro:
        log(f"[midia] não consegui enviar {comando} à sessão: {erro}")
        return None


class LeitorMidia(QThread):
    """Lê a sessão de mídia em segundo plano e avisa com o resultado (dict ou None)."""
    lido = Signal(object)

    def run(self):
        self.lido.emit(ler_midia())


class ComandoMidia(QThread):
    """Envia comandos de transporte à sessão selecionada sem bloquear a interface."""

    resultado = Signal(object)

    def __init__(self, comando, parent=None):
        super().__init__(parent)
        self.comando = comando

    def run(self):
        self.resultado.emit(executar_comando_sessao(self.comando))


class BuscadorPosicao(QThread):
    """Envia uma busca assíncrona ao player, sem bloquear a thread da interface."""

    resultado = Signal(bool)

    def __init__(self, segundos, parent=None):
        super().__init__(parent)
        self.segundos = segundos

    def run(self):
        self.resultado.emit(buscar_posicao(self.segundos))
