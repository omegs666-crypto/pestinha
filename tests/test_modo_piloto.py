import json
import subprocess
import sys
import time
from pathlib import Path

import pytest

from pestinha.sense.comando_voz import eh_piloto_parar, pedido_modo_piloto
from tests.test_jorge_voz import _ponte_com_fluxo
from tests.test_web_island import FakeApp, _js, _qt


def test_frases_que_entram_e_saem_do_modo():
    for frase in ("modo piloto", "entrar em modo piloto", "Entra no modo piloto.", "ativa o modo piloto",
                  "liga o piloto", "entrar em modo pilo"):
        assert pedido_modo_piloto(frase) == "", frase
    assert pedido_modo_piloto("modo piloto, abre o Chrome") == "abre o Chrome"
    for frase in ("piloto, abre o chrome", "abre o modo escuro", "sair do modo piloto", "desliga o piloto"):
        assert pedido_modo_piloto(frase) is None, frase
    assert eh_piloto_parar("sair do modo piloto") and eh_piloto_parar("desliga o modo piloto")


def _no_modo(tmp_path, monkeypatch):
    app, ponte, avisos = _ponte_com_fluxo(tmp_path)
    app.perms["piloto"] = True
    mouse, esc, ordens = [(100, 100)], [False], []
    ponte._vigia.cursor = lambda: mouse[0]
    ponte._vigia.esc = lambda: esc[0]
    monkeypatch.setattr(ponte, "_iniciar_piloto", lambda objetivo: ordens.append(objetivo) or "ok")
    ponte._ouvir_fala("Ok Núcleo, entrar em modo piloto")
    ponte._falando_ate = 0.0
    return app, ponte, avisos, ordens, mouse, esc


def test_no_modo_a_ordem_vai_sem_ok_nucleo(tmp_path, monkeypatch):
    app, ponte, avisos, ordens, _, _ = _no_modo(tmp_path, monkeypatch)
    assert ponte._modo_piloto and "Cuidado" in avisos[-1]["texto"]
    ponte._ouvir_fala("abre a calculadora")
    ponte._falando_ate = 0.0
    ponte._ouvir_fala("sair do piloto")
    ponte._falando_ate = 0.0
    ponte._ouvir_fala("abre o bloco de notas")          # fora do modo: conversa solta não age
    assert ordens == ["abre a calculadora"] and not ponte._modo_piloto
    ponte.shutdown()


def test_mouse_esc_e_tempo_parado_encerram_o_modo(tmp_path, monkeypatch):
    app, ponte, avisos, _, mouse, esc = _no_modo(tmp_path, monkeypatch)
    ponte._vigiar_piloto()
    assert ponte._modo_piloto
    mouse[0] = (400, 100)
    ponte._vigiar_piloto()
    assert not ponte._modo_piloto and "mouse" in avisos[-1]["texto"]

    ponte._entrar_modo_piloto()
    for apertado in (True, False, True):
        esc[0] = apertado
        ponte._vigiar_piloto()
    assert not ponte._modo_piloto and "Esc" in avisos[-1]["texto"]

    ponte._entrar_modo_piloto()
    esc[0] = False
    ponte._modo_piloto_ate = time.monotonic() - 1
    ponte._vigiar_piloto()
    assert not ponte._modo_piloto
    ponte.shutdown()


def test_sem_permissao_nao_entra(tmp_path):
    app, ponte, avisos = _ponte_com_fluxo(tmp_path)
    ponte._ouvir_fala("Ok Núcleo, modo piloto")
    assert not ponte._modo_piloto and "Hub" in avisos[-1]["texto"]
    ponte.shutdown()


def test_piloto_digitado_nao_vai_para_o_devin(tmp_path, monkeypatch):
    app, ponte, _ = _ponte_com_fluxo(tmp_path)
    app.perms.update(piloto=True, provedor_llm="devin")
    ordens, ao_devin = [], []
    monkeypatch.setattr(ponte, "_iniciar_piloto", lambda o: ordens.append(o) or "ok")
    monkeypatch.setattr(ponte, "_enviar_chat_devin", lambda t, i=(): ao_devin.append(t))
    ponte.enviar_chat("", json.dumps([{"role": "user", "content": "piloto, abre a calculadora"}]))
    assert ordens == ["abre a calculadora"] and ao_devin == []
    ponte.shutdown()


