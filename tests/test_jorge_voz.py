"""Conversa por voz com o Jorge: perguntas respondidas na ilha e comandos que viram nós no fluxo."""
import json
import time
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from pestinha.sense.comando_voz import acao_para, eh_confirmacao, eh_pergunta  # noqa: E402


def test_classifica_perguntas_e_confirmacoes():
    assert eh_pergunta("o que é um buraco negro?")
    assert eh_pergunta("quanto é dois mais dois")
    assert not eh_pergunta("pausa a música")
    assert eh_confirmacao("confirma") and eh_confirmacao("Sim.")
    assert not eh_confirmacao("pausa a música")


def test_comandos_viram_acoes_do_catalogo():
    assert acao_para("pausa a música") == {"acao": "musica", "comando": "tocar_pausar"}
    assert acao_para("próxima música")["comando"] == "proxima"
    assert acao_para("abre o calendário") == {"acao": "abrir_app", "app": "calendario", "sensivel": False}
    assert acao_para("fecha o bloco de notas") == {"acao": "fechar_app", "app": "bloco de notas", "sensivel": True}
    assert acao_para("bom dia") is None


def esperar_ate(condicao, s=3.0):
    """Abrir/fechar app rodam numa thread e a resposta volta por sinal: bombeia a fila até ela chegar."""
    from PySide6.QtCore import QCoreApplication, QEventLoop
    fim = time.monotonic() + s
    while time.monotonic() < fim:
        QCoreApplication.processEvents(QEventLoop.ProcessEventsFlag.AllEvents, 100)
        if condicao():
            return True
        time.sleep(0.02)
    return condicao()


def _ponte_com_fluxo(tmp_path):
    from PySide6.QtWidgets import QApplication
    from pestinha.ui.web_bridge import Ponte
    from tests.test_web_island import FakeApp
    QApplication.instance() or QApplication([])
    app = FakeApp(tmp_path)
    app.disparar_automacao = lambda evento, texto="": app.automacao.disparar(evento, {"evento": evento, "texto": texto})
    app._executar_acao_automacao = lambda cfg, contexto: None
    ponte = Ponte(app)
    ponte.falar_resposta = lambda modelo, texto: None           # teste não fala em voz alta
    avisos = []
    ponte.aviso.connect(lambda s: avisos.append(json.loads(s)))
    return app, ponte, avisos


def _nos_comando(app, filtro):
    return [n for n in app.automacao.grafo["nos"]
            if n["tipo"] == "gatilho" and n["config"]["evento"] == "comando" and n["config"]["filtro"] == filtro]


def test_comando_sem_no_cria_o_no_e_nao_repete(tmp_path):
    app, ponte, _ = _ponte_com_fluxo(tmp_path)
    ponte._voz_para_automacao("Ok Nucleo, pausa a música")
    ponte._voz_para_automacao("Ok Nucleo, pausa a música")
    assert len(_nos_comando(app, "pausa a música")) == 1
    acoes = [n for n in app.automacao.grafo["nos"] if n["tipo"] == "acao"]
    assert any(n["config"] == {"acao": "musica", "comando": "tocar_pausar"} for n in acoes)
    assert app.automacao.grafo["ativo"] is True
    ponte.shutdown()


def test_acao_sensivel_pede_confirmacao_por_voz(tmp_path):
    app, ponte, avisos = _ponte_com_fluxo(tmp_path)
    ponte._voz_para_automacao("Ok Nucleo, fecha o bloco de notas")
    assert _nos_comando(app, "fecha o bloco de notas") == []
    assert any(a.get("confirmar") for a in avisos)
    ponte._voz_para_automacao("Ok Nucleo, confirma")
    # app fora do catálogo: executa o encerramento pelo nome, sem criar nó no Fluxos
    # (o encerramento roda numa thread — a resposta chega por sinal)
    assert esperar_ate(lambda: "bloco de notas" in avisos[-1]["texto"])
    ponte.shutdown()


