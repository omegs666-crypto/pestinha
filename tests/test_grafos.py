import json
import subprocess
from pathlib import Path

import pytest

from pestinha.automacao import apps as apps_mod
from pestinha.automacao import midia
from pestinha.automacao.apps import Apps
from pestinha.automacao.catalogo import EXEMPLO, criar_automacao
from pestinha.grafos import persona as persona_mod
from pestinha.grafos.motor import MAX_EXECUCOES, MAX_PASSOS, Motor, normalizar
from pestinha.grafos.persona import MODELOS, criar_persona, migrar_reacoes


def no(ident, tipo, config=None, **extra):
    return {"id": ident, "tipo": tipo, "x": 0, "y": 0, "config": config or {}, **extra}


def aresta(origem, porta, destino):
    return {"id": f"{origem}-{porta}-{destino}", "origem": origem, "porta": porta, "destino": destino}


class Fila:
    """Agendador de teste: guarda as esperas e roda quando mandamos."""

    def __init__(self):
        self.pendentes = []

    def __call__(self, ms, fn):
        self.pendentes.append((ms, fn))

    def rodar(self):
        while self.pendentes:
            _, fn = self.pendentes.pop(0)
            fn()


def motor_persona(tmp_path, grafo, executar=None, fila=None):
    fila = fila or Fila()
    acoes = []
    m = criar_persona(tmp_path / "persona.json", tmp_path / "sem-antigo.json",
                      executar or (lambda cfg, ctx: acoes.append(cfg["acao"])), fila,
                      lambda evento="manual", texto="": {"evento": evento, "texto": texto, "emocao": "contente"})
    m.definir(grafo)
    m.grafo["ativo"] = True
    return m, acoes, fila


def grafo_reacao(espera=10):
    return {"ativo": True, "nos": [
        no("g", "gatilho", {"evento": "cutucada", "filtro": ""}),
        no("w", "esperar_reacao", {"segundos": espera}),
        no("sim_a", "acao", {"acao": "falar", "texto": "sim", "tom": "calmo"}),
        no("nao_a", "acao", {"acao": "falar", "texto": "nao", "tom": "calmo"}),
    ], "arestas": [aresta("g", "saida", "w"), aresta("w", "sim", "sim_a"), aresta("w", "nao", "nao_a")]}


def test_normalizar_descarta_tipos_portas_e_campos_fora_da_lista(tmp_path):
    m, _, _ = motor_persona(tmp_path, {})
    fluxo = normalizar({
        "ativo": True,
        "nos": [no("g", "gatilho", {"evento": "os.system"}), no("a", "acao", {"acao": "executar", "texto": "x"}),
                no("ruim", ["exec"]), no("f", "fim")],
        "arestas": [aresta("g", "saida", "a"), aresta("a", "saida", "f"), aresta("a", "saida", "gatilho-x"),
                    {"id": "x", "origem": "f", "porta": "saida", "destino": "a"}],
    }, m.spec)
    tipos = [n["tipo"] for n in fluxo["nos"]]
    assert tipos == ["gatilho", "acao", "fim"]
    assert fluxo["nos"][0]["config"]["evento"] == "manual"
    assert fluxo["nos"][1]["config"]["acao"] == "falar"
    assert [a["id"] for a in fluxo["arestas"]] == ["g-saida-a", "a-saida-f"]


def test_numeros_invalidos_viram_padrao_e_limites_sao_respeitados(tmp_path):
    m, _, _ = motor_persona(tmp_path, {})
    fluxo = normalizar({"nos": [no("w", "esperar_reacao", {"segundos": float("nan")}),
                                no("e", "acao", {"acao": "emocao", "emocao": "bravo", "segundos": 999})]}, m.spec)
    assert fluxo["nos"][0]["config"]["segundos"] == 3.0
    assert fluxo["nos"][1]["config"]["segundos"] == 10.0


