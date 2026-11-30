from pestinha.mind.fluxo_grafo import FluxoGrafo, MAX_PASSOS, normalizar_grafo


def node(ident, tipo, x=0, y=0, config=None):
    return {"id": ident, "tipo": tipo, "x": x, "y": y, "config": config or {}}


def test_normalizar_grafo_restringe_tipos_parametros_e_arestas():
    dados = {
        "versao": 1,
        "ativo": True,
        "nos": [
            node("inicio", "gatilho", config={"evento": "manual"}),
            node("cond", "condicao", config={"campo": [], "operador": "igual", "valor": "sim"}),
            node("acao", "acao", config={"acao": "os.system", "texto": "x"}),
            node("ruim", ["exec"], config={}),
        ],
        "arestas": [
            {"id": "e1", "origem": "inicio", "porta": "saida", "destino": "cond"},
            {"id": "e2", "origem": "cond", "porta": "sim", "destino": "acao"},
            {"id": "e3", "origem": "cond", "porta": "exec", "destino": "acao"},
            {"id": "e4", "origem": "acao", "porta": "saida", "destino": "missing"},
        ],
    }
    fluxo = normalizar_grafo(dados)
    assert fluxo["ativo"] is True
    assert [n["tipo"] for n in fluxo["nos"]] == ["gatilho", "condicao", "acao"]
    assert fluxo["nos"][1]["config"]["campo"] == "evento"
    assert fluxo["nos"][2]["config"]["acao"] == "falar"
    assert [a["id"] for a in fluxo["arestas"]] == ["e1", "e2"]
    com_nan = normalizar_grafo({
        "nos": [node("nan", "condicao", config={"campo": "energia", "operador": "maior", "valor": float("nan")})],
    })
    assert com_nan["nos"][0]["config"]["valor"] == ""


def test_grafo_rota_condicao_por_saida_e_agenda_espera():
    eventos = []
    acoes = []
    agendados = []
    graph = {
        "versao": 1, "ativo": True, "configurado": True,
        "nos": [
            node("t", "gatilho", config={"evento": "manual"}),
            node("c", "condicao", config={"campo": "energia", "operador": "maior", "valor": 50}),
            node("s", "acao", config={"acao": "falar", "texto": "alta energia"}),
            node("w", "espera", config={"segundos": 2}),
            node("f", "acao", config={"acao": "falar_voz", "texto": "recarregar"}),
        ],
        "arestas": [
            {"id": "a", "origem": "t", "porta": "saida", "destino": "c"},
            {"id": "b", "origem": "c", "porta": "sim", "destino": "s"},
            {"id": "c", "origem": "c", "porta": "nao", "destino": "w"},
            {"id": "d", "origem": "w", "porta": "saida", "destino": "f"},
        ],
    }
    engine = FluxoGrafo(
        "unused.json",
        lambda action, context: acoes.append(action["texto"]),
        lambda ms, callback: agendados.append((ms, callback)),
        lambda: {"energia": 80},
    )
    engine.definir(graph)
    assert engine.disparar("manual")
    assert acoes == ["alta energia"]
    assert engine._ativas == 0

    engine.obter_contexto = lambda: {"energia": 20}
    assert engine.disparar("manual")
    assert acoes == ["alta energia"]
    assert agendados[0][0] == 2000
    agendados.pop(0)[1]()
    assert acoes == ["alta energia", "recarregar"]
    assert engine._ativas == 0


def test_grafo_desativado_so_roda_quando_teste_e_solicitado():
    acoes = []
    engine = FluxoGrafo("unused.json", lambda action, context: acoes.append(action),
                        lambda _ms, callback: callback(), lambda: {})
    engine.definir({
        "ativo": False,
        "nos": [node("t", "gatilho", config={"evento": "manual"}),
                node("a", "acao", config={"acao": "carinho"})],
        "arestas": [{"id": "e", "origem": "t", "porta": "saida", "destino": "a"}],
    })
    assert engine.disparar("manual") is False
    assert engine.disparar("manual", forcar=True) is True
    assert len(acoes) == 1


def test_grafo_com_ciclo_tem_limite_de_passos_e_libera_execucao():
    acoes = []
    engine = FluxoGrafo("unused.json", lambda action, context: acoes.append(1),
                        lambda _ms, callback: callback(), lambda: {})
    engine.definir({
        "ativo": True,
        "nos": [node("t", "gatilho", config={"evento": "manual"}),
                node("a", "acao", config={"acao": "carinho"})],
        "arestas": [{"id": "ta", "origem": "t", "porta": "saida", "destino": "a"},
                    {"id": "aa", "origem": "a", "porta": "saida", "destino": "a"}],
    })
    assert engine.disparar("manual")
    assert len(acoes) <= MAX_PASSOS
    assert engine._ativas == 0


def test_grafo_salva_e_recarrega_separado(tmp_path):
    path = tmp_path / "pets" / "teste" / "fluxo_grafo.json"
    engine = FluxoGrafo(path, lambda action, context: None, lambda _ms, callback: None, lambda: {})
    engine.definir({
        "ativo": True,
        "nos": [node("t", "gatilho", config={"evento": "mensagem"})],
        "arestas": [],
    }, salvar=True)
    outro = FluxoGrafo(path, lambda action, context: None, lambda _ms, callback: None, lambda: {})
    outro.carregar()
    assert outro.grafo["ativo"]
    assert outro.grafo["nos"][0]["config"]["evento"] == "mensagem"


def test_grafo_pode_filtrar_mensagem_do_usuario_e_nao_conecta_em_gatilho():
    acoes = []
    engine = FluxoGrafo("unused.json", lambda action, context: acoes.append(action["texto"]),
                        lambda _ms, callback: callback(), lambda: {})
    engine.definir({
        "ativo": True,
        "nos": [
            node("t", "gatilho", config={"evento": "mensagem"}),
            node("c", "condicao", config={"campo": "mensagem", "operador": "contem", "valor": "pestinha"}),
            node("a", "acao", config={"acao": "falar", "texto": "Oi!"}),
        ],
        "arestas": [
            {"id": "tc", "origem": "t", "porta": "saida", "destino": "c"},
            {"id": "ca", "origem": "c", "porta": "sim", "destino": "a"},
            {"id": "at", "origem": "a", "porta": "saida", "destino": "t"},
        ],
    })
    assert len(engine.grafo["arestas"]) == 2
    engine.disparar("mensagem", {"mensagem": "Oi, Pestinha!"})
    engine.disparar("mensagem", {"mensagem": "Oi"})
    assert acoes == ["Oi!"]