def test_pergunta_vai_ao_jorge_e_resposta_chega_na_ilha(tmp_path, monkeypatch):
    app, ponte, avisos = _ponte_com_fluxo(tmp_path)
    ponte._modelos = ["modelo-local"]
    enviados = []
    monkeypatch.setattr(ponte._ollama_voz, "chat_stream_async", lambda modelo, msgs: enviados.append((modelo, msgs)))
    ponte._voz_para_automacao("Ok Nucleo, o que é um buraco negro?")
    assert enviados and enviados[0][1][-1] == {"role": "user", "content": "o que é um buraco negro?"}
    ponte._voz_token("Um buraco negro é ")
    ponte._voz_token("uma região de gravidade extrema.")
    ponte._voz_fim()
    assert avisos[-1]["origem"] == "jorge"
    assert avisos[-1]["texto"].startswith("Um buraco negro")
    ponte.shutdown()


def test_respostas_do_jorge_tambem_sao_faladas(tmp_path, monkeypatch):
    app, ponte, _avisos = _ponte_com_fluxo(tmp_path)
    ponte._modelos = ["modelo-local"]
    falas = []
    monkeypatch.setattr(ponte, "falar_resposta", lambda modelo, texto: falas.append((modelo, texto)))
    monkeypatch.setattr(ponte._ollama_voz, "chat_stream_async", lambda modelo, msgs: None)
    ponte._voz_para_automacao("Ok Nucleo, quanto é dois mais dois?")
    ponte._voz_token("São quatro.")
    ponte._voz_fim()
    ponte._voz_para_automacao("Ok Nucleo, pausa a música")
    assert falas[0] == ("modelo-local", "São quatro.")
    assert falas[-1][1].startswith("Feito") or falas[-1][1].startswith("Pronto")
    ponte.shutdown()


def test_escuta_continua_so_liga_com_a_permissao_e_o_modelo_de_voz(tmp_path, monkeypatch):
    from pestinha.sense import ouvir
    from pestinha.ui import web_bridge
    app, ponte, _ = _ponte_com_fluxo(tmp_path)
    criadas = []

    class Falsa:
        def __init__(self, parent=None):
            self.iniciada = False
            self.fala = SimpleNamespace(connect=lambda funcao: None)
            self.amostras = SimpleNamespace(connect=lambda funcao: None)
            self.erro = SimpleNamespace(connect=lambda funcao: None)
            self.nivel = SimpleNamespace(connect=lambda funcao: None)
            criadas.append(self)

        def start(self):
            self.iniciada = True

        def isRunning(self):
            return self.iniciada

        def requestInterruption(self):
            self.iniciada = False

    monkeypatch.setattr(web_bridge.ouvir_mod, "EscutaContinua", Falsa, raising=False)
    monkeypatch.setattr(web_bridge.ouvir_mod, "pronto", lambda *a, **k: True)
    app.perms["escuta_jorge"] = False
    ponte._sincronizar_escuta()
    assert criadas == []
    app.perms["escuta_jorge"] = True
    ponte._sincronizar_escuta()
    assert len(criadas) == 1 and criadas[0].iniciada
    ponte.hub_definir("escuta_jorge", "false")
    assert not criadas[0].iniciada and app.perms["escuta_jorge"] is False
    monkeypatch.setattr(web_bridge.ouvir_mod, "pronto", lambda *a, **k: False)
    app.perms["escuta_jorge"] = True
    ponte._sincronizar_escuta()
    assert len(criadas) == 1
    ponte.shutdown()


def test_ativacao_da_escuta_continua_executa_o_comando(tmp_path):
    app, ponte, _ = _ponte_com_fluxo(tmp_path)
    ponte._ouvir_fala("Ok Nucleo, pausa a música")
    assert len(_nos_comando(app, "pausa a música")) == 1
    ponte.shutdown()


def test_reconhecimento_real_do_microfone_e_entendido(tmp_path):
    from pestinha.sense.comando_voz import acao_para, extrair_comando
    assert extrair_comando("Okay, Nucleo. Pausar a m'usica.") == "Pausar a m'usica."
    assert acao_para("pause a m'usica") == {"acao": "musica", "comando": "tocar_pausar"}


def test_so_a_palavra_arma_a_escuta_e_o_comando_seguinte_executa(tmp_path):
    app, ponte, _ = _ponte_com_fluxo(tmp_path)
    ponte._ouvir_fala("Ok, Nucleo.")
    assert _nos_comando(app, "pausa a música") == []
    ponte._ouvir_fala("pausa a música")
    assert len(_nos_comando(app, "pausa a música")) == 1
    ponte.shutdown()


