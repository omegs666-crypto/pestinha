"""Notas: um bloco de texto que se salva sozinho em memory/notas.md."""

from pathlib import Path

LIMITE = 200_000


def ler(caminho):
    try:
        return Path(caminho).read_text(encoding="utf-8")[:LIMITE]
    except OSError:
        return ""


def gravar(caminho, texto):
    caminho = Path(caminho)
    caminho.parent.mkdir(parents=True, exist_ok=True)
    tmp = caminho.with_name(caminho.name + ".tmp")
    tmp.write_text(str(texto)[:LIMITE], encoding="utf-8")
    tmp.replace(caminho)
