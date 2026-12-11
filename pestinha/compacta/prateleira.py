"""Prateleira de arquivos: solte fotos e arquivos na ilha, leve-os para outra pasta depois.

Os arquivos não são copiados para cá; a prateleira só lembra o caminho (memory/prateleira.json).
"""

import uuid
from pathlib import Path

from ..store import read_json, write_json

LIMITE = 60
IMAGENS = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp"}


class Prateleira:
    def __init__(self, caminho):
        self.caminho = caminho
        dados = read_json(caminho, default=[])
        self.itens = [i for i in dados if isinstance(i, dict) and i.get("caminho")] if isinstance(dados, list) else []

    def salvar(self):
        write_json(self.caminho, self.itens[:LIMITE], indent=1)

    def adicionar(self, caminhos):
        novos = 0
        for bruto in caminhos:
            caminho = Path(str(bruto))
            if not caminho.exists() or any(i["caminho"] == str(caminho) for i in self.itens):
                continue
            self.itens.insert(0, {"id": uuid.uuid4().hex[:10], "caminho": str(caminho), "nome": caminho.name})
            novos += 1
        if novos:
            self.itens = self.itens[:LIMITE]
            self.salvar()
        return novos

    def item(self, ident):
        return next((i for i in self.itens if i.get("id") == ident), None)

    def remover(self, ident):
        antes = len(self.itens)
        self.itens = [i for i in self.itens if i.get("id") != ident]
        if antes != len(self.itens):
            self.salvar()

    def limpar_ausentes(self):
        antes = len(self.itens)
        self.itens = [i for i in self.itens if Path(i["caminho"]).exists()]
        if antes != len(self.itens):
            self.salvar()

    def listar(self):
        self.limpar_ausentes()
        saida = []
        for i in self.itens:
            caminho = Path(i["caminho"])
            saida.append({"id": i["id"], "nome": i["nome"], "pasta": caminho.is_dir(),
                          "imagem": caminho.suffix.casefold() in IMAGENS,
                          "url": caminho.as_uri() if caminho.suffix.casefold() in IMAGENS else ""})
        return saida
