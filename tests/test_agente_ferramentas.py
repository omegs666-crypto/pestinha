"""Laço do agente: executa um plano de ferramentas, respeitando o nível de permissão de cada uma."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from pestinha.automacao.ferramentas_agente import Registro, executar_plano  # noqa: E402


def _registro():
    reg = Registro()
    reg.adicionar("consultar", "Lê um valor.", "livre", lambda **kw: {"valor": 42})
    reg.adicionar("abrir", "Abre um app.", "pergunta_uma_vez", lambda **kw: {"aberto": kw.get("app")})
    reg.adicionar("apagar", "Apaga algo.", "sempre", lambda **kw: {"apagado": True})
    return reg


def test_ferramenta_livre_roda_sem_perguntar():
    chamadas = []
    resultados = executar_plano(_registro(), [{"ferramenta": "consultar", "args": {}}],
                                pedir_permissao=lambda nome, nivel: chamadas.append(nome) or False)
    assert resultados == [{"ferramenta": "consultar", "ok": True, "resultado": {"valor": 42}}]
    assert chamadas == []


def test_ferramenta_com_permissao_so_roda_se_aprovada():
    negada = executar_plano(_registro(), [{"ferramenta": "abrir", "args": {"app": "calc"}}],
                            pedir_permissao=lambda nome, nivel: False)
    assert negada[0]["ok"] is False and negada[0]["motivo"] == "sem permissão"
    aprovada = executar_plano(_registro(), [{"ferramenta": "abrir", "args": {"app": "calc"}}],
                              pedir_permissao=lambda nome, nivel: True)
    assert aprovada[0]["ok"] is True


def test_ferramenta_desconhecida_e_recusada_e_o_laco_tem_limite():
    resultado = executar_plano(_registro(), [{"ferramenta": "inventada", "args": {}}],
                               pedir_permissao=lambda nome, nivel: True)
    assert resultado[0]["ok"] is False and resultado[0]["motivo"] == "ferramenta desconhecida"
    muitos = [{"ferramenta": "consultar", "args": {}}] * 20
    assert len(executar_plano(_registro(), muitos, pedir_permissao=lambda n, v: True, limite=5)) == 5


def test_permissao_sempre_pergunta_mesmo_depois_de_aprovada_uma_vez():
    perguntas = []
    reg = _registro()
    passos = [{"ferramenta": "apagar", "args": {}}, {"ferramenta": "apagar", "args": {}}]
    executar_plano(reg, passos, pedir_permissao=lambda nome, nivel: perguntas.append(nome) or True)
    assert perguntas == ["apagar", "apagar"]


def test_ferramentas_de_consulta_reais_do_app(tmp_path, monkeypatch):
    from tests.test_jorge_voz import _ponte_com_fluxo
    from pestinha.automacao.ferramentas_agente import construir_registro
    app, ponte, _avisos = _ponte_com_fluxo(tmp_path)
    ponte._pedidos_nao_atendidos.append("envia o relatório")
    ponte._registrar_auditoria({"acao": "musica", "comando": "tocar_pausar"}, "Pronto")
    reg = construir_registro(ponte)
    assert {"listar_funcoes", "ver_auditoria", "pedidos_anotados", "musica_atual"} <= set(reg.nomes())
    assert reg.obter("ver_auditoria")["nivel"] == "livre"
    res = executar_plano(reg, [{"ferramenta": "pedidos_anotados"}, {"ferramenta": "ver_auditoria"},
                               {"ferramenta": "listar_funcoes"}], pedir_permissao=lambda n, v: False)
    assert all(r["ok"] for r in res)
    assert res[0]["resultado"] == ["envia o relatório"]
    assert res[1]["resultado"][-1]["acao"] == "musica"
    assert "musica" in res[2]["resultado"]
    ponte.shutdown()
