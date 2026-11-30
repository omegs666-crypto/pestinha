"""
LAB MLP - painel didático e interativo da rede feedforward (6 -> 4 -> 4 -> 2).

Você mexe nas entradas e nos alvos; a rede responde na hora (forward) e os neurônios
acendem com as ativações reais. O botão Treinar roda backpropagation em segundo plano,
com progresso ao vivo: os pesos, a saída e a curva de perda se atualizam enquanto a rede aprende.
Pausar guarda o ponto alcançado; Reiniciar volta aos pesos iniciais.
"""

import math
import threading

import numpy as np
from PySide6.QtCore import QObject, QPointF, QRectF, QRunnable, QThreadPool, Qt, QTimer, Signal
from PySide6.QtGui import QBrush, QColor, QLinearGradient, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QCheckBox, QGridLayout, QHBoxLayout, QLabel, QPushButton, QSlider, QVBoxLayout, QWidget,
)

from ..core.mlp import NeuralNetwork
from ..world.arrastavel import FloatingWidget
from . import tema

ENTRADAS_INFO = (                    # as seis medidas do pet que a rede recebe
    {"id": "x1", "nome": "energia", "escala": "0 = esgotado · 1 = cheio",
     "desc": "Quanto ele tem de energia. Baixa energia leva ao cansaço e ao descanso."},
    {"id": "x2", "nome": "estimulação", "escala": "0 = tédio · 1 = animado",
     "desc": "Quanto ele está estimulado pelo que acontece no PC. Pouca estimulação gera tédio."},
    {"id": "x3", "nome": "contato", "escala": "0 = sozinho · 1 = muito contato",
     "desc": "Quanto você interagiu com ele recentemente (cutucadas e carinhos)."},
    {"id": "x4", "nome": "atividade", "escala": "0 = parado · 1 = trabalhando",
     "desc": "O que você está fazendo: ocioso, programando ou jogando."},
    {"id": "x5", "nome": "insatisfação", "escala": "0 = tranquilo · 1 = irritado",
     "desc": "Acúmulo de queixas: travessuras ignoradas, cantinho e castigos."},
    {"id": "x6", "nome": "hora do dia", "escala": "0 = madrugada · 1 = fim do dia",
     "desc": "Momento do dia: influencia o sono e a disposição."},
)
SAIDAS_INFO = (                      # o que a rede responde
    {"id": "y1", "nome": "ficar contente",
     "desc": "Quão contente ele fica: sobe com carinho e bom contato."},
    {"id": "y2", "nome": "pedir atenção",
     "desc": "Quanto ele pede atenção: sobe com solidão e insatisfação."},
)
ENTRADAS = tuple(e["id"] for e in ENTRADAS_INFO)
SAIDAS = tuple(s["id"] for s in SAIDAS_INFO)
X_PADRAO = (0.2, 0.8, 0.5, 0.1, 0.9, 0.3)
Y_PADRAO = (0.9, 0.1)
NOMES_PESOS = ("W1", "W2", "W3", "b1", "b2", "b3")
FORMAS = {"W1": (6, 4), "W2": (4, 4), "W3": (4, 2), "b1": (4,), "b2": (4,), "b3": (2,)}
EPOCAS_LOTE = 500
TAXA = 0.5
PASSO_PROGRESSO = 5          # a cada quantas épocas a interface recebe o estado
MAX_PERDAS = 5000
LIMITE_ENTRADA = (0.0, 1.0)         # sliders vão de 0 a 1: é o que a rede recebe
PONTOS = (                          # estímulos prontos: entradas e a resposta que a rede deve dar
    {"nome": "Ponto 1", "tema": "contente",
     "X": (0.9, 0.8, 0.85, 0.3, 0.1, 0.4), "Y": (0.9, 0.1),
     "dica": "Pet feliz: muita energia, estimulado e com contato. Fica contente.",
     "explica": "energia, estimulação e contato altos, insatisfação baixa. "
                "Esperado: ficar contente alto e pedir atenção baixo."},
    {"nome": "Ponto 2", "tema": "carente",
     "X": (0.4, 0.2, 0.1, 0.2, 0.85, 0.8), "Y": (0.1, 0.9),
     "dica": "Pet carente: pouco contato e muita insatisfação. Pede atenção.",
     "explica": "contato e estimulação baixos, insatisfação alta e fim do dia. "
                "Esperado: pedir atenção alto e ficar contente baixo."},
    {"nome": "Ponto 3", "tema": "indeciso",
     "X": (0.5, 0.5, 0.5, 0.5, 0.5, 0.5), "Y": (0.5, 0.5),
     "dica": "Todas as medidas no meio: a resposta fica equilibrada.",
     "explica": "todas as medidas no meio. Sem preferência: as duas respostas ficam perto de 0,5."},
)
DURACAO = 2.5                       # um ciclo da coreografia do sinal, em segundos
CHEGADA = (0.25, 0.70, 1.15, 1.60)  # quando a onda chega a cada camada (entrada pulsa antes, até 0,25 s)
TRAJETO = 0.45                      # tempo base de um feixe entre camadas; conexão mais forte é mais rápida
ONDA_S = 0.5                        # duração do anel de choque ao atingir um neurônio
CORES_CAMADA = (tema.CYAN, tema.INDIGO, tema.VERDE, tema.LARANJA)   # entrada, oculta 1, oculta 2, saída
CORES_ALVO = tema.ROSA              # resposta desejada e rótulos da saída


