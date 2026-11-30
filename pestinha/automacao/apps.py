"""Aplicativos que as automações podem abrir e fechar: só os que você cadastrou (lista explícita).

A automação escolhe um app pelo id; o caminho nunca vem do diagrama. Abrir usa só o caminho do
executável (sem shell). Fechar pede o encerramento normal (taskkill sem /F), como o botão X.
"""

import re
import subprocess
from pathlib import Path

from ..log import log
from ..store import read_json, write_json

MAX_APPS = 50
MAX_CAMINHO = 260
ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,48}$")


class Apps:
    def __init__(self, caminho):
        self.caminho = Path(caminho)
        self.itens = []

    def carregar(self):
        self.definir(read_json(self.caminho, default=[]))

    def definir(self, bruto, salvar=False):
        bruto = bruto.get("apps") if isinstance(bruto, dict) else bruto
        itens, ids = [], set()
        for item in (bruto if isinstance(bruto, list) else [])[:MAX_APPS]:
            if not isinstance(item, dict):
                continue
            ident = item.get("id") if isinstance(item.get("id"), str) and ID_RE.match(item["id"]) else ""
            caminho = item.get("caminho") if isinstance(item.get("caminho"), str) else ""
            if not ident or ident in ids or not _caminho_valido(caminho):
                continue
            ids.add(ident)
            nome = item.get("nome") if isinstance(item.get("nome"), str) else ""
            itens.append({"id": ident, "nome": (nome.strip() or Path(caminho).stem)[:40], "caminho": caminho})
        self.itens = itens
        if salvar:
            self.salvar()

    def exportar(self):
        return {"apps": self.itens}

    def salvar(self):
        try:
            write_json(self.caminho, self.itens, indent=1)
        except OSError as error:
            log(f"[automação] não salvou os apps: {error}")

    def _item(self, ident):
        return next((i for i in self.itens if i["id"] == ident), None)

    def abrir(self, ident):
        item = self._item(ident)
        if item is None or not Path(item["caminho"]).is_file():
            log(f"[automação] app não encontrado para abrir: {ident}")
            return False
        subprocess.Popen([item["caminho"]], close_fds=True)
        return True

    def fechar(self, ident):
        item = self._item(ident)
        if item is None:
            log(f"[automação] app não cadastrado para fechar: {ident}")
            return False
        try:
            subprocess.run(["taskkill", "/IM", Path(item["caminho"]).name], capture_output=True, timeout=10)
        except (OSError, subprocess.SubprocessError) as error:
            log(f"[automação] não fechou {item['nome']}: {error}")
            return False
        return True


def _caminho_valido(caminho):
    return (0 < len(caminho) <= MAX_CAMINHO and Path(caminho).is_absolute()
            and caminho.lower().endswith(".exe") and "*" not in caminho and "?" not in caminho)
