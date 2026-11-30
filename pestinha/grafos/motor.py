"""Motor de grafos: valida um fluxo (nós, portas, arestas) e o executa só com ações de uma lista permitida.

Serve a dois diagramas independentes (Persona do pet e Automações). Cada diagrama traz a sua
Especificacao: gatilhos, ações com campos tipados, campos de condição e tipos de nó. O motor nunca
avalia texto como código: um nó tem tipo fixo e cada ação recebe só os campos declarados.
"""

import math
import re
from pathlib import Path

from ..log import log
from ..store import read_json, write_json

VERSAO = 2
MAX_NOS = 100
MAX_ARESTAS = 200
MAX_PASSOS = 128
MAX_EXECUCOES = 12
MAX_ESPERA_S = 120
MAX_TEXTO = 500
PORTAS = {"gatilho": ("saida",), "condicao": ("sim", "nao"), "espera": ("saida",),
          "esperar_reacao": ("sim", "nao"), "acao": ("saida",), "fim": ()}
NOMES_TIPOS = {"gatilho": "Gatilho", "condicao": "Condição", "espera": "Esperar",
               "esperar_reacao": "Esperar reação", "acao": "Ação", "fim": "Fim"}
OPERADORES = {"igual": "é igual a", "diferente": "é diferente de", "contem": "contém"}
ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,48}$")


class Especificacao:
    """O que um diagrama pode usar: gatilhos, ações (com campos validados), campos de condição e tipos de nó."""

    def __init__(self, gatilhos, acoes, campos, reacoes=(), modelos=(), ia=False):
        self.gatilhos = dict(gatilhos)
        self.acoes = dict(acoes)
        self.campos = dict(campos)
        self.reacoes = frozenset(reacoes)
        self.modelos = list(modelos)
        self.ia = ia
        self.tipos = {t: p for t, p in PORTAS.items() if t != "esperar_reacao" or self.reacoes}

    def catalogo(self):
        return {
            "tipos": [{"id": t, "nome": NOMES_TIPOS[t], "portas": list(p)} for t, p in self.tipos.items()],
            "gatilhos": [{"id": k, "nome": v} for k, v in self.gatilhos.items()],
            "acoes": [{"id": k, "nome": v["nome"], "campos": v["campos"]} for k, v in self.acoes.items()],
            "campos": [{"id": k, "nome": v} for k, v in self.campos.items()],
            "operadores": [{"id": k, "nome": v} for k, v in OPERADORES.items()],
            "reacoes": sorted(self.reacoes), "ia": self.ia, "modelos": self.modelos,
        }


def _texto(bruto, limite=MAX_TEXTO):
    return bruto.strip()[:limite] if isinstance(bruto, str) else ""


def _numero(bruto, padrao, minimo, maximo):
    if type(bruto) not in (int, float) or not math.isfinite(bruto):
        bruto = padrao
    return min(maximo, max(minimo, float(bruto)))


def _escolha(bruto, opcoes, padrao):
    return bruto if isinstance(bruto, str) and bruto in opcoes else padrao


def _id(bruto):
    texto = bruto if isinstance(bruto, str) else ""
    return texto if ID_RE.match(texto) else ""


def _valor_campo(campo, bruto):
    tipo = campo["tipo"]
    if tipo == "numero":
        return _numero(bruto, campo["padrao"], campo["min"], campo["max"])
    if tipo == "opcao":
        return _escolha(bruto, {o["id"] for o in campo["opcoes"]}, campo["padrao"])
    if tipo == "app":
        return _id(bruto)
    return _texto(bruto, campo.get("max", MAX_TEXTO))