def _pesos_validos(pesos):
    """Dict com os seis parâmetros nas formas certas e sem valores não finitos."""
    try:
        return all(
            isinstance(pesos.get(n), np.ndarray) and pesos[n].shape == FORMAS[n] and np.isfinite(pesos[n]).all()
            for n in NOMES_PESOS
        )
    except (AttributeError, TypeError):
        return False


def _copia_pesos(rede):
    return {n: getattr(rede, n).copy() for n in NOMES_PESOS}


def _limitada(valor):
    """Ativação para o desenho: número finito entre 0 e 1."""
    try:
        valor = float(valor)
    except (TypeError, ValueError, OverflowError):
        return 0.0
    return max(0.0, min(1.0, valor)) if np.isfinite(valor) else 0.0


class _TreinoSignals(QObject):
    """Sinais do worker; chegam à thread da interface em fila."""

    progresso = Signal(object)
    concluido = Signal(object)
    falhou = Signal(str)
    liberado = Signal(object)


class _TreinoTask(QRunnable):
    """Treina uma cópia isolada da rede com as entradas e alvos escolhidos, emitindo o estado a cada passo."""

    def __init__(self, pesos, X, Y, epocas, taxa, cancelamento):
        super().__init__()
        self.pesos = pesos
        self.X, self.Y = X, Y
        self.epocas = epocas
        self.taxa = taxa
        self.cancelamento = cancelamento
        self.signals = _TreinoSignals()
        self.thread_ident = None

    def run(self):
        self.thread_ident = threading.get_ident()
        try:
            rede = NeuralNetwork()
            for nome in NOMES_PESOS:
                setattr(rede, nome, self.pesos[nome].copy())
            pendentes = []
            epoca = 0
            while epoca < self.epocas and not self.cancelamento.is_set():
                epoca += 1
                pendentes.append(rede.mse(self.Y, rede.forward(self.X)))
                rede.backward(self.X, self.Y, self.taxa)
                if epoca % PASSO_PROGRESSO == 0:
                    self.signals.progresso.emit({"pesos": _copia_pesos(rede), "perdas": pendentes, "epoca": epoca})
                    pendentes = []
            self.signals.concluido.emit({
                "pesos": _copia_pesos(rede), "perdas": pendentes, "epoca": epoca,
                "cancelado": self.cancelamento.is_set(),
            })
        except Exception as error:
            self.signals.falhou.emit(str(error)[:240])
        finally:
            self.signals.liberado.emit(self)

    def cancelar(self):
        """Para o loop de épocas no próximo passo; o ponto alcançado é mantido."""
        self.cancelamento.set()


def _suave(t):
    t = min(1.0, max(0.0, t))
    return t * t * (3 - 2 * t)


def _curva(x0, y0, x1, y1):
    """Fibra em S: sai na horizontal do neurônio de origem e chega na horizontal do de destino."""
    dx = (x1 - x0) * 0.5
    return (x0, y0), (x0 + dx, y0), (x1 - dx, y1), (x1, y1)


def _bezier(p0, p1, p2, p3, s):
    u = 1 - s
    a, b, c, d = u * u * u, 3 * u * u * s, 3 * u * s * s, s * s * s
    return (a * p0[0] + b * p1[0] + c * p2[0] + d * p3[0], a * p0[1] + b * p1[1] + c * p2[1] + d * p3[1])


