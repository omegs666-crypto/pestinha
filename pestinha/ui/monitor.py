"""
NEURAL MONITOR - o que a rede está fazendo agora, sincronizado com o corpo.

    esquerda   raster de todos os neurônios (últimos 3 s, colunas de 10 ms),
               agrupados por população: sensores, interneurônios, motores
    direita    entrada de cada canal + eficácia sináptica (habituação),
               atividade de cada motor e o parâmetro do corpo que ela controla,
               emoção, homeostase e a resposta da última cutucada

Abre pela bandeja ("Monitor neural"). Só grava o raster enquanto está aberto.
"""

import numpy as np
from PySide6.QtCore import QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QImage, QPainter
from ..world.arrastavel import FloatingWidget

from ..config import EMOTION_NAMES
from . import tema
from .rotulos import nome_canal
from ..core.protesto import STAGE_NAMES

BG = tema.BG
PANEL = tema.CARTAO
TEXT = tema.TEXTO
MUTED = tema.FRACO
GRID = tema.BORDA
INPUT = tema.AZUL
EFFICACY = tema.LARANJA
MOTOR = QColor("#ffd84d")
GOOD = tema.VERDE

# cor do disparo por tipo: 0 sensor, 1 excitatório, 2 inibitório, 3 motor
KIND_RGB = {0: (79, 179, 255), 1: (95, 224, 122), 2: (255, 140, 90), 3: (255, 216, 77)}

IMPULSOS = ("POKE", "CARESS", "NOVELTY", "THROW", "BOREDOM", "LONELY")   # canais que você pode forçar

MOTOR_EFFECT = {
    "WANDER": "velocidade, passeios",
    "WATCH": "fixa o cursor",
    "CHEER": "pulinhos, giros",
    "STARTLE": "pulo de susto",
    "DROWSE": "lentidão, pálpebras",
    "ANGRY": "tremor",
    "SAD": "menos exploração",
    "SETTLE": "balanço",
}