def test_fala_sem_palavra_e_sem_armar_nao_executa(tmp_path):
    app, ponte, _ = _ponte_com_fluxo(tmp_path)
    ponte._ouvir_fala("pausa a música")
    assert _nos_comando(app, "pausa a música") == []
    ponte.shutdown()


def test_resposta_por_voz_usa_a_mesma_personalidade_do_chat(tmp_path, monkeypatch):
    app, ponte, _avisos = _ponte_com_fluxo(tmp_path)
    app.mente = {"nome": "Jorge", "persona": "Fala como um coach de startup, direto e com humor leve."}
    ponte._modelos = ["modelo-local"]
    enviados = []
    monkeypatch.setattr(ponte._ollama_voz, "chat_stream_async", lambda modelo, msgs: enviados.append(msgs))
    ponte._voz_para_automacao("Ok Nucleo, o que é um buraco negro?")
    sistema = enviados[0][0]["content"]
    assert "coach de startup" in sistema and "português do Brasil" in sistema
    ponte.shutdown()


def test_summary_do_menu_nao_inicia_arraste_da_ilha():
    # o ⋮ do chat é um <summary>: sem estar na lista, a ilha captura o ponteiro e o clique nunca chega a ele
    texto = (ROOT / "pestinha" / "ui" / "web" / "ilha.js").read_text(encoding="utf-8")
    bloco = texto[texto.index("const SEM_ARRASTE"):texto.index("nucleo.addEventListener('pointerdown'")]
    assert "summary" in bloco and "details" in bloco


def _conversa_com_stub(tmp_path, monkeypatch):
    app, ponte, avisos = _ponte_com_fluxo(tmp_path)
    app.perms["voz_conversa_continua"] = True
    ponte._modelos = ["modelo-local"]
    enviados = []
    monkeypatch.setattr(ponte._ollama_voz, "chat_stream_async", lambda modelo, msgs: enviados.append(msgs))
    return app, ponte, avisos, enviados


def test_conversa_continua_sem_a_palavra_e_lembra_do_que_foi_dito(tmp_path, monkeypatch):
    app, ponte, avisos, enviados = _conversa_com_stub(tmp_path, monkeypatch)
    ponte._ouvir_fala("Ok Nucleo, o que é um buraco negro?")
    ponte._voz_token("Uma região de gravidade extrema.")
    ponte._voz_fim()
    ponte._falando_ate = 0.0                                  # o Jorge terminou de falar
    ponte._ouvir_fala("e a Lua, tem algo assim?")
    ultimas = enviados[-1]
    assert ultimas[-1] == {"role": "user", "content": "e a Lua, tem algo assim?"}
    assert {"role": "user", "content": "o que é um buraco negro?"} in ultimas
    assert {"role": "assistant", "content": "Uma região de gravidade extrema."} in ultimas
    ponte.shutdown()


def test_sem_conversa_aberta_fala_sem_palavra_nao_vai_ao_jorge(tmp_path, monkeypatch):
    app, ponte, avisos, enviados = _conversa_com_stub(tmp_path, monkeypatch)
    ponte._ouvir_fala("bom dia, tudo bem com você")
    assert enviados == []
    ponte.shutdown()


def test_analisar_arquivos_abre_sessao_ate_pode_dormir(tmp_path, monkeypatch):
    app, ponte, avisos, enviados = _conversa_com_stub(tmp_path, monkeypatch)
    ponte._ouvir_fala("Ok Nucleo, analise os arquivos da pasta de testes")
    assert ponte._sessao_tarefa is True and enviados
    ponte._voz_token("Certo, pode me mostrar o primeiro.")
    ponte._voz_fim()
    ponte._falando_ate = 0.0
    ponte._ouvir_fala("o primeiro é o relatório de vendas")
    assert enviados[-1][-1]["content"] == "o primeiro é o relatório de vendas"
    ponte._ouvir_fala("Ok Nucleo, pode dormir")
    assert ponte._sessao_tarefa is False and ponte._conversa_ate == 0.0 and ponte._historico_voz == []
    ponte._ouvir_fala("mais uma coisa")
    assert len(enviados) == 2
    ponte.shutdown()


