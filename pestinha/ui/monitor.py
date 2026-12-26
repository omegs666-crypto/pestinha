"""
MONITOR NEURAL - o que o pet está sentindo agora, e a rede que produz isso.

    esquerda   a rede dele: sentidos -> interneurônios -> motores, com os disparos reais
    direita    o rosto dele, o que está sentindo, o que isso faz no corpo e o jeito dele

Abre pelo Hub, pelo menu do pet ou pela bandeja; fecha no botão "Fechar" do próprio painel.
O que não muda (fundo, fibras) fica guardado numa imagem: cada quadro desenha só o que se move.
"""

import math
import random
import time

import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import (QColor, QFont, QGuiApplication, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap,
                           QRadialGradient, QRegion)
from ..core.nervous_system import CONNECTIONS
from ..world.arrastavel import FloatingWidget

from .. import config
from ..body.desenho_rosto import draw_face, draw_zzz
from ..config import EMOTION_NAMES
from ..core.emotion import EYE_SHAPES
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

# canais que você pode forçar, com o nome do gesto
IMPULSOS = (("POKE", "Cutucar"), ("CARESS", "Fazer carinho"), ("NOVELTY", "Mostrar novidade"),
            ("THROW", "Arremessar"), ("BOREDOM", "Entediar"), ("LONELY", "Deixar sozinho"))
