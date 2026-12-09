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


def montar(titulo, artista, album, status, capa, app, timeline=None, seekavel=False):
    """Dados brutos da sessão → o que a ilha mostra. Campos faltando viram texto vazio."""
    posicao, duracao = normalizar_linha_do_tempo(timeline)
    return {
        "titulo": str(titulo or "")[:200],
        "artista": str(artista or "")[:200],
        "album": str(album or "")[:200],
        "tocando": int(status or 0) == STATUS_TOCANDO,
        "app": str(app or "")[:80],
        "capa": capa_data_url(capa if capa and len(capa) <= LIMITE_CAPA else None),
        "posicao": posicao,
        "duracao": duracao,
        "seekavel": bool(seekavel and duracao > 0),
    }


async def _ler_sessao():
    from winrt.windows.media.control import GlobalSystemMediaTransportControlsSessionManager as Gerenciador
    from winrt.windows.storage.streams import Buffer, DataReader, InputStreamOptions

    gerenciador = await Gerenciador.request_async()
    sessao = gerenciador.get_current_session()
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
    sessao = gerenciador.get_current_session()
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


class LeitorMidia(QThread):
    """Lê a sessão de mídia em segundo plano e avisa com o resultado (dict ou None)."""
    lido = Signal(object)

    def run(self):
        self.lido.emit(ler_midia())


class BuscadorPosicao(QThread):
    """Envia uma busca assíncrona ao player, sem bloquear a thread da interface."""

    resultado = Signal(bool)

    def __init__(self, segundos, parent=None):
        super().__init__(parent)
        self.segundos = segundos

    def run(self):
        self.resultado.emit(buscar_posicao(self.segundos))
