"""Escuta do Núcleo (modo escuta após "Ok Núcleo"), visão da tela pelo modelo local e frases diretas."""
import json
import sys
import time
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from pestinha.automacao.ferramentas_agente import ferramenta_direta  # noqa: E402
from pestinha.sense import tela  # noqa: E402
from tests.test_jorge_voz import _ponte_com_fluxo, esperar_ate  # noqa: E402

WEB = ROOT / "pestinha" / "ui" / "web"


def _esperar(condicao, limite=3.0):
    from PySide6.QtWidgets import QApplication
    fim = time.monotonic() + limite
    while time.monotonic() < fim and not condicao():
        QApplication.processEvents()
        time.sleep(0.02)
    return condicao()


# ----- escuta: só depois do "Ok Núcleo" o Jorge entra em modo escuta -----

def test_escuta_so_vale_na_janela_depois_do_ok_nucleo(tmp_path):
    app, ponte, _avisos = _ponte_com_fluxo(tmp_path)
    agora = 1000.0
    ponte._escuta = SimpleNamespace(isRunning=lambda: True, requestInterruption=lambda: None, wait=lambda *a: True)   # escuta contínua ligada, sem palavra
    assert ponte._humor_jorge(agora) == "ocioso"
    ponte._ouvindo_ate = agora + 5
    assert ponte._humor_jorge(agora) == "escutando"
    ponte._ouvindo_ate = 0.0
    ponte.shutdown()


def test_ok_nucleo_abre_a_janela_de_escuta(tmp_path):
    app, ponte, _avisos = _ponte_com_fluxo(tmp_path)
    antes = time.monotonic()
    ponte._ouvir_fala("Ok Núcleo, pausa a música")
    assert ponte._ouvindo_ate > antes
    ponte.shutdown()


def test_ilha_mostra_o_modo_escuta_com_barras_ciano():
    ilha = (WEB / "ilha.js").read_text(encoding="utf-8")
    html = (WEB / "index.html").read_text(encoding="utf-8")
    css = (WEB / "ilha.css").read_text(encoding="utf-8")
    assert "ouvindoNucleo" in ilha and "'escuta'" in ilha and "escuta:" in ilha
    assert 'id="nucleo-ondas"' in html and html.count("<i></i>") >= 5 or html.count('class="nucleo-onda"') >= 5
    assert ".nucleo.ouvindo #nucleo-ondas" in css


# ----- frases: o que o usuário fala vira a ferramenta certa -----

PARES = [
    ("veja minha tela", "tela_ver"),
    ("olha minha tela", "tela_ver"),
    ("o que tem na tela", "tela_ver"),
    ("o que está na tela?", "tela_ver"),
    ("o que eu estou vendo", "tela_ver"),
    ("o que você vê", "tela_ver"),
    ("mostra a janela", "tela_ver"),
    ("leia os botões da janela", "tela_ler"),
    ("quais campos tem na tela", "tela_ler"),
    ("lê minhas notas", "notas_ler"),
    ("mostra minhas notas", "notas_ler"),
    ("quais notificações eu tenho", "notificacoes_ler"),
    ("o que eu copiei", "clipboard_ler"),
    ("o que tem na prateleira", "prateleira_ler"),
]


def test_frases_diversas_viram_a_ferramenta_certa():
    for frase, ferramenta in PARES:
        passos = ferramenta_direta(frase)
        assert passos and passos[0]["ferramenta"] == ferramenta, frase


def test_descrever_a_tela_usa_o_modelo_de_visao():
    assert ferramenta_direta("descreve a tela")[0]["ferramenta"] == "tela_ver"


def test_clicar_extrai_o_nome_do_elemento():
    assert ferramenta_direta("clica em Enviar") == [{"ferramenta": "tela_clicar", "args": {"nome": "enviar"}}]
    assert ferramenta_direta("clique no botão Salvar")[0]["args"]["nome"] == "salvar"


def test_perguntas_normais_nao_viram_ferramenta():
    assert ferramenta_direta("como está a música?") is None
    assert ferramenta_direta("o que é uma nota promissória?") is None
    assert ferramenta_direta("toca música") is None


def test_veja_minha_tela_nao_vai_ao_modelo_de_conversa(tmp_path, monkeypatch):
    app, ponte, avisos = _ponte_com_fluxo(tmp_path)
    monkeypatch.setattr(ponte, "_consultar_modelo", lambda *a, **k: (_ for _ in ()).throw(AssertionError("modelo chamado")))
    ponte._executar_comando_voz("veja minha tela")
    assert esperar_ate(lambda: bool(avisos)), "a ferramenta deveria responder no balão"
    assert "não posso" not in avisos[-1]["texto"].lower()
    ponte.shutdown()


# ----- visão: a tela inteira vai para o modelo com visão -----