class NeuralMonitor(FloatingWidget):
    """Janela de diagnóstico: mostra os disparos da rede, a atividade dos motores e as necessidades do pet em tempo real."""
    def __init__(self, app, default_pos):
        """Cria a janela do monitor e um relógio para redesenhar."""
        super().__init__(app, "neural", f"{app.nome} · Monitor neural", (1180, 700), (980, 620), default_pos)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update)
        self._chips = []

    def showEvent(self, event):
        """Ao abrir, a rede passa a gravar os disparos para o desenho."""
        super().showEvent(event)
        if hasattr(self.app.brain, "recording"):
            self.app.brain.recording = True
        self.timer.start(100)

    def hideEvent(self, event):
        """Ao fechar, a rede para de gravar e apaga o histórico de disparos (economiza memória)."""
        self.timer.stop()
        if hasattr(self.app.brain, "recording"):
            self.app.brain.recording = False
        raster = getattr(self.app.brain, "raster", None)
        clear = getattr(raster, "clear", None)
        if callable(clear):
            clear()
        super().hideEvent(event)

    # ---------------- desenho ----------------

    def paintEvent(self, _event):
        """Desenha o monitor inteiro: raster, barras e painéis."""
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        tema.fundo_arredondado(p, w, h, raio=16)
        split = int(w * 0.52)
        try:
            self._raster(p, QRectF(16, 16, split - 24, h - 32))
            self._panel(p, QRectF(split + 8, 16, w - split - 24, h - 32))
            self._impulsos(p, QRectF(16, h - 38, split - 24, 22), QRectF(split + 8, h - 38, w - split - 24, 22))
        except (
            AttributeError, IndexError, KeyError, TypeError, ValueError,
            ZeroDivisionError, FloatingPointError,
        ):
            p.setPen(MUTED)
            p.setFont(tema.fonte(10))
            p.drawText(self.rect(), Qt.AlignCenter, "Dados da rede indisponíveis")
        p.end()

    def mousePressEvent(self, event):
        """Clique num botão de impulso manda o sinal ao cérebro do pet; o resto arrasta o painel."""
        for rect, canal in self._chips:
            if rect.contains(event.position()):
                self.app.forcar_impulso(canal)
                self.update()
                return
        super().mousePressEvent(event)

    def _impulsos(self, p, area, registro):
        """Botões que forçam impulsos (cutucada, carinho...) e, ao lado, o que foi enviado por último."""
        self._chips = []
        p.setFont(tema.fonte(8, mono=True))
        x = area.left()
        for canal in IMPULSOS:
            texto = nome_canal(canal)
            largura = 18 + 7 * len(texto)
            r = QRectF(x, area.top(), largura, area.height())
            tema.cartao(p, r, raio=8)
            p.setPen(TEXT)
            p.drawText(r, Qt.AlignCenter, texto)
            self._chips.append((r, canal))
            x += largura + 6
        recentes = getattr(self.app, "registro_impulsos", [])[-3:]
        texto = "últimos: " + ("  ·  ".join(f"{hora} {nome_canal(c)}" for hora, c in recentes) or "nenhum ainda")
        p.setPen(MUTED)
        p.drawText(registro, Qt.AlignLeft | Qt.AlignVCenter, texto)

    def _title(self, p, x, y, text):
        """Escreve um título de seção no monitor (estilo do tema)."""
        tema.titulo_secao(p, x, y, text)

    def _raster(self, p, area):
        """Desenha o raster dos disparos dos últimos 3 segundos (uma coluna = 10 ms)."""
        brain = self.app.brain
        self._title(p, area.left(), area.top() + 10, "Disparos · últimos 3 s · 1 coluna = 10 ms")
        label_w = 92
        box = QRectF(area.left() + label_w, area.top() + 20, area.width() - label_w, area.height() - 66)
        tema.cartao(p, box, raio=8)

        try:
            n = int(getattr(brain, "N", 0))
            kinds = np.asarray(getattr(brain, "kind", []))
            raster = getattr(brain, "raster", ())
            capacity = int(getattr(raster, "maxlen", None) or len(raster) or 1)
            raw_bins = list(raster)[-min(1000, max(1, capacity)):]
        except (AttributeError, TypeError, ValueError, OverflowError):
            n, kinds, capacity, raw_bins = 0, np.asarray([]), 1, []
        bins = []
        if 0 < n <= 100_000 and kinds.shape == (n,):
            for sample in raw_bins:
                try:
                    values = np.asarray(sample, dtype=bool)
                    if values.shape == (n,):
                        bins.append(values)
                except (TypeError, ValueError, OverflowError):
                    continue
        if bins:
            try:
                fired = np.stack(bins, axis=1)
                if fired.ndim == 2 and fired.shape[0] == n and fired.shape[1] <= 1000:
                    T = fired.shape[1]
                    base = np.asarray((20, 27, 22), dtype=float)
                    luz = fired.astype(float)                  # disparo agora = brilho máximo
                    luz[:, 1:] = np.maximum(luz[:, 1:], 0.45 * fired[:, :-1])   # cauda: o sinal apaga aos poucos
                    if T > 2:
                        luz[:, 2:] = np.maximum(luz[:, 2:], 0.2 * fired[:, :-2])
                    rgb = np.zeros((n, T, 3), dtype=float)
                    rgb[:] = base
                    for kind, color in KIND_RGB.items():
                        rows = kinds == kind
                        cor = np.asarray(color, dtype=float)
                        rgb[rows] = base + (cor - base) * luz[rows][..., None]
                    rgb = np.clip(rgb, 0, 255).astype(np.uint8)
                    data = np.ascontiguousarray(rgb)
                    img = QImage(data.data, T, n, 3 * T, QImage.Format_RGB888)
                    width = box.width() * T / max(1, capacity)
                    target = QRectF(box.right() - width, box.top(), width, box.height())
                    p.drawImage(target, img)
            except (ValueError, IndexError, TypeError):
                p.setPen(MUTED)
                p.drawText(box, Qt.AlignCenter, "Raster indisponível")

        # nomes e divisões das populações
        p.setFont(tema.fonte(7, mono=True))
        row_h = box.height() / brain.N
        for pool in brain.pools:
            y0 = box.top() + pool["start"] * row_h
            y1 = y0 + pool["n"] * row_h
            p.setPen(GRID)
            p.drawLine(int(box.left()), int(y0), int(box.right()), int(y0))
            if pool["n"] * row_h >= 7:
                color = {"sensory": INPUT, "motor": MOTOR}.get(pool["group"], TEXT)
                p.setPen(color)
                p.drawText(QRectF(area.left(), y0, label_w - 6, y1 - y0), Qt.AlignRight | Qt.AlignVCenter, nome_canal(pool["name"]))
        p.setPen(MUTED)
        p.drawText(QRectF(box.left(), box.bottom() + 4, box.width(), 14), Qt.AlignLeft, "−3 s")
        p.drawText(QRectF(box.left(), box.bottom() + 4, box.width(), 14), Qt.AlignRight, "agora")

    def _bar(self, p, x, y, w, value, color, h=6):
        """Desenha uma barra de 0 a 1 (cheia = 1), no estilo do tema."""
        tema.barra(p, x, y, w, value, color, h=h)

    def _panel(self, p, area):
        """Desenha o painel de motores e necessidades, com as barras e o comportamento atual."""
        app = self.app
        brain = app.brain
        x, y, w = area.left(), area.top(), area.width()
        mono = tema.fonte(8, mono=True)

        # ---- entradas e habituação ----
        self._title(p, x, y + 10, "Entrada (azul) · eficácia sináptica / habituação (laranja)")
        y += 20
        eff = brain.efficacy()
        names = brain.sensory_names
        col_w = (w - 12) / 2
        for i, name in enumerate(names):
            cx = x + (i % 2) * (col_w + 12)
            cy = y + (i // 2) * 22
            p.setFont(mono)
            p.setPen(TEXT)
            p.drawText(QRectF(cx, cy, 64, 12), Qt.AlignLeft | Qt.AlignVCenter, nome_canal(name))
            bx = cx + 66
            bw = col_w - 66 - 34
            self._bar(p, bx, cy + 1, bw, app.intensities.get(name, 0.0), INPUT, 5)
            self._bar(p, bx, cy + 8, bw, eff[name], EFFICACY, 3)
            p.setPen(MUTED)
            p.drawText(QRectF(bx + bw + 2, cy, 32, 12), Qt.AlignRight | Qt.AlignVCenter, f"{eff[name]:.2f}")
        y += ((len(names) + 1) // 2) * 22 + 10

        # ---- motores -> corpo ----
        self._title(p, x, y + 10, "Motores → o que controlam no corpo")
        y += 20
        motor = brain.motor_activity()
        tone = app.behavior.tone
        for m in tone.r:
            p.setFont(mono)
            p.setPen(MOTOR)
            p.drawText(QRectF(x, y, 62, 14), Qt.AlignLeft | Qt.AlignVCenter, nome_canal(m))
            self._bar(p, x + 64, y + 4, w * 0.36, tone.r[m], MOTOR)
            p.setPen(TEXT)
            p.drawText(QRectF(x + 70 + w * 0.36, y, 60, 14), Qt.AlignLeft | Qt.AlignVCenter, f"{motor[m]:5.1f} Hz")
            p.setPen(MUTED)
            p.drawText(QRectF(x + 130 + w * 0.36, y, w, 14), Qt.AlignLeft | Qt.AlignVCenter, MOTOR_EFFECT[m])
            y += 17
        y += 4
        p.setPen(TEXT)
        p.drawText(QRectF(x, y, w, 14), Qt.AlignLeft,
                   f"velocidade {tone.speed():3.0f} px/s · pulinho {tone.hop_chance():.0%} · "
                   f"altura {tone.hop_power():3.0f} · tremor {tone.shake():.1f} px")
        y += 15
        p.drawText(QRectF(x, y, w, 14), Qt.AlignLeft,
                   f"balanço {tone.sway():.1f}° · pálpebra +{tone.lid_droop():.2f} · "
                   f"fixa cursor {tone.watch():.0%} · sobe janela {tone.climb_chance():.0%}")
        y += 26

        # ---- estado ----
        self._title(p, x, y, "Estado")
        y += 10
        emo = app.emotion
        p.setFont(tema.fonte(11, QFont.Bold))
        p.setPen(GOOD)
        p.drawText(QRectF(x, y, w, 18), Qt.AlignLeft, EMOTION_NAMES.get(app.pet_state.emotion, app.pet_state.emotion))
        p.setFont(mono)
        p.setPen(TEXT)
        p.drawText(QRectF(x + 140, y + 3, w, 16), Qt.AlignLeft,
                   f"valência {emo.valence:+.2f} · ativação {emo.arousal:+.2f}")
        y += 24
        d = app.drives
        for label, value in (("energia", d.energy), ("estimulação", d.stimulation), ("carência", d.contact)):
            p.setPen(TEXT)
            p.drawText(QRectF(x, y, 90, 12), Qt.AlignLeft | Qt.AlignVCenter, label)
            self._bar(p, x + 92, y + 3, w * 0.4, value, GOOD)
            p.drawText(QRectF(x + 98 + w * 0.4, y, 50, 12), Qt.AlignLeft | Qt.AlignVCenter, f"{value:.2f}")
            y += 16
        y += 6
        pr = app.protest
        p.drawText(QRectF(x, y, w, 14), Qt.AlignLeft,
                   f"insatisfação {pr.grievance:.2f} · protesto: {STAGE_NAMES[pr.stage]} · revoluções {pr.revolutions}")
        y += 16
        poke = app.last_poke_response
        poke_text = "—" if poke is None else f"{poke:.2f}"
        p.drawText(QRectF(x, y, w, 14), Qt.AlignLeft,
                   f"última cutucada: resposta {poke_text} · eficácia da cutucada {eff['POKE']:.2f}"
                   + ("   · DORMINDO" if app.asleep else ""))
