"""Fluxos locais em grafo: validacao, persistencia e execucao limitada."""

import json
import math
from pathlib import Path

from ..config import EMOTION_NAMES
from ..log import log
from ..store import read_json, write_json
from .convivencia import EVENTOS

VERSAO = 1
MAX_NOS = 100
MAX_ARESTAS = 200
MAX_PASSOS = 128
MAX_EXECUCOES = 12
MAX_SEGUNDOS_ESPERA = 120
GATILHOS = set(EMOTION_NAMES) | set(EVENTOS) | {"manual", "cutucada", "carinho", "mensagem"}
ACOES = {"falar", "falar_voz", "emocao", "carinho", "painel"}
PAINEIS = {"neural", "greve", "mlp"}
OPERADORES = {"igual", "diferente", "contem", "maior", "menor"}
CAMPOS = {"evento", "mensagem", "emocao", "energia", "estimulacao", "contato", "atividade", "pausado"}

GRAFO_VAZIO = {"versao": VERSAO, "ativo": False, "configurado": False, "nos": [], "arestas": []}


def _numero(valor, padrao=0):
    if type(valor) is int:
        return valor
    if type(valor) is float and math.isfinite(valor):
        return valor
    return padrao


def _id(valor):
    texto = str(valor or "")
    return texto[:48] if texto and all(c.isalnum() or c in "-_" for c in texto) else ""


def normalizar_grafo(bruto):
    """Aceita apenas nos, portas e parametros conhecidos; nunca executa codigo do JSON."""
    if not isinstance(bruto, dict):
        return dict(GRAFO_VAZIO)
    nos, vistos = [], set()
    for item in bruto.get("nos", [])[:MAX_NOS] if isinstance(bruto.get("nos"), list) else []:
        if not isinstance(item, dict):
            continue
        ident = _id(item.get("id"))
        tipo = item.get("tipo")
        if (not ident or ident in vistos or not isinstance(tipo, str)
                or tipo not in {"gatilho", "condicao", "espera", "acao", "fim"}):
            continue
        vistos.add(ident)
        cfg = item.get("config") if isinstance(item.get("config"), dict) else {}
        bruto_cfg = cfg
        if tipo == "gatilho":
            if not isinstance(cfg.get("evento"), str) or cfg["evento"] not in GATILHOS:
                cfg = {"evento": "manual"}
            else:
                cfg = {"evento": cfg["evento"]}
        elif tipo == "condicao":
            campo = cfg.get("campo") if isinstance(cfg.get("campo"), str) and cfg["campo"] in CAMPOS else "evento"
            op = cfg.get("operador") if isinstance(cfg.get("operador"), str) and cfg["operador"] in OPERADORES else "igual"
            valor = cfg.get("valor", "")
            if type(valor) not in (str, int, float, bool):
                valor = ""
            if type(valor) is float and not math.isfinite(valor):
                valor = ""
            cfg = {"campo": campo, "operador": op, "valor": valor}
        elif tipo == "espera":
            segundos = _numero(cfg.get("segundos", 1), 1)
            cfg = {"segundos": min(MAX_SEGUNDOS_ESPERA, max(0, float(segundos)))}
        elif tipo == "acao":
            acao = cfg.get("acao") if isinstance(cfg.get("acao"), str) and cfg["acao"] in ACOES else "falar"
            texto = cfg.get("texto") if isinstance(cfg.get("texto"), str) else ""
            cfg = {"acao": acao, "texto": texto[:500]}
            if acao == "emocao":
                cfg["emocao"] = bruto_cfg.get("emocao", "contente")
                if not isinstance(cfg["emocao"], str) or cfg["emocao"] not in EMOTION_NAMES:
                    cfg["emocao"] = "contente"
                segundos = _numero(bruto_cfg.get("segundos", 2), 2)
                cfg["segundos"] = min(10, max(.1, float(segundos)))
            elif acao == "painel":
                painel = bruto_cfg.get("painel")
                cfg["painel"] = painel if isinstance(painel, str) and painel in PAINEIS else "neural"
        x, y = _numero(item.get("x")), _numero(item.get("y"))
        x = min(20_000, max(-20_000, x))
        y = min(20_000, max(-20_000, y))
        nome = item.get("nome") if isinstance(item.get("nome"), str) else ""
        nos.append({"id": ident, "tipo": tipo, "nome": nome[:60], "x": x, "y": y, "config": cfg})

    arestas, ids_aresta = [], set()
    portas = {"gatilho": {"saida"}, "condicao": {"sim", "nao"},
              "espera": {"saida"}, "acao": {"saida"}, "fim": set()}
    tipos = {n["id"]: n["tipo"] for n in nos}
    for i, a in enumerate(bruto.get("arestas", []) if isinstance(bruto.get("arestas"), list) else []):
        if len(arestas) >= MAX_ARESTAS or not isinstance(a, dict):
            break
        aid, origem, destino = _id(a.get("id")) or f"e{i}", _id(a.get("origem")), _id(a.get("destino"))
        porta = a.get("porta") if isinstance(a.get("porta"), str) else "saida"
        if (aid in ids_aresta or origem not in tipos or destino not in tipos
                or origem == destino or tipos[destino] == "gatilho"
                or porta not in portas[tipos[origem]]):
            continue
        ids_aresta.add(aid)
        arestas.append({"id": aid, "origem": origem, "destino": destino, "porta": porta})
    return {"versao": VERSAO, "ativo": bruto.get("ativo") is True,
            "configurado": bruto.get("configurado") is True, "nos": nos, "arestas": arestas}


