"""Regressões da varredura de 2026-12-26 nos lançamentos do dia."""

import io
import json
import os
import threading
import time

from PySide6.QtWidgets import QApplication

from pestinha.automacao.ferramentas_agente import PARADA, liberar_agente
from tests.test_jorge_voz import _ponte_com_fluxo
from tests.test_canais import _CanalFalso, _canal, _update


def _girar(condicao, segundos=5):
    fim = time.monotonic() + segundos
    while not condicao() and time.monotonic() < fim:
        QApplication.processEvents()
        time.sleep(0.01)
    return condicao()


# ---------- Telegram ----------

def test_telegram_sem_lista_nao_obedece_estranho_e_informa_o_id():
    canal, recebidas = _canal(fila_get=[{"ok": True, "result": [_update(1, 8, "desliga o pc")]}])
    canal._uma_rodada(0)
    assert recebidas == []
    assert "8" in canal._sessao.posts[-1][1]["text"]


def test_telegram_falha_de_rede_espera_antes_de_tentar_de_novo():
    canal, _ = _canal(chats="7")

    def cair(*a, **k):
        raise OSError("sem rede")

    esperas = []
    canal._sessao.get = cair
    canal._parar.wait = esperas.append
    assert canal._uma_rodada(5) == 5
    assert esperas


def test_telegram_parado_nao_processa_resposta_atrasada():
    canal, recebidas = _canal(chats="7", fila_get=[{"ok": True, "result": [_update(1, 7, "oi")]}])
    canal._parar.set()
    canal._uma_rodada(0)
    assert recebidas == []


# ---------- WhatsApp ----------

def test_whatsapp_le_a_ponte_em_utf8():
    from pestinha.sense.whatsapp_canal import WhatsAppCanal
    visto = {}

    def spawn(cmd, **kw):
        visto.update(kw)
        return type("P", (), {"stdin": io.StringIO(), "stdout": iter(())})()

    c = WhatsAppCanal(pasta="x", _spawn=spawn)
    c._preparar_bridge = lambda: "bridge.js"
    c.iniciar()
    c._leitor.join(3)
    assert visto.get("encoding") == "utf-8"


def test_whatsapp_preparo_lento_ou_quebrado_nao_trava_nem_derruba():
    from pestinha.sense.whatsapp_canal import WhatsAppCanal
    erros, solto = [], threading.Event()

    def preparar():
        solto.wait(3)
        raise OSError("npm falhou")

    c = WhatsAppCanal(pasta="x", ao_erro=erros.append)
    c._preparar_bridge = preparar
    antes = time.monotonic()
    c.iniciar()
    assert time.monotonic() - antes < 1
    solto.set()
    c._leitor.join(3)
    assert erros


def test_whatsapp_recompila_quando_a_fonte_mudou(tmp_path, monkeypatch):
    from pestinha.sense import whatsapp_canal as wc
    (tmp_path / "node_modules").mkdir()
    (tmp_path / "dist").mkdir()
    js = tmp_path / "dist" / "bridge.js"
    js.write_text("velho")
    os.utime(js, (1, 1))
    rodados = []
    monkeypatch.setattr(wc.shutil, "which", lambda n: n)
    monkeypatch.setattr(wc.subprocess, "run", lambda cmd, **kw: rodados.append(cmd))
    wc.WhatsAppCanal(pasta=tmp_path)._preparar_bridge()
    assert any("build" in cmd for cmd in rodados)


# ---------- canais na ponte ----------

def _remota(tmp_path):
    app, ponte, avisos = _ponte_com_fluxo(tmp_path)
    ponte._canais["telegram"] = _CanalFalso()
    return app, ponte, avisos


def test_remoto_com_ollama_escolhe_um_modelo(tmp_path):
    app, ponte, _ = _remota(tmp_path)
    app.perms["provedor_llm"] = "ollama"
    ponte._modelos = ["modelo-falso"]
    usados = []
    ponte._ollama.chat_stream_async = lambda m, msgs: usados.append(m)
    ponte._canal_mensagem("telegram", "Ana", "7", "me conta uma piada rápida e boa demais")
    assert usados == ["modelo-falso"]
    ponte.shutdown()


