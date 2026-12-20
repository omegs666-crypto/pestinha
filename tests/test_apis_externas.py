"""APIs externas: cliente OpenRouter, ferramentas de dados (clima, cotação, notícias, pesquisa)
e o roteamento dessas ferramentas pelo Núcleo. A rede é sempre simulada."""
import io
import json
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


class _Resposta:
    def __init__(self, dados, status=200):
        self._dados = dados if isinstance(dados, bytes) else str(dados).encode("utf-8")
        self.status = status

    def read(self, n=-1):
        return self._dados if n < 0 else self._dados[:n]

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def _urlopen_falso(corpo, gravar=None):
    def falso(pedido, timeout=0, **kw):
        if gravar is not None:
            gravar["url"] = pedido.full_url
            gravar["headers"] = dict(pedido.header_items())
            gravar["corpo"] = pedido.data
        return _Resposta(corpo)
    return falso


# ---------- cliente OpenRouter ----------

def test_chat_envia_bearer_e_devolve_o_texto(monkeypatch):
    from pestinha.mind import nuvem
    chamada = {}
    resposta = {"choices": [{"message": {"content": "olá da nuvem"}}]}
    monkeypatch.setattr(urllib.request, "urlopen", _urlopen_falso(json.dumps(resposta), chamada))
    texto = nuvem.chat([{"role": "user", "content": "oi"}], "modelo/x", "sk-or-teste")
    assert texto == "olá da nuvem"
    assert chamada["url"] == nuvem.URL
    assert chamada["headers"]["Authorization"] == "Bearer sk-or-teste"
    assert json.loads(chamada["corpo"].decode("utf-8"))["model"] == "modelo/x"


def test_chave_vem_das_permissoes_ou_do_ambiente(monkeypatch):
    from pestinha.mind import nuvem
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    assert nuvem.chave({"openrouter_key": "  sk-x  "}) == "sk-x"
    assert nuvem.chave({}) == ""
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-env")
    assert nuvem.chave({}) == "sk-env"
    assert nuvem.chave({"openrouter_key": "sk-perms"}) == "sk-perms"


def test_visao_manda_a_imagem_em_base64(monkeypatch):
    from pestinha.mind import nuvem
    chamada = {}
    resposta = {"choices": [{"message": {"content": "um bloco de notas"}}]}
    monkeypatch.setattr(urllib.request, "urlopen", _urlopen_falso(json.dumps(resposta), chamada))
    texto = nuvem.visao("o que tem na tela?", b"PNGDATA", "modelo/vl", "sk-x")
    assert texto == "um bloco de notas"
    conteudo = json.loads(chamada["corpo"].decode("utf-8"))["messages"][0]["content"]
    assert conteudo[0]["type"] == "text" and conteudo[1]["type"] == "image_url"
    assert conteudo[1]["image_url"]["url"].startswith("data:image/png;base64,")


# ---------- ferramentas de dados (rede simulada) ----------

def test_clima_resume_o_tempo_da_cidade():
    from pestinha.automacao import apis_externas
    respostas = [
        json.dumps({"results": [{"name": "São Paulo", "latitude": -23.5, "longitude": -46.6}]}),
        json.dumps({"current": {"temperature_2m": 24.5, "weather_code": 61, "wind_speed_10m": 12}}),
    ]
    texto = apis_externas.clima("são paulo", _buscar=lambda url, **kw: respostas.pop(0))
    assert "São Paulo" in texto and "24.5" in texto and "chuva" in texto
    assert apis_externas.clima("", _buscar=lambda u, **k: "") == "Diga a cidade."
    assert "Não achei" in apis_externas.clima("xyz", _buscar=lambda u, **k: '{"results": []}')


