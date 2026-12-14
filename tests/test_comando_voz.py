"""Palavra de ativação "Ok Nucleo": a frase que começa com ela vira um evento "comando" nas Automações."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from pestinha.sense.comando_voz import extrair_comando  # noqa: E402


def test_frase_com_a_palavra_de_ativacao_devolve_o_comando():
    assert extrair_comando("Ok Nucleo, pausa a música") == "pausa a música"
    assert extrair_comando("ok nucleo: abre o calendário.") == "abre o calendário."
    assert extrair_comando("Ok, Núcleo! liga as travessuras") == "liga as travessuras"


def test_so_a_palavra_de_ativacao_devolve_comando_vazio():
    assert extrair_comando("Ok Nucleo") == ""
    assert extrair_comando("  ok   nucleo  ") == ""


def test_frase_sem_a_palavra_de_ativacao_nao_vira_comando():
    assert extrair_comando("pausa a música") is None
    assert extrair_comando("oi jorge, tudo bem") is None
    assert extrair_comando("eu disse ok nucleo no meio") is None
    assert extrair_comando("") is None
    assert extrair_comando(None) is None


def test_gatilho_comando_existe_no_catalogo_de_automacoes():
    from pestinha.automacao.catalogo import GATILHOS
    assert "comando" in GATILHOS


def test_voz_com_palavra_de_ativacao_dispara_o_evento_comando(tmp_path, monkeypatch):
    from PySide6.QtWidgets import QApplication
    from pestinha.ui.web_bridge import Ponte
    from tests.test_web_island import FakeApp
    QApplication.instance() or QApplication([])
    app = FakeApp(tmp_path)
    disparos = []
    app.disparar_automacao = lambda evento, texto="": disparos.append((evento, texto))
    ponte = Ponte(app)
    ponte._voz_para_automacao("Ok Nucleo, pausa a música")
    ponte._voz_para_automacao("bom dia")
    assert ("comando", "pausa a música") in disparos
    assert ("voz", "bom dia") in disparos and ("comando", "bom dia") not in disparos
    ponte.shutdown()


def test_ok_jorge_e_ok_nucleo_valem_para_o_comando_de_voz():
    assert extrair_comando("Ok Jorge, pausa a música") == "pausa a música"
    assert extrair_comando("Ok Nucleo, pausa a música") == "pausa a música"


def test_tirar_endereco_remove_nucleo_ou_jorge_do_inicio_do_pedido():
    from pestinha.sense.comando_voz import tirar_endereco
    assert tirar_endereco("nucleo, toca música") == "toca música"
    assert tirar_endereco("Jorge toca música") == "toca música"
    assert tirar_endereco("ok nucleo abre o calendário") == "abre o calendário"
    assert tirar_endereco("pausa a música") == "pausa a música"


def test_resposta_da_acao_fala_do_que_foi_feito():
    from pestinha.sense.comando_voz import resposta_acao
    assert resposta_acao({"acao": "musica", "comando": "proxima"}) == "Pulei para a próxima música."
    assert resposta_acao({"acao": "abrir_app", "app": "calendario"}) == "Abrindo calendario."
    assert resposta_acao({"acao": "hub_alternar", "funcao": "travessuras", "valor": "false"}) == "Desliguei as travessuras."
    assert resposta_acao({"acao": "capturar_tela"}) == "Print salvo na pasta Imagens."
    assert "Fluxos" in resposta_acao({"acao": "musica", "comando": "tocar_pausar"}, criou=True)
    assert "Fluxos" not in resposta_acao({"acao": "musica", "comando": "tocar_pausar"}, criou=False)