def test_nao_responde_a_propria_voz_enquanto_fala(tmp_path, monkeypatch):
    app, ponte, avisos, enviados = _conversa_com_stub(tmp_path, monkeypatch)
    ponte._ouvir_fala("Ok Nucleo, o que é um buraco negro?")
    ponte._voz_token("Uma região de gravidade extrema.")
    ponte._voz_fim()
    ponte._ouvir_fala("Uma região de gravidade extrema")
    assert len(enviados) == 1
    ponte._falando_ate = 0.0
    ponte._ouvir_fala("e a Lua?")
    assert len(enviados) == 2
    ponte.shutdown()


def test_arquivos_de_texto_entram_no_chat():
    html = (ROOT / "pestinha" / "ui" / "web" / "index.html").read_text(encoding="utf-8")
    js = (ROOT / "pestinha" / "ui" / "web" / "ilha.js").read_text(encoding="utf-8")
    css = (ROOT / "pestinha" / "ui" / "web" / "ilha.css").read_text(encoding="utf-8")
    assert ".py" in html
    assert "readAsText" in js


def test_modo_jorge_so_fica_ativo_durante_a_conversa(tmp_path, monkeypatch):
    app, ponte, _avisos, _enviados = _conversa_com_stub(tmp_path, monkeypatch)
    agora = 1000.0
    assert ponte._modo_jorge_ativo(agora) is False
    ponte._conversa_ate = agora + 60
    assert ponte._modo_jorge_ativo(agora) is True
    ponte._conversa_ate = 0.0
    ponte._sessao_tarefa = True
    assert ponte._modo_jorge_ativo(agora) is True
    ponte._sessao_tarefa = False
    ponte.shutdown()


def test_modo_jorge_so_avisa_a_pagina_quando_muda(tmp_path, monkeypatch):
    app, ponte, _avisos, _enviados = _conversa_com_stub(tmp_path, monkeypatch)
    recebidos = []
    ponte.modo_jorge.connect(recebidos.append)
    ponte._emitir_modo_jorge()
    ponte._emitir_modo_jorge()
    ponte._conversa_ate = time.monotonic() + 60
    ponte._emitir_modo_jorge()
    ponte._conversa_ate = 0.0
    ponte._emitir_modo_jorge()
    assert recebidos == [True, False]
    ponte.shutdown()


def test_falas_de_voz_chegam_ao_chat_como_mensagens(tmp_path, monkeypatch):
    app, ponte, _avisos, _enviados = _conversa_com_stub(tmp_path, monkeypatch)
    recebidas = []
    ponte.chat_voz.connect(lambda s: recebidas.append(json.loads(s)))
    ponte._ouvir_fala("Ok Nucleo, o que é um buraco negro?")
    ponte._voz_token("Uma região de gravidade extrema.")
    ponte._voz_fim()
    assert recebidas == [{"role": "user", "texto": "o que é um buraco negro?"},
                         {"role": "assistant", "texto": "Uma região de gravidade extrema."}]
    ponte.shutdown()


def test_comentarios_automaticos_do_nucleo_ficam_desligados(tmp_path, monkeypatch):
    app, ponte, _avisos, _enviados = _conversa_com_stub(tmp_path, monkeypatch)
    ponte._pedir_midia = lambda: None
    ponte.iniciar()
    assert not ponte._timer_insight.isActive() and not ponte._timer_falas.isActive()
    assert ponte.narrador_auto is False
    ponte.shutdown()


def test_ok_jorge_le_arquivo_da_pasta_e_responde_sobre_ele(tmp_path, monkeypatch):
    from pestinha.ui import web_bridge
    app, ponte, _avisos, enviados = _conversa_com_stub(tmp_path, monkeypatch)
    pasta = tmp_path / "Downloads"
    pasta.mkdir()
    (pasta / "notas da reunião.txt").write_text("Fechar contrato até sexta.", encoding="utf-8")
    monkeypatch.setattr(web_bridge, "pastas_padrao", lambda: [pasta])
    recebidas = []
    ponte.chat_voz.connect(lambda s: recebidas.append(json.loads(s)))
    ponte._ouvir_fala("Ok Nucleo, lê o arquivo notas da reunião")
    assert "Fechar contrato até sexta." in enviados[-1][-1]["content"]
    assert recebidas[0]["texto"] == "Li o arquivo notas da reunião.txt."
    ponte._ouvir_fala("Ok Nucleo, lê o arquivo que não existe")
    assert "Não achei" in _avisos[-1]["texto"]
    ponte.shutdown()