def test_condicao_escolhe_sim_ou_nao_pelo_contexto(tmp_path):
    grafo = {"ativo": True, "nos": [
        no("g", "gatilho", {"evento": "manual"}),
        no("c", "condicao", {"campo": "emocao", "operador": "igual", "valor": "bravo"}),
        no("s", "acao", {"acao": "carinho"}), no("n", "acao", {"acao": "emocao", "emocao": "triste", "segundos": 2}),
    ], "arestas": [aresta("g", "saida", "c"), aresta("c", "sim", "s"), aresta("c", "nao", "n")]}
    m, acoes, _ = motor_persona(tmp_path, grafo)
    assert m.disparar("manual", {"emocao": "contente", "evento": "manual"})
    assert acoes == ["emocao"]
    m.disparar("manual", {"emocao": "BRAVO", "evento": "manual"})
    assert acoes == ["emocao", "carinho"]


def test_espera_reacao_vira_sim_quando_voce_reage(tmp_path):
    m, acoes, fila = motor_persona(tmp_path, grafo_reacao())
    assert m.disparar("cutucada")
    assert m.reagiu("cutucada") == 1
    fila.rodar()
    assert acoes == ["falar"]
    assert m._ativas == 0


def test_espera_reacao_vira_nao_quando_o_tempo_acaba(tmp_path):
    textos = []
    m, _, fila = motor_persona(tmp_path, grafo_reacao(), executar=lambda cfg, ctx: textos.append(cfg["texto"]))
    m.disparar("cutucada")
    fila.rodar()
    assert textos == ["nao"]
    assert m._ativas == 0


def test_reacao_so_resolve_eventos_de_reacao(tmp_path):
    m, _, _ = motor_persona(tmp_path, grafo_reacao())
    m.disparar("cutucada")
    assert m.reagiu("bravo") == 0
    assert m._esperas


def test_disparos_respeitam_limite_de_execucoes_simultaneas(tmp_path):
    m, _, _ = motor_persona(tmp_path, grafo_reacao())
    for _ in range(MAX_EXECUCOES):
        assert m.disparar("cutucada")
    assert m.disparar("cutucada") is False


def test_ciclo_no_grafo_para_no_limite_de_passos(tmp_path):
    acoes = []
    grafo = {"ativo": True, "nos": [no("g", "gatilho", {"evento": "manual"}), no("a", "acao", {"acao": "carinho"})],
             "arestas": [aresta("g", "saida", "a"), aresta("a", "saida", "a")]}
    m, _, _ = motor_persona(tmp_path, grafo, executar=lambda cfg, ctx: acoes.append(1))
    assert m.disparar("manual")
    assert len(acoes) <= MAX_PASSOS
    assert m._ativas == 0


def test_erro_em_acao_nao_derruba_o_fluxo(tmp_path):
    def quebra(cfg, ctx):
        raise RuntimeError("falhou")
    m, _, _ = motor_persona(tmp_path, grafo_reacao(), executar=quebra)
    m.disparar("cutucada")
    m.reagiu("cutucada")
    assert m._ativas == 0


def test_desativado_so_roda_no_teste_explicito(tmp_path):
    m, acoes, _ = motor_persona(tmp_path, grafo_reacao())
    m.grafo["ativo"] = False
    assert m.disparar("cutucada") is False
    assert m.disparar("cutucada", forcar=True) is True


def test_definir_salva_e_recarrega(tmp_path):
    caminho = tmp_path / "persona.json"
    m = Motor(caminho, persona_mod.especificacao(), lambda: {}, lambda c, x: None, lambda ms, fn: None, lambda e: {})
    m.definir({"ativo": True, "ia": False, "nos": [no("g", "gatilho", {"evento": "bravo"})], "arestas": []}, salvar=True)
    outro = Motor(caminho, persona_mod.especificacao(), lambda: {}, lambda c, x: None, lambda ms, fn: None, lambda e: {})
    outro.carregar()
    assert outro.grafo["ativo"] and outro.grafo["ia"] is False
    assert outro.grafo["nos"][0]["config"]["evento"] == "bravo"


