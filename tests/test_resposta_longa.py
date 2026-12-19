"""Resposta longa do Núcleo vai para o chat; o balão só avisa. Resposta curta continua no balão."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from pestinha.automacao.ferramentas_agente import construir_registro_completo  # noqa: E402
from tests.test_jorge_voz import _ponte_com_fluxo  # noqa: E402


def _preparar(tmp_path):
    app, ponte, avisos = _ponte_com_fluxo(tmp_path)
    chat = []
    ponte.chat_voz.connect(lambda s: chat.append(json.loads(s)))
    registro = construir_registro_completo(ponte, executor=ponte._executar_cfg_plano)
    return ponte, avisos, chat, registro


def test_resposta_longa_vai_para_o_chat_e_balao_fica_curto(tmp_path):
    ponte, avisos, chat, registro = _preparar(tmp_path)
    longa = "Janela X: " + "botão «Enviar»; " * 40
    ponte._dizer_plano(registro, "o que está na tela", [{"ferramenta": "tela_ler", "ok": True, "resultado": longa}], [])
    assert chat and chat[-1]["texto"] == longa
    assert avisos[-1]["texto"] == "Respondi no chat."
    ponte.shutdown()


def test_resposta_curta_continua_no_balao(tmp_path):
    ponte, avisos, chat, registro = _preparar(tmp_path)
    ponte._dizer_plano(registro, "pausa", [{"ferramenta": "musica_controlar", "ok": True, "resultado": "Pronto."}], [])
    assert avisos[-1]["texto"] == "Pronto."
    assert chat == []
    ponte.shutdown()