class RedeWidget(QWidget):
    """Rede 6-4-4-2 desenhada como fibras luminosas sobre fundo preto (estilo de rede neural animada):
    cada conexão é uma fibra curva colorida pela camada de origem, com brilho proporcional ao peso;
    a onda é um ponto branco que percorre as fibras, e cada neurônio acende e emite um anel."""

    QUADRO_MS = 33

    def __init__(self):
        super().__init__()
        self.rede = None
        self.ativ = None          # [entrada, oculta1, oculta2, saída] do último forward
        self.alvo = np.zeros(2)
        self._t = None            # tempo dentro do ciclo da coreografia; None = parada
        self._continuo = False    # durante o treino a onda repete sem parar
        self.setMinimumSize(360, 230)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setToolTip("Fibras = conexões entre neurônios; quanto mais brilhante, mais forte o peso.\n"
                        "Pontos brancos = o sinal viajando pela rede.\n"
                        "Anel vermelho tracejado = resposta desejada (alvo).")
        self._timer = QTimer(self)
        self._timer.setInterval(self.QUADRO_MS)
        self._timer.timeout.connect(self._quadro)

    def atualizar(self, rede, ativ, alvo):
        self.rede, self.ativ, self.alvo = rede, ativ, alvo
        self.update()

    def disparar(self):
        """Uma entrada mudou: o sinal percorre a rede uma vez (o ciclo dura DURACAO segundos)."""
        self._t = 0.0
        self._ligar()

    def definir_continuo(self, ativo):
        """Durante o treino o sinal repete em ciclos; ao parar, o ciclo atual termina e a rede se acalma."""
        self._continuo = bool(ativo)
        if self._continuo and self._t is None:
            self._t = 0.0
        self._ligar()

    def _ligar(self):
        if self.isVisible() and self._t is not None:
            if not self._timer.isActive():
                self._timer.start()
        else:
            self._timer.stop()

    def _quadro(self):
        if self._t is None:
            self._timer.stop()
            return
        self._t += self.QUADRO_MS / 1000.0
        if self._t >= DURACAO:
            if self._continuo:
                self._t -= DURACAO
            else:
                self._t = None
                self._timer.stop()
        self.update()

    def showEvent(self, event):
        super().showEvent(event)
        self._ligar()

    def hideEvent(self, event):
        self._timer.stop()
        super().hideEvent(event)

    def _posicoes(self):
        w, h = self.width(), self.height()
        camadas = [6, 4, 4, 2]
        esq, dir_ = 100, 130                      # à esquerda cabe o rótulo x1..x6; à direita, y1 e o alvo
        xs = [esq + (w - esq - dir_) * i / (len(camadas) - 1) for i in range(len(camadas))]
        margem = 26
        return [[(x, margem + (h - 2 * margem) * (i + 0.5) / n) for i in range(n)] for x, n in zip(xs, camadas)]

    def paintEvent(self, _ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0, 0, 0))
        p.drawRoundedRect(QRectF(0, 0, self.width(), self.height()), 12, 12)
        pos = self._posicoes()
        if self.rede is None or not _pesos_validos({n: getattr(self.rede, n) for n in NOMES_PESOS}):
            p.setFont(tema.fonte(8))
            p.setPen(tema.FRACO)
            p.drawText(self.rect(), Qt.AlignCenter, "Pesos inválidos: clique em Reiniciar")
            p.end()
            return
        ativ = self.ativ or [np.zeros(6), np.zeros(4), np.zeros(4), np.zeros(2)]
        self._fibras(p, pos, [self.rede.W1, self.rede.W2, self.rede.W3])
        if self._t is not None:
            self._coreografia(p, pos, ativ)
        for ci, camada in enumerate(pos):
            for j, (x, y) in enumerate(camada):
                self._neuronio(p, x, y, CORES_CAMADA[ci], _limitada(ativ[ci][j]), 0.0)
        p.setBrush(Qt.NoBrush)
        for j, (x, y) in enumerate(pos[-1]):
            p.setPen(QPen(CORES_ALVO, 1.2, Qt.DashLine))
            p.drawEllipse(QPointF(x, y), 15, 15)
        p.setFont(tema.fonte(8))
        for j, (x, y) in enumerate(pos[0]):
            p.setPen(QPen(CORES_CAMADA[0]))
            p.drawText(QRectF(0, y - 8, x - 16, 16), Qt.AlignRight | Qt.AlignVCenter, ENTRADAS_INFO[j]["nome"])
        vencedora = int(np.argmax([float(v) if np.isfinite(v) else 0.0 for v in ativ[3]]))
        for j, (x, y) in enumerate(pos[-1]):
            saida = float(ativ[3][j]) if np.isfinite(ativ[3][j]) else 0.0
            nome = ("★ " if j == vencedora and saida > 0.5 else "") + SAIDAS_INFO[j]["nome"]
            p.setPen(QPen(CORES_ALVO))
            p.drawText(QRectF(x + 18, y - 17, 130, 14), Qt.AlignLeft | Qt.AlignVCenter, nome)
            p.setPen(tema.FRACO)
            p.drawText(QRectF(x + 18, y + 1, 130, 14), Qt.AlignLeft | Qt.AlignVCenter,
                       f"{saida:.2f} · alvo {self.alvo[j]:.2f}")
        p.setPen(tema.FRACO)
        for ci, nome in enumerate(("entrada", "oculta 1", "oculta 2", "saída")):
            x = pos[ci][0][0]
            p.drawText(QRectF(x - 40, self.height() - 17, 80, 14), Qt.AlignCenter, nome)
        p.end()

    def _fibras(self, p, pos, pesos):
        """Todas as conexões como fibras curvas: cor da camada de origem, brilho pelo peso."""
        p.setBrush(Qt.NoBrush)
        for cam, W in enumerate(pesos):
            wmax = max(1e-6, float(np.abs(W).max()))
            for i, (x0, y0) in enumerate(pos[cam]):
                for j, (x1, y1) in enumerate(pos[cam + 1]):
                    forca = abs(float(W[i, j])) / wmax
                    caminho = QPainterPath(QPointF(x0, y0))
                    a, b, c, d = _curva(x0, y0, x1, y1)
                    caminho.cubicTo(QPointF(*b), QPointF(*c), QPointF(*d))
                    brilho = QColor(CORES_CAMADA[cam])
                    brilho.setAlpha(int(40 + 70 * forca))
                    p.setPen(QPen(brilho, 4.0))
                    p.drawPath(caminho)
                    nucleo = QColor(CORES_CAMADA[cam]).lighter(140)
                    nucleo.setAlpha(int(90 + 165 * forca))
                    p.setPen(QPen(nucleo, 0.7 + 1.1 * forca))
                    p.drawPath(caminho)

    def _neuronio(self, p, x, y, cor, a, f):
        """Neurônio: anel colorido sobre miolo escuro; acende com a ativação e com o brilho da onda."""
        intensidade = min(1.0, 0.45 + 0.5 * a + f)
        for raio, alfa in ((15 + 3 * f, 45), (10.5, 110), (7.5, 255)):
            disco = QColor(cor).lighter(120 if raio == 7.5 else 100)
            disco.setAlpha(int(alfa * intensidade))
            p.setPen(Qt.NoPen)
            p.setBrush(disco)
            p.drawEllipse(QPointF(x, y), raio, raio)
        p.setBrush(QColor(255, 255, 255, int(60 + 180 * min(1.0, a + f))))
        p.drawEllipse(QPointF(x, y), 2.6, 2.6)

    def _coreografia(self, p, pos, ativ):
        """O sinal: entrada pulsa, um ponto branco percorre cada fibra forte, o neurônio acende e emite um anel."""
        t = self._t
        pulso = 1.0 + 0.15 * math.sin(math.pi * t / 0.3) if t < 0.3 else 1.0
        p.setPen(Qt.NoPen)
        if t < 0.3:
            for x, y in pos[0]:
                halo = QColor(CORES_CAMADA[0])
                halo.setAlpha(int(90 * math.sin(math.pi * t / 0.3)))
                p.setBrush(halo)
                p.drawEllipse(QPointF(x, y), 8.5 * pulso + 3, 8.5 * pulso + 3)
        for ci in range(1, len(pos)):
            desde = t - CHEGADA[ci]
            for j, (x, y) in enumerate(pos[ci]):
                if desde < 0:
                    continue
                if desde <= ONDA_S:
                    fr = desde / ONDA_S
                    cor = QColor(CORES_CAMADA[ci])
                    cor.setAlpha(int(190 * (1 - fr)))
                    p.setBrush(Qt.NoBrush)
                    p.setPen(QPen(cor, 1.4))
                    r = 9 + 16 * _suave(fr)
                    p.drawEllipse(QPointF(x, y), r, r)
                    p.setPen(Qt.NoPen)
                f = max(0.0, 1.0 - desde / 0.6)
                if f > 0:
                    self._neuronio(p, x, y, CORES_CAMADA[ci], _limitada(ativ[ci][j]), f)
        vencedora = int(np.argmax([float(v) if np.isfinite(v) else 0.0 for v in ativ[3]]))
        desde = t - CHEGADA[3]
        if desde >= 0:
            x, y = pos[3][vencedora]
            pulsa = 1 + 0.25 * max(0.0, math.sin(2 * math.pi * 2 * desde))
            halo = QColor(CORES_CAMADA[3])
            halo.setAlpha(90)
            p.setPen(Qt.NoPen)
            p.setBrush(halo)
            p.drawEllipse(QPointF(x, y), 13 * pulsa, 13 * pulsa)
        for cam, W in enumerate([self.rede.W1, self.rede.W2, self.rede.W3]):
            wmax = max(1e-6, float(np.abs(W).max()))
            inicio = CHEGADA[cam]
            for i, (x0, y0) in enumerate(pos[cam]):
                for j, (x1, y1) in enumerate(pos[cam + 1]):
                    forca = abs(float(W[i, j])) / wmax
                    if forca < 0.2:
                        continue
                    s = (t - inicio) / (TRAJETO * (1.25 - 0.5 * forca))   # conexão forte = ponto mais rápido
                    if s < 0 or s > 1:
                        continue
                    a, b, c, d = _curva(x0, y0, x1, y1)
                    for k, atraso in enumerate((0.0, 0.05)):
                        if s - atraso < 0:
                            continue
                        px, py = _bezier(a, b, c, d, min(1.0, s - atraso))
                        cor = QColor(255, 255, 255)
                        cor.setAlpha(int((240 - 150 * k) * (0.4 + 0.6 * forca)))
                        p.setBrush(cor)
                        r = 2.6 - 1.0 * k
                        p.drawEllipse(QPointF(px, py), r, r)
        p.setBrush(Qt.NoBrush)