def test_piloto_nao_toma_o_proprio_clique_por_usuario():
    from pestinha.automacao import piloto
    mouse = [(0, 0)]
    vigia = piloto.Vigia(cursor=lambda: mouse[0], esc=lambda: False)

    class Registro:
        def nomes(self): return []
        def obter(self, nome): return {"nivel": "livre"}

    def clicar(passo):
        assert agente.agindo
        mouse[0] = (500, 500)
        return "clicado"

    respostas = iter(['{"ferramenta": "tela_clicar", "args": {}}', '{"fim": "pronto"}'])
    agente = piloto.Piloto("x", Registro(), lambda: "tela", lambda m: next(respostas), executar=clicar, vigia=vigia)
    vigia.marcar()
    agente.run()
    assert not agente.agindo and vigia.retomou() is None


def test_ilha_mostra_o_selo_do_modo_piloto(tmp_path):
    from pestinha.ui import web_island
    _qt()
    app = FakeApp(tmp_path)
    app.perms["escuta_jorge"] = False
    ilha = web_island.WebIlha(app)
    ilha.show()
    _js(ilha, "1")
    ilha.ponte.modo_piloto.emit(True)
    for _ in range(20):
        if _js(ilha, "!!document.querySelector('.modo-piloto')"):
            break
        time.sleep(0.1)
    assert _js(ilha, "!!document.querySelector('.modo-piloto')")
    ilha.ponte.shutdown()


def test_o_modelo_recebe_o_nome_dos_argumentos(tmp_path):
    from pestinha.automacao import piloto
    from pestinha.automacao.ferramentas_agente import prompt_plano
    from pestinha.ui.web_bridge import construir_registro_completo
    app, ponte, _ = _ponte_com_fluxo(tmp_path)
    registro = construir_registro_completo(ponte, executor=lambda cfg: "ok", niveis={})
    for mensagens in (piloto.prompt_passo("x", "tela", [], registro), prompt_plano("x", registro)):
        linhas = mensagens[0]["content"].splitlines()
        assert "args: app" in next(l for l in linhas if l.startswith("- abrir_app"))
        assert "args: campo, texto" in next(l for l in linhas if l.startswith("- tela_digitar"))
    ponte.shutdown()


def test_sair_vale_mesmo_enquanto_ele_fala(tmp_path, monkeypatch):
    app, ponte, avisos, ordens, _, _ = _no_modo(tmp_path, monkeypatch)
    aviso = avisos[-1]["texto"].lower()
    assert "sair do piloto" not in aviso          # senão o eco do próprio aviso encerraria o modo
    ponte._voz_tocando = True
    ponte._ouvir_fala("abre a calculadora")       # ordem durante a fala continua ignorada (pode ser eco)
    ponte._ouvir_fala("sair do piloto")
    assert ordens == [] and not ponte._modo_piloto
    ponte.shutdown()


def test_aceita_o_passo_com_a_ferramenta_como_chave():
    from pestinha.automacao import piloto
    assert piloto.passo_do_modelo('{"tela_digitar": {"texto": "oi"}}') == \
        {"tipo": "passo", "ferramenta": "tela_digitar", "args": {"texto": "oi"}}
    assert piloto.passo_do_modelo('{"a": 1}') is None


def test_piloto_abre_programa_que_nao_esta_na_lista_do_hub(tmp_path, monkeypatch):
    from pestinha.automacao import pc
    app, ponte, _ = _ponte_com_fluxo(tmp_path)
    abertos = []
    monkeypatch.setattr(pc, "abrir", lambda nome: abertos.append(nome) or "Abrindo Bloco de notas.")
    assert ponte._executar_cfg_plano({"acao": "abrir_app", "app": "bloco de notas"}) == "Abrindo Bloco de notas."
    assert abertos == ["bloco de notas"]
    monkeypatch.setattr(pc, "abrir", lambda nome: None)
    assert "Não achei" in ponte._executar_cfg_plano({"acao": "abrir_app", "app": "xyz"})
    ponte.shutdown()


def test_contorno_segue_os_concavos_e_nao_ha_saudacao(tmp_path):
    from pestinha.ui import web_island
    _qt()
    app = FakeApp(tmp_path)
    app.perms["escuta_jorge"] = False
    ilha = web_island.WebIlha(app)
    ilha.show()
    _js(ilha, "1")
    estilo = ("(() => { const n = document.querySelector('.nucleo'); n.classList.add('topo', '{classe}');"
              " const s = p => getComputedStyle(n, p); const r = [s().boxShadow, s().outlineStyle,"
              " s('::before').backgroundImage, s('::after').backgroundImage, s('::after').content];"
              " n.classList.remove('{classe}'); return JSON.stringify(r); })()")
    for classe, cor in (("modo-piloto", "255, 77, 77"), ("ouvindo", "69, 230, 255")):
        sombra, contorno, esquerda, direita, conteudo = json.loads(_js(ilha, estilo.replace("{classe}", classe)))
        assert sombra == "none" and contorno == "none", classe
        assert cor in esquerda and cor in direita and conteudo == '""', classe
    time.sleep(1.5)
    _qt().processEvents()
    assert "Estou de olho" not in _js(ilha, "document.body.innerText")
    ilha.ponte.shutdown()


