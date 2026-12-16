"""Ferramentas do agente: cada uma tem nome, descrição e nível de permissão. O laço só roda o que a permissão libera."""

NIVEIS = ("livre", "pergunta_uma_vez", "sempre")


class Registro:
    def __init__(self):
        self._ferramentas = {}

    def adicionar(self, nome, descricao, nivel, executar):
        if nivel not in NIVEIS:
            raise ValueError(f"nível desconhecido: {nivel}")
        self._ferramentas[nome] = {"descricao": descricao, "nivel": nivel, "executar": executar}

    def obter(self, nome):
        return self._ferramentas.get(nome)

    def nomes(self):
        return sorted(self._ferramentas)


def executar_plano(registro, passos, pedir_permissao, limite=8):
    """Executa os passos em ordem. Para em `limite` passos. Ferramenta sem permissão é pulada e registrada."""
    resultados = []
    aprovadas = set()
    for passo in passos[:limite]:
        nome = passo.get("ferramenta")
        ferramenta = registro.obter(nome)
        if ferramenta is None:
            resultados.append({"ferramenta": nome, "ok": False, "motivo": "ferramenta desconhecida"})
            continue
        nivel = ferramenta["nivel"]
        liberada = nivel == "livre" or (nivel == "pergunta_uma_vez" and nome in aprovadas)
        if not liberada:
            if not pedir_permissao(nome, nivel):
                resultados.append({"ferramenta": nome, "ok": False, "motivo": "sem permissão"})
                continue
            if nivel == "pergunta_uma_vez":
                aprovadas.add(nome)
        resultado = ferramenta["executar"](**(passo.get("args") or {}))
        resultados.append({"ferramenta": nome, "ok": True, "resultado": resultado})
    return resultados


def construir_registro(ponte):
    """Ferramentas de consulta ligadas às funções reais do app (todas livres: só leem)."""
    from .funcoes import FUNCOES
    reg = Registro()
    reg.adicionar("listar_funcoes", "Lista as funções do app com a descrição de cada uma.", "livre",
                  lambda: sorted(FUNCOES))
    reg.adicionar("ver_auditoria", "Mostra as ações já executadas pelo Núcleo.", "livre",
                  lambda: list(ponte._auditoria))
    reg.adicionar("pedidos_anotados", "Mostra os pedidos que o Núcleo ainda não sabe fazer.", "livre",
                  lambda: list(ponte._pedidos_nao_atendidos))
    reg.adicionar("musica_atual", "Mostra a música que está tocando no Spotify.", "livre",
                  lambda: {"titulo": (getattr(ponte, "_midia_dados", None) or {}).get("titulo")})
    return reg
