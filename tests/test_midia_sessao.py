"""Sessão de mídia do Windows (cartão de música da ilha): interpretação dos dados e fallback."""
import base64
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from pestinha.sense import midia_sessao  # noqa: E402

PNG = b"\x89PNG\r\n\x1a\n" + b"resto"
JPG = b"\xff\xd8\xff\xe0" + b"resto"


def test_capa_vira_data_url_com_o_tipo_certo():
    assert midia_sessao.capa_data_url(PNG).startswith("data:image/png;base64,")
    assert midia_sessao.capa_data_url(JPG).startswith("data:image/jpeg;base64,")
    assert base64.b64decode(midia_sessao.capa_data_url(PNG).split(",", 1)[1]) == PNG
    assert midia_sessao.capa_data_url(None) == ""
    assert midia_sessao.capa_data_url(b"") == ""


def test_montar_marca_tocando_so_no_status_playing():
    tocando = midia_sessao.montar("Faixa", "Artista", "Álbum", 4, PNG, "Spotify.exe")
    pausada = midia_sessao.montar("Faixa", "Artista", "Álbum", 5, PNG, "Spotify.exe")
    assert tocando["tocando"] is True and pausada["tocando"] is False
    assert tocando["titulo"] == "Faixa" and tocando["artista"] == "Artista" and tocando["album"] == "Álbum"
    assert tocando["app"] == "Spotify"
    assert tocando["capa"].startswith("data:image/png;base64,")


def test_nome_aplicativo_normaliza_identificadores_do_windows():
    assert midia_sessao.nome_aplicativo("SpotifyAB.SpotifyMusic_zpdnekdrzrea0!Spotify") == "Spotify"
    assert midia_sessao.nome_aplicativo("chrome.exe") == "Google Chrome"


def test_selecionar_sessao_prioriza_spotify_mesmo_quando_chrome_toca():
    def sessao(app, status):
        return SimpleNamespace(
            source_app_user_model_id=app,
            get_playback_info=lambda: SimpleNamespace(playback_status=status),
        )

    chrome = sessao("Chrome", midia_sessao.STATUS_TOCANDO)
    spotify_pausado = sessao("SpotifyAB.SpotifyMusic!Spotify", 5)
    spotify_tocando = sessao("SpotifyAB.SpotifyMusic!Spotify", midia_sessao.STATUS_TOCANDO)

    assert midia_sessao.selecionar_sessao([chrome, spotify_pausado], chrome) is spotify_pausado
    assert midia_sessao.selecionar_sessao([chrome, spotify_pausado], None) is spotify_pausado
    assert midia_sessao.selecionar_sessao(
        [chrome, spotify_pausado], spotify_pausado, "Google Chrome") is chrome
    chrome_pausado = sessao("Chrome", 5)
    assert midia_sessao.selecionar_sessao([chrome_pausado, spotify_pausado], chrome_pausado) is spotify_pausado
    assert midia_sessao.selecionar_sessao([chrome, spotify_tocando], chrome) is spotify_tocando


def test_montar_aceita_campos_faltando_sem_quebrar():
    vazio = midia_sessao.montar(None, None, None, None, None, None)
    assert vazio == {
        "titulo": "", "artista": "", "album": "", "tocando": False, "app": "", "capa": "",
        "posicao": 0.0, "duracao": 0.0, "seekavel": False,
    }


def test_midia_sem_capa_ainda_tem_metadados_e_controles():
    dados = midia_sessao.montar("Faixa", "Artista", "Álbum", 5, None, "Spotify.exe")
    assert dados["titulo"] == "Faixa" and dados["artista"] == "Artista"
    assert dados["app"] == "Spotify" and dados["capa"] == "" and not dados["tocando"]


def test_capa_grande_demais_nao_vai_para_a_pagina():
    grande = b"\x89PNG" + b"x" * (midia_sessao.LIMITE_CAPA + 1)
    assert midia_sessao.montar("t", "a", "b", 4, grande, "app")["capa"] == ""


def test_textos_muito_longos_sao_cortados():
    dados = midia_sessao.montar("x" * 500, "y" * 500, "z" * 500, 4, None, "a" * 300)
    assert len(dados["titulo"]) == 200 and len(dados["artista"]) == 200 and len(dados["app"]) == 80