def test_exportar_inclui_catalogo_para_o_editor(tmp_path):
    m, _, _ = motor_persona(tmp_path, {})
    dados = m.exportar()
    assert {"tipos", "gatilhos", "acoes", "modelos", "reacoes"} <= set(dados["catalogo"])
    assert "esperar_reacao" in [t["id"] for t in dados["catalogo"]["tipos"]]


def test_migracao_converte_regras_antigas_e_mantem_o_arquivo(tmp_path):
    antigo = tmp_path / "reacoes.json"
    antigo.write_text(json.dumps({"ia": False, "regras": [{
        "id": "bravo x", "gatilho": "bravo", "ativa": True, "texto": "ei!", "tom": "alerta", "voz": True, "espera": 12,
        "sim": {"texto": "ok", "acao": "carinho"}, "nao": {"texto": "hmph", "acao": "falar_voz"}}]}), encoding="utf-8")
    antes = antigo.read_text(encoding="utf-8")
    grafo = migrar_reacoes(antigo)
    assert grafo["ia"] is False and grafo["ativo"] is True
    tipos = [n["tipo"] for n in grafo["nos"]]
    assert tipos.count("esperar_reacao") == 1 and "gatilho" in tipos
    espera = next(n for n in grafo["nos"] if n["tipo"] == "esperar_reacao")
    assert espera["config"]["segundos"] == 12
    assert antigo.read_text(encoding="utf-8") == antes
    m = Motor(tmp_path / "p.json", persona_mod.especificacao(), lambda: grafo, lambda c, x: None,
              lambda ms, fn: None, lambda e: {})
    m.carregar()
    assert [n["tipo"] for n in m.grafo["nos"]] == [n["tipo"] for n in grafo["nos"]]
    assert len(m.grafo["arestas"]) == len(grafo["arestas"])


def test_migracao_sem_arquivo_usa_o_padrao_do_app(tmp_path):
    grafo = migrar_reacoes(tmp_path / "nada.json")
    gatilhos = {n["config"]["evento"] for n in grafo["nos"] if n["tipo"] == "gatilho"}
    assert {"preso", "bravo"} <= gatilhos


@pytest.mark.parametrize("modelo", MODELOS, ids=lambda m: m["id"])
def test_modelos_da_persona_sao_validos(tmp_path, modelo):
    spec = persona_mod.especificacao()
    refs = {n["ref"] for n in modelo["nos"]}
    nos = [{"id": r, "tipo": n["tipo"], "x": n["x"], "y": n["y"], "config": n["config"]}
           for r, n in ((n["ref"], n) for n in modelo["nos"])]
    arestas = [aresta(o, p, d) for o, p, d in modelo["arestas"]]
    limpo = normalizar({"ativo": True, "nos": nos, "arestas": arestas}, spec)
    assert len(limpo["nos"]) == len(modelo["nos"])
    assert len(limpo["arestas"]) == len(modelo["arestas"])
    assert all(a["origem"] in refs and a["destino"] in refs for a in arestas)


def test_exemplo_de_automacoes_e_valido_e_comeca_desligado(tmp_path):
    m = criar_automacao(tmp_path / "a.json", lambda c, x: None, lambda ms, fn: None, lambda e, t="": {})
    m.definir(EXEMPLO, salvar=True)
    assert m.grafo["ativo"] is False
    assert len(m.grafo["nos"]) == len(EXEMPLO["nos"]) and len(m.grafo["arestas"]) == len(EXEMPLO["arestas"])
    eventos = {n["config"]["evento"] for n in m.grafo["nos"] if n["tipo"] == "gatilho"}
    assert eventos <= set(m.spec.gatilhos)
    assert not {"email", "mensagem"} & set(m.spec.gatilhos)


@pytest.mark.parametrize("evento_antigo", ["email", "mensagem"])
def test_gatilho_de_integracao_removida_vira_teste_manual(evento_antigo, tmp_path):
    m = criar_automacao(tmp_path / "a.json", lambda c, x: None, lambda ms, fn: None, lambda e, t="": {})
    fluxo = normalizar({"nos": [no("g", "gatilho", {"evento": evento_antigo})]}, m.spec)
    assert fluxo["nos"][0]["config"]["evento"] == "manual"


