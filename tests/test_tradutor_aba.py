"""Aba Tradutor: tradução rápida via MyMemory, com segredos removidos antes de sair do PC."""
import json
import re
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from PySide6.QtWidgets import QApplication  # noqa: E402

from pestinha.automacao import apis_externas  # noqa: E402

WEB = ROOT / "pestinha" / "ui" / "web"


def _resp(texto):
    return json.dumps({"responseData": {"translatedText": texto}, "responseStatus": 200})


def test_traduzir_chama_mymemory_e_devolve_o_texto():
    chamadas = []
    def buscar(url, **kw):
        chamadas.append(url)
        return _resp("hello world")
    assert apis_externas.traduzir("olá mundo", "en", _buscar=buscar) == "hello world"
    assert "api.mymemory.translated.net" in chamadas[0]
    assert "langpair=Autodetect%7Cen" in chamadas[0]


def test_traduzir_remove_segredos_antes_de_enviar():
    vistos = []
    def buscar(url, **kw):
        vistos.append(url)
        return _resp("ok")
    apis_externas.traduzir("a senha é senha: supersecreta123", "en", _buscar=buscar)
    assert "supersecreta123" not in vistos[0]


def test_traduzir_vazio_nao_chama_a_rede():
    chamadas = []
    assert apis_externas.traduzir("   ", "en", _buscar=lambda u, **k: chamadas.append(u) or _resp("x")) == ""
    assert chamadas == []


def test_traduzir_erro_de_rede_vira_mensagem_amigavel():
    def cair(url, **kw):
        raise OSError("sem internet")
    assert apis_externas.traduzir("oi", "en", _buscar=cair) == "Sem internet agora — tente de novo."


def test_ponte_compacta_traduz_em_thread_e_avisa(tmp_path, monkeypatch):
    QApplication.instance() or QApplication([])
    from pestinha.ui import compacta_bridge as cb
    app = SimpleNamespace(paths=SimpleNamespace(memory=tmp_path), perms={})
    ponte = cb.Compacta(app)
    monkeypatch.setattr(ponte, "_thread", lambda alvo, *a: alvo(*a))
    monkeypatch.setattr(apis_externas, "traduzir", lambda texto, destino: f"{texto}→{destino}")
    recebidas = []
    ponte.tradutor_pronto.connect(recebidas.append)
    ponte.traduzir_aba("bom dia", "en")
    assert json.loads(recebidas[0])["texto"] == "bom dia→en"
    ponte.parar()


def test_aba_tradutor_esta_registrada_em_todo_lugar():
    from pestinha.ui import web_bridge
    assert "tradutor" in web_bridge.ABAS_COMPACTA

    index = (WEB / "index.html").read_text(encoding="utf-8")
    assert 'data-aba="tradutor"' in index
    assert 'id="trad-origem"' in index and 'id="trad-saida"' in index

    ilha = (WEB / "ilha.js").read_text(encoding="utf-8")
    assert "tradutor:" in ilha                # TAM_ABA

    hub = (WEB / "hub.js").read_text(encoding="utf-8")
    assert "'tradutor'" in hub

    compacta = (WEB / "compacta.js").read_text(encoding="utf-8")
    assert "traduzir_aba" in compacta and "tradutor_pronto" in compacta


def test_agente_ganha_ferramenta_traduzir():
    from pestinha.automacao import ferramentas_agente as fa
    nome, descricao, nivel, montar = fa.MAPA_ACOES["traduzir"]
    cfg = montar({"texto": "olá", "para": "en"})
    assert cfg["acao"] == "traduzir" and cfg["texto"] == "olá" and cfg["para"] == "en"
    assert nivel == "livre"


def test_chat_sem_rail_nem_rotulo_de_secao():
    index = (WEB / "index.html").read_text(encoding="utf-8")
    assert "chat-rail" not in index
    assert "chat-msg-count" not in index and "chat-clipboard-lista" not in index
    assert ">ATALHOS<" not in index.replace(" ", "") or "ATALHOS" not in index
    ilha = (WEB / "ilha.js").read_text(encoding="utf-8")
    # os IDs saíram do HTML: o JS só pode escrever neles com guarda
    assert re.search(r"const \w+ = \$\('#chat-activity'\); if \(\w+\)", ilha)
    assert re.search(r"const \w+ = \$\('#chat-msg-count'\); if \(\w+\)", ilha)
