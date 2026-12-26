"""Lembretes de água, pausa e descanso dos olhos, contados só enquanto você está no PC."""

AUSENTE_S = 5 * 60                      # sem teclado nem mouse por este tempo: a contagem recomeça
LEMBRETES = (
    ("lembrete_agua", 45 * 60, "Hora de beber água."),
    ("lembrete_pausa", 60 * 60, "Uma hora seguida no PC: faça uma pausa e estique as pernas."),
    ("lembrete_olhos", 20 * 60, "Descanse os olhos: olhe para longe por 20 segundos."),
)


class Pausas:
    def __init__(self):
        self._desde = {}

    def tick(self, agora, ocioso_s, perms):
        """Textos dos lembretes que venceram agora."""
        if ocioso_s >= AUSENTE_S:
            self._desde.clear()
            return []
        avisos = []
        for chave, intervalo, texto in LEMBRETES:
            if not perms.get(chave):
                self._desde.pop(chave, None)
            elif agora - self._desde.setdefault(chave, agora) >= intervalo:
                self._desde[chave] = agora
                avisos.append(texto)
        return avisos