INTERVALO_MS = 66                    # 15 quadros por segundo: fluido sem pesar no resto do PC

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
        self.setAttribute(Qt.WA_OpaquePaintEvent)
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
        self._btn_fechar = QRectF()
        self._fundo = (None, None)          # (assinatura, imagem) do que não se move na rede
        self._lado = (0.0, None)            # (quando, imagem) da coluna do pet
        self._pet_def = None

    def showEvent(self, event):
        """Ao abrir, a rede passa a gravar os disparos para o desenho."""
        super().showEvent(event)
        if hasattr(self.app.brain, "recording"):
            self.app.brain.recording = True
        self._lado = (0.0, None)
        self.timer.start(INTERVALO_MS)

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

    def resizeEvent(self, event):
        """Cantos arredondados por máscara: janela opaca é muito mais leve que janela translúcida."""
        super().resizeEvent(event)
        forma = QPainterPath()
        forma.addRoundedRect(QRectF(self.rect()), 16, 16)
        self.setMask(QRegion(forma.toFillPolygon().toPolygon()))
        self._fundo, self._lado = (None, None), (0.0, None)

    # ---------------- desenho ----------------

    def paintEvent(self, _event):
        """Rede à esquerda, o pet à direita, botões de fechar e ampliar no topo."""
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        p.fillRect(self.rect(), BG)
        split = int(w * 0.6)
        try:
            self._rede_rect = QRectF(16, 16, split - 24, h - 80)
            self._rede_viva(p, self._rede_rect)
            self._coluna_do_pet(p, QRectF(split + 8, 16, w - split - 24, h - 32))
            self._impulsos(p, QRectF(16, h - 54, split - 24, 26), QRectF(16, h - 24, split - 24, 16))
            self._btn_fechar = QRectF(w - 108, 18, 92, 30)
            self._btn_exp = QRectF(w - 146, 18, 30, 30)
            for rect, texto, cor in ((self._btn_fechar, "✕  Fechar", QColor("#e5484d")),
                                     (self._btn_exp, "⤡" if self._geo_normal is not None else "⤢", QColor("#2a2f3a"))):
                p.setPen(Qt.NoPen)
                p.setBrush(cor)
                p.drawRoundedRect(rect, 9, 9)
                p.setPen(QColor("#ffffff"))
                p.setFont(tema.fonte(9, QFont.Bold))
                p.drawText(rect, Qt.AlignCenter, texto)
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
        if event.button() == Qt.LeftButton and self._btn_fechar.contains(event.position()):
            self.app.floats.close("neural")
            return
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
        """Botões para testar a sensibilidade dele e o que foi feito por último."""
        self._chips = []
        p.setFont(tema.fonte(9, QFont.Bold))
        x = area.left()
        for canal, texto in IMPULSOS:
            largura = p.fontMetrics().horizontalAdvance(texto) + 22
            r = QRectF(x, area.top(), largura, area.height())
            tema.cartao(p, r, raio=10)
            p.setPen(TEXT)
            p.drawText(r, Qt.AlignCenter, texto)
            self._chips.append((r, canal))
            x += largura + 6
        recentes = getattr(self.app, "registro_impulsos", [])[-3:]
        texto = "Você fez: " + ("  ·  ".join(f"{hora} {nome_canal(c)}" for hora, c in recentes)
                                or "nada ainda. Clique num botão e veja como ele reage.")
        p.setFont(tema.fonte(8))
        p.setPen(MUTED)
        p.drawText(registro, Qt.AlignLeft | Qt.AlignVCenter, texto)

    def _title(self, p, x, y, text):
        """Escreve um título de seção no monitor (estilo do tema)."""
        tema.titulo_secao(p, x, y, text)

    COR_GRUPO = {"sensory": QColor("#22d3ee"), "inter": QColor("#e040fb"), "motor": QColor("#f5d54a")}
    COR_INIBIDORA = QColor("#ff5a6e")
    COR_RETORNO = QColor("#e8f7ff")
    MAX_SINAIS_REDE = 60
    PULSOS_MAX_POR_NO = 2                # mais estímulos = mais sinais, até este teto
    LIMIAR_ABSORCAO = 0.02               # fração da rede disparando no intervalo que mostra a absorção

    def _fundo_rede(self, area, pools, arestas, pos):
        """Imagem com o fundo e as fibras; só é refeita quando o tamanho, o zoom ou um nó mudam."""
        dpr = self.devicePixelRatioF()
        chave = (self.width(), self.height(), dpr, self._vista.zoom, self._vista.deslocamento, tuple(pos.values()))
        if self._fundo[0] == chave:
            return self._fundo[1]
        imagem = QPixmap(int(self.width() * dpr), int(self.height() * dpr))
        imagem.setDevicePixelRatio(dpr)
        imagem.fill(BG)
        p = QPainter(imagem)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        base = QLinearGradient(area.topLeft(), area.bottomRight())
        base.setColorAt(0.0, QColor(10, 18, 34))
        base.setColorAt(1.0, QColor(4, 7, 16))
        p.setBrush(base)
        p.drawRoundedRect(area, 12, 12)
        brilho = QRadialGradient(area.center(), max(area.width(), area.height()) * 0.6)
        brilho.setColorAt(0.0, QColor(40, 90, 140, 60))
        brilho.setColorAt(1.0, QColor(0, 0, 0, 0))
        p.setBrush(brilho)
        p.drawRoundedRect(area, 12, 12)
        self._title(p, area.left() + 12, area.top() + 20, "O cérebro dele ao vivo")
        p.setFont(tema.fonte(8))
        p.setPen(MUTED)
        p.drawText(QRectF(area.left() + 12, area.top() + 26, area.width(), 16), Qt.AlignLeft,
                   "azul: o que ele percebe  ·  rosa: o que se mistura por dentro  ·  amarelo: o que ele faz")
        p.setClipRect(area)
        p.translate(*self._vista.deslocamento)
        p.scale(self._vista.zoom, self._vista.zoom)
        p.setBrush(Qt.NoBrush)
        for a, b, w in arestas:
            (xa, ya), (xb, yb) = pos[a], pos[b]
            caminho = QPainterPath(QPointF(xa, ya))
            _, c1, c2, d = _curva(xa, ya, xb, yb)
            caminho.cubicTo(QPointF(*c1), QPointF(*c2), QPointF(*d))
            cor = QColor(self.COR_INIBIDORA if w < 0 else self.COR_GRUPO[pools[a]["group"]])
            cor.setAlpha(int(28 + 50 * min(1.0, abs(w) / 0.2)))
            p.setPen(QPen(cor, 1.0))
            p.drawPath(caminho)
        p.end()
        self._fundo = (chave, imagem)
        return imagem

    def _rede_viva(self, p, area):
        """Rede do cérebro real em fluxo. Cada disparo real gera sinais proporcionais à intensidade;
        as conexões ativas ganham fluxo de luz; motores disparam sinais de retorno (só visual)."""
        brain = self.app.brain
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
        x0, x2 = area.left() + 130, area.right() - 150
        xs = (x0, (x0 + x2) / 2, x2)
        topo, base = area.top() + 54, area.bottom() - 8
        pos = {}
        for c, ks in enumerate(grupos):
            for r, k in enumerate(ks):
                pos[k] = (xs[c], topo + (base - topo) * (r + 0.5) / max(1, len(ks)))
        for k in list(pos):
            if k not in self._vista.nos:
                self._vista.nos[k] = pos[k]
            pos[k] = self._vista.nos[k]

        p.drawPixmap(0, 0, self._fundo_rede(area, pools, arestas, pos))
        p.save()
        p.setClipRect(area)
        dx, dy = self._vista.deslocamento
        p.translate(dx, dy)
        p.scale(self._vista.zoom, self._vista.zoom)

        p.setPen(Qt.NoPen)
        for sg in st["sinais"]:
            (xa, ya), (xb, yb) = pos[sg["a"]], pos[sg["b"]]
            a_, c1, c2, d = _curva(xa, ya, xb, yb)
            if sg["retorno"]:
                cor = self.COR_RETORNO
            else:
                cor = self.COR_INIBIDORA if sg["w"] < 0 else self.COR_GRUPO[pools[sg["a"]]["group"]]
            s = min(1.0, sg["s"])
            px, py = _bezier(a_, c1, c2, d, s)
            halo = QColor(cor)
            halo.setAlpha(60 if sg.get("basal") else 130)
            p.setBrush(halo)
            p.drawEllipse(QPointF(px, py), 5, 5)
            p.setBrush(QColor(255, 255, 255, 240))
            p.drawEllipse(QPointF(px, py), 2, 2)

        p.setBrush(Qt.NoBrush)
        for an in st["aneis"]:
            x, y = pos[an["k"]]
            f = min(1.0, an["idade"] / (0.9 if an["absorcao"] else 0.5))
            cor = QColor(255, 255, 255) if an["absorcao"] else QColor(self.COR_GRUPO[pools[an["k"]]["group"]])
            cor.setAlpha(int((150 if an["absorcao"] else 200) * (1 - f)))
            p.setPen(QPen(cor, 1.6 if an["absorcao"] else 1.2))
            r = (10 + 16 * f) if an["absorcao"] else (5 + 12 * f)
            p.drawEllipse(QPointF(x, y), r, r)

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
        p.setFont(tema.fonte(8))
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

    def _definicao(self):
        if self._pet_def is None:
            try:
                self._pet_def = config.load_pet(self.app.paths, self.app.cerebro2.pet_id)
            except (OSError, ValueError, AttributeError):
                self._pet_def = {}
        return self._pet_def

    def _jeito_dele(self):
        """O temperamento do pet.json dito em português: o que o faz reagir mais ou menos que o normal."""
        frases = []
        for chave, fator in (self._definicao().get("temperamento") or {}).items():
            if abs(fator - 1) < 0.15:
                continue
            quanto = "mais" if fator > 1 else "menos"
            origem, seta, destino = chave.partition("->")
            frases.append((abs(fator - 1), f"Sente {quanto} {nome_canal(destino)} com {nome_canal(origem)}" if seta
                           else f"Tem {quanto} {nome_canal(origem)} que o normal"))
        return [texto for _, texto in sorted(frases, reverse=True)[:4]]

    def _coluna_do_pet(self, p, area):
        """A coluna muda devagar: é redesenhada 4 vezes por segundo e reaproveitada no resto."""
        agora = time.monotonic()
        if self._lado[1] is None or agora - self._lado[0] >= 0.25:
            dpr = self.devicePixelRatioF()
            imagem = QPixmap(int(area.width() * dpr), int(area.height() * dpr))
            imagem.setDevicePixelRatio(dpr)
            imagem.fill(BG)
            q = QPainter(imagem)
            q.setRenderHint(QPainter.Antialiasing)
            try:
                self._desenhar_pet(q, area.width())
            finally:
                q.end()
            self._lado = (agora, imagem)
        p.drawPixmap(area.topLeft(), self._lado[1])

    def _desenhar_pet(self, p, w):
        """Rosto, estado, o que sente, o que faz com isso e o jeito dele."""
        app = self.app
        estado = app.pet_state
        dormindo = app.asleep
        # rosto
        p.save()
        p.translate(62, 76)
        p.scale(0.68, 0.68)
        draw_face(p, dict(EYE_SHAPES.get(estado.emotion, EYE_SHAPES["observando"])), emotion=estado.emotion,
                  aparencia=app.pet.aparencia)
        if dormindo:
            draw_zzz(p, 0, 0, time.monotonic(), app.pet.aparencia.olho)
        p.restore()
        p.setPen(TEXT)
        p.setFont(tema.fonte(16, QFont.Bold))
        p.drawText(QRectF(134, 46, w - 134, 28), Qt.AlignLeft | Qt.AlignVCenter, app.nome)
        p.setPen(app.pet.aparencia.olho)
        p.setFont(tema.fonte(11, QFont.Bold))
        sentir = EMOTION_NAMES.get(estado.emotion, estado.emotion).capitalize()
        p.drawText(QRectF(134, 76, w - 134, 20), Qt.AlignLeft | Qt.AlignVCenter,
                   "Dormindo" if dormindo else f"Está: {sentir.lower()}")
        humor = "de bom humor" if app.emotion.valence > 0.15 else "incomodado" if app.emotion.valence < -0.15 else "tranquilo"
        agito = "agitado" if app.emotion.arousal > 0.35 else "calmo"
        p.setPen(MUTED)
        p.setFont(tema.fonte(9))
        p.drawText(QRectF(134, 98, w - 134, 18), Qt.AlignLeft | Qt.AlignVCenter, f"{humor}, {agito}")
        y = 132

        def titulo(texto):
            nonlocal y
            self._title(p, 0, y + 10, texto)
            y += 20

        def linha(nome, valor, cor, extra=""):
            nonlocal y
            p.setFont(tema.fonte(9))
            p.setPen(TEXT)
            p.drawText(QRectF(0, y, 140, 18), Qt.AlignLeft | Qt.AlignVCenter, nome.capitalize())
            self._bar(p, 144, y + 6, w * 0.3, min(1.0, valor), cor)
            p.setPen(MUTED)
            p.drawText(QRectF(152 + w * 0.3, y, w, 18), Qt.AlignLeft | Qt.AlignVCenter, extra)
            y += 20

        titulo("O que ele está sentindo")
        eff = app.brain.efficacy()
        sentidos = sorted(((app.intensities.get(n, 0.0), n) for n in app.brain.sensory_names), reverse=True)[:5]
        for valor, nome in sentidos:
            if valor > 0.02:
                linha(nome_canal(nome), valor, INPUT, "já está enjoando" if eff[nome] < 0.7 else "")
        if sentidos[0][0] <= 0.02:
            p.setFont(tema.fonte(9))
            p.setPen(MUTED)
            p.drawText(QRectF(0, y, w, 18), Qt.AlignLeft | Qt.AlignVCenter, "Nada de novo por perto.")
            y += 20
        y += 6
        titulo("O que isso faz nele")
        tom = app.behavior.tone
        for valor, motor in sorted(((tom.r[m], m) for m in tom.r), reverse=True)[:4]:
            linha(nome_canal(motor), valor, MOTOR, MOTOR_EFFECT[motor])
        y += 6
        titulo("Do que ele precisa")
        d = app.drives
        for nome, valor in (("energia", d.energy), ("estímulo", d.stimulation), ("carência", d.contact)):
            linha(nome, valor, GOOD)
        y += 6
        titulo("O jeito dele")
        enjoados = [nome_canal(n) for n in app.brain.sensory_names if eff[n] < 0.7][:4]
        frases = self._jeito_dele() + ([f"Já se acostumou com: {', '.join(enjoados)}"] if enjoados else [])
        p.setFont(tema.fonte(9))
        p.setPen(TEXT)
        for frase in frases or ["Reage como um pet comum, sem nada muito forte."]:
            p.drawText(QRectF(0, y, w, 18), Qt.AlignLeft | Qt.AlignVCenter, "•  " + frase)
            y += 18
        if app.protest.stage:
            y += 4
            p.setPen(EFFICACY)
            p.drawText(QRectF(0, y, w, 18), Qt.AlignLeft | Qt.AlignVCenter,
                       f"Protesto: {STAGE_NAMES[app.protest.stage]}")
