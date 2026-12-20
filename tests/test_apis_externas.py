"""APIs externas: cliente OpenRouter, ferramentas de dados (clima, cotação, notícias, pesquisa)
e o roteamento dessas ferramentas pelo Núcleo. A rede é sempre simulada."""
import io
import json
import sys
import time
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
    texto = nuvem.chat([{"role": "user", "content": "oi"}], "modelo/x:free", "sk-or-teste")
    assert texto == "olá da nuvem"
    assert chamada["url"] == nuvem.URL
    assert chamada["headers"]["Authorization"] == "Bearer sk-or-teste"
    assert json.loads(chamada["corpo"].decode("utf-8"))["model"] == "modelo/x:free"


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
    texto = nuvem.visao("o que tem na tela?", b"PNGDATA", "modelo/vl:free", "sk-x")
    assert texto == "um bloco de notas"
    conteudo = json.loads(chamada["corpo"].decode("utf-8"))["messages"][0]["content"]
    assert conteudo[0]["type"] == "text" and conteudo[1]["type"] == "image_url"
    assert conteudo[1]["image_url"]["url"].startswith("data:image/png;base64,")


def test_glm_gratis_envia_pensamento_e_bearer_no_endpoint_zai(monkeypatch):
    from pestinha.mind import glm
    chamada = {}
    resposta = {"choices": [{"message": {"content": "resposta GLM"}}]}
    monkeypatch.setattr(urllib.request, "urlopen", _urlopen_falso(json.dumps(resposta), chamada))
    texto = glm.chat([{"role": "user", "content": "oi"}], "glm-4.7-flash", "zai-teste")
    corpo = json.loads(chamada["corpo"].decode("utf-8"))
    assert texto == "resposta GLM"
    assert chamada["url"] == glm.URL
    assert chamada["headers"]["Authorization"] == "Bearer zai-teste"
    assert corpo["model"] == "glm-4.7-flash"
    assert corpo["thinking"] == {"type": "enabled"}


def test_glm_recusa_modelo_pago_antes_de_tocar_a_rede(monkeypatch):
    from pestinha.mind import glm
    chamadas = []
    monkeypatch.setattr(urllib.request, "urlopen", lambda *a, **k: chamadas.append(a))
    try:
        glm.chat([{"role": "user", "content": "oi"}], "glm-4.7", "zai-teste")
    except ValueError as error:
        assert "gratuito" in str(error).lower()
    else:
        raise AssertionError("modelo pago não foi bloqueado")
    assert chamadas == []


def test_glm_visao_usa_o_modelo_free_com_imagem_jpeg(monkeypatch):
    from pestinha.mind import glm
    chamada = {}
    corpo = {"choices": [{"message": {"content": "descrição"}}]}
    monkeypatch.setattr(urllib.request, "urlopen", _urlopen_falso(json.dumps(corpo), chamada))
    assert glm.visao("Analise a tela", b"\xff\xd8imagem", "zai-teste") == "descrição"
    payload = json.loads(chamada["corpo"].decode("utf-8"))
    assert payload["model"] == "glm-4.6v-flash"
    assert payload["thinking"] == {"type": "enabled"}
    blocos = payload["messages"][0]["content"]
    assert blocos[1]["image_url"]["url"].startswith("data:image/jpeg;base64,")


def test_glm_converte_anexos_do_chat_e_rejeita_base64_invalido():
    from pestinha.mind import glm
    import base64
    imagem = base64.b64encode(b"\xff\xd8jpeg").decode("ascii")
    convertido = glm.converter_imagens([{
        "role": "user", "content": "O que aparece?", "images": [imagem],
    }])
    blocos = convertido[0]["content"]
    assert blocos[0] == {"type": "text", "text": "O que aparece?"}
    assert blocos[1]["image_url"]["url"].startswith("data:image/jpeg;base64,")
    try:
        glm.converter_imagens([{"role": "user", "content": "x", "images": ["!"]}])
    except ValueError as error:
        assert "inválida" in str(error)
    else:
        raise AssertionError("imagem Base64 inválida foi aceita")