def test_fora_do_windows_nao_le_nada(monkeypatch):
    monkeypatch.setattr(midia_sessao, "sys", SimpleNamespace(platform="linux"))
    assert midia_sessao.ler_midia() is None


def test_sem_pywinrt_a_leitura_devolve_none(monkeypatch):
    async def sem_pacote(_preferido=None):
        raise ImportError("winrt não instalado")

    monkeypatch.setattr(midia_sessao, "sys", SimpleNamespace(platform="win32"))
    monkeypatch.setattr(midia_sessao, "_ler_sessao", sem_pacote)
    assert midia_sessao.ler_midia() is None


def test_timeout_winrt_nao_prende_o_proximo_poll(monkeypatch):
    import asyncio

    async def lenta(_preferido=None):
        await asyncio.sleep(.05)
        return {"titulo": "atrasada"}

    monkeypatch.setattr(midia_sessao, "sys", SimpleNamespace(platform="win32"))
    monkeypatch.setattr(midia_sessao, "LER_TIMEOUT_S", .005)
    monkeypatch.setattr(midia_sessao, "_ler_sessao", lenta)
    assert midia_sessao.ler_midia() is None


def test_leitor_de_midia_nao_roda_uia_das_letras_sincrono(monkeypatch):
    from pestinha.sense import volume_midia

    monkeypatch.setattr(midia_sessao, "ler_midia", lambda _preferido=None: {
        "app": "Spotify", "titulo": "Faixa", "artista": "Artista",
    })
    monkeypatch.setattr(volume_midia, "ler_volume", lambda _app: 0.5)
    leitor = midia_sessao.LeitorMidia()
    recebidos = []
    leitor.lido.connect(recebidos.append)
    leitor.run()
    assert recebidos[0]["volume"] == 0.5
    assert "letras" not in recebidos[0]


def test_erro_inesperado_do_player_nao_derruba_a_ilha(monkeypatch):
    async def erro(_preferido=None):
        raise RuntimeError("sessão estranha")

    monkeypatch.setattr(midia_sessao, "sys", SimpleNamespace(platform="win32"))
    monkeypatch.setattr(midia_sessao, "_ler_sessao", erro)
    assert midia_sessao.ler_midia() is None


def test_spotify_destaca_apenas_a_linha_com_cor_ativa():
    from pestinha.sense.spotify_letras import _indice_destaque

    assert _indice_destaque([0x808080, 0xFFFFFF, 0x808080]) == 1
    assert _indice_destaque([0x808080, 0x808080]) == -1
    assert _indice_destaque([0xFFFFFF, 0xFFFFFF]) == -1


def test_volume_midia_altera_so_a_sessao_do_app(monkeypatch):
    import types
    from pestinha.sense import volume_midia

    class Volume:
        def __init__(self, valor):
            self.valor = valor
            self.ajustes = []

        def GetMasterVolume(self):
            return self.valor

        def SetMasterVolume(self, valor, _contexto):
            self.ajustes.append(valor)

    class Processo:
        def __init__(self, nome):
            self.nome_processo = nome

        def name(self):
            return self.nome_processo

    spotify = types.SimpleNamespace(Process=Processo("Spotify.exe"), SimpleAudioVolume=Volume(.8))
    chrome = types.SimpleNamespace(Process=Processo("chrome.exe"), SimpleAudioVolume=Volume(.4))
    fake = types.ModuleType("pycaw.pycaw")
    fake.AudioUtilities = types.SimpleNamespace(GetAllSessions=lambda: [spotify, chrome])
    monkeypatch.setitem(sys.modules, "pycaw", types.ModuleType("pycaw"))
    monkeypatch.setitem(sys.modules, "pycaw.pycaw", fake)
    monkeypatch.setattr(volume_midia.sys, "platform", "win32")

    assert volume_midia.ler_volume("Spotify") == .8
    assert volume_midia.ajustar_volume("Spotify", .3)
    assert spotify.SimpleAudioVolume.ajustes == [.3]
    assert chrome.SimpleAudioVolume.ajustes == []
    assert not volume_midia.ajustar_volume("Google Chrome", 1.1)
