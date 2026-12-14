"""Leitura de arquivos de texto para o Jorge: só nas pastas conhecidas do usuário e só o que é texto."""

import os
import unicodedata
from pathlib import Path

TEXTO_EXT = {".txt", ".md", ".py", ".js", ".ts", ".json", ".csv", ".log", ".html", ".css", ".xml", ".yaml",
             ".yml", ".ini", ".toml", ".sql", ".bat", ".ps1", ".sh", ".c", ".cpp", ".h", ".java", ".go", ".rs"}
TEXTO_MAX = 40_000
LIMITE_BUSCA = 5_000


def pastas_padrao(home=None):
    base = Path(home) if home else Path.home()
    nomes = ["Downloads", "Documents", "Documentos", "Desktop", "Área de Trabalho"]
    return [base / n for n in nomes] + [base / "OneDrive" / "Área de Trabalho", base / "OneDrive" / "Desktop"]


def _chave(texto):
    sem_acento = "".join(c for c in unicodedata.normalize("NFKD", str(texto)) if not unicodedata.combining(c))
    return " ".join(sem_acento.casefold().replace(".", " ").replace("_", " ").replace("-", " ").split())


def buscar_arquivo(nome, raizes):
    """Primeiro arquivo de texto cujo nome contém o pedido (ignora acento e pontuação); None se não achar."""
    pedido = _chave(nome)
    if not pedido:
        return None
    visitados = 0
    for raiz in raizes:
        raiz = Path(raiz)
        if not raiz.is_dir():
            continue
        for atual, pastas, arquivos in os.walk(raiz):
            pastas[:] = [p for p in pastas if not p.startswith(".")][:200]
            for arquivo in arquivos:
                visitados += 1
                caminho = Path(atual) / arquivo
                if caminho.suffix.lower() in TEXTO_EXT and pedido in _chave(caminho.stem + " " + caminho.suffix):
                    return caminho
                if visitados >= LIMITE_BUSCA:
                    return None
    return None


def ler_texto(caminho):
    """Conteúdo do arquivo de texto (até TEXTO_MAX caracteres); None se não for texto suportado."""
    caminho = Path(caminho)
    if caminho.suffix.lower() not in TEXTO_EXT or not caminho.is_file():
        return None
    try:
        with open(caminho, encoding="utf-8", errors="replace") as arquivo:
            return arquivo.read(TEXTO_MAX)
    except OSError:
        return None
