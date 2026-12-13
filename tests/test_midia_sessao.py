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


def test_selecionar_sessao_mostra_somente_o_spotify():
    def sessao(app, status):
        return SimpleNamespace(
            source_app_user_model_id=app,
            get_playback_info=lambda: SimpleNamespace(playback_status=status),
        )

    chrome = sessao("Chrome", midia_sessao.STATUS_TOCANDO)
    spotify_pausado = sessao("SpotifyAB.SpotifyMusic!Spotify", 5)

    assert midia_sessao.selecionar_sessao([chrome, spotify_pausado], chrome) is spotify_pausado
    assert midia_sessao.selecionar_sessao([chrome, spotify_pausado], None, "Google Chrome") is spotify_pausado
    assert midia_sessao.selecionar_sessao([chrome], chrome) is None
    assert midia_sessao.selecionar_sessao([], None) is None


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


def test_spotify_destaca_a_linha_cantada_pela_cor():
    from pestinha.sense.spotify_letras import _indice_destaque

    cinza, branco, escuro = 0x808080, 0xFFFFFF, 0x303030
    assert _indice_destaque([cinza, branco, cinza]) == 1
    assert _indice_destaque([branco, branco, branco, escuro, escuro]) == 2   # já cantadas também claras
    assert _indice_destaque([cinza, cinza]) == -1                            # nada destacado
    assert _indice_destaque([branco, branco]) == -1                          # sem contraste: não dá para saber
    assert _indice_destaque([branco, escuro, branco]) == -1                  # ambíguo
    assert _indice_destaque([None, branco, escuro]) == 1


def test_lrclib_le_carimbos_e_acha_a_linha_atual():
    from pestinha.sense import letras_lrclib as lrc

    linhas = lrc.parse_lrc("\n".join(["[ar:x]", "[00:12.50][01:02]Refrão", "[00:05.1] Verso ",
                                      "sem carimbo", "[00:01.250]a"]))
    assert linhas == [(1250, "a"), (5100, "Verso"), (12500, "Refrão"), (62000, "Refrão")]
    tempos = [ms for ms, _ in linhas]
    assert lrc.linha_atual(tempos, 1000) == -1
    assert lrc.linha_atual(tempos, 5100) == 1
    assert lrc.linha_atual(tempos, 99_000) == 3
    assert lrc.limpar_termos("Ariana Grande - 7 rings (Official Video)", "ArianaGrandeVevo") == ("7 rings", "Ariana Grande")
    assert lrc.limpar_termos("Blinding Lights [Official Audio]", "The Weeknd - Topic") == ("Blinding Lights", "The Weeknd")


def test_lrclib_busca_exata_e_cai_para_busca_pela_duracao():
    from pestinha.sense import letras_lrclib as lrc

    class Resposta:
        def __init__(self, status, dados):
            self.status_code, self._dados = status, dados

        def raise_for_status(self):
            pass

        def json(self):
            return self._dados

    class Sessao:
        def __init__(self):
            self.headers, self.urls = {}, []

        def get(self, url, params=None, timeout=None):
            self.urls.append(url)
            if url.endswith("/get"):
                return Resposta(404, None)
            return Resposta(200, [
                {"trackName": "\u52c7\u8005", "artistName": "YOASOBI", "duration": 300,
                 "syncedLyrics": "[00:01.00]errada"},
                {"trackName": "\u52c7\u8005", "artistName": "YOASOBI", "duration": 196.5,
                 "syncedLyrics": "[00:00.71]certa"},
            ])

    sessao = Sessao()
    assert lrc.buscar_letras("勇者", "YOASOBI", "", 196, sessao=sessao) == [(710, "certa")]
    assert sessao.urls[0].endswith("/get") and sessao.urls[1].endswith("/search")
    assert lrc.buscar_letras("", "x", sessao=sessao) == []


def test_lrclib_descarta_resultados_com_metadados_de_outra_faixa():
    from pestinha.sense import letras_lrclib as lrc

    class Resposta:
        status_code = 200

        def __init__(self, dados):
            self.dados = dados

        def raise_for_status(self):
            pass

        def json(self):
            return self.dados

    class Sessao:
        headers = {}

        def get(self, url, params=None, timeout=None):
            if url.endswith("/get"):
                return Resposta({"trackName": "Outra", "artistName": "YOASOBI", "duration": 196,
                                 "syncedLyrics": "[00:00.10]letra errada"})
            return Resposta([
                {"trackName": "Outra", "artistName": "YOASOBI", "duration": 196,
                 "syncedLyrics": "[00:00.10]letra errada"},
                {"trackName": "勇者", "artistName": "YOASOBI", "duration": 196.5,
                 "syncedLyrics": "[00:00.71]letra certa"},
            ])

    assert lrc.buscar_letras("勇者", "YOASOBI", duracao_s=196, sessao=Sessao()) == [(710, "letra certa")]


def test_identidade_da_midia_separa_edicoes_com_album_ou_duracao_diferentes():
    from pestinha.ui.web_bridge import _identidade_midia

    base = {"app": "Spotify", "titulo": "Faixa", "artista": "Artista", "album": "Ao vivo", "duracao": 180}
    assert _identidade_midia(base) != _identidade_midia({**base, "album": "Estúdio"})
    assert _identidade_midia(base) != _identidade_midia({**base, "duracao": 181})


def test_notificacoes_informam_a_exigencia_de_msix_e_separam_titulo_do_corpo(monkeypatch):
    from pestinha.sense import notificacoes_windows as notificacoes

    monkeypatch.setattr(notificacoes, "tem_identidade_pacote", lambda: False)
    assert notificacoes.listar() == {"estado": "requer_msix", "itens": []}
    assert notificacoes.dividir_texto(["  Alerta  ", "", "Linha 1", "Linha 2"]) == (
        "Alerta", "Linha 1\nLinha 2"
    )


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


def test_com_prazo_abandona_chamada_presa_e_repassa_erros():
    import threading
    import pytest
    from pestinha.sense.midia_sessao import com_prazo

    preso = threading.Event()
    with pytest.raises(TimeoutError):
        com_prazo(preso.wait, 0.05, "teste-preso")
    preso.set()
    assert com_prazo(lambda: 7, 1, "teste-ok") == 7
    with pytest.raises(ValueError):
        com_prazo(lambda: int("x"), 1, "teste-erro")
