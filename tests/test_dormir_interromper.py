"""Dormir/acordar, filtro de ruído do microfone, interrupção de resposta (barge-in)
e resposta de voz pela nuvem."""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from pestinha.sense.comando_voz import eh_acordar, eh_descanso, eh_ruido  # noqa: E402


def _esperar(cond, limite=5.0):
    from PySide6.QtWidgets import QApplication
    fim = time.monotonic() + limite
    while time.monotonic() < fim:
        QApplication.processEvents()
        if cond():
            return True
        time.sleep(0.05)
    return False


# ----- frases -----

def test_pedidos_de_parar_de_ouvir_viram_descanso():
    for frase in ["para de ouvir", "para de escutar", "vai dormir", "cala a boca",
                  "fica quieto", "para de me ouvir", "silêncio"]:
        assert eh_descanso(frase), frase
    assert not eh_descanso("pausa a música")


def test_acordar_so_vale_para_frases_de_despertar():
    assert eh_acordar("acorda") and eh_acordar("acorda jorge") and eh_acordar("bom dia")
    assert not eh_acordar("toca música") and not eh_acordar("clima em curitiba")


def test_ruido_de_respiracao_e_transcricao_fantasma_sao_filtrados():
    for fantasma in ["hmm", "ah", "obrigado.", "Obrigado por assistir", "legendas", "amara.org", "é", "…"]:
        assert eh_ruido(fantasma), fantasma
    assert not eh_ruido("que horas são")
    assert not eh_ruido("sim")          # confirmações seguem valendo


# ----- ponte -----

def test_dormir_ignora_a_ambiente_mas_ok_nucleo_acorda(tmp_path):
    from tests.test_jorge_voz import _ponte_com_fluxo
    app, ponte, avisos = _ponte_com_fluxo(tmp_path)
    ponte._ouvir_fala("Ok Núcleo, vai dormir")
    assert ponte._dormindo is True
    assert "acorda" in avisos[-1]["texto"]
    # conversa ambiente não responde mais
    antes = len(avisos)
    ponte._ouvir_fala("que dia lindo hoje")
    assert len(avisos) == antes
    # comando explícito continua valendo mesmo dormindo
    ponte._ouvir_fala("Ok Núcleo, acorda")
    assert ponte._dormindo is False
    assert "Acordei" in avisos[-1]["texto"]
    ponte.shutdown()


def test_ruido_na_janela_de_conversa_nao_chama_o_modelo(tmp_path, monkeypatch):
    from tests.test_jorge_voz import _ponte_com_fluxo
    app, ponte, _avisos = _ponte_com_fluxo(tmp_path)
    app.perms["voz_conversa_continua"] = True
    ponte._conversa_ate = time.monotonic() + 60          # conversa aberta: ele seguiria qualquer fala
    chamadas = []
    monkeypatch.setattr(ponte, "_perguntar_jorge", lambda *a, **k: chamadas.append(a))
    ponte._ouvir_fala("hmm")
    ponte._ouvir_fala("obrigado.")
    ponte._ouvir_fala("o que você acha de pizza?")
    assert chamadas == [("o que você acha de pizza?",)]
    ponte.shutdown()


def test_ok_nucleo_no_meio_da_resposta_interrompe_e_manda_o_pedido_novo(tmp_path, monkeypatch):
    from tests.test_jorge_voz import _ponte_com_fluxo
    app, ponte, _avisos = _ponte_com_fluxo(tmp_path)
    ponte._turno_voz = "pergunta anterior"             # resposta em andamento
    paradas, cancels = [], []
    monkeypatch.setattr(ponte, "parar_audio", lambda: paradas.append(1))
    monkeypatch.setattr(ponte._ollama_voz, "cancel_chat", lambda: cancels.append(1))
    ponte._ouvir_fala("Ok Núcleo, pausa a música")
    assert paradas and cancels and ponte._turno_voz is None
    ponte.shutdown()