def test_fala_local_nao_vaza_para_o_canal(tmp_path):
    app, ponte, _ = _remota(tmp_path)
    ponte._canal_mensagem("telegram", "Ana", "7", "que horas são")
    canal = ponte._canais["telegram"]
    _girar(lambda: canal.enviadas)
    total = len(canal.enviadas)
    ponte._voz_para_automacao("Ok Nucleo, que horas são")
    time.sleep(0.3)
    assert len(canal.enviadas) == total
    ponte.shutdown()


# ---------- Piloto ----------

def test_piloto_parado_enquanto_o_modelo_pensa_nao_executa():
    from pestinha.automacao.piloto import Piloto
    liberar_agente()
    executados = []

    def perguntar(_msgs):
        p.parar()
        return '{"ferramenta": "x", "args": {}}'

    p = Piloto("obj", type("R", (), {"nomes": lambda s: []})(), observar=lambda: "", perguntar=perguntar,
               executar=executados.append)
    p.run()
    assert executados == []


def test_piloto_antigo_nao_apaga_o_novo(tmp_path):
    app, ponte, _ = _ponte_com_fluxo(tmp_path)
    app.perms["piloto"] = True
    soltar = threading.Event()
    ponte._chamar_llm = lambda m: (soltar.wait(5), '{"fim": "x"}')[1]
    ponte._piloto_observar = lambda: "tela"
    ponte._iniciar_piloto("primeiro")
    antigo = ponte._piloto
    ponte._piloto_parar()
    ponte._chamar_llm = lambda m: (time.sleep(1.5), '{"fim": "y"}')[1]
    ponte._iniciar_piloto("segundo")
    novo = ponte._piloto
    soltar.set()
    _girar(lambda: not antigo.is_alive())
    _girar(lambda: False, 0.2)
    assert ponte._piloto is novo
    _girar(lambda: not novo.is_alive())
    ponte.shutdown()


def test_piloto_executa_ferramentas_na_thread_certa(tmp_path):
    """Ferramenta sem Qt (hora) roda na thread do piloto; a que toca Qt (abrir_aba) volta à interface."""
    app, ponte, _ = _ponte_com_fluxo(tmp_path)
    app.perms["piloto"] = True
    respostas = iter(['{"ferramenta": "hora_agora", "args": {}}',
                      '{"ferramenta": "abrir_aba", "args": {"aba": "notas"}}', '{"fim": "ok"}'])
    ponte._chamar_llm = lambda m: next(respostas, '{"fim": "ok"}')
    ponte._piloto_observar = lambda: "tela"
    threads, original = [], ponte._executar_cfg_plano
    ponte._executar_cfg_plano = lambda cfg: (threads.append((cfg["acao"], threading.current_thread())),
                                           original(cfg))[1]
    ponte._iniciar_piloto("diz as horas e abre notas")
    assert _girar(lambda: ponte._piloto is None)
    por_acao = dict(threads)
    assert por_acao["hora"] is not threading.main_thread()
    assert por_acao["abrir_aba"] is threading.main_thread()
    ponte.shutdown()


def test_piloto_remoto_entrega_o_resultado_uma_vez_mesmo_demorando(tmp_path):
    app, ponte, _ = _remota(tmp_path)
    app.perms["piloto"] = True
    soltar = threading.Event()
    ponte._chamar_llm = lambda m: (soltar.wait(5), '{"fim": "tudo pronto"}')[1]
    ponte._piloto_observar = lambda: "tela"
    ponte._canal_mensagem("telegram", "Ana", "7", "piloto, arruma a mesa")
    ponte._remoto["ate"] = 0            # passou a janela de 120 s
    soltar.set()
    canal = ponte._canais["telegram"]
    assert _girar(lambda: any("tudo pronto" in t for _a, t in canal.enviadas))
    _girar(lambda: False, 0.2)
    assert sum("tudo pronto" in t for _a, t in canal.enviadas) == 1
    ponte.shutdown()


def test_objetivo_do_piloto_preserva_acentos_e_maiusculas():
    from pestinha.sense.comando_voz import objetivo_piloto
    assert objetivo_piloto("Piloto, escreve Olá João") == "escreve Olá João"
    assert objetivo_piloto("modo piloto abre www.site.com") == "abre www.site.com"


