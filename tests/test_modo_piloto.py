import json
import time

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
