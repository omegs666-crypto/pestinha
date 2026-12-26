"""Abrir programas, jogos, pastas e arquivos pelo nome, e mensagem pronta no WhatsApp (nada abre de verdade)."""
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from pestinha.automacao import pc  # noqa: E402
from pestinha.sense.comando_voz import acao_para  # noqa: E402

ABRIR = pc.abrir          # a função real, guardada antes de o conftest trocar por um dublê


def _catalogo(monkeypatch, itens):
    monkeypatch.setitem(pc._CACHE, "itens", itens)
    monkeypatch.setitem(pc._CACHE, "quando", time.monotonic())


def test_acha_o_jogo_pelo_nome_falado_e_ignora_artigos(monkeypatch):
    _catalogo(monkeypatch, [("League of Legends", "lol.lnk"), ("Google Chrome", "chrome.lnk"), ("Steam", "steam.lnk")])
    assert pc.achar("o jogo league of legends") == ("League of Legends", "lol.lnk")
    assert pc.achar("o chrome") == ("Google Chrome", "chrome.lnk")
    assert pc.achar("fortnite") is None


def test_abrir_inicia_o_alvo_e_avisa_quando_nao_acha(monkeypatch):
    _catalogo(monkeypatch, [("Steam", "steam.lnk")])
    abertos = []
    monkeypatch.setattr(pc, "_iniciar", abertos.append)
    monkeypatch.setattr(pc, "achar_arquivo", lambda nome: None)
    assert ABRIR("a steam") == "Abrindo Steam."
    assert abertos == ["steam.lnk"]
    assert "Não achei" in ABRIR("coisa inexistente")


def test_abrir_pasta_conhecida(monkeypatch, tmp_path):
    abertos = []
    monkeypatch.setattr(pc, "_iniciar", abertos.append)
    monkeypatch.setattr(pc, "pastas_conhecidas", lambda: {"downloads": tmp_path})
    assert ABRIR("a pasta downloads").startswith("Abri a pasta")
    assert abertos == [str(tmp_path)]


def test_verbos_de_abrir_e_jogar_viram_abrir_app():
    assert acao_para("joga league of legends")["acao"] == "abrir_app"
    assert acao_para("inicia o discord") == {"acao": "abrir_app", "app": "discord", "sensivel": False}


def test_pedido_de_whatsapp_separa_contato_e_mensagem():
    assert pc.pedido_whatsapp("manda mensagem no whatsapp para a Ana dizendo chego em 10 minutos") == {
        "contato": "Ana", "mensagem": "chego em 10 minutos"}
    assert pc.pedido_whatsapp("manda no zap: oi tudo bem") == {"contato": "", "mensagem": "oi tudo bem"}
    assert pc.pedido_whatsapp("abre o whatsapp") is None
    assert pc.pedido_whatsapp("manda no WhatsApp para Gabriel que vou chegar") == {
        "contato": "Gabriel", "mensagem": "vou chegar"}


def test_whatsapp_abre_com_o_texto_e_nao_envia_sozinho(monkeypatch):
    abertos = []
    monkeypatch.setattr(pc, "_iniciar", abertos.append)
    texto = pc.whatsapp("oi, tudo bem?", "Ana")
    assert abertos == ["whatsapp://send?text=oi%2C%20tudo%20bem%3F"]
    assert "Ana" in texto and "Enter" in texto


def test_ok_nucleo_abre_o_que_nao_esta_cadastrado_e_manda_whatsapp(tmp_path, monkeypatch):
    import time
    from PySide6.QtWidgets import QApplication
    from tests.test_jorge_voz import _ponte_com_fluxo, esperar_ate
    from pestinha.sense import whatsapp
    app, ponte, avisos = _ponte_com_fluxo(tmp_path)
    monkeypatch.setattr(pc, "abrir", lambda nome: f"Abrindo {nome}.")
    ponte._ouvir_fala("Ok Núcleo, abre o league of legends")
    # a busca no PC roda numa thread: a resposta chega por sinal
    assert esperar_ate(lambda: avisos and avisos[-1]["texto"] == "Abrindo league of legends.")
    monkeypatch.setattr(whatsapp, "preparar", lambda contato, mensagem: {
        "status": "pronto", "contato": "João Silva", "mensagem": mensagem, "texto": "Prévia"})
    ponte._ouvir_fala("Ok Núcleo, manda no whatsapp para o João dizendo já vou")
    fim = time.monotonic() + 2
    while time.monotonic() < fim and ponte._whatsapp_pendente is None:
        QApplication.processEvents()
        time.sleep(.02)
    assert ponte._whatsapp_pendente["contato"] == "João Silva"
    assert avisos[-1]["confirmar"] is True
    assert "João" in avisos[-1]["texto"]
    ponte.shutdown()


def test_pedido_de_whatsapp_aceita_fala_natural_sem_a_palavra_zap():
    casos = {
        "manda mensagem para o Gabriel dizendo que cheguei": ("Gabriel", "cheguei"),
        "manda uma mensagem pro Gabriel Bispo falando oi tudo bem": ("Gabriel Bispo", "oi tudo bem"),
        "avisa o Gabriel que cheguei": ("Gabriel", "cheguei"),
        "manda pro gabriel que eu to chegando": ("gabriel", "eu to chegando"),
        "manda um oi pro Gabriel": ("Gabriel", "oi"),
        "envie para Gabriel Bispo pelo whatsapp a mensagem estou a caminho": ("Gabriel Bispo", "estou a caminho"),
        "manda oi pro Gabriel no zap": ("Gabriel", "oi"),
    }
    for fala, (contato, mensagem) in casos.items():
        assert pc.pedido_whatsapp(fala) == {"contato": contato, "mensagem": mensagem}, fala


def test_pedido_de_whatsapp_nao_sequestra_outros_comandos():
    for fala in ("manda isso pro lixo", "diz que horas são", "manda email para Ana dizendo oi",
                 "abre o whatsapp", "manda mensagem pra Maria"):
        assert pc.pedido_whatsapp(fala) is None or pc.pedido_whatsapp(fala)["mensagem"], fala
    assert pc.pedido_whatsapp("manda isso pro lixo") is None
    assert pc.pedido_whatsapp("manda email para Ana dizendo oi") is None
