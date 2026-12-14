"""Palavra de ativação "Ok Jorge": separa o comando da frase que a começa com essa palavra."""

import re
import unicodedata

PALAVRA_DE_ATIVACAO = ("ok", "jorge")


def _normalizar(texto):
    sem_acento = "".join(c for c in unicodedata.normalize("NFKD", texto) if not unicodedata.combining(c))
    return re.sub(r"[^\w\s]", " ", sem_acento.casefold())


def extrair_comando(texto):
    """Devolve o que vem depois de "Ok Jorge" (vazio se só falou a palavra); None se não começou com ela."""
    if not isinstance(texto, str):
        return None
    limpo = texto.strip()
    palavras = limpo.split()
    if len(palavras) < len(PALAVRA_DE_ATIVACAO):
        return None
    inicio = [p.casefold() for p in palavras[:2]]
    if tuple(_normalizar(p).strip() for p in inicio) != PALAVRA_DE_ATIVACAO:
        return None
    return " ".join(palavras[2:])