def _config(tipo, cfg, spec):
    if tipo == "gatilho":
        return {"evento": _escolha(cfg.get("evento"), spec.gatilhos, "manual"), "filtro": _texto(cfg.get("filtro"), 80)}
    if tipo == "condicao":
        return {"campo": _escolha(cfg.get("campo"), spec.campos, next(iter(spec.campos))),
                "operador": _escolha(cfg.get("operador"), OPERADORES, "igual"),
                "valor": _texto(cfg.get("valor"), 200)}
    if tipo in ("espera", "esperar_reacao"):
        return {"segundos": _numero(cfg.get("segundos"), 3, 0 if tipo == "espera" else 1, MAX_ESPERA_S)}
    if tipo == "acao":
        acao = _escolha(cfg.get("acao"), spec.acoes, next(iter(spec.acoes)))
        saida = {"acao": acao}
        for campo in spec.acoes[acao]["campos"]:
            saida[campo["chave"]] = _valor_campo(campo, cfg.get(campo["chave"]))
        return saida
    return {}


def normalizar(bruto, spec):
    """Aceita só nós, portas e configurações conhecidas; o resto é descartado sem erro."""
    bruto = bruto if isinstance(bruto, dict) else {}
    nos, vistos = [], set()
    for item in (bruto.get("nos") if isinstance(bruto.get("nos"), list) else [])[:MAX_NOS]:
        if not isinstance(item, dict):
            continue
        ident, tipo = _id(item.get("id")), item.get("tipo")
        if not ident or ident in vistos or not isinstance(tipo, str) or tipo not in spec.tipos:
            continue
        vistos.add(ident)
        cfg = item.get("config") if isinstance(item.get("config"), dict) else {}
        nos.append({"id": ident, "tipo": tipo, "nome": _texto(item.get("nome"), 60),
                    "x": _numero(item.get("x"), 0, -20_000, 20_000), "y": _numero(item.get("y"), 0, -20_000, 20_000),
                    "config": _config(tipo, cfg, spec)})
    tipos = {n["id"]: n["tipo"] for n in nos}
    arestas, ids = [], set()
    for i, a in enumerate(bruto.get("arestas") if isinstance(bruto.get("arestas"), list) else []):
        if len(arestas) >= MAX_ARESTAS:
            break
        if not isinstance(a, dict):
            continue
        aid, origem, destino = _id(a.get("id")) or f"e{i}", _id(a.get("origem")), _id(a.get("destino"))
        porta = a.get("porta") if isinstance(a.get("porta"), str) else "saida"
        if (aid in ids or origem not in tipos or destino not in tipos or origem == destino
                or tipos[destino] == "gatilho" or porta not in spec.tipos[tipos[origem]]):
            continue
        ids.add(aid)
        arestas.append({"id": aid, "origem": origem, "destino": destino, "porta": porta})
    saida = {"versao": VERSAO, "ativo": bruto.get("ativo") is True, "nos": nos, "arestas": arestas}
    if spec.ia:
        saida["ia"] = bruto.get("ia") is not False
    return saida


def _comparar(atual, operador, esperado):
    atual = "" if atual is None else str(atual)
    if operador == "contem":
        return esperado.casefold() in atual.casefold()
    igual = atual.casefold() == esperado.casefold()
    return igual if operador == "igual" else not igual


class _Corrida:
    """Uma execução disparada por um gatilho. Conta os caminhos abertos para saber quando termina."""

    def __init__(self, contexto, mapa, arestas, caminhos):
        self.contexto, self.mapa, self.arestas = contexto, mapa, arestas
        self.passos, self.caminhos, self.ativa = 0, caminhos, True


class _Espera:
    """Um nó esperar_reacao aguardando: vira 'sim' se você reagir a tempo, 'não' se o tempo acabar."""

    def __init__(self, corrida, no):
        self.corrida, self.no = corrida, no