def test_confirmacao_por_botao_executa_ou_cancela_a_acao_sensivel(tmp_path, monkeypatch):
    app, ponte, avisos, _enviados = _conversa_com_stub(tmp_path, monkeypatch)
    ponte._ouvir_fala("Ok Nucleo, fecha o bloco de notas")
    assert avisos[-1]["confirmar"] is True and _nos_comando(app, "fecha o bloco de notas") == []
    ponte.confirmar_voz(True)
    # o encerramento pelo nome roda numa thread: a resposta chega por sinal
    assert esperar_ate(lambda: "bloco de notas" in avisos[-1]["texto"])
    ponte._ouvir_fala("Ok Nucleo, fecha a calculadora")
    ponte.confirmar_voz(False)
    assert _nos_comando(app, "fecha a calculadora") == [] and ponte._pendente_voz is None
    ponte.shutdown()


def test_botoes_de_confirmacao_estao_na_ilha():
    html = (ROOT / "pestinha" / "ui" / "web" / "index.html").read_text(encoding="utf-8")
    js = (ROOT / "pestinha" / "ui" / "web" / "ilha.js").read_text(encoding="utf-8")
    assert 'id="confirma-sim"' in html and 'id="confirma-nao"' in html
    assert "ponte.confirmar_voz(true)" in js and "a.confirmar" in js
    assert "$('#balao-confirma').hidden = !item.confirmar" in js


def test_humor_do_jorge_segue_a_conversa_e_so_avisa_a_mudanca(tmp_path, monkeypatch):
    app, ponte, _avisos, _enviados = _conversa_com_stub(tmp_path, monkeypatch)
    agora = 1000.0
    assert ponte._humor_jorge(agora) == "ocioso"
    ponte._turno_voz = "o que é?"
    assert ponte._humor_jorge(agora) == "pensando"
    ponte._turno_voz = None
    ponte._falando_ate = agora + 5
    assert ponte._humor_jorge(agora) == "falando"
    ponte._falando_ate = 0.0
    ponte._escuta = SimpleNamespace(isRunning=lambda: True)
    assert ponte._humor_jorge(agora) == "ocioso"          # escuta contínua sem "Ok Núcleo" não anima
    ponte._ouvindo_ate = agora + 5
    assert ponte._humor_jorge(agora) == "escutando"
    ponte._ouvindo_ate = 0.0
    ponte._escuta = None
    ponte._erro_ate = agora + 2
    assert ponte._humor_jorge(agora) == "erro"
    ponte._erro_ate = 0.0
    recebidos = []
    ponte.jorge_humor.connect(recebidos.append)
    ponte._emitir_modo_jorge()
    ponte._emitir_modo_jorge()
    assert recebidos == ["ocioso"]
    ponte._ouvindo_ate = float("inf")
    ponte._emitir_modo_jorge()
    assert recebidos == ["ocioso", "escutando"]
    ponte._ouvindo_ate = 0.0
    ponte._escuta = None
    ponte.shutdown()


def test_comando_com_dois_passos_vira_duas_acoes(tmp_path, monkeypatch):
    from pestinha.sense.comando_voz import passos_voz
    assert passos_voz("pausa a música e abre o calendário") == ["pausa a música", "abre o calendário"]
    assert passos_voz("pausa a música") == ["pausa a música"]
    assert passos_voz("bom dia e boa noite") == ["bom dia e boa noite"]
    app, ponte, _avisos, _enviados = _conversa_com_stub(tmp_path, monkeypatch)
    ponte._ouvir_fala("Ok Nucleo, pausa a música e abre o calendário")
    assert len(_nos_comando(app, "pausa a música")) == 1
    # a busca no PC do passo "abre" roda numa thread: o nó aparece quando a resposta volta
    assert esperar_ate(lambda: len(_nos_comando(app, "abre o calendário")) == 1)
    ponte.shutdown()


