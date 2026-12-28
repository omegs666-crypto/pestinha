"""Atalhos por voz: aperta/foca/monitor/fechar/minimiza — tudo sem IA, em <1 s."""
import time

from pestinha.sense.comando_voz import acao_para, passos_voz
from pestinha.sense import tela


def test_aperta_vira_sequencia_de_teclas():
    assert acao_para("aperta ctrl z") == {"acao": "tecla", "sequencia": "ctrl+z"}
    assert acao_para("aperte control v")["sequencia"] == "ctrl+v"
    assert acao_para("pressiona alt tab")["sequencia"] == "alt+tab"
    assert acao_para("aperta enter")["sequencia"] == "enter"
    assert acao_para("aperta seta pra direita")["sequencia"] == "direita"
    assert acao_para("aperta shift f10")["sequencia"] == "shift+f10"
    assert acao_para("aperta") is None                       # sem tecla, sem ação
    assert not tela.teclas("alt+f4")                     # proibida: o executor recusa


def test_digita_e_aperta_enter_em_dois_passos():
    passos = passos_voz("digita oi e aperta enter")
    assert len(passos) == 2
    assert acao_para(passos[0]) == {"acao": "digitar_texto", "texto": "oi"}
    assert acao_para(passos[1])["sequencia"] == "enter"


def test_foca_janela_pelo_nome():
    assert acao_para("foca o chrome") == {"acao": "focar_janela", "app": "chrome"}
    assert acao_para("vai pro discord")["app"] == "discord"
    assert acao_para("foca no bloco de notas")["app"] == "bloco de notas"
    assert acao_para("vai para a calculadora")["app"] == "calculadora"


def test_monitor_e_minimizar():
    acao = acao_para("joga essa janela pro outro monitor")
    assert acao["acao"] == "janela_monitor" and acao.get("lado") in (None, "direita")
    assert acao_para("move a janela pro monitor da esquerda")["lado"] == "esquerda"
    assert acao_para("minimiza tudo") == {"acao": "tecla", "sequencia": "win+d"}
    assert acao_para("mostra a area de trabalho")["sequencia"] == "win+d"


def test_fechar_janela_e_sensivel_e_nao_confunde_com_app():
    acao = acao_para("fecha essa janela")
    assert acao["acao"] == "janela_fechar" and acao.get("sensivel")
    assert acao_para("fecha a janela atual")["acao"] == "janela_fechar"
    assert acao_para("fecha o chrome")["acao"] == "fechar_app"      # app continua sendo app


def test_focar_encontra_a_janela_pelo_titulo(tmp_path, monkeypatch):
    from tests.test_jorge_voz import _ponte_com_fluxo
    app, ponte, _ = _ponte_com_fluxo(tmp_path)
    janelas = {10: "YouTube - Google Chrome", 20: "Sem título - Bloco de notas"}
    monkeypatch.setattr(tela, "_top_windows", lambda: list(janelas))
    import win32gui
    monkeypatch.setattr(win32gui, "GetWindowText", lambda h: janelas[h])
    monkeypatch.setattr(tela, "_nosso_pid", lambda h, pid: False)
    trazidas = []
    monkeypatch.setattr(tela, "trazer_para_frente", trazidas.append)
    assert "Foquei" in ponte._janela_agente({"acao": "focar_janela", "app": "bloco de notas"})
    assert trazidas == [20]
    assert "Não achei" in ponte._janela_agente({"acao": "focar_janela", "app": "navegador xyz"})
    ponte.shutdown()


def test_fechar_nao_fecha_a_propria_ilha(tmp_path, monkeypatch):
    from tests.test_jorge_voz import _ponte_com_fluxo
    app, ponte, _ = _ponte_com_fluxo(tmp_path)
    monkeypatch.setattr(tela, "janela_ativa", lambda: (77, "Pestinha", "python"))
    monkeypatch.setattr(tela, "_nosso_pid", lambda h, pid: True)
    assert "minha" in ponte._janela_agente({"acao": "janela_fechar"})
    ponte.shutdown()
