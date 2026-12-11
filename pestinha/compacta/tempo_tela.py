"""Tempo de tela: quanto tempo cada programa ficou em primeiro plano, hoje e nos últimos 7 dias."""

from datetime import date, timedelta
from pathlib import Path

from ..store import read_json, write_json

DIAS_GUARDADOS = 8


class TempoTela:
    def __init__(self, caminho):
        self.caminho = caminho
        dados = read_json(caminho, default={})
        self.dias = dados if isinstance(dados, dict) else {}
        self._sujo = 0

    def somar(self, programa, segundos, hoje=None):
        programa = str(programa or "").strip()[:60]
        if not programa or segundos <= 0:
            return
        hoje = (hoje or date.today()).isoformat()
        dia = self.dias.setdefault(hoje, {})
        dia[programa] = round(dia.get(programa, 0) + segundos, 1)
        for chave in sorted(self.dias)[:-DIAS_GUARDADOS]:
            del self.dias[chave]
        self._sujo += 1
        if self._sujo >= 12:
            self.salvar()

    def salvar(self):
        """Grava só o que mudou e nunca recria a pasta de memória que o usuário apagou."""
        if not self._sujo or not Path(self.caminho).parent.exists():
            return
        self._sujo = 0
        write_json(self.caminho, self.dias)

    def resumo(self, hoje=None):
        hoje = hoje or date.today()
        dia = self.dias.get(hoje.isoformat(), {})
        principais = sorted(dia.items(), key=lambda kv: kv[1], reverse=True)[:8]
        semana = []
        for n in range(6, -1, -1):
            d = hoje - timedelta(days=n)
            semana.append({"dia": d.isoformat(), "segundos": round(sum(self.dias.get(d.isoformat(), {}).values()))})
        return {"hoje": round(sum(dia.values())),
                "apps": [{"nome": k, "segundos": round(v)} for k, v in principais],
                "semana": semana}