class Motor:
    """Carrega, valida, salva e executa um diagrama. `executar(config, contexto)` faz a ação já validada."""

    def __init__(self, caminho, spec, padrao, executar, agendar, contexto):
        self.caminho, self.spec, self._padrao = Path(caminho), spec, padrao
        self.executar, self.agendar, self.contexto = executar, agendar, contexto
        self.grafo = normalizar({}, spec)
        self._ativas = 0
        self._esperas = []

    def carregar(self):
        dados = read_json(self.caminho, default=None)
        if dados is None:
            self.definir(self._padrao(), salvar=True)
        else:
            self.definir(dados)

    def definir(self, bruto, salvar=False):
        for espera in self._esperas:
            self._fechar(espera.corrida)
        self._esperas = []
        self.grafo = normalizar(bruto, self.spec)
        if salvar:
            self.salvar()

    def salvar(self):
        try:
            write_json(self.caminho, self.grafo, indent=1)
        except OSError as error:
            log(f"[grafo] não salvou {self.caminho.name}: {error}")

    def exportar(self):
        return {"grafo": self.grafo, "catalogo": self.spec.catalogo()}

    def disparar(self, evento, contexto=None, forcar=False):
        """Um gatilho aconteceu: inicia todas as execuções que começam nele (se o diagrama estiver ativo)."""
        if (not self.grafo["ativo"] and not forcar) or self._ativas >= MAX_EXECUCOES:
            return False
        ctx = dict(self.contexto(evento) if contexto is None else contexto)
        ctx["evento"] = evento
        texto = str(ctx.get("texto", "")).casefold()
        mapa = {n["id"]: n for n in self.grafo["nos"]}
        entradas = [n for n in mapa.values() if n["tipo"] == "gatilho" and n["config"]["evento"] == evento
                    and (not n["config"]["filtro"] or n["config"]["filtro"].casefold() in texto)]
        if not entradas:
            return False
        self._ativas += 1
        corrida = _Corrida(ctx, mapa, tuple(self.grafo["arestas"]), len(entradas))
        for no in entradas:
            self._seguir(corrida, no["id"], "saida")
        return True

    def reagiu(self, evento):
        """Você reagiu (ex.: cutucou de novo): as esperas por reação seguem o ramo sim."""
        if not self.grafo["ativo"] or evento not in self.spec.reacoes:
            return 0
        esperando, self._esperas = self._esperas, []
        for espera in esperando:
            self._seguir(espera.corrida, espera.no["id"], "sim")
        return len(esperando)

    def _seguir(self, corrida, origem, porta):
        if not corrida.ativa:
            return
        proximos = [a["destino"] for a in corrida.arestas if a["origem"] == origem and a["porta"] == porta]
        if corrida.passos >= MAX_PASSOS:
            proximos = []
        if not proximos:
            return self._fechar(corrida)
        for i, destino in enumerate(proximos):
            if i:
                corrida.caminhos += 1
            corrida.passos += 1
            no = corrida.mapa.get(destino)
            if no is None or no["tipo"] == "fim":
                self._fechar(corrida)
            else:
                self._no(corrida, no)

    def _no(self, corrida, no):
        tipo, cfg = no["tipo"], no["config"]
        if tipo == "condicao":
            ok = _comparar(corrida.contexto.get(cfg["campo"]), cfg["operador"], cfg["valor"])
            return self._seguir(corrida, no["id"], "sim" if ok else "nao")
        if tipo == "espera":
            return self._adiar(corrida, cfg["segundos"], lambda: self._seguir(corrida, no["id"], "saida"))
        if tipo == "esperar_reacao":
            espera = _Espera(corrida, no)
            self._esperas.append(espera)
            return self._adiar(corrida, cfg["segundos"], lambda: self._expirar(espera))
        if tipo == "acao":
            try:
                self.executar(cfg, corrida.contexto)
            except Exception as error:
                log(f"[grafo] ação {no['id']} falhou: {error}")
                return self._fechar(corrida)
        self._seguir(corrida, no["id"], "saida")

    def _adiar(self, corrida, segundos, acao):
        try:
            self.agendar(int(segundos * 1000), lambda: acao() if corrida.ativa else None)
        except Exception as error:
            log(f"[grafo] espera falhou: {error}")
            self._fechar(corrida)

    def _expirar(self, espera):
        if espera not in self._esperas:
            return
        self._esperas.remove(espera)
        self._seguir(espera.corrida, espera.no["id"], "nao")

    def _fechar(self, corrida):
        if not corrida.ativa:
            return
        corrida.caminhos -= 1
        if corrida.caminhos <= 0:
            corrida.ativa = False
            self._ativas = max(0, self._ativas - 1)
