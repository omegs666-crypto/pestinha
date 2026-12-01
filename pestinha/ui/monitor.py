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
from PySide6.QtGui import QColor, QFont, QGuiApplication, QImage, QLinearGradient, QPainter, QPainterPath, QPen, QRadialGradient
from ..core.nervous_system import CONNECTIONS
from ..world.arrastavel import FloatingWidget

from ..config import EMOTION_NAMES
from . import tema
from .rotulos import nome_canal
from .rede_vista import Vista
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
    dx = (x1 - x0) * 0.6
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
        self._btn_exp = QRectF()
        self._geo_normal = None
        self._vista = Vista()
        self._arrasto_no = None
        self._rede_rect = QRectF()
        self._rot_rects = {}
        self._movel = set()

    def showEvent(self, event):
        """Ao abrir, a rede passa a gravar os disparos para o desenho."""
        super().showEvent(event)
        if hasattr(self.app.brain, "recording"):
            self.app.brain.recording = True
        self.timer.start(33)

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
        split = int(w * 0.6)
        try:
            self._rede_rect = QRectF(16, 16, split - 24, h - 80)
            self._rede_viva(p, self._rede_rect)
            p.save()
            p.setClipRect(QRectF(split + 8, 16, w - split - 24, h - 32))
            self._panel(p, QRectF(split + 8, 16, w - split - 24, h - 32))
            p.restore()
            self._impulsos(p, QRectF(16, h - 52, split - 24, 22), QRectF(16, h - 26, split - 24, 16))
            self._btn_exp = QRectF(split - 44, 18, 30, 18)
            tema.cartao(p, self._btn_exp, raio=8)
            p.setFont(tema.fonte(9))
            p.setPen(TEXT)
            p.drawText(self._btn_exp, Qt.AlignCenter, "⤡" if self._geo_normal is not None else "⤢")
        except (
            AttributeError, IndexError, KeyError, TypeError, ValueError,
            ZeroDivisionError, FloatingPointError,
        ):
            p.setPen(MUTED)
            p.setFont(tema.fonte(10))
            p.drawText(self.rect(), Qt.AlignCenter, "Dados da rede indisponíveis")
        p.end()

    def wheelEvent(self, event):
        """Roda do mouse sobre a rede: zoom no ponto do cursor. Fora da rede, o evento segue normalmente."""
        pos = event.position()
        if pos.x() < self.width() * 0.6:
            self._vista.ampliar((pos.x(), pos.y()), para_cima=event.angleDelta().y() > 0)
            self.update()
            event.accept()
            return
        super().wheelEvent(event)

    def _no_em(self, ponto):
        """Nó movível sob o cursor: o rótulo (pill) ou o círculo do nó. Só sensores e motores são movíveis."""
        for k, rect in self._rot_rects.items():
            if rect.contains(ponto):
                return k
        for k, (x, y) in self._vista.nos.items():
            if k not in self._movel:
                continue
            sx, sy = self._vista.para_tela(x, y)
            if (ponto.x() - sx) ** 2 + (ponto.y() - sy) ** 2 <= 196:
                return k
        return None

    def mousePressEvent(self, event):
        """Botões: impulso, expandir. Nó sob o cursor: arrastar o nó. Resto: arrasta o painel."""
        if event.button() == Qt.LeftButton and self._btn_exp.contains(event.position()):
            self._alternar_tamanho()
            return
        for rect, canal in self._chips:
            if rect.contains(event.position()):
                self.app.forcar_impulso(canal)
                self.update()
                return
        if event.button() == Qt.LeftButton and self._rede_rect.contains(event.position()):
            k = self._no_em(event.position())
            if k is not None:
                self._arrasto_no = (k, event.position())
            return
        if event.position().y() <= 40:                 # só a faixa do título arrasta a janela
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._arrasto_no is not None:
            k, ultimo = self._arrasto_no
            delta = event.position() - ultimo
            self._vista.mover(k, delta.x(), delta.y())
            self._arrasto_no = (k, event.position())
            self.update()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if self._arrasto_no is not None:
            self._arrasto_no = None
            return
        super().mouseReleaseEvent(event)

    def _alternar_tamanho(self):
        """Expande o monitor (dentro da tela) e volta ao tamanho normal; os nós são recalculados no novo tamanho."""
        tela = (QGuiApplication.screenAt(self.geometry().center()) or QGuiApplication.primaryScreen()).availableGeometry()
        if self._geo_normal is None:
            self._geo_normal = self.geometry()
            self.setGeometry(tela)
            self._vista.expandida = True
        else:
            self.setGeometry(self._geo_normal)
            self._geo_normal = None
            self._vista.expandida = False
        self._vista.nos.clear()
        self.update()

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
    COR_RETORNO = QColor("#e8f7ff")
    MAX_SINAIS_REDE = 320
    PULSOS_MAX_POR_NO = 6                # mais estímulos = mais sinais, até este teto
    LIMIAR_ABSORCAO = 0.02               # fração da rede disparando no intervalo que mostra a absorção

    def _fundo_rede(self, p, area, st):
        """Fundo fixo do painel: profundidade com brilho suave e vinheta, grade discreta, poeira lenta
        e um único feixe de sinal que atravessa o quadro de forma contínua."""
        fase = st["fase"]
        p.setPen(Qt.NoPen)
        base = QLinearGradient(area.left(), area.top(), area.right(), area.bottom())
        base.setColorAt(0.0, QColor(7, 12, 24))
        base.setColorAt(1.0, QColor(4, 7, 16))
        p.setBrush(base)
        p.drawRoundedRect(area, 12, 12)
        cx = area.left() + area.width() * (0.45 + 0.05 * math.sin(fase * 0.13))
        cy = area.top() + area.height() * (0.5 + 0.04 * math.cos(fase * 0.11))
        brilho = QRadialGradient(QPointF(cx, cy), max(area.width(), area.height()) * 0.6)
        brilho.setColorAt(0.0, QColor(40, 90, 140, 75))
        brilho.setColorAt(1.0, QColor(0, 0, 0, 0))
        p.setBrush(brilho)
        p.drawRoundedRect(area, 12, 12)
        p.setBrush(QColor(154, 180, 194, 26))
        x = area.left() + 4
        while x < area.right():
            y = area.top() + 4
            while y < area.bottom():
                p.drawEllipse(QPointF(x, y), 0.8, 0.8)
                y += 22
            x += 22
        p.setBrush(Qt.NoBrush)
        caminho = QPainterPath()
        for xx in range(0, int(area.width()) + 6, 6):
            u = xx / max(1.0, area.width())
            ondas = math.sin(u * 3.0 - fase * 0.45) * (0.6 + 0.4 * math.sin(u * 1.3 + fase * 0.2))
            y = area.top() + area.height() * (0.5 + 0.10 * ondas)
            (caminho.moveTo if xx == 0 else caminho.lineTo)(area.left() + xx, y)
        feixe = QColor(90, 200, 255, 16)
        p.setPen(QPen(feixe, 12))
        p.drawPath(caminho)
        p.setPen(QPen(QColor(150, 230, 255, 70), 1.1))
        p.drawPath(caminho)
        p.setPen(Qt.NoPen)
        for k in range(70):
            px = area.left() + ((k * 71.3 + fase * (4 + k % 5) * 6) % area.width())
            py = area.top() + (k * 53.1) % area.height()
            tom = 0.5 + 0.5 * math.sin(fase * 1.1 + k)
            p.setBrush(QColor(170, 210, 255, int(18 + 45 * tom)))
            p.drawEllipse(QPointF(px, py), 0.7 + 0.5 * tom, 0.7 + 0.5 * tom)
        vinheta = QRadialGradient(area.center(), max(area.width(), area.height()) * 0.72)
        vinheta.setColorAt(0.0, QColor(0, 0, 0, 0))
        vinheta.setColorAt(1.0, QColor(0, 0, 0, 170))
        p.setBrush(vinheta)
        p.drawRoundedRect(area, 12, 12)

    def _rede_viva(self, p, area):
        """Rede do cérebro real em fluxo. Cada disparo real gera sinais proporcionais à intensidade;
        as conexões ativas ganham fluxo de luz; motores disparam sinais de retorno (só visual)."""
        brain = self.app.brain
        self._title(p, area.left(), area.top() + 10, "Rede viva · fluxo = disparos reais do cérebro")
        p.setFont(tema.fonte(7, mono=True))
        p.setPen(MUTED)
        p.drawText(QRectF(area.left(), area.top() + 22, area.width(), 14), Qt.AlignLeft,
                   "cyan = sensores · magenta = interneurônios · amarelo = motores · branco = retorno dos motores")
        pools = list(brain.pools)
        if not pools:
            return
        st = getattr(self, "_rv", None)
        if st is None:
            st = self._rv = {"sinais": [], "brilho": {}, "aneis": [], "visto": 0, "fase": 0.0,
                             "t": time.monotonic(), "rng": random.Random(3)}
        agora = time.monotonic()
        dt = min(0.2, agora - st["t"])
        st["t"] = agora
        st["fase"] += dt
        raster = getattr(brain, "raster", ())
        total = len(raster)
        novos = total - st["visto"] if total >= st["visto"] else total
        st["visto"] = total
        bins = list(raster)[-novos:] if novos > 0 else []
        index = {pl["name"]: k for k, pl in enumerate(pools)}
        arestas = [(index[a], index[b], float(w)) for a, b, w, *_ in CONNECTIONS if a in index and b in index]
        saidas, entradas = {}, {}
        for a, b, w in arestas:
            saidas.setdefault(a, []).append((b, w))
            entradas.setdefault(b, []).append((a, w))
        motores = {k for k, pl in enumerate(pools) if pl["group"] == "motor"}

        disparos_totais = 0
        for k, pl in enumerate(pools):
            s, n = pl["start"], pl["n"]
            c = sum(int(np.count_nonzero(b[s:s + n])) for b in bins) if bins and n else 0
            if not c:
                continue
            disparos_totais += c
            intensidade = c / n                              # fração do grupo que disparou
            st["brilho"][k] = min(1.0, st["brilho"].get(k, 0.0) + intensidade * 2)
            quantos = min(self.PULSOS_MAX_POR_NO, max(1, round(intensidade * 10)))
            for destino, w in saidas.get(k, []):
                self._lancar(st, k, destino, w, quantos, retorno=False)
            if k in motores:                                  # o motor dispara: o sinal volta pela rede
                for origem, w in entradas.get(k, []):
                    self._lancar(st, k, origem, w, 1, retorno=True)

        sensoriais = [(a, b, w) for a, b, w in arestas if pools[a]["group"] == "sensory"]
        if sensoriais and len(st["sinais"]) < self.MAX_SINAIS_REDE and st["rng"].random() < 0.06:
            a, b, w = st["rng"].choice(sensoriais)
            self._lancar(st, a, b, w, 1, retorno=False)
            st["sinais"][-1]["basal"] = True
            st["sinais"][-1]["vel"] *= 0.45
        carga = disparos_totais / max(1, brain.N)
        if carga > self.LIMIAR_ABSORCAO:                     # muito estímulo: a rede mostra que está absorvendo
            for k, pl in enumerate(pools):
                if pl["group"] == "inter" and st["brilho"].get(k, 0.0) > 0.5 and len(st["aneis"]) < 40:
                    st["aneis"].append({"k": k, "idade": 0.0, "absorcao": True})

        for sinal in st["sinais"]:
            sinal["s"] += dt * sinal["vel"]
        chegaram = [sg for sg in st["sinais"] if sg["s"] >= 1.0]
        st["sinais"] = [sg for sg in st["sinais"] if sg["s"] < 1.0]
        for sg in chegaram:
            st["brilho"][sg["b"]] = 1.0
            if len(st["aneis"]) < 40:
                st["aneis"].append({"k": sg["b"], "idade": 0.0, "absorcao": False})
        for k in list(st["brilho"]):
            st["brilho"][k] *= math.exp(-dt * 2.6)
            if st["brilho"][k] < 0.02:
                del st["brilho"][k]
        for anel in st["aneis"]:
            anel["idade"] += dt
        st["aneis"] = [an for an in st["aneis"] if an["idade"] < (0.9 if an["absorcao"] else 0.5)]

        grupos = [[k for k, pl in enumerate(pools) if pl["group"] == g] for g in ("sensory", "inter", "motor")]
        x0, x2 = area.left() + 100, area.right() - 100
        xs = (x0, (x0 + x2) / 2, x2)
        topo, base = area.top() + 44, area.bottom() - 6
        pos = {}
        for c, ks in enumerate(grupos):
            for r, k in enumerate(ks):
                pos[k] = (xs[c], topo + (base - topo) * (r + 0.5) / max(1, len(ks)))
        for k in list(pos):
            if k not in self._vista.nos:
                self._vista.nos[k] = pos[k]
            pos[k] = self._vista.nos[k]

        self._fundo_rede(p, area, st)
        p.save()
        p.setClipRect(area)
        dx, dy = self._vista.deslocamento
        p.translate(dx, dy)
        p.scale(self._vista.zoom, self._vista.zoom)
        p.setBrush(Qt.NoBrush)
        caminhos = {}
        for a, b, w in arestas:
            (xa, ya), (xb, yb) = pos[a], pos[b]
            caminho = QPainterPath(QPointF(xa, ya))
            _, c1, c2, d = _curva(xa, ya, xb, yb)
            caminho.cubicTo(QPointF(*c1), QPointF(*c2), QPointF(*d))
            curva = (_curva(xa, ya, xb, yb), caminho)
            caminhos[(a, b)] = curva
            cor = self.COR_INIBIDORA if w < 0 else self.COR_GRUPO[pools[a]["group"]]
            forca = min(1.0, abs(w) / 0.2)
            for largura, alfa in ((4.0, 7), (1.6, 18), (0.8, 46)):
                c = QColor(cor)
                c.setAlpha(int(alfa * (0.6 + 0.8 * forca)))
                p.setPen(QPen(c, largura))
                p.drawPath(caminho)
        for (a, b), (_, caminho) in caminhos.items():
            ativo = st["brilho"].get(a, 0.0)
            cor = QColor(self.COR_GRUPO[pools[a]["group"]])
            cor.setAlpha(int(40 + 180 * min(1.0, ativo)))
            pen = QPen(cor, 1.2 + 1.2 * min(1.0, ativo))
            pen.setDashPattern([3.0, 7.0])
            pen.setDashOffset(-st["fase"] * (18.0 + 40.0 * min(1.0, ativo)))
            p.setPen(pen)
            p.drawPath(caminho)
        # partículas correndo pelas fibras: uma em repouso, mais numerosas e rápidas nas conexões ativas
        p.setPen(Qt.NoPen)
        for (a, b), (curva, _) in caminhos.items():
            ativo = min(1.0, st["brilho"].get(a, 0.0))
            cor = QColor(self.COR_GRUPO[pools[a]["group"]])
            n = (1 if ativo > 0.05 else 0) + int(4 * ativo)
            velocidade = 0.22 + 0.5 * ativo
            semente = (a * 7 + b * 13) % 17 / 17.0
            for i in range(n):
                s = (st["fase"] * velocidade + semente + i / n) % 1.0
                px, py = _bezier(*curva, s)
                cor.setAlpha(int(70 + 170 * ativo))
                p.setBrush(cor)
                p.drawEllipse(QPointF(px, py), 1.4 + 1.2 * ativo, 1.4 + 1.2 * ativo)

        p.setPen(Qt.NoPen)
        for sg in st["sinais"]:
            (xa, ya), (xb, yb) = pos[sg["a"]], pos[sg["b"]]
            a_, c1, c2, d = _curva(xa, ya, xb, yb)
            if sg["retorno"]:
                cor = self.COR_RETORNO
            else:
                cor = self.COR_INIBIDORA if sg["w"] < 0 else self.COR_GRUPO[pools[sg["a"]]["group"]]
            s = min(1.0, sg["s"])
            for kk in range(5):
                px, py = _bezier(a_, c1, c2, d, max(0.0, s - 0.03 * kk))
                halo = QColor(cor)
                halo.setAlpha(int((130 if kk == 0 else 80) * (1 - kk / 5) * (0.45 if sg.get("basal") else 1.0)))
                p.setBrush(halo)
                raio = 6.5 - 1.0 * kk
                p.drawEllipse(QPointF(px, py), raio, raio)
            p.setBrush(QColor(255, 255, 255, 245))
            px, py = _bezier(a_, c1, c2, d, s)
            p.drawEllipse(QPointF(px, py), 2.4, 2.4)

        p.setBrush(Qt.NoBrush)
        for an in st["aneis"]:
            x, y = pos[an["k"]]
            f = min(1.0, an["idade"] / (0.9 if an["absorcao"] else 0.5))
            cor = QColor(255, 255, 255) if an["absorcao"] else QColor(self.COR_GRUPO[pools[an["k"]]["group"]])
            cor.setAlpha(int((150 if an["absorcao"] else 200) * (1 - f)))
            p.setPen(QPen(cor, 1.6 if an["absorcao"] else 1.2))
            r = (10 + 16 * f) if an["absorcao"] else (5 + 12 * f)
            p.drawEllipse(QPointF(x, y), r, r)

        p.setFont(tema.fonte(7, mono=True))
        for k, (x, y) in pos.items():
            pl = pools[k]
            b = st["brilho"].get(k, 0.0)
            if pl["group"] == "sensory":                      # respiração lenta dos sensores em repouso
                b = max(b, 0.07 + 0.05 * math.sin(st["fase"] * 0.9 + k))
            cor = self.COR_GRUPO[pl["group"]]
            halo = QColor(cor)
            halo.setAlpha(int(30 + 170 * b))
            p.setPen(Qt.NoPen)
            p.setBrush(halo)
            p.drawEllipse(QPointF(x, y), 3.5 + 6 * b, 3.5 + 6 * b)
            p.setBrush(QColor(cor))
            p.drawEllipse(QPointF(x, y), 2.6, 2.6)
        p.restore()
        p.setFont(tema.fonte(7, mono=True))
        p.setFont(tema.fonte(7, mono=True))
        metrica = p.fontMetrics()
        self._rot_rects = {}
        for k, (x, y) in pos.items():
            pl = pools[k]
            if pl["group"] == "inter":
                continue
            sx, sy = self._vista.para_tela(x, y)
            cor = self.COR_GRUPO[pl["group"]]
            b = min(1.0, st["brilho"].get(k, 0.0))
            nome = nome_canal(pl["name"])
            largura = metrica.horizontalAdvance(nome) + 14 + 12 * b
            altura = 16
            if pl["group"] == "sensory":
                r = QRectF(sx - 12 - largura, sy - altura / 2, largura, altura)
            else:
                r = QRectF(sx + 12, sy - altura / 2, largura, altura)
            self._rot_rects[k] = r
            self._movel.add(k)
            p.setPen(QPen(QColor(cor.red(), cor.green(), cor.blue(), int(60 + 120 * b)), 1))
            p.setBrush(QColor(8, 12, 22, 215))
            p.drawRoundedRect(r, altura / 2, altura / 2)
            p.setPen(QColor(cor.red(), cor.green(), cor.blue(), int(190 + 65 * b)))
            p.drawText(r, Qt.AlignCenter, nome)

    def _lancar(self, st, origem, destino, peso, quantos, retorno):
        """Cria `quantos` sinais de `origem` para `destino` (ou o caminho de retorno, quando `retorno`)."""
        for _ in range(quantos):
            if len(st["sinais"]) >= self.MAX_SINAIS_REDE:
                return
            vel = 1.2 + 1.6 * min(1.0, abs(peso) / 0.3)
            st["sinais"].append({"a": origem, "b": destino, "s": st["rng"].random() * 0.15,
                                 "vel": vel, "w": peso, "retorno": retorno})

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