class FluxoGrafo:
    """Executor de workflows: apenas eventos e acoes locais explicitamente permitidos."""

    eventos_permitidos = GATILHOS

    def __init__(self, caminho, executar_acao, agendar, obter_contexto):
        self.caminho = Path(caminho)
        self.executar_acao = executar_acao
        self.agendar = agendar
        self.obter_contexto = obter_contexto
        self.grafo = dict(GRAFO_VAZIO)
        self._ativas = 0

    def carregar(self):
        dados = read_json(self.caminho, default=GRAFO_VAZIO)
        self.grafo = normalizar_grafo(dados)

    def definir(self, dados, salvar=False):
        self.grafo = normalizar_grafo(dados)
        if salvar:
            write_json(self.caminho, self.grafo, indent=1)

    def exportar(self):
        return json.dumps(self.grafo, ensure_ascii=False)

    def disparar(self, evento, contexto=None, forcar=False):
        if (not self.grafo["ativo"] and not forcar) or self._ativas >= MAX_EXECUCOES:
            return False
        contexto = dict(contexto or self.obter_contexto())
        contexto["evento"] = evento
        mapa = {n["id"]: n for n in self.grafo["nos"]}
        arestas = tuple(self.grafo["arestas"])
        entradas = [n for n in mapa.values()
                    if n["tipo"] == "gatilho" and n["config"]["evento"] == evento]
        if not entradas:
            return False
        self._ativas += 1
        execucao = {"passos": 0, "pendentes": len(entradas), "ativa": True}
        for no in entradas:
            self._seguir(no["id"], "saida", mapa, arestas, contexto, execucao)
        return True

    def _fechar_caminho(self, execucao):
        if not execucao["ativa"]:
            return
        execucao["pendentes"] -= 1
        if execucao["pendentes"] <= 0:
            execucao["ativa"] = False
            self._ativas = max(0, self._ativas - 1)

    def _seguir(self, origem, porta, mapa, arestas, contexto, execucao):
        if not execucao["ativa"]:
            return
        if execucao["passos"] >= MAX_PASSOS:
            self._fechar_caminho(execucao)
            return
        proximos = [a["destino"] for a in arestas
                    if a["origem"] == origem and a["porta"] == porta]
        if not proximos:
            self._fechar_caminho(execucao)
            return
        for indice, destino in enumerate(proximos):
            if indice:
                execucao["pendentes"] += 1
            execucao["passos"] += 1
            no = mapa.get(destino)
            if no is None:
                self._fechar_caminho(execucao)
                continue
            if no["tipo"] == "fim":
                self._fechar_caminho(execucao)
                continue
            if no["tipo"] == "condicao":
                cfg = no["config"]
                ok = _comparar(contexto.get(cfg["campo"]), cfg["operador"], cfg["valor"])
                self._seguir(no["id"], "sim" if ok else "nao", mapa, arestas, contexto, execucao)
            elif no["tipo"] == "espera":
                ms = int(no["config"]["segundos"] * 1000)
                try:
                    self.agendar(ms, lambda n=no, c=contexto, r=execucao, a=arestas:
                                 self._seguir(n["id"], "saida", mapa, a, c, r))
                except Exception as error:
                    log(f"[grafo] espera {no['id']} falhou: {error}")
                    self._fechar_caminho(execucao)
            else:
                if no["tipo"] == "acao":
                    try:
                        self.executar_acao(no["config"], contexto)
                    except Exception as error:
                        log(f"[grafo] acao {no['id']} falhou: {error}")
                        self._fechar_caminho(execucao)
                        continue
                self._seguir(no["id"], "saida", mapa, arestas, contexto, execucao)


def _comparar(atual, operador, esperado):
    if operador == "igual":
        return atual == esperado
    if operador == "diferente":
        return atual != esperado
    if operador == "contem":
        return isinstance(atual, str) and str(esperado).casefold() in atual.casefold()
    try:
        a, b = float(atual), float(esperado)
    except (OverflowError, TypeError, ValueError):
        return False
    return a > b if operador == "maior" else a < b
