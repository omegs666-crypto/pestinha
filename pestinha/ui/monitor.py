"""
NEURAL MONITOR - o que a rede está fazendo agora, sincronizado com o corpo.

    esquerda   raster de todos os neurônios (últimos 3 s, colunas de 10 ms),
               agrupados por população: sensores, interneurônios, motores
    direita    entrada de cada canal + eficácia sináptica (habituação),
               atividade de cada motor e o parâmetro do corpo que ela controla,
               emoção, homeostase e a resposta da última cutucada

Abre pelo Hub, pelo menu do pet ou pela bandeja; fecha no botão "Fechar" do próprio painel.
Só grava o raster enquanto está aberto. O desenho vai para a placa de vídeo (OpenGL) para não
pesar no resto do PC; sem ela (offscreen ou PESTINHA_SOFTWARE=1) é feito pelo processador.
"""

import math
import os
import random
import time

import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import (QColor, QFont, QGuiApplication, QImage, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap,
                           QRadialGradient, QRegion, QSurfaceFormat)
from PySide6.QtOpenGLWidgets import QOpenGLWidget
from PySide6.QtWidgets import QWidget
from ..core.nervous_system import CONNECTIONS
from ..world.arrastavel import FloatingWidget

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


INTERVALO_MS = 33                    # 30 quadros por segundo


def _usa_placa_de_video():
    return QGuiApplication.platformName() != "offscreen" and os.environ.get("PESTINHA_SOFTWARE") != "1"


class _Tela:
    """Superfície que pinta o monitor inteiro; o mouse passa direto para a janela."""

    def __init__(self, monitor):
        super().__init__(monitor)
        self.monitor = monitor
        self.setAttribute(Qt.WA_TransparentForMouseEvents)

    def desenhar(self):
        p = QPainter(self)
        self.monitor._pintar(p)
        p.end()


class TelaGL(_Tela, QOpenGLWidget):
    def __init__(self, monitor):
        super().__init__(monitor)
        formato = QSurfaceFormat()
        formato.setSamples(4)
        self.setFormat(formato)

    def paintGL(self):
        self.desenhar()


class TelaSoftware(_Tela, QWidget):
    def paintEvent(self, _event):
        self.desenhar()


class Bolas:
    """Carimba os pontos do quadro: cada tamanho, cor e transparência é desenhado uma vez e reaproveitado."""
    _discos = {}

    def __init__(self, p):
        self.p = p

    def __call__(self, x, y, raio, cor, alfa):
        chave = (cor.rgb(), int(raio * 4), min(255, alfa) >> 3)
        disco = self._discos.get(chave) or self._novo(chave)
        self.p.drawPixmap(QPointF(x - disco[1], y - disco[1]), disco[0])

    def cometa(self, x, y, angulo, cor, fraco):
        """O sinal e a sua cauda num desenho só, virado para onde ele anda."""
        chave = ("cometa", cor.rgb(), fraco)
        imagem = self._discos.get(chave)
        if imagem is None:
            imagem = QPixmap(150, 48)                   # 3x o tamanho na tela: cabeça em (41, 8)
            imagem.fill(Qt.transparent)
            q = QPainter(imagem)
            q.setRenderHint(QPainter.Antialiasing)
            q.setPen(Qt.NoPen)
            q.scale(3, 3)
            for k in range(4, -1, -1):
                halo = QColor(cor)
                halo.setAlpha(int((130 if k == 0 else 80) * (1 - k / 5) * (0.45 if fraco else 1.0)))
                q.setBrush(halo)
                q.drawEllipse(QPointF(41 - 8 * k, 8), 6.5 - k, 6.5 - k)
            q.setBrush(QColor(255, 255, 255, 245))
            q.drawEllipse(QPointF(41, 8), 2.4, 2.4)
            q.end()
            self._discos[chave] = imagem
        # o centro do recorte fica 16 px atrás da cabeça
        rad = math.radians(angulo)
        self.p.drawPixmapFragments(QPainter.PixmapFragment.create(
            QPointF(x - 16 * math.cos(rad), y - 16 * math.sin(rad)), QRectF(0, 0, 150, 48), 1 / 3, 1 / 3, angulo), 1, imagem)

    def _novo(self, chave):
        rgb, quartos, alfa = chave
        raio, escala = quartos / 4, 3                    # desenhado 3x maior: continua nítido com zoom
        lado = int(2 * (raio + 1) * escala)
        imagem = QPixmap(lado, lado)
        imagem.setDevicePixelRatio(escala)
        imagem.fill(Qt.transparent)
        q = QPainter(imagem)
        q.setRenderHint(QPainter.Antialiasing)
        q.setPen(Qt.NoPen)
        cor = QColor.fromRgb(rgb)
        cor.setAlpha(min(255, alfa * 8 + 4))
        q.setBrush(cor)
        meio = lado / escala / 2
        q.drawEllipse(QPointF(meio, meio), raio, raio)
        q.end()
        self._discos[chave] = imagem, meio
        return self._discos[chave]