def test_cotacao_devolve_o_valor_em_reais():
    from pestinha.automacao import apis_externas
    texto = apis_externas.cotacao("USD", _buscar=lambda u, **k: json.dumps({"rates": {"BRL": 5.43}}))
    assert "USD" in texto and "5.43" in texto
    assert "Não achei" in apis_externas.cotacao("XYZ", _buscar=lambda u, **k: '{"rates": {}}')


def test_noticias_le_os_titulos_do_rss():
    from pestinha.automacao import apis_externas
    rss = ("<rss><channel>"
           "<item><title>Manchete um</title></item>"
           "<item><title>Manchete dois</title></item>"
           "</channel></rss>")
    texto = apis_externas.noticias(_buscar=lambda u, **k: rss)
    assert "Manchete um" in texto and "Manchete dois" in texto


def test_pesquisar_usa_a_resposta_instantanea():
    from pestinha.automacao import apis_externas
    dados = {"AbstractText": "O Brasil é um país."}
    assert "Brasil" in apis_externas.pesquisar("brasil", _buscar=lambda u, **k: json.dumps(dados))
    vazio = apis_externas.pesquisar("xyz", _buscar=lambda u, **k: "{}")
    assert "não achou" in vazio.lower() or "Não achou" in vazio or "Tente" in vazio


def test_http_pedir_so_aceita_http_e_devolve_status_e_trecho():
    from pestinha.automacao import apis_externas
    assert "http" in apis_externas.http_pedir("file:///c:/x", _buscar=lambda *a, **k: "").lower()
    assert "GET ou POST" in apis_externas.http_pedir("https://x.com", "DELETE")
    texto = apis_externas.http_pedir(
        "https://api.exemplo.com/dados",
        _buscar=lambda url, timeout=15, dados=None, metodo=None, **kw: "conteúdo da api")
    assert "conteúdo da api" in texto


# ---------- registro e roteamento ----------

def test_novas_ferramentas_no_mapa_com_niveis_certos():
    from pestinha.automacao.ferramentas_agente import MAPA_ACOES
    for nome in ("clima", "cotacao", "noticias", "web_pesquisar"):
        assert MAPA_ACOES[nome][2] == "livre", nome
    assert MAPA_ACOES["http_pedir"][2] == "sempre"


def test_ferramenta_direta_reconhece_pedidos_de_internet():
    from pestinha.automacao.ferramentas_agente import ferramenta_direta
    assert ferramenta_direta("como está o clima em são paulo") == [
        {"ferramenta": "clima", "args": {"cidade": "sao paulo"}}]
    assert ferramenta_direta("vai chover hoje")[0]["ferramenta"] == "clima"
    assert ferramenta_direta("cotação do dólar") == [{"ferramenta": "cotacao", "args": {"moeda": "USD"}}]
    assert ferramenta_direta("quanto está o euro") == [{"ferramenta": "cotacao", "args": {"moeda": "EUR"}}]
    assert ferramenta_direta("quais as notícias") == [{"ferramenta": "noticias", "args": {}}]
    busca = ferramenta_direta("pesquisa receita de bolo na internet")
    assert busca[0]["ferramenta"] == "web_pesquisar" and "bolo" in busca[0]["args"]["termo"]
    # frases antigas continuam valendo
    assert ferramenta_direta("veja minha tela")[0]["ferramenta"] == "tela_ver"


def test_plano_do_modelo_aceita_json_com_cerca_de_markdown():
    from pestinha.automacao.ferramentas_agente import plano_do_modelo
    texto = 'Aqui está:\n```json\n{"passos": [{"ferramenta": "clima", "args": {"cidade": "rio"}}]}\n```'
    assert plano_do_modelo(texto) == [{"ferramenta": "clima", "args": {"cidade": "rio"}}]


# ---------- provedor na ponte ----------

