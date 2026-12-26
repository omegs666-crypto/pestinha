"""O modelo local escolhe a ação a partir do catálogo; só ações permitidas são executadas."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from pestinha.sense.intencao import interpretar_resposta, prompt_intencao  # noqa: E402


def test_resposta_valida_vira_acao_permitida():
    assert interpretar_resposta('{"acao": "musica", "comando": "proxima"}') == {"acao": "musica", "comando": "proxima"}
    assert interpretar_resposta('{"acao": "abrir_app", "app": "calendario"}')["app"] == "calendario"
    assert interpretar_resposta('{"acao": "hub_alternar", "funcao": "travessuras", "valor": "true"}')["valor"] == "true"


def test_acao_fora_da_lista_ou_argumento_invalido_e_recusado():
    assert interpretar_resposta('{"acao": "apagar_tudo"}') is None
    assert interpretar_resposta('{"acao": "musica", "comando": "formatar"}') is None
    assert interpretar_resposta('{"acao": "hub_alternar", "funcao": "inventada", "valor": "true"}') is None
    assert interpretar_resposta('{"acao": null}') is None
    assert interpretar_resposta("texto que nao e json") is None


def test_prompt_traz_o_catalogo_e_o_pedido():
    mensagens = prompt_intencao("envia o relatório para a Ana")
    assert mensagens[0]["role"] == "system" and "abrir_app" in mensagens[0]["content"]
    assert mensagens[-1] == {"role": "user", "content": "envia o relatório para a Ana"}
    assert json.loads(json.dumps(mensagens))


def test_ponte_executa_a_acao_escolhida_pelo_modelo_e_recusa_o_resto(tmp_path, monkeypatch):
    from tests.test_jorge_voz import _ponte_com_fluxo, _nos_comando, esperar_ate
    app, ponte, avisos = _ponte_com_fluxo(tmp_path)
    ponte._intencao_recebida("abre o calendário", '{"acao": "abrir_app", "app": "calendario"}')
    # abrir_app procura no PC numa thread; sem resultado, o pedido cria o nó do Fluxos
    assert esperar_ate(lambda: any(n["config"].get("acao") == "abrir_app" for n in app.automacao.grafo["nos"]))
    ponte._intencao_recebida("faz outra coisa", '{"acao": "apagar_tudo"}')
    assert ponte._pedidos_nao_atendidos == ["faz outra coisa"]
    ponte.shutdown()