def test_print_e_ligar_funcao_do_hub_viram_acoes(tmp_path, monkeypatch):
    from pestinha.sense.comando_voz import acao_para
    assert acao_para("tira um print") == {"acao": "capturar_tela"}
    assert acao_para("captura a tela") == {"acao": "capturar_tela"}
    assert acao_para("liga as travessuras") == {"acao": "hub_alternar", "funcao": "travessuras", "valor": "true"}
    assert acao_para("desliga o cartão de música") == {"acao": "hub_alternar", "funcao": "ilha_midia", "valor": "false"}
    app, ponte, _avisos, _enviados = _conversa_com_stub(tmp_path, monkeypatch)
    ponte._ouvir_fala("Ok Nucleo, tira um print")
    assert any(n["config"].get("acao") == "capturar_tela" for n in app.automacao.grafo["nos"])
    ponte.shutdown()


def test_volte_a_dormir_e_outras_formas_de_pedir_silencio_sao_reconhecidas():
    from pestinha.sense.comando_voz import eh_descanso
    for frase in ["volte a dormir", "volta a dormir", "pode dormir", "pode descansar", "tchau", "pode parar", "dorme"]:
        assert eh_descanso(frase), frase
    assert not eh_descanso("pausa a música")


def test_pedido_de_dormir_digitado_no_chat_nao_chama_o_modelo(tmp_path, monkeypatch):
    import json
    app, ponte, _avisos, enviados = _conversa_com_stub(tmp_path, monkeypatch)
    ponte._sessao_tarefa = True
    recebidas = []
    ponte.chat_voz.connect(lambda s: recebidas.append(json.loads(s)))
    ponte.enviar_chat("modelo-local", json.dumps([{"role": "user", "content": "Estou te dando um comando. Volte a dormir."}]))
    assert enviados == [] and ponte._sessao_tarefa is False
    assert recebidas[-1]["role"] == "assistant"
    ponte.shutdown()


def test_jorge_nao_aparece_mais_na_ilha():
    css = (ROOT / "pestinha" / "ui" / "web" / "ilha.css").read_text(encoding="utf-8")
    assert "#jorge-slot-ilha" in css and "display: none" in css
    assert ".nucleo.modo-jorge #mascote" not in css


def test_pet_e_jorge_saem_da_ilha_e_ficam_no_hub():
    css = (ROOT / "pestinha" / "ui" / "web" / "ilha.css").read_text(encoding="utf-8")
    hub = (ROOT / "pestinha" / "ui" / "web" / "hub.js").read_text(encoding="utf-8")
    assert "#mascote" in css and "display: none !important" in css
    assert "tipo: 'pessoa'" in hub and "mascote_interacao('cutucada')" in hub
    assert "mostrarVista('chat')" in hub and "g.itens.filter(i => !i.tipo &&" in hub


def test_quero_que_voce_volte_a_dormir_digitado_no_chat_para_o_jorge(tmp_path, monkeypatch):
    import json
    app, ponte, _avisos, enviados = _conversa_com_stub(tmp_path, monkeypatch)
    recebidas = []
    ponte.chat_voz.connect(lambda s: recebidas.append(json.loads(s)))
    ponte.enviar_chat("modelo-local", json.dumps([{"role": "user", "content": "Quero que você volte a dormir."}]))
    assert enviados == [] and recebidas[-1]["role"] == "assistant"
    ponte.shutdown()


def test_interface_resolve_o_pedido_de_silencio_sem_chamar_o_modelo(tmp_path, monkeypatch):
    app, ponte, _avisos, enviados = _conversa_com_stub(tmp_path, monkeypatch)
    ponte._sessao_tarefa = True
    ponte.dormir_chat()
    assert ponte._sessao_tarefa is False and enviados == []
    ponte.shutdown()
    js = (ROOT / "pestinha" / "ui" / "web" / "ilha.js").read_text(encoding="utf-8")
    assert "ponte.dormir_chat()" in js and "PEDIDO_SILENCIO" in js


def test_pedido_de_acao_digitado_no_chat_executa_em_vez_de_conversar(tmp_path, monkeypatch):
    import json
    app, ponte, _avisos, enviados = _conversa_com_stub(tmp_path, monkeypatch)
    recebidas = []
    ponte.chat_voz.connect(lambda s: recebidas.append(json.loads(s)))
    ponte.enviar_chat("modelo-local", json.dumps([{"role": "user", "content": "pausa a música"}]))
    assert enviados == [] and len(_nos_comando(app, "pausa a música")) == 1
    assert recebidas[-1]["role"] == "assistant" and recebidas[-1]["texto"].startswith("Pronto")
    chamadas_chat = []
    monkeypatch.setattr(ponte._ollama, "chat_stream_async", lambda modelo, msgs: chamadas_chat.append(msgs))
    ponte.enviar_chat("modelo-local", json.dumps([{"role": "user", "content": "como está a música?"}]))
    assert len(chamadas_chat) == 1
    ponte.shutdown()


