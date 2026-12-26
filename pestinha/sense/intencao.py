"""Escolha de ação pelo modelo local: o Núcleo vê o catálogo e devolve uma ação em JSON; só ações permitidas rodam."""

import json

from ..automacao.funcoes import FUNCOES

ACOES_PERMITIDAS = {"musica", "abrir_app", "fechar_app", "capturar_tela", "hub_alternar",
                    "hora", "resumo_dia", "status_pc", "volume", "brilho", "bloquear", "energia"}
COMANDOS_MUSICA = {"tocar_pausar", "proxima", "anterior"}
COMANDOS_ENERGIA = {"desligar", "reiniciar", "cancelar"}
COMANDOS_VOLUME = {"subir", "descer", "definir", "mudo", "desmudo", "ver"}
COMANDOS_BRILHO = {"subir", "descer", "definir", "ver"}
FUNCOES_HUB = {"travessuras", "letras_online", "escuta_jorge", "ilha_midia"}


def prompt_intencao(pedido):
    catalogo = "\n".join(f"- {chave}: {descricao}" for chave, descricao in FUNCOES.items())
    sistema = ("Você escolhe UMA ação do Núcleo para o pedido do usuário. Responda só com JSON, sem texto extra. "
               "Ações possíveis: "
               '{"acao": "musica", "comando": "tocar_pausar|proxima|anterior"}, '
               '{"acao": "abrir_app", "app": "nome"}, {"acao": "fechar_app", "app": "nome"}, '
               '{"acao": "capturar_tela"}, {"acao": "hub_alternar", "funcao": "travessuras|letras_online|escuta_jorge|ilha_midia", "valor": "true|false"}, '
               '{"acao": "hora"}, {"acao": "resumo_dia"}, {"acao": "status_pc"}, {"acao": "bloquear"}, '
               '{"acao": "volume", "comando": "subir|descer|definir|mudo|desmudo|ver", "nivel": "0-100"}, '
               '{"acao": "brilho", "comando": "subir|descer|definir|ver", "nivel": "0-100"}, '
               '{"acao": "energia", "comando": "desligar|reiniciar|cancelar"}. '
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
    if acao in {"hora", "resumo_dia", "status_pc", "bloquear"}:
        return {"acao": acao}
    if acao == "energia" and dados.get("comando") in COMANDOS_ENERGIA:
        return {"acao": "energia", "comando": dados["comando"], "sensivel": dados["comando"] != "cancelar"}
    if acao in {"volume", "brilho"} and dados.get("comando") in (COMANDOS_VOLUME if acao == "volume" else COMANDOS_BRILHO):
        saida = {"acao": acao, "comando": dados["comando"]}
        if isinstance(dados.get("nivel"), (int, float)):
            saida["nivel"] = max(0, min(100, int(dados["nivel"])))
        return saida
    return None