def test_chat_digitado_aciona_piloto_e_voice_id(tmp_path):
    app, ponte, _ = _ponte_com_fluxo(tmp_path)
    pedidos = []
    ponte._iniciar_piloto = lambda o: pedidos.append(o) or "assumindo"
    ponte._ollama.chat_stream_async = lambda *a: pedidos.append("modelo")
    ponte.enviar_chat("m", json.dumps([{"role": "user", "content": "piloto, abre o bloco de notas"}]))
    assert pedidos == ["abre o bloco de notas"]
    ponte.enviar_chat("m", json.dumps([{"role": "user", "content": "aprende minha voz"}]))
    assert ponte._vozid_capturando == []
    ponte.shutdown()


def test_esc_esc_nao_trava_os_planos_seguintes(tmp_path):
    app, ponte, _ = _ponte_com_fluxo(tmp_path)
    ponte.parar_agente()
    assert PARADA.is_set()
    ponte._pedir_plano("clica em salvar")
    assert not PARADA.is_set()
    ponte.shutdown()


# ---------- tela ----------

def test_combo_proibido_em_outra_ordem_continua_proibido():
    from pestinha.sense import tela
    apertos = []
    for seq in ("f4+alt", "l+win", "delete+shift", "delete+alt+ctrl"):
        assert not tela.teclas(seq, _pressionar=lambda *a: apertos.append(a)), seq
    assert apertos == []


def test_apontar_elemento_sem_area_nao_clica_no_canto(monkeypatch):
    from pestinha.sense import tela
    ret = type("R", (), {"left": 0, "right": 0, "top": 0, "bottom": 0})()
    elemento = type("E", (), {"CurrentBoundingRectangle": ret})()
    monkeypatch.setattr(tela, "_uia", lambda: None)
    monkeypatch.setattr(tela, "_achar_elemento", lambda *a: elemento)
    monkeypatch.setattr(tela.sys, "platform", "win32")
    cliques = []
    assert not tela.apontar(1, "Salvar", _mouse=lambda *a: cliques.append(a))
    assert cliques == []


# ---------- segredos, tradutor, fechar app, Hub ----------

def test_codigo_comum_nao_e_tratado_como_segredo():
    from pestinha.mind import segredos
    codigo = "nome = input()\ntotal_geral=soma(a, b)"
    assert segredos.limpar(codigo) == codigo


def test_traduzir_texto_longo_em_partes():
    from urllib.parse import parse_qs, urlsplit
    from pestinha.automacao import apis_externas
    tamanhos = []

    def buscar(url, timeout=0):
        q = parse_qs(urlsplit(url).query)["q"][0]
        tamanhos.append(len(q.encode("utf-8")))
        return json.dumps({"responseData": {"translatedText": q.upper()}})

    texto = "Este é um parágrafo comprido. " * 60
    saida = apis_externas.traduzir(texto, "en", _buscar=buscar)
    assert max(tamanhos) <= 500 and len(tamanhos) > 1
    assert saida.split() == texto.upper().split()


def test_fechar_por_nome_nao_derruba_quem_so_contem_o_texto(tmp_path, monkeypatch):
    import psutil
    app, ponte, _ = _ponte_com_fluxo(tmp_path)
    mortos = []

    class P:
        def __init__(self, pid, nome):
            self.pid, self.info = pid, {"name": nome}

        def terminate(self):
            mortos.append(self.info["name"])

    monkeypatch.setattr(psutil, "process_iter",
                        lambda attrs: [P(1, "chrome.exe"), P(2, "explorer.exe"), P(3, "Spotify.exe")])
    ponte._tarefa_agente({"nome": "r"})
    ponte._tarefa_agente({"nome": "explorer"})
    assert mortos == []
    ponte._tarefa_agente({"nome": "spotify"})
    assert mortos == ["Spotify.exe"]
    ponte.shutdown()


def test_hub_piloto_e_vozid_mostram_a_permissao_salva():
    from pathlib import Path
    js = (Path(__file__).parents[1] / "pestinha/ui/web/hub.js").read_text(encoding="utf-8")
    for chave in ("piloto", "vozid"):
        linha = next(l for l in js.splitlines() if f"chave: '{chave}'" in l)
        assert f"ligado: e => !!e.{chave} }}" in linha or f"ligado: e => !!e.{chave}," in linha, linha
