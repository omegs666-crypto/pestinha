"""Leitura da janela ativa por UIA (sem clicar, sem captura de imagem)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from pestinha.sense.tela import resumir  # noqa: E402


def test_resumir_monta_linhas_legiveis():
    texto = resumir([{"tipo": "botão", "nome": "Enviar", "x": 10, "y": 20},
                     {"tipo": "campo de texto", "nome": "Mensagem", "x": 5, "y": 8}],
                    titulo="Chat", processo="app.exe")
    assert "Chat" in texto and "Enviar" in texto and "campo de texto" in texto


def test_resumir_sem_elementos_avisa():
    assert "consegui ler" in resumir([], titulo="Vazio")


def test_ler_janela_ativa_nao_quebra_e_respeita_limite():
    from pestinha.sense.tela import janela_ativa, ler_janela
    if sys.platform != "win32":
        return
    hwnd, titulo, processo = janela_ativa()
    if not hwnd:
        return
    elementos = ler_janela(hwnd, limite=5)
    assert len(elementos) <= 5
    for e in elementos:
        assert e["nome"] and e["tipo"] and "x" in e and "y" in e


def test_tela_ler_e_ferramenta_livre(tmp_path):
    from pestinha.automacao.ferramentas_agente import construir_registro_completo
    from tests.test_jorge_voz import _ponte_com_fluxo
    app, ponte, _avisos = _ponte_com_fluxo(tmp_path)
    reg = construir_registro_completo(ponte, executor=ponte._executar_cfg_plano)
    assert reg.obter("tela_ler")["nivel"] == "livre"
    resposta = ponte._executar_cfg_plano({"acao": "tela_ler"})
    assert isinstance(resposta, str) and resposta
    ponte.shutdown()
