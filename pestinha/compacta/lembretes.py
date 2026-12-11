"""Lembretes digitados em linguagem natural: "ligar pra mãe 18h", "dentista amanhã 9:30",
"relatório sexta 10h", "chá em 5 min" (também em inglês: "call mum 6pm").

O texto é entendido localmente; os lembretes ficam em memory/lembretes.json.
"""

import re
import unicodedata
import uuid
from datetime import date, datetime, time, timedelta

from ..store import read_json, write_json

DIAS_SEMANA = {
    "segunda": 0, "seg": 0, "terca": 1, "ter": 1, "quarta": 2, "qua": 2, "quinta": 3, "qui": 3,
    "sexta": 4, "sex": 4, "sabado": 5, "sab": 5, "domingo": 6, "dom": 6,
    "monday": 0, "mon": 0, "tuesday": 1, "tue": 1, "wednesday": 2, "wed": 2, "thursday": 3, "thu": 3,
    "friday": 4, "fri": 4, "saturday": 5, "sat": 5, "sunday": 6, "sun": 6,
}
HORA_PADRAO = time(9, 0)
LIGACOES = {"as", "a", "at", "on", "no", "na", "em", "de", "do", "da", "pra", "para", "proxima", "proximo",
            "feira", "-feira", "next", "this", "dia", "o", "the", "-"}
LIMITE = 300


def _sem_acento(texto):
    return "".join(c for c in unicodedata.normalize("NFD", texto) if unicodedata.category(c) != "Mn").casefold()


def _hora(token, seguinte=""):
    """'18h', '18h30', '18:30', '6pm', '6:30pm', '9' (+ 'pm' separado) → time ou None."""
    t = token.casefold()
    m = re.fullmatch(r"(\d{1,2})(?::|h)(\d{2})?h?", t) or re.fullmatch(r"(\d{1,2})h", t)
    if m:
        h, mi = int(m.group(1)), int(m.group(2) or 0) if m.lastindex and m.lastindex >= 2 else 0
        return time(h, mi) if h < 24 and mi < 60 else None
    m = re.fullmatch(r"(\d{1,2})(?::(\d{2}))?(am|pm)?", t)
    if not m:
        return None
    sufixo = m.group(3) or (seguinte.casefold() if seguinte.casefold() in {"am", "pm"} else "")
    if not sufixo and m.group(2) is None:
        return None
    h, mi = int(m.group(1)), int(m.group(2) or 0)
    if sufixo:
        if not 1 <= h <= 12:
            return None
        h = (h % 12) + (12 if sufixo == "pm" else 0)
    return time(h, mi) if h < 24 and mi < 60 else None


def entender(texto, agora=None, dia_escolhido=None):
    """Devolve {'texto', 'quando' (datetime)} ou None quando não há o que lembrar."""
    agora = agora or datetime.now().replace(second=0, microsecond=0)
    bruto = " ".join(str(texto or "").split())[:LIMITE]
    if not bruto:
        return None
    tokens = bruto.split(" ")
    normais = [_sem_acento(t).strip(",.;") for t in tokens]
    usados = set()
    dia, hora, relativo = None, None, None

    for i, t in enumerate(normais):
        prox = normais[i + 1] if i + 1 < len(normais) else ""
        # "em 5 min", "in 2 hours", "daqui 10 minutos"
        if t.isdigit() and prox[:3] in {"min", "hor", "hou", "h"} and i > 0 and normais[i - 1] in {"em", "in", "daqui"}:
            n = int(t)
            relativo = timedelta(hours=n) if prox[:1] == "h" else timedelta(minutes=n)
            usados.update({i - 1, i, i + 1})
        elif t in {"hoje", "today"}:
            dia = agora.date(); usados.add(i)
        elif t in {"amanha", "tomorrow"}:
            if i > 0 and normais[i - 1] == "de" and i > 1 and normais[i - 2] == "depois":
                dia = agora.date() + timedelta(days=2); usados.update({i - 2, i - 1, i})
            else:
                dia = agora.date() + timedelta(days=1); usados.add(i)
        elif t in DIAS_SEMANA and dia is None:
            delta = (DIAS_SEMANA[t] - agora.weekday()) % 7 or 7
            dia = agora.date() + timedelta(days=delta); usados.add(i)
        elif re.fullmatch(r"\d{1,2}/\d{1,2}(/\d{2,4})?", t):
            partes = [int(p) for p in t.split("/")]
            ano = partes[2] if len(partes) == 3 else agora.year
            ano = ano + 2000 if ano < 100 else ano
            try:
                dia = date(ano, partes[1], partes[0])
                if len(partes) == 2 and dia < agora.date():
                    dia = date(ano + 1, partes[1], partes[0])
                usados.add(i)
            except ValueError:
                pass
        elif hora is None:
            h = _hora(t, prox)
            if h is not None:
                hora = h; usados.add(i)
                if prox in {"am", "pm"}:
                    usados.add(i + 1)
            elif t in {"as", "at"} and prox.isdigit() and int(prox) < 24:
                depois = normais[i + 2] if i + 2 < len(normais) else ""
                hora = _hora(prox, depois) if depois in {"am", "pm"} else time(int(prox), 0)
                usados.update({i, i + 1} | ({i + 2} if depois in {"am", "pm"} else set()))

    if relativo is None and dia is None and hora is None:
        return None
    if relativo is not None:
        quando = agora + relativo
    else:
        base = dia or dia_escolhido or agora.date()
        quando = datetime.combine(base, hora or HORA_PADRAO)
        if dia is None and dia_escolhido is None and quando <= agora:
            quando += timedelta(days=1)
    restante = [tok for i, tok in enumerate(tokens) if i not in usados]
    while restante and _sem_acento(restante[-1]).strip(",.") in LIGACOES:
        restante.pop()
    while restante and _sem_acento(restante[0]).strip(",.") in LIGACOES:
        restante.pop(0)
    descricao = " ".join(restante).strip(" ,.-") or "Lembrete"
    return {"texto": descricao[:160], "quando": quando}


class Lembretes:
    """Lista persistida; `vencidos` devolve (e marca) o que já passou da hora."""

    def __init__(self, caminho):
        self.caminho = caminho
        dados = read_json(caminho, default=[])
        self.itens = [i for i in dados if isinstance(i, dict) and "quando" in i] if isinstance(dados, list) else []

    def salvar(self):
        write_json(self.caminho, self.itens[-LIMITE:], indent=1)

    def adicionar(self, texto, agora=None, dia_escolhido=None):
        entendido = entender(texto, agora, dia_escolhido)
        if not entendido:
            return None
        item = {"id": uuid.uuid4().hex[:10], "texto": entendido["texto"],
                "quando": entendido["quando"].isoformat(timespec="minutes"), "avisado": False}
        self.itens.append(item)
        self.itens.sort(key=lambda i: i["quando"])
        self.salvar()
        return item

    def remover(self, ident):
        antes = len(self.itens)
        self.itens = [i for i in self.itens if i.get("id") != ident]
        if len(self.itens) != antes:
            self.salvar()
            return True
        return False

    def vencidos(self, agora=None):
        agora = agora or datetime.now()
        saida = []
        for item in self.itens:
            try:
                quando = datetime.fromisoformat(item["quando"])
            except (TypeError, ValueError):
                continue
            if not item.get("avisado") and quando <= agora:
                item["avisado"] = True
                saida.append(item)
        if saida:
            self.salvar()
        return saida