def test_temporizador_da_ilha_so_aparece_no_menu_hub():
    js = (ROOT / "pestinha" / "ui" / "web" / "ilha.js").read_text(encoding="utf-8")
    assert "contagem.hidden = vista !== 'hub';" in js


def test_barra_de_tempo_comeca_escondida_na_ilha():
    html = (ROOT / "pestinha" / "ui" / "web" / "index.html").read_text(encoding="utf-8")
    assert 'id="contagem" aria-hidden="true" hidden' in html


def test_inicio_mostra_bryan_e_jorge_dormindo_no_lugar_de_monitor_e_memoria():
    html = (ROOT / "pestinha" / "ui" / "web" / "index.html").read_text(encoding="utf-8")
    js = (ROOT / "pestinha" / "ui" / "web" / "ilha.js").read_text(encoding="utf-8")
    assert "c-bryan" in html and "c-jorge" in html and "c-monitor" not in html and "c-memoria" not in html
    assert "cartao-bryan-estado" in js and "cartao-jorge-estado" in html


def test_pet_e_jorge_animados_nos_cartoes_do_inicio():
    js = (ROOT / "pestinha" / "ui" / "web" / "ilha.js").read_text(encoding="utf-8")
    css = (ROOT / "pestinha" / "ui" / "web" / "ilha.css").read_text(encoding="utf-8")
    assert "montarPersonasNoInicio" in js and ".c-bryan .atalho-icone" in js and ".c-jorge .atalho-icone" in js
    assert ".c-bryan #mascote" in css and ".c-jorge #jorge-slot-ilha" in css


def test_frases_diferentes_da_mesma_intencao_usam_um_no_so(tmp_path, monkeypatch):
    app, ponte, _avisos, _enviados = _conversa_com_stub(tmp_path, monkeypatch)
    executadas = []
    app._executar_acao_automacao = lambda cfg, contexto: executadas.append(cfg)
    ponte._ouvir_fala("Ok Nucleo, pausa a música")
    ponte._ouvir_fala("Ok Nucleo, toca música")
    ponte._ouvir_fala("Ok Nucleo, para a música")
    nos_musica = [n for n in app.automacao.grafo["nos"] if n["id"].startswith("voz-") and n["tipo"] == "acao" and n["config"].get("acao") == "musica"]
    assert len(nos_musica) == 1
    assert len(executadas) == 2 and all(c == {"acao": "musica", "comando": "tocar_pausar"} for c in executadas)
    ponte.shutdown()


def test_catalogo_de_funcoes_cobre_as_chaves_do_hub():
    from pestinha.automacao.funcoes import FUNCOES, descricao
    from pestinha.ui.web_bridge import HUB_CHAVES
    assert {"musica", "travessuras", "escuta_jorge", "letras_online", "ilha_midia"} <= set(FUNCOES)
    assert all(descricao(chave) for chave in FUNCOES)
    assert descricao("inexistente") == ""
    assert {"abrir_app", "fechar_app", "capturar_tela"} <= set(FUNCOES)
    assert HUB_CHAVES & {"travessuras", "escuta_jorge", "letras_online", "ilha_midia"} == {"travessuras", "escuta_jorge", "letras_online", "ilha_midia"}


def test_pedido_de_acao_que_nao_sabe_fazer_vira_registro_sem_conversa(tmp_path, monkeypatch):
    app, ponte, avisos, enviados = _conversa_com_stub(tmp_path, monkeypatch)
    ponte._modelos = []
    ponte._ouvir_fala("Ok Nucleo, envia o relatório para a Ana")
    assert enviados == []
    assert ponte._pedidos_nao_atendidos == ["envia o relatório para a Ana"]
    assert "Anotei" in avisos[-1]["texto"]
    ponte.shutdown()


