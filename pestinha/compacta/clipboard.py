"""Histórico do que você copia (só texto, desligado por padrão). Fica em memory/clipboard.json."""

import time
import uuid

from ..store import read_json, write_json

LIMITE = 60
TAMANHO_MAX = 8_000


class Historico:
    def __init__(self, caminho):
        self.caminho = caminho
        dados = read_json(caminho, default=[])
        self.itens = [i for i in dados if isinstance(i, dict) and i.get("texto")] if isinstance(dados, list) else []

    def salvar(self):
        write_json(self.caminho, self.itens)

    def adicionar(self, texto):
        texto = str(texto or "")
        if not texto.strip() or len(texto) > TAMANHO_MAX:
            return False
        existente = next((i for i in self.itens if i["texto"] == texto), None)
        self.itens = [i for i in self.itens if i["texto"] != texto]
        self.itens.insert(0, {"id": existente["id"] if existente else uuid.uuid4().hex[:10], "texto": texto,
                              "fixo": bool(existente and existente.get("fixo")), "quando": time.time()})
        fixos = [i for i in self.itens if i.get("fixo")]
        soltos = [i for i in self.itens if not i.get("fixo")][:max(0, LIMITE - len(fixos))]
        self.itens = fixos + soltos
        self.salvar()
        return True

    def item(self, ident):
        return next((i for i in self.itens if i["id"] == ident), None)

    def fixar(self, ident):
        item = self.item(ident)
        if item:
            item["fixo"] = not item.get("fixo")
            self.itens.sort(key=lambda i: (not i.get("fixo"), -float(i.get("quando") or 0)))
            self.salvar()

    def remover(self, ident):
        self.itens = [i for i in self.itens if i["id"] != ident]
        self.salvar()

    def limpar(self):
        self.itens = [i for i in self.itens if i.get("fixo")]
        self.salvar()