def test_resposta_de_voz_vai_para_a_nuvem_quando_o_provedor_e_openrouter(tmp_path, monkeypatch):
    import urllib.request as ur
    from tests.test_jorge_voz import _ponte_com_fluxo
    app, ponte, _avisos = _ponte_com_fluxo(tmp_path)
    app.perms["provedor_llm"] = "openrouter"
    app.perms["openrouter_key"] = "sk-or-x"
    app.perms["openrouter_modelo"] = "modelo/x:free"
    chamada = {}
    corpo = {"choices": [{"message": {"content": "Resposta da nuvem."}}]}
    def falso(pedido, timeout=0, **kw):
        chamada["url"] = pedido.full_url
        return _Resp(json.dumps(corpo))
    monkeypatch.setattr(ur, "urlopen", falso)
    chat = []
    ponte.chat_voz.connect(lambda s: chat.append(json.loads(s)))
    ponte.falar_resposta = lambda modelo, texto: None
    ponte._perguntar_jorge("oi, núcleo")
    assert chamada.get("url", "").startswith("https://openrouter.ai")
    assert _esperar(lambda: any(m["texto"] == "Resposta da nuvem." for m in chat))
    assert ponte._historico_voz[-1]["content"] == "Resposta da nuvem."
    ponte.shutdown()


def test_resposta_de_voz_usa_glm_quando_selecionado(tmp_path, monkeypatch):
    from pestinha.mind import glm, nuvem
    from tests.test_jorge_voz import _ponte_com_fluxo
    app, ponte, _avisos = _ponte_com_fluxo(tmp_path)
    app.perms.update({"provedor_llm": "glm", "glm_api_key": "zai-local-test"})
    chamadas = []
    monkeypatch.setattr(glm, "chat", lambda mensagens, modelo, chave, timeout=90:
                        chamadas.append((modelo, chave)) or "Resposta GLM.")
    monkeypatch.setattr(nuvem, "chat", lambda *a, **k: (_ for _ in ()).throw(AssertionError("OpenRouter chamado")))
    ponte.falar_resposta = lambda modelo, texto: None
    chat = []
    ponte.chat_voz.connect(lambda s: chat.append(json.loads(s)))
    ponte._perguntar_jorge("oi")
    assert _esperar(lambda: any(m.get("texto") == "Resposta GLM." for m in chat))
    assert chamadas == [("glm-4.7-flash", "zai-local-test")]
    assert ponte._historico_voz[-1]["content"] == "Resposta GLM."
    ponte.shutdown()


def test_escuta_continua_emite_o_nivel_do_microfone():
    from pestinha.sense.ouvir import EscutaContinua
    assert hasattr(EscutaContinua, "nivel")


class _Resp:
    def __init__(self, dados):
        self._b = str(dados).encode("utf-8")

    def read(self, n=-1):
        return self._b

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def test_sugestoes_do_chat_passam_pelas_ferramentas_e_nao_pelo_modelo():
    from pestinha.sense.comando_voz import eh_consulta_ferramenta
    html = (ROOT / "pestinha" / "ui" / "web" / "index.html").read_text(encoding="utf-8")
    bloco = html[html.index('id="chat-sugestoes"'):html.index('id="anexos"')]
    import re
    frases = re.findall(r'class="pilula chat-prompt" data-prompt="([^"]+)"', bloco)
    assert len(frases) >= 4
    for frase in frases:
        assert eh_consulta_ferramenta(frase), frase


def test_botao_abrir_spotify_tenta_o_app_e_depois_a_web(tmp_path, monkeypatch):
    from tests.test_jorge_voz import _ponte_com_fluxo
    from pestinha.ui import web_bridge
    app, ponte, _ = _ponte_com_fluxo(tmp_path)
    abertos = []
    def falso(alvo):
        abertos.append(alvo)
        if alvo == "spotify:":
            raise OSError("sem spotify")
    monkeypatch.setattr(web_bridge.os, "startfile", falso, raising=False)
    ponte.abrir_spotify()
    assert abertos == ["spotify:", "https://open.spotify.com"]
    ponte.shutdown()
