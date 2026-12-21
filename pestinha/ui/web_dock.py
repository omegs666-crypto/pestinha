"""WebDock — faixa de apps estilo macOS/Linux para o rodapé/lateral.

Janela separada da ilha (a ilha continua no topo): fina, sem moldura, sempre
visível e sem roubar foco (WS_EX_NOACTIVATE via sem_foco_nativo). A posição
vem de perms["dock_posicao"]: rodape centralizado, rodape-cheio (largura
total) ou lateral. O conteúdo web informa o tamanho via
ponte.redimensionar_pedido e a janela acompanha.
"""
from pathlib import Path

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QColor, QGuiApplication
from PySide6.QtWebChannel import QWebChannel
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import QVBoxLayout, QWidget

from .. import plataforma
from .dock_bridge import DockPonte

PAGINA = Path(__file__).resolve().parent / "web" / "dock.html"
MARGEM = 12
ALTURA_FAIXA = 76            # rodape centralizado
ALTURA_CHEIA = 52            # rodape-cheio
LARGURA_LATERAL = 76
MIN_LARGURA, MAX_FRACAO = 120, 0.9


class WebDock(QWidget):
    """A faixa do dock — apps fixados + janelas abertas, sem taskbar nativa."""

    def __init__(self, app, parent=None):
        super().__init__(parent, Qt.WindowType.FramelessWindowHint
                         | Qt.WindowType.WindowStaysOnTopHint
                         | Qt.WindowType.Tool)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setWindowTitle("Pestinha Dock")
        self._app = app
        self.ponte = DockPonte(app)
        self.ponte.redimensionar_pedido.connect(self._redimensionar)
        self.view = QWebEngineView(self)
        self.view.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.view.page().setBackgroundColor(QColor(0, 0, 0, 0))
        self.view.setContextMenuPolicy(Qt.ContextMenuPolicy.NoContextMenu)
        canal = QWebChannel(self.view.page())
        canal.registerObject("ponte", self.ponte)
        self.view.page().setWebChannel(canal)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.view)
        self.view.setUrl(QUrl.fromLocalFile(str(PAGINA)))
        plataforma.sem_foco_nativo(int(self.winId()))
        self._posicionar()
        tela = self._tela()
        self._chave_geo = (self._posicao(), tela.getRect() if tela is not None else None)

    # ------------------------------------------------------------ geometria

    def _tela(self):
        tela = QGuiApplication.screenAt(self.pos()) or QGuiApplication.primaryScreen()
        return tela.availableGeometry() if tela else None

    def _posicao(self):
        return self._app.perms.get("dock_posicao", "rodape")

    def _posicionar(self):
        tela = self._tela()
        if tela is None:
            self.setGeometry(40, 40, 480, ALTURA_FAIXA)
            return
        pos = self._posicao()
        if pos == "lateral":
            self.setGeometry(tela.right() - MARGEM - LARGURA_LATERAL + 1,
                             tela.top() + tela.height() // 4,
                             LARGURA_LATERAL, tela.height() // 2)
        elif pos == "rodape-cheio":
            self.setGeometry(tela.left(), tela.bottom() - ALTURA_CHEIA + 1,
                             tela.width(), ALTURA_CHEIA)
        else:
            largura = min(560, int(tela.width() * MAX_FRACAO))
            self.setGeometry(tela.left() + (tela.width() - largura) // 2,
                             tela.bottom() - MARGEM - ALTURA_FAIXA + 1,
                             largura, ALTURA_FAIXA)

    def _redimensionar(self, largura, altura):
        """A faixa centralizada/lateral acompanha o número de ícones."""
        tela = self._tela()
        if tela is None:
            return
        pos = self._posicao()
        if pos == "rodape":
            w = max(MIN_LARGURA, min(int(largura), int(tela.width() * MAX_FRACAO)))
            self.setGeometry(tela.left() + (tela.width() - w) // 2, self.y(),
                             w, ALTURA_FAIXA)
        elif pos == "lateral":
            h = max(ALTURA_FAIXA, min(int(altura), int(tela.height() * MAX_FRACAO)))
            self.setGeometry(self.x(), tela.top() + (tela.height() - h) // 2,
                             LARGURA_LATERAL, h)
        # rodape-cheio: largura fixa da tela; a altura não muda

    def reposicionar(self):
        """Só mexe na janela quando posição ou área útil mudaram: chamado a cada apply_perms,
        refazer a geometria aqui desfazia a largura que a página acabou de pedir."""
        tela = self._tela()
        chave = (self._posicao(), tela.getRect() if tela is not None else None)
        if chave == getattr(self, "_chave_geo", None):
            return
        self._chave_geo = chave
        self._posicionar()
        self.ponte.reemitir()

    def shutdown(self):
        self.ponte.shutdown()
        self.close()