def test_acoes_executadas_ficam_na_auditoria(tmp_path, monkeypatch):
    app, ponte, _avisos, _enviados = _conversa_com_stub(tmp_path, monkeypatch)
    ponte._ouvir_fala("Ok Nucleo, pausa a música")
    assert ponte._auditoria and ponte._auditoria[-1]["acao"] == "musica"
    ponte.shutdown()


def test_eco_da_propria_voz_nao_executa_na_janela_armada(tmp_path, monkeypatch):
    """A janela armada vinha antes do freio de eco: a fala do Núcleo, transcrita de
    volta pelo microfone, executava comandos e podia virar um ciclo sem fim."""
    app, ponte, avisos, enviados = _conversa_com_stub(tmp_path, monkeypatch)
    acoes = []
    monkeypatch.setattr(ponte, "_executar_comando_voz", lambda comando: acoes.append(comando))
    ponte._ouvir_fala("Ok Nucleo")               # arma a escuta e ele responde "Pode falar."
    ponte._voz_tocando = True                    # o áudio real ainda está saindo do PC
    ponte._ouvir_fala("pode falar")              # eco da própria fala: não é pedido seu
    assert acoes == [] and enviados == []
    ponte.shutdown()


def test_eco_apos_estimativa_zerada_nao_repergunta(tmp_path, monkeypatch):
    """A estimativa _falando_ate expira antes do áudio real acabar; sem a marca de
    reprodução, a resposta falada voltava como pergunta e a conversa se alimentava."""
    app, ponte, avisos, enviados = _conversa_com_stub(tmp_path, monkeypatch)
    ponte._ouvir_fala("Ok Nucleo, o que é um buraco negro?")
    ponte._voz_token("Uma região de gravidade extrema.")
    ponte._voz_fim()
    ponte._falando_ate = 0.0                     # a estimativa acabou…
    ponte._voz_tocando = True                    # …mas o alto-falante ainda toca a resposta
    ponte._ouvir_fala("Uma região de gravidade extrema")
    assert len(enviados) == 1
    ponte._voz_tocando = False
    ponte._eco_ate = 0.0
    ponte._ouvir_fala("e a Lua?")
    assert len(enviados) == 2
    ponte.shutdown()


def test_ok_nucleo_interrompe_durante_reproducao_real(tmp_path, monkeypatch):
    """Você pode cortar a fala no meio: 'Ok Núcleo' com o áudio tocando interrompe,
    mesmo quando a estimativa de fala já expirou."""
    app, ponte, avisos, enviados = _conversa_com_stub(tmp_path, monkeypatch)
    paradas = []
    monkeypatch.setattr(ponte, "parar_audio", lambda: paradas.append(True))
    ponte._falando_ate = 0.0
    ponte._voz_tocando = True
    ponte._ouvir_fala("Ok Nucleo, pausa a música")
    assert paradas and ponte._turno_voz is None
    ponte.shutdown()


def test_voz_atividade_marca_reproducao_e_cauda_de_eco(tmp_path):
    app, ponte, _ = _ponte_com_fluxo(tmp_path)
    ponte._voz_atividade("falando")
    assert ponte._voz_tocando is True
    ponte._voz_atividade("parada")
    assert ponte._voz_tocando is False and ponte._eco_ate > time.monotonic()
    ponte.shutdown()


def test_turno_de_voz_perdido_destrava_no_relogio(tmp_path):
    """Se a resposta se perde (sinal descartado, thread morta), o turno não pode ficar
    preso para sempre: o relógio de humor libera a ilha e avisa."""
    app, ponte, avisos = _ponte_com_fluxo(tmp_path)
    ponte._turno_voz = "pergunta que se perdeu"
    ponte._turno_voz_desde = time.monotonic() - 200
    ponte._emitir_modo_jorge()
    assert ponte._turno_voz is None
    ponte.shutdown()


def test_cancelar_chat_destrava_a_interface(tmp_path):
    """Cancelar invalidava a resposta remota sem emitir chat_fim: a ilha ficava
    'pensando' para sempre e a caixa de texto bloqueada."""
    app, ponte, _ = _ponte_com_fluxo(tmp_path)
    fins = []
    ponte.chat_fim.connect(lambda: fins.append(True))
    ponte.cancelar_chat()
    assert fins == [True]
    ponte.shutdown()