def test_piloto_prefere_o_modelo_rapido_e_cai_no_do_chat(tmp_path, monkeypatch):
    from pestinha.mind import glm, nvidia
    app, ponte, _ = _ponte_com_fluxo(tmp_path)
    app.perms.update(provedor_llm="nvidia", glm_api_key="k", nvidia_key="k")
    chamados = []
    monkeypatch.setattr(glm, "chat", lambda m, mdl, k: chamados.append("glm") or '{"fim": "ok"}')
    monkeypatch.setattr(nvidia, "chat", lambda m, mdl, k, **kw: chamados.append("nvidia") or '{"fim": "lento"}')
    assert ponte._chamar_llm([]) == '{"fim": "ok"}' and chamados == ["glm"]

    chamados.clear()
    monkeypatch.setattr(glm, "chat", lambda m, mdl, k: chamados.append("glm-vazio") or "")
    assert ponte._chamar_llm([]) == '{"fim": "lento"}'
    assert chamados == ["glm-vazio", "nvidia"]   # sem resposta do rápido, cai no do chat

    chamados.clear()
    app.perms["provedor_llm"] = "glm"             # GLM já é o do chat: uma chamada só, sem repetição
    monkeypatch.setattr(glm, "chat", lambda m, mdl, k: chamados.append("glm") or '{"fim": "ok"}')
    assert ponte._chamar_llm([]) == '{"fim": "ok"}' and chamados == ["glm"]
    ponte.shutdown()


def test_piloto_leitura_e_clique_nao_travam_a_interface(tmp_path, monkeypatch):
    """tela_* roda na thread do piloto (o FindAll travou a UI por 8 s); o resto continua na interface."""
    app, ponte, _ = _ponte_com_fluxo(tmp_path)
    direto, na_ui = [], []
    monkeypatch.setattr(ponte, "_executar_cfg_plano", lambda cfg: direto.append(cfg["acao"]) or "ok")
    monkeypatch.setattr(ponte, "_na_ui", lambda fn: na_ui.append("na_ui") or "ui")
    for acao in ("tela_ler", "tela_clicar", "tela_digitar", "tela_teclas", "tela_rolar", "tela_apontar"):
        ponte._executar_cfg_piloto({"acao": acao, "nome": "x"})
    assert direto == ["tela_ler", "tela_clicar", "tela_digitar", "tela_teclas", "tela_rolar", "tela_apontar"]
    assert na_ui == []
    ponte._executar_cfg_piloto({"acao": "telegram_enviar", "texto": "oi"})
    monkeypatch.setattr(app.automacao_apps, "_item", lambda n: {"app": n} if "hub" in n else None)
    ponte._executar_cfg_piloto({"acao": "abrir_app", "app": "app cadastrado no hub"})
    assert na_ui == ["na_ui"] and direto[-1] == "abrir_app"   # só o telegram volta: apps são Popen puro
    direto.clear(); na_ui.clear()
    ponte._executar_cfg_piloto({"acao": "abrir_app", "app": "notepad"})
    assert direto == ["abrir_app"] and na_ui == []    # busca no PC (Get-StartApps) também fora da UI
    ponte.shutdown()


def test_piloto_resposta_invalida_e_fim_sao_avisados(tmp_path, monkeypatch):
    """Sem isso o piloto morria em silêncio quando o modelo não devolvia um passo válido."""
    from pestinha.automacao import piloto as piloto_mod
    from PySide6.QtWidgets import QApplication
    app, ponte, _ = _ponte_com_fluxo(tmp_path)
    app.perms["piloto"] = True
    avisos, falas, chat = [], [], []
    monkeypatch.setattr(ponte, "_chamar_llm", lambda m: "não é json")
    monkeypatch.setattr(ponte, "_aviso_jorge", lambda texto, **kw: (avisos.append(texto),
                                                                    falas.append(kw.get("falar", True))) or texto)
    ponte.chat_voz.connect(lambda s: chat.append(json.loads(s).get("texto", "")))
    ponte._piloto_observar = lambda: "tela"           # _iniciar_piloto usa esta como observar
    ponte._iniciar_piloto("teste")
    fim = time.monotonic() + 10
    while ponte._piloto is not None and time.monotonic() < fim:
        QApplication.processEvents()
    assert any("passo válido" in c for c in chat)                             # a tentativa inválida aparece no chat
    assert "não devolveu passos válidos" in avisos[-1] and falas[-1]          # e o fim é falado
    ponte.shutdown()