class CurvaPerda(QWidget):
    """Curva da perda em escala logarítmica, com animação suave, ponto pulsando durante o treino e leitura ao passar o mouse.

    Anima só enquanto há algo se movendo ou treinando, e só com o painel visível: fora disso o timer para."""

    QUADRO_MS = 33                      # ~30 quadros por segundo, enquanto anima
    SUAVIZA = 0.22                      # fração do caminho até o valor novo a cada quadro

    def __init__(self):
        super().__init__()
        self.perdas = []
        self._alvo = []                 # log10 da perda (valores reais)
        self._mostra = []               # log10 exibido (interpolado até o alvo)
        self._pulsar = False
        self._fase = 0.0
        self._mouse_x = None
        self.setMinimumHeight(110)
        self.setMouseTracking(True)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self._timer = QTimer(self)
        self._timer.setInterval(self.QUADRO_MS)
        self._timer.timeout.connect(self._quadro)

    def definir(self, perdas):
        self.perdas = [float(v) for v in perdas[-600:] if np.isfinite(v)]
        self._alvo = [math.log10(max(v, 1e-12)) for v in self.perdas]
        if len(self._mostra) > len(self._alvo):
            self._mostra = self._mostra[:len(self._alvo)]
        while len(self._mostra) < len(self._alvo):          # ponto novo nasce do último exibido e cresce até o alvo
            self._mostra.append(self._mostra[-1] if self._mostra else self._alvo[len(self._mostra)])
        self._ligar()
        self.update()

    def pulsar(self, ativo):
        """Liga o pulso do último ponto enquanto o treino roda."""
        self._pulsar = bool(ativo)
        self._ligar()

    def _ligar(self):
        movendo = any(abs(a - m) > 1e-4 for a, m in zip(self._alvo, self._mostra))
        if self.isVisible() and (self._pulsar or movendo):
            if not self._timer.isActive():
                self._timer.start()
        else:
            self._timer.stop()

    def _quadro(self):
        self._fase += self.QUADRO_MS / 1000.0
        mexeu = False
        for i, alvo in enumerate(self._alvo):
            diff = alvo - self._mostra[i]
            if abs(diff) > 1e-4:
                self._mostra[i] += diff * self.SUAVIZA
                mexeu = True
            else:
                self._mostra[i] = alvo
        if not mexeu and not self._pulsar:
            self._timer.stop()
        self.update()

    def hideEvent(self, event):
        self._timer.stop()
        super().hideEvent(event)

    def showEvent(self, event):
        super().showEvent(event)
        self._ligar()

    def leaveEvent(self, event):
        self._mouse_x = None
        self.update()
        super().leaveEvent(event)

    def mouseMoveEvent(self, event):
        self._mouse_x = event.position().x()
        self.update()
        event.ignore()                  # o hover não pode engolir o arraste do painel (o movimento sobe ao painel)

    def _area(self):
        """Retângulo do gráfico, descontando eixos e rótulos."""
        return QRectF(44, 20, self.width() - 56, self.height() - 42)

    def paintEvent(self, _ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        tema.cartao(p, QRectF(0, 0, w, h), raio=10)
        area = self._area()
        p.setFont(tema.fonte(8))
        if len(self._mostra) < 2:
            p.setPen(tema.FRACO)
            p.drawText(self.rect(), Qt.AlignCenter, "Treine para ver a perda cair")
            p.end()
            return
        lo = min(self._mostra) - 0.05
        hi = max(self._mostra) + 0.05
        span = max(1e-6, hi - lo)
        n = len(self._mostra)

        def xy(i, v):
            return (area.left() + area.width() * i / (n - 1),
                    area.bottom() - (v - lo) / span * area.height())

        # grade horizontal com valores em escala real (potências de 10)
        for decada in range(math.floor(lo), math.ceil(hi) + 1):      # marcas em potências de 10
            if not lo <= decada <= hi:
                continue
            _, y = xy(0, decada)
            p.setPen(QPen(QColor(255, 255, 255, 16), 1))
            p.drawLine(int(area.left()), int(y), int(area.right()), int(y))
            p.setPen(tema.FRACO)
            p.drawText(QRectF(0, y - 7, 40, 14), Qt.AlignRight | Qt.AlignVCenter, f"1e{decada}")
        p.drawText(QRectF(area.left(), h - 16, area.width(), 14), Qt.AlignLeft, "épocas")
        p.drawText(QRectF(area.left(), h - 16, area.width(), 14), Qt.AlignRight, str(len(self.perdas)))

        # área preenchida com degradê e a linha
        pts = [xy(i, v) for i, v in enumerate(self._mostra)]
        caminho = QPainterPath(QPointF(pts[0][0], area.bottom()))
        for x, y in pts:
            caminho.lineTo(x, y)
        caminho.lineTo(pts[-1][0], area.bottom())
        caminho.closeSubpath()
        degrade = QLinearGradient(0, area.top(), 0, area.bottom())
        degrade.setColorAt(0, QColor(tema.VERDE.red(), tema.VERDE.green(), tema.VERDE.blue(), 90))
        degrade.setColorAt(1, QColor(tema.VERDE.red(), tema.VERDE.green(), tema.VERDE.blue(), 0))
        p.fillPath(caminho, QBrush(degrade))
        p.setPen(QPen(tema.VERDE, 1.8))
        p.setBrush(Qt.NoBrush)
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            p.drawLine(QPointF(x0, y0), QPointF(x1, y1))

        # ponto final, com brilho pulsando durante o treino
        ux, uy = pts[-1]
        if self._pulsar:
            raio = 6 + 3 * (0.5 + 0.5 * math.sin(self._fase * 6))
            halo = QColor(tema.VERDE)
            halo.setAlpha(70)
            p.setPen(Qt.NoPen)
            p.setBrush(halo)
            p.drawEllipse(QPointF(ux, uy), raio, raio)
        p.setBrush(tema.VERDE)
        p.setPen(QPen(tema.INK, 1))
        p.drawEllipse(QPointF(ux, uy), 3.5, 3.5)

        # leitura ao passar o mouse
        if self._mouse_x is not None and area.left() <= self._mouse_x <= area.right():
            i = round((self._mouse_x - area.left()) / area.width() * (n - 1))
            i = max(0, min(n - 1, i))
            x, y = pts[i]
            p.setPen(QPen(QColor(255, 255, 255, 60), 1))
            p.drawLine(int(x), int(area.top()), int(x), int(area.bottom()))
            p.setBrush(tema.VERDE)
            p.setPen(QPen(tema.INK, 1))
            p.drawEllipse(QPointF(x, y), 3.5, 3.5)
            texto = f"época {i + 1} · perda {self.perdas[i]:.6f}"
            p.setPen(tema.TEXTO)
            largura = 190
            tx = min(max(x - largura / 2, area.left()), area.right() - largura)
            p.drawText(QRectF(tx, 2, largura, 16), Qt.AlignCenter, texto)
        else:
            p.setPen(tema.TEXTO)
            p.drawText(QRectF(area.left(), 2, area.width(), 16), Qt.AlignRight, f"perda {self.perdas[-1]:.6f}")
        p.end()


class LabMLP(FloatingWidget):
    """Painel 'Laboratório MLP': entradas e alvos ao vivo, treino com progresso, pausa e reinício."""

    def __init__(self, app, pos):
        super().__init__(app, "mlp", "Laboratório MLP", (480, 760), (420, 640), pos)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.rede = NeuralNetwork()
        self.perdas = []
        self.saida = np.zeros(2)
        self._pool = QThreadPool(self)
        self._pool.setMaxThreadCount(1)
        self._treino_task = None
        corpo = QVBoxLayout(self)
        corpo.setContentsMargins(14, 12, 24, 14)
        corpo.setSpacing(8)
        cabeca = QLabel("Laboratório MLP")
        cabeca.setStyleSheet(f"color: {tema.TEXTO.name()}; font-family: '{tema.FONTE}'; font-size: 13px; font-weight: 700;")
        subtitulo = QLabel("rede 6 → 4 → 4 → 2  ·  ReLU nas ocultas, sigmoide na saída")
        subtitulo.setStyleSheet(f"color: {tema.FRACO.name()}; font-family: '{tema.FONTE}'; font-size: 10px;")
        corpo.addWidget(cabeca)
        corpo.addWidget(subtitulo)
        self.desenho = RedeWidget()
        corpo.addWidget(self.desenho, 1)
        self._x_visto = None
        grade = QGridLayout()
        grade.setHorizontalSpacing(8)
        grade.setVerticalSpacing(4)
        self.sl_entrada, self.sl_alvo, self.lbl_valor = [], [], []
        info = list(ENTRADAS_INFO) + list(SAIDAS_INFO)
        valores = [v for v in X_PADRAO] + [v for v in Y_PADRAO]
        for linha, (item, valor) in enumerate(zip(info, valores)):
            nome = item["id"]
            entrada = linha < len(ENTRADAS_INFO)
            rotulo = QLabel(f"{item['nome']} ({nome})")
            escala = item.get('escala', 'resposta da rede, de 0 a 1')
            rotulo.setToolTip(f"{item['nome']}: {item['desc']}\nEscala: {escala}")
            rotulo.setStyleSheet(f"color: {tema.FRACO.name()}; font-family: '{tema.FONTE}'; font-size: 10px;")
            rotulo.setFixedWidth(84)
            sl = QSlider(Qt.Horizontal)
            sl.setMinimumWidth(120)
            sl.setRange(round(LIMITE_ENTRADA[0] * 100), round(LIMITE_ENTRADA[1] * 100))
            sl.setValue(round(valor * 100))
            sl.setStyleSheet(self._estilo_slider())
            if entrada:
                dica = f"{item['nome']} · {item['escala']}\n{item['desc']}"
            else:
                dica = f"alvo para {item['nome']} ({nome}), de 0 a 1.\nO treino empurra a resposta para este valor."
            sl.setToolTip(dica)
            num = QLabel(f"{valor:.2f}")
            num.setStyleSheet(f"color: {tema.TEXTO.name()}; font-family: '{tema.FONTE}'; font-size: 10px;")
            num.setFixedWidth(34)
            sl.valueChanged.connect(lambda _v, i=linha: self._valor_mudou(i))
            grade.addWidget(rotulo, linha, 0)
            grade.addWidget(sl, linha, 1)
            grade.addWidget(num, linha, 2)
            (self.sl_entrada if entrada else self.sl_alvo).append(sl)
            self.lbl_valor.append(num)
        corpo.addLayout(grade)
        pontos = QHBoxLayout()
        pontos.setSpacing(6)
        rotulo_pontos = QLabel("estímulos:")
        rotulo_pontos.setStyleSheet(f"color: {tema.FRACO.name()}; font-family: '{tema.FONTE}'; font-size: 10px;")
        pontos.addWidget(rotulo_pontos)
        self.btn_pontos = []
        for i, ponto in enumerate(PONTOS):
            botao = QPushButton(ponto["nome"])
            botao.setStyleSheet(tema.qss_pill())
            botao.setToolTip(ponto["dica"])
            botao.clicked.connect(lambda _c=False, k=i: self.aplicar_ponto(k))
            pontos.addWidget(botao)
            self.btn_pontos.append(botao)
        corpo.addLayout(pontos)
        self.explica = QLabel("Escolha um estímulo para carregar entradas e alvo prontos, ou mexa nos sliders.")
        self.explica.setWordWrap(True)
        self.explica.setStyleSheet(f"color: {tema.TEXTO.name()}; font-family: '{tema.FONTE}'; font-size: 10px;")
        corpo.addWidget(self.explica)
        self.usar_pontos = QCheckBox("treinar com os 3 estímulos juntos (em vez do ponto atual)")
        self.usar_pontos.setToolTip(
            "Os três estímulos ao mesmo tempo ensinam a rede a responder certo nos casos contente, "
            "carente e indeciso. Os sliders continuam mostrando o ponto atual.")
        self.usar_pontos.setStyleSheet(f"color: {tema.FRACO.name()}; font-family: '{tema.FONTE}'; font-size: 10px;")
        corpo.addWidget(self.usar_pontos)
        botoes = QHBoxLayout()
        self.btn_treinar = QPushButton(f"Treinar {EPOCAS_LOTE} épocas")
        self.btn_treinar.setStyleSheet(tema.qss_pill())
        self.btn_treinar.setToolTip(
            "Ajusta os pesos por 500 épocas com o estímulo atual (ou com os 3, se marcado). "
            "Clique de novo para pausar: o ponto alcançado fica guardado.")
        self.btn_treinar.clicked.connect(self.treinar)
        self.btn_reiniciar = QPushButton("Reiniciar pesos")
        self.btn_reiniciar.setStyleSheet(tema.qss_pill())
        self.btn_reiniciar.setToolTip("Volta aos pesos iniciais e apaga a curva. Indisponível durante o treino.")
        self.btn_reiniciar.clicked.connect(self.reiniciar)
        botoes.addWidget(self.btn_treinar)
        botoes.addWidget(self.btn_reiniciar)
        corpo.addLayout(botoes)
        self.curva = CurvaPerda()
        self.curva.setToolTip("Perda (erro) por época, em escala logarítmica: quanto mais baixa, melhor a rede "
                              "responde aos alvos.")
        corpo.addWidget(self.curva)
        self.saida_lbl = QLabel()
        self.saida_lbl.setStyleSheet(f"color: {tema.TEXTO.name()}; background: transparent; font-size: 11px;")
        corpo.addWidget(self.saida_lbl)
        self.rotulo = QLabel("Mexa nas entradas: a rede responde na hora e uma onda percorre a rede.")
        self.rotulo.setWordWrap(True)
        self.rotulo.setStyleSheet(f"color: {tema.FRACO.name()}; font-family: '{tema.FONTE}'; font-size: 10px;")
        corpo.addWidget(self.rotulo)
        self.limites = QLabel("limites: entradas e alvos de 0 a 1 · 500 épocas por clique · "
                              "guarda até 5000 épocas (a curva mostra as últimas 600)")
        self.limites.setWordWrap(True)
        self.limites.setStyleSheet(f"color: {tema.FRACO.name()}; font-family: '{tema.FONTE}'; font-size: 9px;")
        corpo.addWidget(self.limites)
        self._prever()

    def paintEvent(self, _ev):
        """Fundo escuro arredondado, como o monitor e o protesto: sem ele o painel ficava transparente."""
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        tema.fundo_arredondado(p, self.width(), self.height(), raio=16)
        p.end()

    @staticmethod
    def _estilo_slider():
        return (
            "QSlider::groove:horizontal { height: 3px; background: #34363b; border-radius: 2px; }"
            f"QSlider::sub-page:horizontal {{ background: {tema.CYAN.name()}; border-radius: 2px; }}"
            f"QSlider::handle:horizontal {{ width: 12px; margin: -5px 0; border-radius: 6px; background: {tema.INK.name()}; }}"
        )

    def _valores_entrada(self):
        return np.array([s.value() / 100.0 for s in self.sl_entrada])

    def _valores_alvo(self):
        return np.array([s.value() / 100.0 for s in self.sl_alvo])

    def _valor_mudou(self, linha):
        self.lbl_valor[linha].setText(f"{(self.sl_entrada + self.sl_alvo)[linha].value() / 100:.2f}")
        self._prever()

    def _prever(self):
        """Forward com as entradas atuais: atualiza ativações, saída e o desenho."""
        x = self._valores_entrada()
        try:
            saida = self.rede.forward(x)
        except (ValueError, FloatingPointError):
            self.desenho.atualizar(None, None, self._valores_alvo())
            self.saida_lbl.setText("Pesos inválidos: clique em Reiniciar pesos.")
            return
        cache = self.rede._cache
        self.saida = np.array(saida, dtype=float)
        ativ = [x.copy(), cache[2][0].copy(), cache[4][0].copy(), self.saida.copy()]
        alvo = self._valores_alvo()
        self.desenho.atualizar(self.rede, ativ, alvo)
        self.saida_lbl.setText(
            f"saída y1 {saida[0]:.3f} · y2 {saida[1]:.3f}  |  erro (MSE) {NeuralNetwork.mse(alvo, saida):.5f}"
        )
        if self._x_visto is None or not np.allclose(x, self._x_visto):
            self.desenho.disparar()           # só uma entrada nova dispara a onda; o treino não repete
        self._x_visto = x.copy()

    def aplicar_ponto(self, k):
        """Carrega um estímulo pronto nas entradas e no alvo, de uma vez (uma só atualização da rede)."""
        ponto = PONTOS[k]
        todos = self.sl_entrada + self.sl_alvo
        for sl, valor in zip(todos, ponto["X"] + ponto["Y"]):
            sl.blockSignals(True)
            sl.setValue(round(valor * 100))
            sl.blockSignals(False)
        for linha, sl in enumerate(todos):
            self.lbl_valor[linha].setText(f"{sl.value() / 100:.2f}")
        self.explica.setText(f"{ponto['nome']} · {ponto['tema']}: {ponto['explica']}")
        self._prever()

    def treinar(self):
        """Inicia o treino com o estímulo atual (ou com os três, se marcado); com treino rodando, pausa."""
        if self._treino_task is not None:
            self.cancelar_treino()
            return
        if self.usar_pontos.isChecked():
            X = np.array([p["X"] for p in PONTOS], dtype=float)
            Y = np.array([p["Y"] for p in PONTOS], dtype=float)
            descricao = "os 3 estímulos juntos"
        else:
            X = self._valores_entrada().reshape(1, 6)
            Y = self._valores_alvo().reshape(1, 2)
            descricao = "o estímulo atual"
        task = _TreinoTask(_copia_pesos(self.rede), X, Y, EPOCAS_LOTE, TAXA, threading.Event())
        task.signals.progresso.connect(self._progresso)
        task.signals.concluido.connect(self._treino_concluido)
        task.signals.falhou.connect(self._treino_falhou)
        task.signals.liberado.connect(self._treino_liberado)
        self._treino_task = task
        self.btn_treinar.setText("Pausar")
        self.curva.pulsar(True)
        self.desenho.definir_continuo(True)
        self.btn_reiniciar.setEnabled(False)
        self.usar_pontos.setEnabled(False)
        self.rotulo.setText(f"Treinando com {descricao} em segundo plano…")
        self._pool.start(task)

    def _aplicar(self, pesos):
        """Copia os pesos do worker para a rede da interface (depois de validar as formas)."""
        if not _pesos_validos(pesos):
            return False
        for nome in NOMES_PESOS:
            setattr(self.rede, nome, pesos[nome].copy())
        return True

    def _progresso(self, dados):
        if not self._aplicar(dados["pesos"]):
            return
        self.perdas = (self.perdas + dados["perdas"])[-MAX_PERDAS:]
        self.curva.definir(self.perdas)
        self.rotulo.setText(f"treinando: época {dados['epoca']}/{EPOCAS_LOTE} · perda {self.perdas[-1]:.6f}")
        self._prever()

    def _treino_concluido(self, dados):
        if not self._aplicar(dados["pesos"]):
            self._treino_falhou("pesos inválidos ao final do treino")
            return
        self.perdas = (self.perdas + dados["perdas"])[-MAX_PERDAS:]
        self.curva.definir(self.perdas)
        estado = "pausado" if dados["cancelado"] else "concluído"
        perda = f"{self.perdas[-1]:.6f}" if self.perdas else "—"
        self.rotulo.setText(f"treino {estado} em {dados['epoca']} épocas · perda {perda}")
        self._prever()

    def _treino_falhou(self, message):
        self.rotulo.setText(f"Treino interrompido: {message}")

    def _treino_liberado(self, _task):
        self._treino_task = None
        self.curva.pulsar(False)
        self.desenho.definir_continuo(False)
        self.btn_treinar.setText(f"Treinar {EPOCAS_LOTE} épocas")
        self.btn_reiniciar.setEnabled(True)
        self.usar_pontos.setEnabled(True)

    def reiniciar(self):
        """Volta aos pesos iniciais e apaga a curva; só quando não há treino rodando."""
        if self._treino_task is not None:
            return
        self.rede = NeuralNetwork()
        self.perdas = []
        self.curva.definir([])
        self.rotulo.setText("Pesos reiniciados.")
        self._prever()

    def cancelar_treino(self):
        """Pede ao worker para parar entre épocas sem bloquear a interface."""
        if self._treino_task is not None:
            self._treino_task.cancelar()

    def hideEvent(self, event):
        self.cancelar_treino()
        super().hideEvent(event)

    def shutdown(self):
        """Para treino pendente e aguarda o worker por um intervalo limitado."""
        self.cancelar_treino()
        self._pool.clear()
        self._pool.waitForDone(750)

    def closeEvent(self, event):
        self.shutdown()
        super().closeEvent(event)
