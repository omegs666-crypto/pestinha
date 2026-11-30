"""Persona do pet: o diagrama de reações (falas, gestos, emoções e reações a você).

Usa o motor de grafos. Os gatilhos e ações são a lista permitida do pet; os modelos são exemplos
prontos (inclusive reações adversas) que você insere e edita. Ao primeiro uso, as reações antigas
(memory/pets/<pet>/reacoes.json) são convertidas para o grafo; o arquivo antigo fica intacto.
"""

from ..config import EMOTION_NAMES
from ..mind.convivencia import EVENTOS, PADRAO, normalizar_regras
from ..store import read_json
from .motor import Especificacao, Motor

MAX_FALA = 160
TONS = [{"id": "calmo", "nome": "Calmo"}, {"id": "alerta", "nome": "Alerta"}]
EMOCOES = [{"id": k, "nome": v.capitalize()} for k, v in EMOTION_NAMES.items() if k != "dormindo"]
GESTOS = [{"id": "cutucada", "nome": "Recuo (cutucada)"}, {"id": "carinho", "nome": "Abraço (carinho)"},
          {"id": "arremesso", "nome": "Moinho (arremesso)"}, {"id": "dispensa", "nome": "Empurrão (dispensa)"},
          {"id": "preso", "nome": "Batendo na parede (preso)"}, {"id": "fuga", "nome": "Debandada (fuga)"},
          {"id": "assustado", "nome": "Sobressalto"}]
CAMPO_TEXTO = {"chave": "texto", "rotulo": "Fala", "tipo": "texto", "padrao": "", "max": MAX_FALA}
CAMPO_TOM = {"chave": "tom", "rotulo": "Tom", "tipo": "opcao", "opcoes": TONS, "padrao": "calmo"}
GATILHOS = {**{k: v.capitalize() for k, v in EMOTION_NAMES.items() if k != "dormindo"}, **EVENTOS,
            "cutucada": "Você cutucou", "carinho": "Você fez carinho"}
REACOES = ("cutucada", "carinho", "atencao")       # o que conta como você reagindo
ACOES = {
    "falar": {"nome": "Fala no balão", "campos": [CAMPO_TEXTO, CAMPO_TOM]},
    "falar_voz": {"nome": "Fala no balão e em voz", "campos": [CAMPO_TEXTO, CAMPO_TOM]},
    "emocao": {"nome": "Expressa emoção", "campos": [
        {"chave": "emocao", "rotulo": "Emoção", "tipo": "opcao", "opcoes": EMOCOES, "padrao": "bravo"},
        {"chave": "segundos", "rotulo": "Duração (s)", "tipo": "numero", "min": 0.5, "max": 10, "padrao": 2}]},
    "carinho": {"nome": "Fica feliz", "campos": []},
    "gesto": {"nome": "Gesto dos braços", "campos": [
        {"chave": "gesto", "rotulo": "Gesto", "tipo": "opcao", "opcoes": GESTOS, "padrao": "cutucada"}]},
}
CAMPOS = {"evento": "Evento", "emocao": "Emoção"}


def _no(ref, tipo, x, y, **config):
    return {"ref": ref, "tipo": tipo, "x": x, "y": y, "config": config}