def test_abrir_app_ingles_cai_no_caminho_do_windows(tmp_path, monkeypatch):
    """'notepad' não está no catálogo em pt-BR, mas o Windows resolve o exe pelo nome."""
    import importlib
    from pestinha.automacao import pc
    importlib.reload(pc)                    # o conftest troca pc.abrir por um stub; o teste quer o real
    monkeypatch.setattr(pc, "catalogo", lambda: [])
    abertos = []
    monkeypatch.setattr(pc, "_iniciar", lambda alvo: abertos.append(alvo))
    assert "notepad" in pc.abrir("notepad").lower()
    assert abertos and "notepad" in abertos[0].lower()
    assert "Não achei" in pc.abrir("programa-que-nao-existe-xyz")
    assert abertos == [abertos[0]]                  # só abriu uma vez


def test_atalho_em_ingles_nunca_abre_comando_do_sistema():
    """logoff.exe sem argumentos encerra a sessão: só programas inofensivos passam pelo atalho."""
    from pestinha.automacao import pc
    for perigoso in ("logoff", "tsdiscon", "shutdown", "diskpart", "format", "regedit", "cmd", "powershell"):
        assert pc._exe_do_windows(perigoso) is None, perigoso
    assert pc._exe_do_windows("notepad") and pc._exe_do_windows("calc")


def test_piloto_sem_chave_de_nuvem_ainda_usa_o_modelo_local(tmp_path, monkeypatch):
    app, ponte, _ = _ponte_com_fluxo(tmp_path)
    app.perms.update(provedor_llm="devin", glm_api_key="")
    pedidos = []
    monkeypatch.setattr(ponte, "_llm_um",
                        lambda p, m: pedidos.append(p) or ('{"fim": "local"}' if p == "ollama" else None))
    assert ponte._chamar_llm([]) == '{"fim": "local"}' and pedidos[-1] == "ollama"
    ponte.shutdown()


def test_piloto_nao_toma_o_resumo_falado_como_nova_ordem(tmp_path, monkeypatch):
    """A transcrição chega depois do áudio e pode vir torta: na cauda de eco não vira ordem."""
    app, ponte, _ = _ponte_com_fluxo(tmp_path)
    ordens = []
    monkeypatch.setattr(ponte, "_vozid_porta", lambda: True)
    monkeypatch.setattr(ponte, "_ordem_piloto", lambda t: ordens.append(t))
    ponte._modo_piloto = True
    ponte._ultimo_aviso_txt = "Abri o bloco de notas e escrevi oi."
    ponte._eco_ate = time.monotonic() + 5
    ponte._ouvir_fala("abrir um bloco de nota e escreveu oi")
    ponte._ouvir_fala("para")
    assert ordens == ["para"]                        # parar continua valendo
    ponte._eco_ate = 0.0
    ponte._ouvir_fala("abre a calculadora")
    assert ordens == ["para", "abre a calculadora"]
    ponte.shutdown()


@pytest.mark.skipif(sys.platform != "win32", reason="UI Automation é do Windows")
def test_leitura_de_tela_funciona_numa_thread_nova():
    """A thread do piloto não tem COM inicializado; processo limpo, senão outro teste mascara a falha."""
    codigo = """
import threading, pythoncom; pythoncom.OleInitialize()
import comtypes, win32gui
from pestinha.sense import tela
hwnd = win32gui.FindWindow("Shell_TrayWnd", None)
def medir():
    print(len(tela.ler_janela(hwnd)), tela._achar_elemento(tela._uia(), hwnd, list(tela.TIPOS_INTERATIVOS), "zzz"))
t = threading.Thread(target=medir); t.start(); t.join(30)
"""
    saida = subprocess.run([sys.executable, "-c", codigo], capture_output=True, text=True, timeout=90,
                           cwd=Path(__file__).resolve().parents[1])
    assert saida.stdout.split() and int(saida.stdout.split()[0]) > 0, saida.stderr[-400:]
