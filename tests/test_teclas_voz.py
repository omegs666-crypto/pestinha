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


def test_atalhos_por_significado():
    esperado = {
        "desfaz": "ctrl+z", "desfaz ai": "ctrl+z",
        "refaz": "ctrl+y", "copia": "ctrl+c", "copia isso": "ctrl+c",
        "cola": "ctrl+v", "recorta": "ctrl+x", "salva": "ctrl+s",
        "seleciona tudo": "ctrl+a", "seleciona o texto todo": "ctrl+a",
        "troca de janela": "alt+tab", "alterna de janela": "alt+tab",
        "pula pro fim do texto": "ctrl+end", "vai pro inicio": "ctrl+home",
    }
    for frase, seq in esperado.items():
        acao = acao_para(frase)
        assert acao == {"acao": "tecla", "sequencia": seq}, frase
    for frase in ("tira print", "printa a tela", "captura de tela"):   # ação de print já existente
        assert acao_para(frase) == {"acao": "capturar_tela"}, frase


def test_abas_e_janelas_novas():
    esperado = {
        "fecha a aba": "ctrl+w", "reabre a aba": "ctrl+shift+t",
        "proxima aba": "ctrl+tab", "aba anterior": "ctrl+shift+tab",
        "nova aba": "ctrl+t", "nova janela": "ctrl+n",
    }
    for frase, seq in esperado.items():
        assert acao_para(frase) == {"acao": "tecla", "sequencia": seq}, frase


def test_zoom_e_snap():
    esperado = {
        "aumenta o zoom": "ctrl+igual", "mais zoom": "ctrl+igual",
        "diminui o zoom": "ctrl+menos", "zoom normal": "ctrl+0",
        "divide a janela pra esquerda": "win+esquerda",
        "joga a janela pra direita": "win+direita",
        "maximiza": "win+cima", "maximiza a janela": "win+cima",
        "minimiza essa janela": "win+baixo", "restaura a janela": "win+baixo",
        "apaga tudo": "ctrl+a,delete",
    }
    for frase, seq in esperado.items():
        assert acao_para(frase) == {"acao": "tecla", "sequencia": seq}, frase


def test_variacoes_dos_comandos_anteriores():
    acao = acao_para("mova essa tela para o outro monitor")
    assert acao["acao"] == "janela_monitor"
    assert acao_para("passa essa janela pro monitor da esquerda")["lado"] == "esquerda"
    assert acao_para("muda pro discord") == {"acao": "focar_janela", "app": "discord"}
    assert acao_para("alterna pro chrome")["acao"] == "focar_janela"
    assert acao_para("fecha essa tela")["acao"] == "janela_fechar"


def test_clica_ai_e_vazio():
    assert acao_para("clica ai") == {"acao": "clique"}
    assert acao_para("clica aqui")["acao"] == "clique"
    assert acao_para("clica")["acao"] == "clique"


def test_sequencia_dupla_pressiona_na_ordem(tmp_path, monkeypatch):
    from tests.test_jorge_voz import _ponte_com_fluxo
    app, ponte, _ = _ponte_com_fluxo(tmp_path)
    pressionadas = []
    monkeypatch.setattr(tela, "teclas", lambda s: pressionadas.append(s) or True)
    ponte._janela_agente({"acao": "tecla", "sequencia": "ctrl+a,delete"})
    assert pressionadas == ["ctrl+a", "delete"]
    ponte.shutdown()