def test_tela_ver_sem_modelo_de_visao_resume_a_estrutura_no_chat(tmp_path, monkeypatch):
    app, ponte, _avisos = _ponte_com_fluxo(tmp_path)
    ponte._modelos = ["qwen2.5:3b"]
    monkeypatch.setattr(tela, "janela_ativa", lambda: (0, "Bloco de Notas", "notepad"))
    monkeypatch.setattr(tela, "ler_janela",
                        lambda hwnd: [{"tipo": "documento", "nome": "", "valor": "comprar pão"}])
    perguntas = []
    monkeypatch.setattr(ponte, "_perguntar_jorge", lambda pergunta, **kw: perguntas.append(pergunta))
    assert ponte._executar_cfg_plano({"acao": "tela_ver"}) == "Descrevi no chat."
    assert perguntas and "comprar pão" in perguntas[0]
    ponte.shutdown()


def test_tela_ver_manda_a_imagem_ao_modelo_e_responde_no_chat(tmp_path, monkeypatch):
    app, ponte, _avisos = _ponte_com_fluxo(tmp_path)
    chat = []
    ponte.chat_voz.connect(lambda s: chat.append(json.loads(s)))
    monkeypatch.setattr(tela, "capturar_png", lambda: b"\x89PNG")
    usados = []
    monkeypatch.setattr(tela, "descrever_com_visao",
                        lambda modelo, pergunta, png: usados.append((modelo, png)) or "Vejo um bloco de notas com 'comprar pão'.")
    ponte._modelos = ["qwen2.5:3b", "qwen3-vl:8b"]
    assert "analisar a imagem" in ponte._executar_cfg_plano({"acao": "tela_ver"}).lower()
    assert _esperar(lambda: any("comprar pão" in m["texto"] for m in chat))
    assert usados == [("qwen3-vl:8b", b"\x89PNG")]
    ponte.shutdown()


def test_tela_ver_prefere_vision_glm_e_responde_sem_api_real(tmp_path, monkeypatch):
    from pestinha.mind import glm, nuvem
    app, ponte, _avisos = _ponte_com_fluxo(tmp_path)
    app.perms.update({"provedor_llm": "glm", "glm_api_key": "zai-local-test"})
    monkeypatch.setattr(tela, "capturar_png", lambda: b"\xff\xd8screen")
    monkeypatch.setattr(tela, "reduzir_imagem", lambda png: png)
    chamadas = []
    monkeypatch.setattr(glm, "visao", lambda pergunta, imagem, chave:
                        chamadas.append((imagem, chave)) or "Vejo uma janela de teste.")
    monkeypatch.setattr(nuvem, "visao", lambda *a, **k: (_ for _ in ()).throw(AssertionError("OpenRouter chamado")))
    chat = []
    ponte.chat_voz.connect(lambda s: chat.append(json.loads(s)))
    assert "imagem" in ponte._executar_cfg_plano({"acao": "tela_ver"}).lower()
    assert _esperar(lambda: any(m.get("texto") == "Vejo uma janela de teste." for m in chat))
    assert chamadas == [(b"\xff\xd8screen", "zai-local-test")]
    ponte.shutdown()


def test_resumo_da_janela_inclui_o_texto_dos_campos():
    texto = tela.resumir([{"tipo": "documento", "nome": "", "valor": "Lista: comprar pão", "x": 1, "y": 2}],
                         titulo="Sem título - Bloco de Notas", processo="notepad.exe")
    assert "comprar pão" in texto and "Bloco de Notas" in texto


def test_tela_ver_tenta_a_nuvem_quando_o_modelo_local_falha(tmp_path, monkeypatch):
    from pestinha.mind import nuvem
    app, ponte, _avisos = _ponte_com_fluxo(tmp_path)
    app.perms.update({"provedor_llm": "openrouter", "openrouter_key": "sk-or-x", "openrouter_visao": "modelo/vl:free"})
    chat = []
    ponte.chat_voz.connect(lambda s: chat.append(json.loads(s)))
    monkeypatch.setattr(tela, "capturar_png", lambda: b"\x89PNG")
    monkeypatch.setattr(tela, "descrever_com_visao", lambda *a: (_ for _ in ()).throw(OSError("ollama fora")))
    monkeypatch.setattr(nuvem, "visao", lambda pergunta, png, modelo, chave: f"nuvem viu com {modelo}")
    ponte._modelos = ["qwen3-vl:8b"]
    ponte._executar_cfg_plano({"acao": "tela_ver"})
    assert _esperar(lambda: any("nuvem viu com modelo/vl:free" in m["texto"] for m in chat))
    ponte.shutdown()


def test_reduzir_imagem_devolve_jpeg_menor_e_aceita_lixo():
    from PySide6.QtGui import QImage, QColor
    from PySide6.QtCore import QBuffer, QIODevice
    imagem = QImage(2560, 1440, QImage.Format.Format_RGB32)
    imagem.fill(QColor("#336699"))
    buf = QBuffer(); buf.open(QIODevice.OpenModeFlag.WriteOnly); imagem.save(buf, "PNG")
    png = bytes(buf.data())
    pequeno = tela.reduzir_imagem(png)
    saida = QImage(); saida.loadFromData(pequeno)
    assert pequeno[:2] == b"\xff\xd8" and saida.width() == 1280 and saida.height() == 720
    assert tela.reduzir_imagem(b"nao e imagem") == b"nao e imagem"
