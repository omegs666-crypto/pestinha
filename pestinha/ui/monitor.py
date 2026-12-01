"""
NEURAL MONITOR - o que a rede está fazendo agora, sincronizado com o corpo.

    esquerda   raster de todos os neurônios (últimos 3 s, colunas de 10 ms),
               agrupados por população: sensores, interneurônios, motores
    direita    entrada de cada canal + eficácia sináptica (habituação),
               atividade de cada motor e o parâmetro do corpo que ela controla,
               emoção, homeostase e a resposta da última cutucada

Abre pela bandeja ("Monitor neural"). Só grava o raster enquanto está aberto.
"""

import math
import random
import time

import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPainterPath, QPen
from ..core.nervous_system import CONNECTIONS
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

def _curva(x0, y0, x1, y1):
    """Fibra em S: sai na horizontal do neurônio de origem e chega na horizontal do de destino."""
    dx = (x1 - x0) * 0.5
    return (x0, y0), (x0 + dx, y0), (x1 - dx, y1), (x1, y1)


def _bezier(p0, p1, p2, p3, s):
    u = 1 - s
    a, b, c, d = u * u * u, 3 * u * u * s, 3 * u * s * s, s * s * s
    return (a * p0[0] + b * p1[0] + c * p2[0] + d * p3[0], a * p0[1] + b * p1[1] + c * p2[1] + d * p3[1])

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
            self._rede_viva(p, QRectF(16, 16, split - 24, h - 80))
            self._panel(p, QRectF(split + 8, 16, w - split - 24, h - 32))
            self._impulsos(p, QRectF(16, h - 52, split - 24, 22), QRectF(16, h - 26, split - 24, 16))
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

    COR_GRUPO = {"sensory": QColor("#22d3ee"), "inter": QColor("#e040fb"), "motor": QColor("#f5d54a")}
    COR_INIBIDORA = QColor("#ff5a6e")
    MAX_SINAIS_REDE = 240

    def _rede_viva(self, p, area):
        """Rede do cérebro real: colunas de sensores, interneurônios e motores, fibras pelas conexões reais
        e pulsos que só nascem quando a população de origem dispara de verdade (10 ms por intervalo)."""
        brain = self.app.brain
        self._title(p, area.left(), area.top() + 10, "Rede viva · sinais = disparos reais do cérebro")
        p.setFont(tema.fonte(7, mono=True))
        p.setPen(MUTED)
        p.drawText(QRectF(area.left(), area.top() + 22, area.width(), 14), Qt.AlignLeft,
                   "cyan = sensores · magenta = interneurônios · amarelo = motores · vermelho = inibição")
        pools = list(brain.pools)
        if not pools:
            return
        st = getattr(self, "_rv", None)
        if st is None:
            st = self._rv = {"pulsos": [], "brilho": {}, "visto": 0, "t": time.monotonic(), "rng": random.Random(3)}
        agora = time.monotonic()
        dt = min(0.2, agora - st["t"])
        st["t"] = agora
        raster = getattr(brain, "raster", ())
        total = len(raster)
        novos = total - st["visto"] if total >= st["visto"] else total
        st["visto"] = total
        bins = list(raster)[-novos:] if novos > 0 else []
        index = {pl["name"]: k for k, pl in enumerate(pools)}
        arestas = [(index[a], index[b], float(w)) for a, b, w, *_ in CONNECTIONS if a in index and b in index]
        saidas = {}
        for a, b, w in arestas:
            saidas.setdefault(a, []).append((b, w))

        for k, pl in enumerate(pools):
            s, n = pl["start"], pl["n"]
            c = sum(int(np.count_nonzero(b[s:s + n])) for b in bins) if bins and n else 0
            if not c:
                continue
            st["brilho"][k] = min(1.0, st["brilho"].get(k, 0.0) + c / (n * 0.5))
            for destino, w in saidas.get(k, []):
                if len(st["pulsos"]) < self.MAX_SINAIS_REDE and st["rng"].random() < min(1.0, 0.3 + c / n):
                    vel = 1.2 + 1.6 * min(1.0, abs(w) / 0.3)
                    st["pulsos"].append({"a": k, "b": destino, "s": 0.0, "vel": vel, "w": w})

        for pu in st["pulsos"]:
            pu["s"] += dt * pu["vel"]
        chegaram = [pu for pu in st["pulsos"] if pu["s"] >= 1.0]
        st["pulsos"] = [pu for pu in st["pulsos"] if pu["s"] < 1.0]
        for pu in chegaram:
            st["brilho"][pu["b"]] = 1.0
        for k in list(st["brilho"]):
            st["brilho"][k] *= math.exp(-dt * 3.0)
            if st["brilho"][k] < 0.02:
                del st["brilho"][k]

        grupos = [[k for k, pl in enumerate(pools) if pl["group"] == g] for g in ("sensory", "inter", "motor")]
        x0, x2 = area.left() + 100, area.right() - 100
        xs = (x0, (x0 + x2) / 2, x2)
        topo, base = area.top() + 44, area.bottom() - 6
        pos = {}
        for c, ks in enumerate(grupos):
            for r, k in enumerate(ks):
                pos[k] = (xs[c], topo + (base - topo) * (r + 0.5) / max(1, len(ks)))

        p.setBrush(Qt.NoBrush)
        for a, b, w in arestas:
            (x0_, y0_), (x1_, y1_) = pos[a], pos[b]
            caminho = QPainterPath(QPointF(x0_, y0_))
            _, c1, c2, d = _curva(x0_, y0_, x1_, y1_)
            caminho.cubicTo(QPointF(*c1), QPointF(*c2), QPointF(*d))
            grupo = pools[a]["group"]
            cor = QColor(self.COR_INIBIDORA if w < 0 else self.COR_GRUPO[grupo])
            cor.setAlpha(int(20 + 90 * min(1.0, abs(w) / 0.2)))
            p.setPen(QPen(cor, 0.8))
            p.drawPath(caminho)

        p.setPen(Qt.NoPen)
        for pu in st["pulsos"]:
            (xa, ya), (xb, yb) = pos[pu["a"]], pos[pu["b"]]
            a_, c1, c2, d = _curva(xa, ya, xb, yb)
            cor = self.COR_INIBIDORA if pu["w"] < 0 else self.COR_GRUPO[pools[pu["a"]]["group"]]
            s = min(1.0, pu["s"])
            halo = QColor(cor)
            halo.setAlpha(90)
            p.setBrush(halo)
            p.drawEllipse(QPointF(*_bezier(a_, c1, c2, d, s)), 5.2, 5.2)
            p.setBrush(QColor(255, 255, 255, 240))
            p.drawEllipse(QPointF(*_bezier(a_, c1, c2, d, s)), 2.2, 2.2)

        p.setFont(tema.fonte(7, mono=True))
        for k, (x, y) in pos.items():
            pl = pools[k]
            b = st["brilho"].get(k, 0.0)
            cor = self.COR_GRUPO[pl["group"]]
            halo = QColor(cor)
            halo.setAlpha(int(30 + 150 * b))
            p.setPen(Qt.NoPen)
            p.setBrush(halo)
            p.drawEllipse(QPointF(x, y), 3.5 + 5 * b, 3.5 + 5 * b)
            p.setBrush(QColor(cor))
            p.drawEllipse(QPointF(x, y), 2.6, 2.6)
            if pl["group"] != "inter":
                p.setPen(cor)
                if pl["group"] == "sensory":
                    p.drawText(QRectF(area.left(), y - 7, x - area.left() - 9, 14), Qt.AlignRight | Qt.AlignVCenter,
                               nome_canal(pl["name"]))
                else:
                    p.drawText(QRectF(x + 9, y - 7, 80, 14), Qt.AlignLeft | Qt.AlignVCenter, nome_canal(pl["name"]))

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
