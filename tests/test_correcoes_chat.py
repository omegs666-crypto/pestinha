"""Devin como provedor salvo, pastas do Devin, conversa sem "Ok Núcleo", chat salvo e guia dos canais."""
import json
import time

from pestinha.mind import devin
from pestinha.ui import web_island
from tests.test_jorge_voz import _ponte_com_fluxo
from tests.test_web_island import FakeApp, _js, _js_pagina, _qt


def test_devin_fica_salvo_como_provedor(tmp_path):
    _qt()
    app = FakeApp(tmp_path)
    ponte = web_island.Ponte(app)
    ponte.hub_definir("provedor_llm", "devin")
    assert app.perms["provedor_llm"] == "devin"
    assert json.loads(ponte.obter_estado())["provedor_llm"] == "devin"


def test_pastas_recentes_e_subpastas(tmp_path):
    projeto = tmp_path / "meu projeto"
    (projeto / "src").mkdir(parents=True)
    (projeto / ".git").mkdir()
    ws = tmp_path / "dados" / "Devin" / "User" / "workspaceStorage" / "a1"
    ws.mkdir(parents=True)
    (ws / "workspace.json").write_text(json.dumps({"folder": projeto.as_uri()}), encoding="utf-8")
    achadas = devin.pastas_recentes(base=tmp_path / "dados")
    assert [p.lower() for p in achadas] == [str(projeto).lower()]
    assert devin.subpastas(str(projeto)) == [str(projeto / "src")]


def test_fala_solta_so_vale_com_conversa_continua(tmp_path, monkeypatch):
    app, ponte, _ = _ponte_com_fluxo(tmp_path)
    perguntas = []
    monkeypatch.setattr(ponte, "_perguntar_jorge", lambda t, exibido=None: perguntas.append(t))
    ponte._conversa_ate = time.monotonic() + 60
    ponte._ouvir_fala("o jogo de ontem foi muito bom")
    assert perguntas == []
    app.perms["voz_conversa_continua"] = True
    ponte._ouvir_fala("o jogo de ontem foi muito bom")
    assert perguntas == ["o jogo de ontem foi muito bom"]


def test_conversa_volta_depois_de_recarregar_e_so_apaga_com_dois_cliques(tmp_path):
    _qt()
    app = FakeApp(tmp_path)
    ilha = web_island.WebIlha(app)
    ilha.show()
    _js(ilha, "1")
    ilha.ponte.chat_voz.emit(json.dumps({"role": "user", "texto": "lembra disso"}))
    assert "lembra disso" in _js_pagina(ilha, "document.querySelector('#mensagens').textContent")
    outra = web_island.WebIlha(app)
    outra.show()
    assert "lembra disso" in _js(outra, "document.querySelector('#mensagens').textContent")
    _js_pagina(outra, "document.querySelector('#chat-limpar').click()")
    assert "lembra disso" in _js_pagina(outra, "document.querySelector('#mensagens').textContent")
    _js_pagina(outra, "document.querySelector('#chat-limpar').click()")
    assert "lembra disso" not in _js_pagina(outra, "document.querySelector('#mensagens').textContent")


def test_menu_do_chat_abre_o_hub_na_aba_de_telegram_e_whatsapp(tmp_path):
    from PySide6.QtCore import QEventLoop, QTimer
    _qt()
    ilha = web_island.WebIlha(FakeApp(tmp_path))
    ilha.show()
    _js(ilha, "1")
    ilha.ponte.abrir_hub_em("canais")
    vista = ilha._janelas["hub"].centralWidget()
    texto = ""
    for _ in range(50):
        laco, achado = QEventLoop(), []
        QTimer.singleShot(200, lambda: vista.page().runJavaScript(
            "(document.querySelector('#hub-titulo')?.textContent || '') + '|' + (document.querySelector('#hub-lista')?.textContent || '')", lambda v: (achado.append(v), laco.quit())))
        QTimer.singleShot(3000, laco.quit)
        laco.exec()
        texto = achado[0] if achado else ""
        if texto.startswith("Telegram e WhatsApp|"):
            break
    assert texto.startswith("Telegram e WhatsApp|") and "BotFather" in texto and "Aparelhos conectados" in texto
    foto = __import__("os").environ.get("FOTO_HUB")
    if foto:
        espera = QEventLoop(); QTimer.singleShot(1500, espera.quit); espera.exec()
        vista.grab().save(foto)
    ilha._janelas["hub"].close()


def test_pedido_nao_casa_com_o_meio_de_uma_palavra(monkeypatch):
    from pestinha.automacao import pc
    monkeypatch.setattr(pc, "catalogo", lambda: [("Node.js website", "x"), ("Google Chrome", "y")])
    for pedido in ("site", "o site para mim", "novamente o site para mim"):
        assert pc.achar(pedido) is None, pedido
    assert pc.achar("chrome")[0] == "Google Chrome"
    assert pc.achar("website")[0] == "Node.js website"


def test_ok_chat_vai_para_o_devin_e_ok_nucleo_para_o_pc(tmp_path, monkeypatch):
    app, ponte, avisos = _ponte_com_fluxo(tmp_path)
    ao_devin, ao_pc = [], []
    ponte.devin_voz.connect(ao_devin.append)
    monkeypatch.setattr(ponte, "_executar_comando_voz", ao_pc.append)

    ponte._ouvir_fala("Ok, chat, abre o site novamente")
    ponte._ouvir_fala("Ok Núcleo, abre o Spotify")
    assert ao_devin == ["abre o site novamente"] and ao_pc == ["abre o Spotify"]

    ponte._falando_ate = 0.0
    ponte._ouvir_fala("Ok chat")                       # só a palavra: a próxima frase é para o chat
    ponte._falando_ate = 0.0
    ponte._ouvir_fala("por que deu erro")
    ponte._ouvir_fala("conversa que sobrou na sala")
    assert ao_devin == ["abre o site novamente", "por que deu erro"] and ao_pc == ["abre o Spotify"]
    ponte.shutdown()


def test_fala_do_ok_chat_vira_mensagem_na_conversa_e_chama_o_devin(tmp_path):
    _qt()
    app = FakeApp(tmp_path)
    app.perms.update(escuta_jorge=False, provedor_llm="ollama")      # vale mesmo com outro modelo no chat
    ilha = web_island.WebIlha(app)
    ilha.show()
    _js(ilha, "1")
    enviados = []
    ilha.ponte._enviar_chat_devin = lambda texto, imagens=(): enviados.append(texto)
    ilha.ponte.devin_voz.emit("por que deu erro?")
    for _ in range(20):
        tela = _js_pagina(ilha, "document.querySelector('#mensagens').textContent")
        if enviados:
            break
    assert enviados == ["por que deu erro?"] and "por que deu erro?" in tela
    ilha.shutdown()