def test_consultar_modelo_usa_openrouter_quando_e_o_provedor(tmp_path, monkeypatch):
    import urllib.request as ur
    from tests.test_jorge_voz import _ponte_com_fluxo
    app, ponte, _avisos = _ponte_com_fluxo(tmp_path)
    app.perms["provedor_llm"] = "openrouter"
    app.perms["openrouter_key"] = "sk-or-teste"
    app.perms["openrouter_modelo"] = "modelo/nuvem"
    chamada = {}
    resposta = {"choices": [{"message": {"content": '{"passos": []}'}}]}
    monkeypatch.setattr(ur, "urlopen", _urlopen_falso(json.dumps(resposta), chamada))
    chegou = []
    sinal = _SinalFalso(lambda comando, texto: chegou.append(texto))
    ponte._consultar_modelo([{"role": "user", "content": "oi"}], sinal, "cmd")
    assert chegou == ['{"passos": []}']
    assert chamada["url"].startswith("https://openrouter.ai")
    ponte.shutdown()


def test_consultar_modelo_sem_chave_cai_no_ollama(tmp_path, monkeypatch):
    import urllib.request as ur
    from tests.test_jorge_voz import _ponte_com_fluxo
    app, ponte, _avisos = _ponte_com_fluxo(tmp_path)
    app.perms["provedor_llm"] = "openrouter"     # sem chave: volta ao local
    ponte._modelos = ["lfm3-omni"]
    chamada = {}
    monkeypatch.setattr(ur, "urlopen", _urlopen_falso('{"message": {"content": "{}"}}', chamada))
    chegou = []
    ponte._consultar_modelo([{"role": "user", "content": "oi"}], _SinalFalso(lambda c, t: chegou.append(t)), "cmd")
    assert chegou == ["{}"]
    assert "11434" in chamada["url"]
    ponte.shutdown()


def test_pesquisa_sem_resposta_pergunta_ao_modelo(tmp_path, monkeypatch):
    from tests.test_jorge_voz import _ponte_com_fluxo
    app, ponte, _avisos = _ponte_com_fluxo(tmp_path)
    perguntas = []
    monkeypatch.setattr(ponte, "_perguntar_jorge", lambda pergunta, **kw: perguntas.append(pergunta))
    monkeypatch.setattr("pestinha.automacao.apis_externas.pesquisar",
                        lambda termo, **kw: "A pesquisa instantânea não achou nada. Tente de outro jeito.")
    resposta = ponte._apis_agente({"acao": "web_pesquisar", "termo": "melhor pizza de curitiba"})
    assert "perguntei ao modelo" in resposta
    assert perguntas == ["melhor pizza de curitiba"]
    ponte.shutdown()


def test_hub_definir_aceita_provedor_e_chave(tmp_path):
    from tests.test_jorge_voz import _ponte_com_fluxo
    app, ponte, _avisos = _ponte_com_fluxo(tmp_path)
    ponte.hub_definir("provedor_llm", "openrouter")
    assert app.perms["provedor_llm"] == "openrouter"
    ponte.hub_definir("provedor_llm", "qualquer-coisa")
    assert app.perms["provedor_llm"] == "ollama"
    ponte.hub_definir("openrouter_key", "sk-or-abc")
    assert app.perms["openrouter_key"] == "sk-or-abc"
    estado = ponte.snapshot()
    assert estado["provedor_llm"] == "ollama"
    assert estado["openrouter_key_set"] is True
    assert "sk-or-abc" not in json.dumps(estado)      # a chave nunca vai para a página
    ponte.shutdown()


class _SinalFalso:
    def __init__(self, func):
        self.emit = func


def test_hub_usa_o_componente_de_lista_e_nao_o_select_nativo():
    hub = (ROOT / "pestinha" / "ui" / "web" / "hub.js").read_text(encoding="utf-8")
    assert "function escolhaMenu" in hub
    assert "escolha-lista" in hub                      # mesmo padrão do seletor de modelo do chat
    for trecho in ("linhaProvedor", "linhaNivel", "linhaPersonagem"):
        assert "escolhaMenu" in hub, trecho
    assert "el('select'" not in hub and 'el("select"' not in hub