def test_glm_expoe_429_com_mensagem_segura(monkeypatch):
    from pestinha.mind import glm
    import urllib.error
    def limitado(*args, **kwargs):
        raise urllib.error.HTTPError(glm.URL, 429, "limite", {}, None)
    monkeypatch.setattr(urllib.request, "urlopen", limitado)
    monkeypatch.setattr(glm.time, "sleep", lambda s: None)
    try:
        glm.chat([{"role": "user", "content": "oi"}], "glm-4.7-flash", "nao-repetir-chave")
    except glm.ErroGLM as error:
        assert error.status == 429
        assert "sobrecarregado ou limitado" in str(error)
        assert "nao-repetir-chave" not in str(error)
    else:
        raise AssertionError("429 deveria ser informado")


def _http_erro(glm, codigo_http, codigo_zai):
    import urllib.error
    corpo = json.dumps({"error": {"code": codigo_zai, "message": "x"}}).encode()
    return urllib.error.HTTPError(glm.URL, codigo_http, "erro", {}, io.BytesIO(corpo))


def test_glm_repete_quando_o_servico_esta_sobrecarregado_1305(monkeypatch):
    from pestinha.mind import glm
    respostas = [_http_erro(glm, 429, "1305"), _http_erro(glm, 429, "1305")]

    class Ctx(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    monkeypatch.setattr(urllib.request, "urlopen", lambda pedido, timeout=0: (
        (_ for _ in ()).throw(respostas.pop(0)) if respostas else
        Ctx(json.dumps({"choices": [{"message": {"content": "ok"}}]}).encode())))
    monkeypatch.setattr(glm.time, "sleep", lambda s: None)
    assert glm.chat([{"role": "user", "content": "oi"}], "glm-4.7-flash", "k") == "ok"
    assert respostas == []


def test_glm_sem_direito_ou_saldo_nao_repete_e_explica(monkeypatch):
    from pestinha.mind import glm
    chamadas = []

    def urlopen(pedido, timeout=0):
        chamadas.append(1)
        raise _http_erro(glm, 429, "1113")

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(glm.time, "sleep", lambda s: None)
    try:
        glm.chat([{"role": "user", "content": "oi"}], "glm-4.7-flash", "k")
    except glm.ErroGLM as error:
        assert "direito ou saldo" in str(error)
    else:
        raise AssertionError("1113 deveria falhar")
    assert len(chamadas) == 1


def test_glm_trata_chave_ausente_e_resposta_malformada(monkeypatch):
    from pestinha.mind import glm
    chamadas = []
    monkeypatch.setattr(urllib.request, "urlopen", lambda *a, **k: chamadas.append(a))
    try:
        glm.chat([{"role": "user", "content": "oi"}], "glm-4.7-flash", "")
    except glm.ErroGLM as error:
        assert "chave" in str(error).lower()
    else:
        raise AssertionError("chave ausente deveria ser recusada")
    assert chamadas == []

    monkeypatch.setattr(urllib.request, "urlopen", _urlopen_falso("{}"))
    try:
        glm.chat([{"role": "user", "content": "oi"}], "glm-4.7-flash", "zai-teste")
    except glm.ErroGLM as error:
        assert "inválida" in str(error).lower() or "vazia" in str(error).lower()
    else:
        raise AssertionError("resposta malformada deveria ser recusada")


def test_openrouter_bloqueia_modelos_sem_sufixo_free(monkeypatch):
    from pestinha.mind import nuvem
    chamadas = []
    monkeypatch.setattr(urllib.request, "urlopen", lambda *a, **k: chamadas.append(a))
    try:
        nuvem.chat([{"role": "user", "content": "oi"}], "openrouter/auto", "sk-or-teste")
    except ValueError as error:
        assert "gratuito" in str(error).lower()
    else:
        raise AssertionError("rota OpenRouter sem preço garantidamente grátis não foi bloqueada")
    assert chamadas == []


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
    app.perms["openrouter_modelo"] = "modelo/nuvem:free"
    chamada = {}
    resposta = {"choices": [{"message": {"content": '{"passos": []}'}}]}
    monkeypatch.setattr(ur, "urlopen", _urlopen_falso(json.dumps(resposta), chamada))
    chegou = []
    sinal = _SinalFalso(lambda comando, texto: chegou.append(texto))
    ponte._consultar_modelo([{"role": "user", "content": "oi"}], sinal, "cmd")
    assert chegou == ['{"passos": []}']
    assert chamada["url"].startswith("https://openrouter.ai")
    ponte.shutdown()


def test_consultar_modelo_usa_glm_selecionado(tmp_path, monkeypatch):
    from pestinha.mind import glm, nuvem
    from tests.test_jorge_voz import _ponte_com_fluxo
    app, ponte, _avisos = _ponte_com_fluxo(tmp_path)
    app.perms.update({"provedor_llm": "glm", "glm_api_key": "zai-local-test",
                      "glm_modelo": "glm-4.7-flash"})
    respostas = []
    monkeypatch.setattr(glm, "chat", lambda mensagens, modelo, chave, timeout=90:
                        respostas.append((modelo, chave)) or '{"passos": []}')
    monkeypatch.setattr(nuvem, "chat", lambda *a, **k: (_ for _ in ()).throw(AssertionError("OpenRouter chamado")))
    recebido = []
    ponte._consultar_modelo([{"role": "user", "content": "oi"}],
                            _SinalFalso(lambda comando, texto: recebido.append(texto)), "cmd")
    fim = time.monotonic() + 2
    while time.monotonic() < fim and not recebido:
        time.sleep(.01)
    assert recebido == ['{"passos": []}']
    assert respostas == [("glm-4.7-flash", "zai-local-test")]
    ponte.shutdown()


def test_chat_digita_imagem_usa_glm_visao_e_audio_local_de_espera(tmp_path, monkeypatch):
    import base64
    from PySide6.QtWidgets import QApplication
    from pestinha.mind import glm, nuvem
    from tests.test_jorge_voz import _ponte_com_fluxo
    app, ponte, _avisos = _ponte_com_fluxo(tmp_path)
    app.perms.update({"provedor_llm": "glm", "glm_api_key": "zai-local-test"})
    imagem = base64.b64encode(b"\xff\xd8imagem").decode("ascii")
    eventos = []
    cancelamentos = []
    monkeypatch.setattr(ponte._voz, "speak", lambda texto: eventos.append(("audio", texto)) or True)
    monkeypatch.setattr(ponte._voz, "cancel", lambda: cancelamentos.append(True))
    monkeypatch.setattr(glm, "chat", lambda mensagens, modelo, chave, timeout=90:
                        eventos.append(("modelo", modelo, mensagens)) or "Resposta visual.")
    monkeypatch.setattr(nuvem, "chat", lambda *a, **k: (_ for _ in ()).throw(AssertionError("OpenRouter chamado")))
    monkeypatch.setattr(ponte._ollama, "chat_stream_async",
                        lambda *a, **k: (_ for _ in ()).throw(AssertionError("Ollama chamado")))
    tokens, terminou = [], []
    ponte.token.connect(tokens.append)
    ponte.chat_fim.connect(lambda: terminou.append(True))
    ponte.enviar_chat("", json.dumps([{
        "role": "user", "content": "O que aparece?", "images": [imagem],
    }]))
    limite = time.monotonic() + 3
    while time.monotonic() < limite and not terminou:
        QApplication.processEvents()
        time.sleep(.01)
    assert tokens == ["Resposta visual."]
    assert terminou
    assert all(evento[0] != "audio" for evento in eventos)  # resposta imediata: sem áudio de espera
    assert cancelamentos == []  # não corta fala alheia se o aviso de espera nem chegou a tocar
    modelo = next(evento for evento in eventos if evento[0] == "modelo")
    assert modelo[1] == glm.MODELO_VISAO
    assert modelo[2][-1]["content"][1]["type"] == "image_url"
    ponte.shutdown()


def test_audio_local_de_espera_toca_somente_se_analise_demorar(tmp_path, monkeypatch):
    import base64
    from PySide6.QtWidgets import QApplication
    from pestinha.mind import glm
    from tests.test_jorge_voz import _ponte_com_fluxo
    app, ponte, _avisos = _ponte_com_fluxo(tmp_path)
    app.perms.update({"provedor_llm": "glm", "glm_api_key": "zai-local-test"})
    imagem = base64.b64encode(b"\xff\xd8imagem").decode("ascii")
    audios = []
    monkeypatch.setattr(ponte._voz, "speak", lambda texto: audios.append(texto) or True)
    monkeypatch.setattr(ponte._voz, "cancel", lambda: None)
    def lento(mensagens, modelo, chave, timeout=90):
        time.sleep(.7)
        return "Análise pronta."
    monkeypatch.setattr(glm, "chat", lento)
    terminou = []
    ponte.chat_fim.connect(lambda: terminou.append(True))
    ponte.enviar_chat("", json.dumps([{
        "role": "user", "content": "Analise.", "images": [imagem],
    }]))
    limite = time.monotonic() + 3
    while time.monotonic() < limite and not terminou:
        QApplication.processEvents()
        time.sleep(.01)
    assert terminou and len(audios) == 1
    assert "imagem" in audios[0].lower() or "captura" in audios[0].lower()
    ponte.shutdown()


def test_cancelar_analise_cancela_audio_de_espera_pendente(tmp_path, monkeypatch):
    from PySide6.QtWidgets import QApplication
    from tests.test_jorge_voz import _ponte_com_fluxo
    app, ponte, _avisos = _ponte_com_fluxo(tmp_path)
    audios = []
    monkeypatch.setattr(ponte._voz, "speak", lambda texto: audios.append(texto) or True)
    monkeypatch.setattr(ponte._voz, "cancel", lambda: None)
    ponte._agendar_audio_espera_imagem()
    ponte.cancelar_chat()
    limite = time.monotonic() + .6
    while time.monotonic() < limite:
        QApplication.processEvents()
        time.sleep(.01)
    assert audios == []
    ponte.shutdown()


def test_consultar_modelo_sem_chave_cai_no_ollama_local(tmp_path, monkeypatch):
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
    assert app.perms["provedor_llm"] == "glm"
    ponte.hub_definir("openrouter_key", "sk-or-abc")
    assert app.perms["openrouter_key"] == "sk-or-abc"
    ponte.hub_definir("glm_api_key", "zai-test-secret")
    assert app.perms["glm_api_key"] == "zai-test-secret"
    estado = ponte.snapshot()
    assert estado["provedor_llm"] == "glm"
    assert estado["openrouter_key_set"] is True
    assert estado["glm_api_key_set"] is True
    assert "sk-or-abc" not in json.dumps(estado)      # a chave nunca vai para a página
    assert "zai-test-secret" not in json.dumps(estado)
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


def test_voz_cai_no_ollama_local_quando_o_glm_esta_sobrecarregado(tmp_path, monkeypatch):
    from PySide6.QtWidgets import QApplication
    from pestinha.mind import glm
    from tests.test_jorge_voz import _ponte_com_fluxo
    app, ponte, _avisos = _ponte_com_fluxo(tmp_path)
    app.perms.update({"provedor_llm": "glm", "glm_api_key": "zai-local-test"})
    ponte._modelos = ["qwen2.5:3b"]
    monkeypatch.setattr(glm, "chat", lambda *a, **k: (_ for _ in ()).throw(glm.ErroGLM("GLM sobrecarregado.", 429)))
    locais = []
    monkeypatch.setattr(ponte._ollama_voz, "chat_stream_async", lambda modelo, msgs: locais.append((modelo, msgs)))
    ponte._perguntar_jorge("oi")
    limite = time.monotonic() + 3
    while time.monotonic() < limite and not locais:
        QApplication.processEvents()
        time.sleep(.01)
    assert locais and locais[0][0] == "qwen2.5:3b" and locais[0][1][-1]["content"] == "oi"
    ponte.shutdown()


def test_chat_digitado_cai_no_ollama_local_quando_o_glm_falha(tmp_path, monkeypatch):
    from PySide6.QtWidgets import QApplication
    from pestinha.mind import glm
    from tests.test_jorge_voz import _ponte_com_fluxo
    app, ponte, _avisos = _ponte_com_fluxo(tmp_path)
    app.perms.update({"provedor_llm": "glm", "glm_api_key": "zai-local-test"})
    ponte._modelos = ["qwen2.5:3b"]
    monkeypatch.setattr(glm, "chat", lambda *a, **k: (_ for _ in ()).throw(glm.ErroGLM("GLM sobrecarregado.", 429)))
    locais = []
    monkeypatch.setattr(ponte._ollama, "chat_stream_async", lambda modelo, msgs: locais.append(modelo))
    ponte.enviar_chat("", json.dumps([{"role": "user", "content": "explique recursão"}]))
    limite = time.monotonic() + 3
    while time.monotonic() < limite and not locais:
        QApplication.processEvents()
        time.sleep(.01)
    assert locais == ["qwen2.5:3b"]
    ponte.shutdown()
