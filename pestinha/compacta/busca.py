"""Busca da ilha: programas do Menu Iniciar, páginas de Configurações e arquivos recentes.

Só abre o que ela mesma listou (por id); a página nunca manda um caminho arbitrário para executar.
"""

import os
import unicodedata
from pathlib import Path

from ..store import read_json, write_json

CONFIGURACOES = [
    ("Wi-Fi", "ms-settings:network-wifi"), ("Bluetooth", "ms-settings:bluetooth"),
    ("Tela e brilho", "ms-settings:display"), ("Som", "ms-settings:sound"),
    ("Luz noturna", "ms-settings:nightlight"), ("Bateria e energia", "ms-settings:powersleep"),
    ("Notificações", "ms-settings:notifications"), ("Plano de fundo", "ms-settings:personalization-background"),
    ("Aplicativos instalados", "ms-settings:appsfeatures"), ("Armazenamento", "ms-settings:storagesense"),
    ("Windows Update", "ms-settings:windowsupdate"), ("Mouse", "ms-settings:mousetouchpad"),
    ("Teclado e idioma", "ms-settings:regionlanguage"), ("Privacidade", "ms-settings:privacy"),
    ("Contas", "ms-settings:yourinfo"), ("Foco", "ms-settings:focus"),
]
EXTENSOES_APP = {".lnk", ".url", ".appref-ms"}
MAX_RESULTADOS = 12
MAX_RECENTES = 10


def normalizar(texto):
    return "".join(c for c in unicodedata.normalize("NFD", str(texto)) if unicodedata.category(c) != "Mn").casefold()


def pastas_menu_iniciar(ambiente=os.environ):
    pastas = []
    for chave in ("ProgramData", "APPDATA"):
        base = ambiente.get(chave)
        if base:
            pastas.append(Path(base) / "Microsoft" / "Windows" / "Start Menu" / "Programs")
    return pastas


def pasta_recentes(ambiente=os.environ):
    base = ambiente.get("APPDATA")
    return Path(base) / "Microsoft" / "Windows" / "Recent" if base else None


class Busca:
    def __init__(self, caminho_recentes, ambiente=os.environ):
        self.caminho_recentes = caminho_recentes
        self.ambiente = ambiente
        self._apps = None
        self._ultimos = {}
        dados = read_json(caminho_recentes, default=[])
        self.recentes = [r for r in dados if isinstance(r, dict) and r.get("alvo")] if isinstance(dados, list) else []

    def _indexar(self):
        apps = {}
        for pasta in pastas_menu_iniciar(self.ambiente):
            if not pasta.is_dir():
                continue
            for arquivo in pasta.rglob("*"):
                if arquivo.suffix.casefold() in EXTENSOES_APP and "uninstall" not in arquivo.stem.casefold() \
                        and "desinstalar" not in arquivo.stem.casefold():
                    apps.setdefault(normalizar(arquivo.stem), (arquivo.stem, str(arquivo)))
        self._apps = sorted(apps.values(), key=lambda a: normalizar(a[0]))

    def _registrar(self, itens):
        self._ultimos = {}
        for n, item in enumerate(itens):
            item["id"] = f"r{n}"
            self._ultimos[item["id"]] = item
        return itens

    def buscar(self, consulta):
        consulta = normalizar(" ".join(str(consulta or "").split()))[:80]
        if not consulta:
            return self._registrar([dict(r) for r in self.recentes[:MAX_RECENTES]])
        if self._apps is None:
            self._indexar()
        achados = []
        for nome, alvo in self._apps:
            n = normalizar(nome)
            if consulta in n:
                achados.append((0 if n.startswith(consulta) else 1, {"nome": nome, "tipo": "app", "alvo": alvo}))
        for nome, uri in CONFIGURACOES:
            if consulta in normalizar(nome):
                achados.append((2, {"nome": nome, "tipo": "config", "alvo": uri}))
        recentes = pasta_recentes(self.ambiente)
        if recentes and recentes.is_dir() and len(achados) < MAX_RESULTADOS:
            for arquivo in sorted(recentes.glob("*.lnk"), key=lambda a: a.stat().st_mtime, reverse=True)[:400]:
                if consulta in normalizar(arquivo.stem):
                    achados.append((3, {"nome": arquivo.stem, "tipo": "arquivo", "alvo": str(arquivo)}))
        achados.sort(key=lambda a: (a[0], normalizar(a[1]["nome"])))
        return self._registrar([item for _p, item in achados[:MAX_RESULTADOS]])

    def item(self, ident):
        return self._ultimos.get(ident)

    def lembrar(self, item):
        registro = {"nome": item["nome"], "tipo": item["tipo"], "alvo": item["alvo"]}
        self.recentes = [registro] + [r for r in self.recentes if r.get("alvo") != item["alvo"]]
        self.recentes = self.recentes[:MAX_RECENTES]
        write_json(self.caminho_recentes, self.recentes, indent=1)

    def esquecer(self, ident=None):
        item = self.item(ident) if ident else None
        self.recentes = [r for r in self.recentes if item and r.get("alvo") != item["alvo"]]
        write_json(self.caminho_recentes, self.recentes, indent=1)