class NeuralMonitor(FloatingWidget):
    """Janela de diagnóstico: mostra os disparos da rede, a atividade dos motores e as necessidades do pet em tempo real."""
    def __init__(self, app, default_pos):
        """Cria a janela do monitor e um relógio para redesenhar."""
        super().__init__(app, "neural", f"{app.nome} · Monitor neural", (1180, 780), (980, 620), default_pos)
        self.setAttribute(Qt.WA_OpaquePaintEvent)
        self.timer = QTimer(self)
        self.timer.setTimerType(Qt.PreciseTimer)
        self._tela = (TelaGL if _usa_placa_de_video() else TelaSoftware)(self)
        self.timer.timeout.connect(self._tela.update)
        self._chips = []
        self._btn_exp = QRectF()
        self._geo_normal = None
        self._vista = Vista()
        self._arrasto_no = None
        self._rede_rect = QRectF()
        self._rot_rects = {}
        self._movel = set()
        self._btn_fechar = QRectF()
        self._fixo = (None, None)          # (assinatura, imagem) do que não se move na rede
        self._lado = (0.0, None)           # (quando, imagem) do painel da direita
        self._pontos = {}                  # pontos de cada fibra, para o tracejado andar
        self._base = (None, None)          # (tamanho, imagem) do fundo parado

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

    # ---------------- desenho ----------------

    def resizeEvent(self, event):
        """Cantos arredondados por máscara: janela opaca é muito mais leve que janela translúcida."""
        super().resizeEvent(event)
        forma = QPainterPath()
        forma.addRoundedRect(QRectF(self.rect()), 16, 16)
        self.setMask(QRegion(forma.toFillPolygon().toPolygon()))
        self._tela.setGeometry(self.rect())
        self._base = self._fixo = (None, None)
        self._lado = (0.0, None)

    def update(self):
        super().update()
        self._tela.update()

    def _pintar(self, p):
        """Desenha o monitor inteiro: raster, barras e painéis."""
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        w, h = self.width(), self.height()
        p.fillRect(self.rect(), BG)
        tema.fundo_arredondado(p, w, h, raio=16)
        split = int(w * 0.6)
        try:
            self._rede_rect = QRectF(16, 16, split - 24, h - 80)
            self._rede_viva(p, self._rede_rect)
            self._lado_direito(p, QRectF(split + 8, 16, w - split - 24, h - 32))
            self._impulsos(p, QRectF(16, h - 52, split - 24, 22), QRectF(16, h - 26, split - 24, 16))
            self._btn_fechar = QRectF(split - 110, 22, 92, 26)
            self._btn_exp = QRectF(split - 146, 22, 30, 26)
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

    def _lado_direito(self, p, area):
        """Os números mudam devagar: o painel é refeito 8 vezes por segundo e reaproveitado no resto."""
        agora = time.monotonic()
        if self._lado[1] is None or agora - self._lado[0] >= 0.12:
            dpr = self.devicePixelRatioF()
            imagem = QPixmap(int(area.width() * dpr), int(area.height() * dpr))
            imagem.setDevicePixelRatio(dpr)
            imagem.fill(Qt.transparent)
            q = QPainter(imagem)
            q.setRenderHint(QPainter.Antialiasing)
            try:
                self._panel(q, QRectF(0, 0, area.width(), area.height()))
            finally:
                q.end()
            self._lado = (agora, imagem)
        p.drawPixmap(area.topLeft(), self._lado[1])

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
        """Fundo do painel: a parte parada (brilho, grade e vinheta) vem pronta; o feixe e a poeira se mexem."""
        dpr = self.devicePixelRatioF()
        chave = (self.width(), self.height(), dpr)
        if self._base[0] != chave:
            imagem = QPixmap(int(self.width() * dpr), int(self.height() * dpr))
            imagem.setDevicePixelRatio(dpr)
            imagem.fill(Qt.transparent)
            q = QPainter(imagem)
            q.setRenderHint(QPainter.Antialiasing)
            self._fundo_parado(q, area)
            q.end()
            self._base = (chave, imagem)
        p.drawPixmap(0, 0, self._base[1])
        fase = st["fase"]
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
        bolas = Bolas(p)
        for k in range(70):
            px = area.left() + ((k * 71.3 + fase * (4 + k % 5) * 6) % area.width())
            py = area.top() + (k * 53.1) % area.height()
            tom = 0.5 + 0.5 * math.sin(fase * 1.1 + k)
            bolas(px, py, 0.7 + 0.5 * tom, QColor(170, 210, 255), int(18 + 45 * tom))

    def _fundo_parado(self, p, area):
        p.setPen(Qt.NoPen)
        base = QLinearGradient(area.left(), area.top(), area.right(), area.bottom())
        base.setColorAt(0.0, QColor(7, 12, 24))
        base.setColorAt(1.0, QColor(4, 7, 16))
        p.setBrush(base)
        p.drawRoundedRect(area, 12, 12)
        brilho = QRadialGradient(area.center(), max(area.width(), area.height()) * 0.6)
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
        vinheta = QRadialGradient(area.center(), max(area.width(), area.height()) * 0.72)
        vinheta.setColorAt(0.0, QColor(0, 0, 0, 0))
        vinheta.setColorAt(1.0, QColor(0, 0, 0, 170))
        p.setBrush(vinheta)
        p.drawRoundedRect(area, 12, 12)

    def _fibras(self, area, pools, caminhos, pos):
        """Imagem com as fibras paradas (três traços cada); só é refeita se o tamanho, o zoom ou um nó mudarem."""
        dpr = self.devicePixelRatioF()
        chave = (self.width(), self.height(), dpr, self._vista.zoom, self._vista.deslocamento, tuple(pos.values()))
        if self._fixo[0] == chave:
            return self._fixo[1]
        self._pontos.clear()
        imagem = QPixmap(int(self.width() * dpr), int(self.height() * dpr))
        imagem.setDevicePixelRatio(dpr)
        imagem.fill(Qt.transparent)
        p = QPainter(imagem)
        p.setRenderHint(QPainter.Antialiasing)
        p.setClipRect(area)
        p.translate(*self._vista.deslocamento)
        p.scale(self._vista.zoom, self._vista.zoom)
        p.setBrush(Qt.NoBrush)
        for (a, _b), ((p0, c1, c2, d), w) in caminhos.items():
            caminho = QPainterPath(QPointF(*p0))
            caminho.cubicTo(QPointF(*c1), QPointF(*c2), QPointF(*d))
            cor = self.COR_INIBIDORA if w < 0 else self.COR_GRUPO[pools[a]["group"]]
            forca = min(1.0, abs(w) / 0.2)
            for largura, alfa in ((4.0, 7), (1.6, 18), (0.8, 46)):
                c = QColor(cor)
                c.setAlpha(int(alfa * (0.6 + 0.8 * forca)))
                p.setPen(QPen(c, largura))
                p.drawPath(caminho)
        p.end()
        self._fixo = (chave, imagem)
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
        x0, x2 = area.left() + 100, area.right() - 100
        xs = (x0, (x0 + x2) / 2, x2)
        topo, base = area.top() + 52, area.bottom() - 6
        pos = {}
        for c, ks in enumerate(grupos):
            for r, k in enumerate(ks):
                pos[k] = (xs[c], topo + (base - topo) * (r + 0.5) / max(1, len(ks)))
        for k in list(pos):
            if k not in self._vista.nos:
                self._vista.nos[k] = pos[k]
            pos[k] = self._vista.nos[k]

        self._fundo_rede(p, area, st)
        self._title(p, area.left() + 12, area.top() + 18, "Rede viva · fluxo = disparos reais do cérebro")
        p.setFont(tema.fonte(7, mono=True))
        p.setPen(MUTED)
        p.drawText(QRectF(area.left() + 12, area.top() + 24, area.width(), 14), Qt.AlignLeft,
                   "cyan = sensores · magenta = interneurônios · amarelo = motores · branco = retorno dos motores")
        caminhos = {(a, b): (_curva(*pos[a], *pos[b]), w) for a, b, w in arestas}
        p.drawPixmap(0, 0, self._fibras(area, pools, caminhos, pos))
        p.save()
        p.setClipRect(area)
        dx, dy = self._vista.deslocamento
        p.translate(dx, dy)
        p.scale(self._vista.zoom, self._vista.zoom)
        for (a, b), (curva, _w) in caminhos.items():
            ativo = min(1.0, st["brilho"].get(a, 0.0))
            cor = QColor(self.COR_GRUPO[pools[a]["group"]])
            cor.setAlpha(int(40 + 180 * ativo))
            p.setPen(QPen(cor, 1.2 + 1.2 * ativo))
            pontos = self._pontos.get(curva)
            if pontos is None:
                pontos = self._pontos[curva] = [QPointF(*_bezier(*curva, i / 48)) for i in range(49)]
            deslocado = int(st["fase"] * (5.0 + 11.0 * ativo))
            p.drawLines([pontos[i + k] for i in range(48) if (i - deslocado) % 3 == 0 for k in (0, 1)])
        caminhos = {chave: (curva, None) for chave, (curva, _w) in caminhos.items()}
        # partículas correndo pelas fibras: uma em repouso, mais numerosas e rápidas nas conexões ativas
        p.setPen(Qt.NoPen)
        bolas = Bolas(p)
        for (a, b), (curva, _) in caminhos.items():
            ativo = min(1.0, st["brilho"].get(a, 0.0))
            cor = QColor(self.COR_GRUPO[pools[a]["group"]])
            n = (1 if ativo > 0.05 else 0) + int(4 * ativo)
            velocidade = 0.22 + 0.5 * ativo
            semente = (a * 7 + b * 13) % 17 / 17.0
            for i in range(n):
                s = (st["fase"] * velocidade + semente + i / n) % 1.0
                px, py = _bezier(*curva, s)
                bolas(px, py, 1.4 + 1.2 * ativo, cor, int(70 + 170 * ativo))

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
            tx, ty = _bezier(a_, c1, c2, d, max(0.0, s - 0.04))
            bolas.cometa(px, py, math.degrees(math.atan2(py - ty, px - tx)) if s else 0.0, cor, sg.get("basal", False))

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
            bolas(x, y, 3.5 + 6 * b, cor, int(30 + 170 * b))
            bolas(x, y, 2.6, cor, 255)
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

    def _rosto(self, p, cx, cy):
        """O pet como está agora: acordado com a expressão do momento, ou dormindo."""
        estado = self.app.pet_state
        p.save()
        p.translate(cx, cy)
        p.scale(0.66, 0.66)
        draw_face(p, dict(EYE_SHAPES.get(estado.emotion, EYE_SHAPES["observando"])), emotion=estado.emotion,
                  aparencia=self.app.pet.aparencia)
        if self.app.asleep:
            draw_zzz(p, 0, 0, time.monotonic(), self.app.pet.aparencia.olho)
        p.restore()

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
            cy = y + (i // 2) * 20
            p.setFont(mono)
            p.setPen(TEXT)
            p.drawText(QRectF(cx, cy, 100, 12), Qt.AlignLeft | Qt.AlignVCenter, nome_canal(name))
            bx = cx + 102
            bw = col_w - 102 - 34
            self._bar(p, bx, cy + 1, bw, app.intensities.get(name, 0.0), INPUT, 5)
            self._bar(p, bx, cy + 8, bw, eff[name], EFFICACY, 3)
            p.setPen(MUTED)
            p.drawText(QRectF(bx + bw + 2, cy, 32, 12), Qt.AlignRight | Qt.AlignVCenter, f"{eff[name]:.2f}")
        y += ((len(names) + 1) // 2) * 20 + 8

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
        self._rosto(p, x + w - 54, y + 46)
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
            p.setPen(TEXT)
            p.drawText(QRectF(x + 98 + w * 0.4, y, 50, 12), Qt.AlignLeft | Qt.AlignVCenter, f"{value:.2f}")
            y += 16
        y += 6
        p.setPen(TEXT)
        pr = app.protest
        p.drawText(QRectF(x, y, w, 14), Qt.AlignLeft,
                   f"insatisfação {pr.grievance:.2f} · protesto: {STAGE_NAMES[pr.stage]} · revoluções {pr.revolutions}")
        y += 16
        poke = app.last_poke_response
        poke_text = "—" if poke is None else f"{poke:.2f}"
        p.drawText(QRectF(x, y, w, 14), Qt.AlignLeft,
                   f"última cutucada: resposta {poke_text} · eficácia da cutucada {eff['POKE']:.2f}"
                   + ("   · DORMINDO" if app.asleep else ""))