MODELOS = [
    {"id": "bronca-cutucadas", "nome": "Bronca por cutucadas",
     "descricao": "Se você cutucar de novo em 6 s, ele fica bravo e reclama.",
     "nos": [_no("g", "gatilho", 0, 0, evento="cutucada", filtro=""),
             _no("w", "esperar_reacao", 260, 0, segundos=6),
             _no("b", "acao", 520, -50, acao="emocao", emocao="bravo", segundos=3),
             _no("f", "acao", 780, -50, acao="falar", texto="Para de me cutucar!", tom="alerta"),
             _no("z", "fim", 1040, -50),
             _no("n", "fim", 520, 110)],
     "arestas": [["g", "saida", "w"], ["w", "sim", "b"], ["b", "saida", "f"], ["f", "saida", "z"], ["w", "nao", "n"]]},
    {"id": "manha-carinho", "nome": "Manhoso depois do carinho",
     "descricao": "Depois do carinho, se você não repetir em 10 s, ele fica triste.",
     "nos": [_no("g", "gatilho", 0, 0, evento="carinho", filtro=""),
             _no("f", "acao", 260, 0, acao="falar", texto="Mais carinho, por favor...", tom="calmo"),
             _no("w", "esperar_reacao", 520, 0, segundos=10),
             _no("s", "acao", 780, -110, acao="gesto", gesto="carinho"),
             _no("t", "acao", 780, 90, acao="emocao", emocao="triste", segundos=2),
             _no("c", "acao", 1020, 90, acao="falar", texto="Cadê o carinho?", tom="alerta"),
             _no("z", "fim", 1260, -110), _no("y", "fim", 1260, 90)],
     "arestas": [["g", "saida", "f"], ["f", "saida", "w"], ["w", "sim", "s"], ["s", "saida", "z"],
                 ["w", "nao", "t"], ["t", "saida", "c"], ["c", "saida", "y"]]},
]


def especificacao():
    return Especificacao(GATILHOS, ACOES, CAMPOS, reacoes=REACOES, modelos=MODELOS, ia=True)


class Persona(Motor):
    """O diagrama do pet. `ia` diz se as falas do pet podem ser criadas pelo Ollama local."""

    @property
    def ia(self):
        return self.grafo.get("ia") is not False


def migrar_reacoes(caminho_antigo):
    """Converte reacoes.json (formato antigo: regras) para o grafo. Sem arquivo antigo, usa o padrão do app."""
    dados = read_json(caminho_antigo, default=None)
    if isinstance(dados, dict):
        regras, ia = normalizar_regras(dados.get("regras")), dados.get("ia") is not False
    else:
        regras, ia = normalizar_regras(PADRAO["regras"]), True
    nos, arestas = [], []

    def no(tipo, x, y, **config):
        nos.append({"id": f"{tipo.replace('_', '-')}-{len(nos) + 1}", "tipo": tipo, "nome": "",
                    "x": x, "y": y, "config": config})
        return nos[-1]["id"]

    def ligar(origem, porta, destino):
        arestas.append({"id": f"e{len(arestas) + 1}", "origem": origem, "porta": porta, "destino": destino})

    def ramo(saida, tom, x, y):
        if saida["acao"] == "carinho":
            atual = no("acao", x, y, acao="carinho")
        elif saida["acao"] in ("falar", "falar_voz") and saida["texto"]:
            atual = no("acao", x, y, acao=saida["acao"], texto=saida["texto"], tom=tom)
        else:
            return no("fim", x, y)
        ligar(atual, "saida", no("fim", x + 240, y))
        return atual

    for linha, regra in enumerate(regras):
        y = 80 + linha * 240
        atual = no("gatilho", 60, y, evento=regra["gatilho"], filtro="")
        if regra["texto"]:
            fala = no("acao", 330, y, acao="falar_voz" if regra["voz"] else "falar", texto=regra["texto"], tom=regra["tom"])
            ligar(atual, "saida", fala)
            atual = fala
        espera = no("esperar_reacao", 600, y, segundos=regra["espera"])
        ligar(atual, "saida", espera)
        ligar(espera, "sim", ramo(regra["sim"], regra["tom"], 880, y))
        ligar(espera, "nao", ramo(regra["nao"], regra["tom"], 880, y + 120))
    return {"versao": 2, "ativo": True, "ia": ia, "nos": nos, "arestas": arestas}


def criar_persona(caminho, caminho_antigo, executar, agendar, contexto):
    return Persona(caminho, especificacao(), lambda: migrar_reacoes(caminho_antigo), executar, agendar, contexto)
