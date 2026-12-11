"""Papéis de parede: fotos livres (Unsplash, via Picsum), suas imagens e a biblioteca local do
Wallpaper Engine, se instalado.

Fontes escolhidas pelos direitos: as fotos do Picsum seguem a licença Unsplash (uso livre); imagens
do usuário ficam no PC; os itens do Wallpaper Engine são só listados e abertos pelo próprio
programa (que o usuário comprou) — nada é copiado nem redistribuído.
"""

import ctypes
import json
import os
import re
import sys
from datetime import date
from pathlib import Path

import requests

PICSUM = "https://picsum.photos"
WALLPAPER_ENGINE_APP = "431960"
IMAGENS = {".png", ".jpg", ".jpeg", ".bmp", ".webp"}
SPI_SETDESKWALLPAPER = 20
TIMEOUT_S = 15


def picsum_lista(pagina=1, limite=24, sessao=None):
    sessao = sessao or requests
    resposta = sessao.get(f"{PICSUM}/v2/list", params={"page": int(pagina), "limit": int(limite)}, timeout=TIMEOUT_S)
    resposta.raise_for_status()
    return [{"id": f"ps-{i['id']}", "autor": str(i.get("author") or "")[:60],
             "miniatura": f"{PICSUM}/id/{int(i['id'])}/320/180", "fonte": "Unsplash"}
            for i in resposta.json() if str(i.get("id", "")).isdigit()]


def url_picsum(ident, largura, altura, hoje=None):
    if ident == "diario":
        return f"{PICSUM}/seed/pestinha-{(hoje or date.today()).isoformat()}/{largura}/{altura}"
    m = re.fullmatch(r"ps-(\d+)", str(ident))
    return f"{PICSUM}/id/{m.group(1)}/{largura}/{altura}" if m else None


def baixar(url, destino, sessao=None):
    sessao = sessao or requests
    resposta = sessao.get(url, timeout=TIMEOUT_S)
    resposta.raise_for_status()
    if not resposta.headers.get("content-type", "image/jpeg").startswith("image/"):
        raise ValueError("não é imagem")
    destino = Path(destino)
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_bytes(resposta.content)
    return destino


def suas_imagens(pastas, limite=48):
    saida = []
    for pasta in pastas:
        pasta = Path(pasta)
        if not pasta.is_dir():
            continue
        for arquivo in sorted(pasta.iterdir(), key=lambda a: a.stat().st_mtime, reverse=True):
            if arquivo.suffix.casefold() in IMAGENS:
                saida.append({"id": f"arq-{len(saida)}", "caminho": str(arquivo), "miniatura": arquivo.as_uri(),
                              "autor": arquivo.name, "fonte": "Suas imagens"})
                if len(saida) >= limite:
                    return saida
    return saida


def _pastas_steam():
    if sys.platform != "win32":
        return []
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as chave:
            steam = Path(winreg.QueryValueEx(chave, "SteamPath")[0])
    except OSError:
        return []
    pastas = [steam]
    vdf = steam / "steamapps" / "libraryfolders.vdf"
    try:
        pastas += [Path(p.replace("\\\\", "\\")) for p in re.findall(r'"path"\s+"([^"]+)"', vdf.read_text("utf-8"))]
    except OSError:
        pass
    return list(dict.fromkeys(pastas))


def wallpaper_engine(bibliotecas=None, limite=60):
    """Itens do Workshop já baixados pelo Wallpaper Engine: título, tipo e prévia."""
    saida, executavel = [], None
    for biblioteca in bibliotecas if bibliotecas is not None else _pastas_steam():
        programa = Path(biblioteca) / "steamapps" / "common" / "wallpaper_engine"
        for nome in ("wallpaper64.exe", "wallpaper32.exe"):
            if (programa / nome).exists():
                executavel = executavel or str(programa / nome)
        conteudo = Path(biblioteca) / "steamapps" / "workshop" / "content" / WALLPAPER_ENGINE_APP
        if not conteudo.is_dir():
            continue
        for pasta in conteudo.iterdir():
            projeto = pasta / "project.json"
            try:
                dados = json.loads(projeto.read_text(encoding="utf-8-sig"))
            except (OSError, ValueError):
                continue
            previa = pasta / str(dados.get("preview") or "preview.jpg")
            saida.append({"id": f"we-{pasta.name}", "projeto": str(projeto), "autor": str(dados.get("title") or pasta.name)[:60],
                          "tipo": str(dados.get("type") or "").casefold(), "fonte": "Wallpaper Engine",
                          "miniatura": previa.as_uri() if previa.exists() else ""})
            if len(saida) >= limite:
                return saida, executavel
    return saida, executavel


def aplicar_imagem(caminho):
    if sys.platform != "win32":
        return False
    return bool(ctypes.windll.user32.SystemParametersInfoW(SPI_SETDESKWALLPAPER, 0, str(caminho), 3))


def pasta_imagens():
    return Path(os.environ.get("USERPROFILE", str(Path.home()))) / "Pictures"
