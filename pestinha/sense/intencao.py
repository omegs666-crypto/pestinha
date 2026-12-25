"""Escolha de ação pelo modelo local: o Núcleo vê o catálogo e devolve uma ação em JSON; só ações permitidas rodam."""

import json

from ..automacao.funcoes import FUNCOES

ACOES_PERMITIDAS = {"musica", "abrir_app", "fechar_app", "capturar_tela", "hub_alternar"}
COMANDOS_MUSICA = {"tocar_pausar", "proxima", "anterior"}
FUNCOES_HUB = {"travessuras", "letras_online", "escuta_jorge", "ilha_midia"}


def prompt_intencao(pedido):
    catalogo = "\n".join(f"- {chave}: {descricao}" for chave, descricao in FUNCOES.items())
    sistema = ("Você escolhe UMA ação do Núcleo para o pedido do usuário. Responda só com JSON, sem texto extra. "
               "Ações possíveis: "
               '{"acao": "musica", "comando": "tocar_pausar|proxima|anterior"}, '
               '{"acao": "abrir_app", "app": "nome"}, {"acao": "fechar_app", "app": "nome"}, '
               '{"acao": "capturar_tela"}, {"acao": "hub_alternar", "funcao": "travessuras|letras_online|escuta_jorge|ilha_midia", "valor": "true|false"}. '
               'Se nenhuma ação serve, responda {"acao": null}.\nFunções do projeto:\n' + catalogo)
    return [{"role": "system", "content": sistema}, {"role": "user", "content": pedido}]


def interpretar_resposta(texto):
    """JSON do modelo → ação permitida e válida; qualquer outra coisa vira None."""
    try:
        dados = json.loads(str(texto))
    except (ValueError, TypeError):
        return None
    if not isinstance(dados, dict) or dados.get("acao") not in ACOES_PERMITIDAS:
        return None
    acao = dados["acao"]
    if acao == "musica" and dados.get("comando") in COMANDOS_MUSICA:
        return {"acao": "musica", "comando": dados["comando"]}
    if acao in {"abrir_app", "fechar_app"} and isinstance(dados.get("app"), str) and dados["app"].strip():
        return {"acao": acao, "app": dados["app"].strip()[:60], "sensivel": acao == "fechar_app"}
    if acao == "capturar_tela":
        return {"acao": acao}
    if acao == "hub_alternar" and dados.get("funcao") in FUNCOES_HUB and dados.get("valor") in {"true", "false"}:
        return {"acao": acao, "funcao": dados["funcao"], "valor": dados["valor"]}
    return None
