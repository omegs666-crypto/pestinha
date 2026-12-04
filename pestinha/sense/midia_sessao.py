"""Música que está tocando no Windows: título, artista, capa e se está tocando.

Lê a sessão de mídia do sistema (GlobalSystemMediaTransportControls), a mesma que as teclas
de mídia usam: Spotify, navegador, Groove e outros players. Só leitura; os comandos
(tocar, pular, volume) continuam em automacao/midia.py.

A leitura roda numa QThread própria, para não travar a ilha. Fora do Windows, ou sem o
pacote pywinrt, `ler_midia` devolve None e a ilha esconde o cartão.
"""

import asyncio
import base64
import sys

from PySide6.QtCore import QThread, Signal

from ..log import log

STATUS_TOCANDO = 4            # GlobalSystemMediaTransportControlsSessionPlaybackStatus.PLAYING
LIMITE_CAPA = 2_000_000       # bytes: capa maior que isso não vai para a página
MIDIA_MS = 3000               # intervalo entre leituras


def capa_data_url(capa):
    """Bytes da imagem → data URL para o <img> da ilha; sem capa, string vazia."""
    if not capa:
        return ""
    dados = bytes(capa)
    tipo = "image/jpeg" if dados[:3] == b"\xff\xd8\xff" else "image/png"
    return f"data:{tipo};base64,{base64.b64encode(dados).decode('ascii')}"


def montar(titulo, artista, album, status, capa, app):
    """Dados brutos da sessão → o que a ilha mostra. Campos faltando viram texto vazio."""
    return {
        "titulo": str(titulo or "")[:200],
        "artista": str(artista or "")[:200],
        "album": str(album or "")[:200],
        "tocando": int(status or 0) == STATUS_TOCANDO,
        "app": str(app or "")[:80],
        "capa": capa_data_url(capa if capa and len(capa) <= LIMITE_CAPA else None),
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
    status = sessao.get_playback_info().playback_status
    return montar(propriedades.title, propriedades.artist, propriedades.album_title,
                  status, capa, sessao.source_app_user_model_id)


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


class LeitorMidia(QThread):
    """Lê a sessão de mídia em segundo plano e avisa com o resultado (dict ou None)."""
    lido = Signal(object)

    def run(self):
        self.lido.emit(ler_midia())