def test_automacao_filtra_voz_pelo_texto_falado(tmp_path):
    acoes = []
    m = criar_automacao(tmp_path / "a.json", lambda cfg, ctx: acoes.append(cfg["acao"]), lambda ms, fn: fn(),
                        lambda e, t="": {})
    m.definir(EXEMPLO, salvar=True)
    m.grafo["ativo"] = True
    m.disparar("voz", {"evento": "voz", "texto": "Por favor, tocar música agora", "hora": "09:00"})
    m.disparar("voz", {"evento": "voz", "texto": "bom dia", "hora": "09:00"})
    assert acoes == ["musica"]


def test_automacao_teste_manual_urgente_fala_em_voz(tmp_path):
    acoes = []
    m = criar_automacao(tmp_path / "a.json", lambda cfg, ctx: acoes.append(cfg["acao"]), lambda ms, fn: fn(),
                        lambda e, t="": {})
    m.definir(EXEMPLO, salvar=True)
    m.grafo["ativo"] = True
    m.disparar("manual", {"evento": "manual", "texto": "Teste URGENTE", "hora": "09:00"})
    m.disparar("manual", {"evento": "manual", "texto": "teste comum", "hora": "09:00"})
    assert acoes == ["falar_voz"]


def test_midia_so_aceita_comandos_da_lista(monkeypatch):
    chamadas = []
    monkeypatch.setattr(midia.sys, "platform", "win32")
    monkeypatch.setattr(midia.ctypes, "windll", type("W", (), {"user32": type("U", (), {
        "keybd_event": staticmethod(lambda *a: chamadas.append(a))})})(), raising=False)
    assert midia.executar("tocar_pausar") is True
    assert midia.executar("apagar_tudo") is False
    assert len(chamadas) == 2


def test_apps_valida_caminho_e_nao_aceita_comando_arbitrario(tmp_path):
    apps = Apps(tmp_path / "apps.json")
    apps.definir({"apps": [
        {"id": "spot", "nome": "Spotify", "caminho": r"C:\Program Files\Spotify\Spotify.exe"},
        {"id": "ruim", "nome": "x", "caminho": "cmd.exe /c del"},
        {"id": "curinga", "nome": "y", "caminho": r"C:\a\*.exe"},
        {"id": "spot", "nome": "duplicado", "caminho": r"C:\b\b.exe"},
        {"id": "../x", "nome": "z", "caminho": r"C:\c\c.exe"},
    ]})
    assert [a["id"] for a in apps.itens] == ["spot"]
    assert apps.abrir("nao-existe") is False


def test_apps_abrir_e_fechar_usam_lista_sem_shell(tmp_path, monkeypatch):
    exe = tmp_path / "Tocador.exe"
    exe.write_bytes(b"")
    apps = Apps(tmp_path / "apps.json")
    apps.definir({"apps": [{"id": "toca", "nome": "Tocador", "caminho": str(exe)}]})
    abertos, rodados = [], []
    monkeypatch.setattr(apps_mod.subprocess, "Popen", lambda args, **kw: abertos.append((args, kw)))
    monkeypatch.setattr(apps_mod.subprocess, "run", lambda args, **kw: rodados.append(args) or None)
    assert apps.abrir("toca") is True
    assert abertos[0][0] == [str(exe)] and "shell" not in abertos[0][1]
    assert apps.fechar("toca") is True
    assert rodados == [["taskkill", "/IM", "Tocador.exe"]]
    assert apps.fechar("outro") is False


def test_apps_salva_e_recarrega(tmp_path):
    caminho = tmp_path / "apps.json"
    a = Apps(caminho)
    a.definir({"apps": [{"id": "x1", "nome": "Bloco", "caminho": r"C:\n\bloco.exe"}]}, salvar=True)
    b = Apps(caminho)
    b.carregar()
    assert b.exportar() == {"apps": [{"id": "x1", "nome": "Bloco", "caminho": r"C:\n\bloco.exe"}]}
