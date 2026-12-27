"""Núcleo: a ilha em WebEngine, sem bordas e sempre no topo.

Três modos:
- "topo": a cápsula fica colada no topo da tela, centralizada (como a pílula do Coucou).
- "livre": depois de "desgrudar", ela vira um flutuante que se arrasta para qualquer lugar.
  Soltando perto da borda de cima, ela encaixa de volta no topo.
- "rodape": soltando perto da borda de baixo, ela encolhe numa mini-faixa colada no rodapé
  (o "modo escondido" do Coucou). Puxando para cima, desgruda de volta para o modo livre.

A janela tem tamanho fixo (a maior área que a interface usa) e fica quase toda transparente.
Toda a animação roda em CSS/canvas dentro da página; a página informa pela ponte o retângulo
visível, e a janela aplica `setMask`: fora dele o clique passa para o desktop.

Sem PySide6-WebEngine instalado, `criar_ilha` devolve a ilha nativa (`ui/ilha.py`).
"""

import json
import time
from pathlib import Path

from PySide6.QtCore import QEvent, QPoint, QRect, Qt, QTimer, QUrl
from PySide6.QtGui import QColor, QGuiApplication, QRegion
from PySide6.QtWidgets import QMainWindow, QVBoxLayout, QWidget

from .ilha import Ilha
from .compacta_bridge import Compacta
from .web_bridge import Ponte
from .. import log as log_module
from ..sense.whatsapp_web import WhatsAppWebSession

try:
    from PySide6.QtWebChannel import QWebChannel
    from PySide6.QtWebEngineWidgets import QWebEngineView
    from PySide6.QtWebEngineCore import QWebEnginePage
    WEB_OK = True
except ImportError:
    WEB_OK = False

PAGINA = Path(__file__).resolve().parent / "web" / "index.html"
HUB_PAGINA = Path(__file__).resolve().parent / "web" / "hub.html"
EDITOR = Path(__file__).resolve().parent / "web" / "moxen" / "grafo" / "index.html"
TITULOS_EDITOR = {"persona": "Persona do pet", "automacao": "Automações"}
JANELA = (1040, 620)            # área máxima usada pela interface expandida
REGIAO_INICIAL = (330, 0, 380, 52)
ARQUIVO_POSICAO = "web_posicao.json"
ENCAIXE_PX = 24                 # solta a até esta distância do topo: volta a encostar
RODAPE_ALTURA = 40              # altura da faixa CSS no modo rodapé
RODAPE_RECUO = 6                # distância da cápsula até a borda inferior
TOPO_LIVRE = 6                  # solta, a cápsula fica 6 px abaixo do topo da janela (.nucleo.livre)


def posicao_topo(tela, largura):
    """Encostada no topo, centralizada na tela."""
    return tela.left() + (tela.width() - largura) // 2, tela.top()


def posicao_rodape(tela, largura, altura):
    """Encostada no rodapé (logo acima da barra de tarefas), centralizada na tela."""
    return tela.left() + (tela.width() - largura) // 2, tela.top() + tela.height() - altura


def limitar_posicao(x, y, tela, largura, altura, regiao):
    """A área visível (`regiao`, em coordenadas da janela) fica sempre inteira dentro da tela.

    A pílula muda de largura quando o balão de narrador aparece (380 → ~940 px), então o limite
    usa a região real informada pela página, não um tamanho fixo. A janela pode sair da tela;
    o conteúdo visível, nunca."""
    lo_x = tela.left() - regiao.left()
    hi_x = tela.left() + tela.width() - 1 - regiao.right()
    lo_y = tela.top() - regiao.top()
    hi_y = tela.top() + tela.height() - 1 - regiao.bottom()
    rx = min(max(int(x), lo_x), max(lo_x, hi_x))
    ry = min(max(int(y), lo_y), max(lo_y, hi_y))
    return rx, ry


class WebIlha(QWidget):
    """Janela transparente que recorta o clique para a forma visível da interface."""

    def __init__(self, app, parent=None):
        super().__init__(parent, Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint
                         | Qt.WindowType.Tool)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setWindowTitle("Pestinha")
        self._app = app
        self.modo = "topo"
        self._regiao = QRect(*REGIAO_INICIAL)
        self.ponte = Ponte(app, self)
        self.ponte.regiao.connect(self.aplicar_regiao)
        self.ponte.movimento.connect(self.mover_por)
        self.ponte.soltou.connect(self.ao_soltar)
        self.ponte.desgrudou.connect(self.desgrudar)
        self.ponte.ocultar.connect(self.recolher_para_rodape)
        self.ponte.janela_pedida.connect(self.abrir_janela)
        self.ponte.hub_pedido.connect(self.abrir_hub)
        self._janelas = {}
        self.view = QWebEngineView(self)
        self.view.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.view.page().setBackgroundColor(QColor(0, 0, 0, 0))
        self.view.setContextMenuPolicy(Qt.ContextMenuPolicy.NoContextMenu)
        self.compacta = Compacta(app, self.ponte, self)
        self.compacta.iniciar()
        self._ligar_canal()
        # Vigia do canal Qt→página: o WebEngine pode perder o transporte (já aconteceu após a
        # interface congelar 1,3 s num comando de voz) e aí nenhum sinal chega mais — a ilha
        # fica presa no último estado. Só recarregar recria o contexto e o transporte; o ping
        # prova que a página recebe sinais (ela marca window.__hb_vivo a cada um).
        self._pagina_ok = False
        self._ultimo_js_vivo = time.monotonic()
        self._canal_surdo_desde = None
        self._canal_reloads = 0
        self.view.loadStarted.connect(self._marca_carga)
        self.view.loadFinished.connect(lambda _ok: setattr(self, "_pagina_ok", True))
        self._timer_canal = QTimer(self)
        self._timer_canal.setInterval(5_000)
        self._timer_canal.timeout.connect(self._vigiar_canal)
        self._timer_canal.start()
        self._filtro_soltar = None
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.view)
        self.view.setUrl(QUrl.fromLocalFile(str(PAGINA)))
        self.whatsapp_web = None
        if WEB_OK:
            self.whatsapp_web = WhatsAppWebSession(
                self, Path(self._app.paths.memory) / "whatsapp-web-profile")
            self.ponte.whatsapp_web = self.whatsapp_web
            self.ponte.whatsapp_web_conectar.connect(self.whatsapp_web.connect_requested)
            self.whatsapp_web.preparation_done.connect(self.ponte._whatsapp_web_preparado)
            self.whatsapp_web.sending_done.connect(self.ponte._whatsapp_web_enviado)
        self._posicionar()
        self.aplicar_regiao(*REGIAO_INICIAL)

    def abrir_janela(self, tipo):
        """Editor de diagrama em tela cheia: a mesma página, numa janela própria ligada à mesma ponte."""
        janela = self._janelas.get(tipo)
        if janela is None:
            janela = QMainWindow()
            janela.setWindowTitle(f"Pestinha · {TITULOS_EDITOR[tipo]}")
            vista = QWebEngineView(janela)
            canal = QWebChannel(vista.page())
            canal.registerObject("ponte", self.ponte)
            vista.page().setWebChannel(canal)
            vista.setUrl(QUrl(f"{EDITOR.as_uri()}?tipo={tipo}&janela=1"))
            janela.setCentralWidget(vista)
            self._janelas[tipo] = janela
        janela.showMaximized()
        janela.raise_()
        janela.activateWindow()

    def tocar_abertura(self):
        """Animação de início; a página pode ainda estar carregando, por isso tenta até ela existir."""
        self.view.page().runJavaScript(
            "(function t(){window.nucleoIlha?window.nucleoIlha.abertura():setTimeout(t,200)})()")

    def _ligar_canal(self):
        canal = QWebChannel(self.view.page())
        canal.registerObject("ponte", self.ponte)
        canal.registerObject("compacta", self.compacta)
        self.view.page().setWebChannel(canal)

    def _recriar_pagina(self):
        """Página e canal novos, para quando recarregar a mesma página não devolve os sinais."""
        self._pagina_ok = False
        pagina = QWebEnginePage(self.view)
        pagina.setBackgroundColor(QColor(0, 0, 0, 0))
        self.view.setPage(pagina)
        self._ligar_canal()
        self.view.setUrl(QUrl.fromLocalFile(str(PAGINA)))

    def _marca_carga(self):
        self._pagina_ok = False
        self._ultimo_js_vivo = time.monotonic()   # o tempo de carga não conta como renderer travado
        self._canal_surdo_desde = None

    def _vigiar_canal(self):
        """Batimento Qt→página: se a página para de receber sinais (ou trava de vez), recarrega."""
        if not self._pagina_ok:
            return
        self.ponte.ping_web.emit()
        self.view.page().runJavaScript(
            "window.__hb_vivo ? Math.round(Date.now() - window.__hb_vivo) : -1", self._canal_resposta)
        if time.monotonic() - self._ultimo_js_vivo > 45:
            self._ultimo_js_vivo = time.monotonic()
            self._recarregar_canal("a página não responde nem JavaScript")

    def _canal_resposta(self, atraso):
        if atraso is None:
            return                            # sem retorno: o guarda de JavaScript vivo cobre
        self._ultimo_js_vivo = time.monotonic()
        if 0 <= atraso <= 30_000:
            self._canal_surdo_desde = None
            self._canal_reloads = 0
            return
        # -1 (nunca chegou um ping) ou velho: deixa um ciclo passar antes de mexer na página
        if self._canal_surdo_desde is None:
            self._canal_surdo_desde = time.monotonic()
        elif time.monotonic() - self._canal_surdo_desde > 15:
            self._canal_surdo_desde = None
            motivo = (f"página sem sinal da ponte há {atraso / 1000:.0f} s" if atraso > 0
                      else "página nunca recebeu sinal da ponte")
            self._recarregar_canal(motivo)

    def _recarregar_canal(self, motivo):
        self._canal_reloads += 1
        if self._canal_reloads > 3:
            if self._canal_reloads == 4:
                log_module.log(f"[ilha] canal continua morto após 3 recargas ({motivo}); parando de tentar")
            return                            # evita laço de reloads se a causa for mais funda
        log_module.log(f"[ilha] canal Qt↔página morto ({motivo}); recarregando")
        if self._canal_reloads == 1:
            self.view.reload()
        else:
            self._recriar_pagina()

    def _mostrar_grupo_hub(self):
        grupo, janela = self.ponte.hub_grupo, self._janelas.get("hub")
        if grupo and janela is not None:
            self.ponte.hub_grupo = ""
            janela.centralWidget().page().runJavaScript(f"window.nucleoHub.abrirGrupo('{grupo}')")

    def abrir_hub(self):
        """O Hub é uma janela própria (como no Coucou), ligada à mesma ponte da ilha."""
        janela = self._janelas.get("hub")
        if janela is None:
            janela = QMainWindow()
            janela.setWindowTitle("Pestinha · Hub")
            vista = QWebEngineView(janela)
            vista.page().setBackgroundColor(QColor(0, 0, 0))
            vista.setContextMenuPolicy(Qt.ContextMenuPolicy.NoContextMenu)
            canal = QWebChannel(vista.page())
            canal.registerObject("ponte", self.ponte)
            vista.page().setWebChannel(canal)
            vista.setUrl(QUrl.fromLocalFile(str(HUB_PAGINA)))
            janela.setCentralWidget(vista)
            livre = QGuiApplication.primaryScreen().availableGeometry()
            janela.resize(min(1180, livre.width() - 40), min(760, livre.height() - 60))
            self._janelas["hub"] = janela
            vista.loadFinished.connect(lambda _ok: QTimer.singleShot(300, self._mostrar_grupo_hub))
        else:
            self._mostrar_grupo_hub()
        janela.show()
        janela.raise_()
        janela.activateWindow()

    def abrir_busca(self):
        """Mostra a ilha e abre a Busca; o JavaScript pode ainda estar carregando."""
        self.show()
        self.raise_()
        self.activateWindow()
        self.view.setFocus(Qt.FocusReason.ShortcutFocusReason)
        self._tentar_abrir_busca(20)

    def _tentar_abrir_busca(self, tentativas):
        self.view.page().runJavaScript(
            "Boolean(window.nucleoCompacta && window.nucleoCompacta.abrirBusca"
            " && window.nucleoCompacta.abrirBusca())",
            lambda pronto: None if pronto or tentativas <= 0
            else QTimer.singleShot(100, lambda: self._tentar_abrir_busca(tentativas - 1)),
        )

    def _tela_salva(self, dados):
        """Monitor onde a ilha estava ao salvar; se ele foi desligado, o principal."""
        centro = QPoint(dados[0] + JANELA[0] // 2, dados[1] + JANELA[1] // 2) if dados else None
        return (centro and QGuiApplication.screenAt(centro)) or self.screen() or QGuiApplication.primaryScreen()

    def _posicionar(self):
        largura, altura = JANELA
        self.setFixedSize(largura, altura)      # sempre o tamanho cheio: só `move` deixava a janela em 100x30
        dados = self._ler_posicao()
        if dados and dados[2] == "livre":
            x, y, _ = dados
            tela = (QGuiApplication.screenAt(QPoint(x, y)) or QGuiApplication.primaryScreen()).geometry()
            self.modo = "livre"
            self.ponte.modo = "livre"
            self.move(*limitar_posicao(x, y, tela, largura, altura, self._regiao))
            return
        if dados and dados[2] == "rodape":
            self.modo = "rodape"
            self.ponte.modo = "rodape"
            tela = self._tela_salva(dados).availableGeometry()
            self.move(*posicao_rodape(tela, largura, altura))
            return
        tela = self._tela_salva(dados).geometry()
        x_topo, y_topo = posicao_topo(tela, largura)
        if dados and dados[2] == "topo":
            # deslizada pelo topo: volta para onde estava, sempre dentro da tela
            x_topo = limitar_posicao(dados[0], y_topo, tela, largura, altura, self._regiao)[0]
        self.move(x_topo, y_topo)

    # ----- modo: encostada no topo, livre ou rodapé -----
    def recolher_para_rodape(self):
        """Limpar tela (ou ocultar sozinha depois de um tempo): a ilha vira a faixa discreta do rodapé."""
        tela = (self.screen() or QGuiApplication.primaryScreen()).availableGeometry()
        self._encaixar_rodape(tela)

    def desgrudar(self):
        """Puxada para fora da borda: a cápsula solta e passa a acompanhar o mouse."""
        if self.modo == "livre":
            self.ponte.definir_modo("livre")   # idempotente: reemite caso a página tenha divergido
            return
        self.clearMask()            # a máscara antiga (do modo encostado) não pode cortar a cápsula durante a troca
        if self.modo == "rodape":
            # A página já pode ter enviado a região do modo livre. Use a geometria estável da faixa
            # para compensar a âncora inferior e manter o núcleo no mesmo ponto da tela.
            deslocamento = self.height() - RODAPE_ALTURA - RODAPE_RECUO - TOPO_LIVRE
            self.move(self.x(), self.y() + deslocamento)
        self.modo = "livre"
        self.ponte.definir_modo("livre")

    def _encaixar(self, tela):
        self.modo = "topo"
        self.clearMask()
        self.move(*posicao_topo(tela, self.width()))
        self.ponte.definir_modo("topo")

    def _encaixar_rodape(self, tela):
        self.modo = "rodape"
        self.clearMask()
        self.move(*posicao_rodape(tela, self.width(), self.height()))
        self.ponte.definir_modo("rodape")

    def ao_soltar(self):
        """Fim do arraste: colada em cima volta ao topo; colada embaixo vira a mini-faixa do rodapé."""
        if self.modo == "livre":
            centro = self.geometry().center()
            tela_cheia = (QGuiApplication.screenAt(centro) or self.screen()).geometry()
            if self.y() + self._regiao.top() <= tela_cheia.top() + ENCAIXE_PX:
                self._encaixar(tela_cheia)
            else:
                disponivel = (QGuiApplication.screenAt(centro) or self.screen()).availableGeometry()
                if self.y() + self._regiao.bottom() >= disponivel.bottom() - ENCAIXE_PX + 1:
                    self._encaixar_rodape(disponivel)
        self.ponte.definir_modo(self.modo)   # fim de arraste: o Python manda — ressincroniza a página
        self.salvar_posicao()

    # ----- arrastar: a cápsula vai para onde você quiser, e a posição fica salva -----
    def mover_por(self, dx, dy):
        if self.modo in ("topo", "rodape"):
            if dy:
                # A página só manda dy real quando já se acha livre — os dois lados
                # dessincronizaram. O Python acompanha: desgrudar reemite o modo e ressincroniza.
                self.desgrudar()
            elif not dx:
                return
            else:
                dy = 0      # encostada: desliza na horizontal pela borda
        destino = QPoint(self.x() + dx, self.y() + dy)
        tela = (QGuiApplication.screenAt(destino) or self.screen()).geometry()
        self.move(*limitar_posicao(destino.x(), destino.y(), tela, self.width(), self.height(), self._regiao))

    def _arquivo_posicao(self):
        return Path(self._app.paths.memory) / ARQUIVO_POSICAO

    def _ler_posicao(self):
        """(x, y, modo) salvos; arquivos antigos (sem modo) são de uma posição livre."""
        try:
            dados = json.loads(self._arquivo_posicao().read_text(encoding="utf-8"))
            x, y = dados["x"], dados["y"]
            modo = dados.get("modo", "livre")
            return (x, y, modo) if type(x) is int and type(y) is int and modo in ("topo", "livre", "rodape") else None
        except (OSError, ValueError, KeyError, TypeError):
            return None

    def salvar_posicao(self):
        try:
            self._arquivo_posicao().write_text(json.dumps({"x": self.x(), "y": self.y(), "modo": self.modo}),
                                               encoding="utf-8")
        except OSError:
            pass

    def aplicar_regiao(self, x, y, largura, altura):
        """Só o retângulo visível recebe o mouse; o resto da janela é atravessável."""
        rect = QRect(int(x), int(y), int(largura), int(altura)).intersected(self.rect())
        self._regiao = rect if not rect.isEmpty() else QRect(0, 0, 1, 1)
        self.setMask(QRegion(self._regiao))
        if self.isVisible() and self.modo == "livre":
            # A região cresceu (balão do narrador)? Traz de volta para dentro da tela.
            tela = (QGuiApplication.screenAt(QPoint(self.x() + self._regiao.center().x(), self.y()))
                    or self.screen()).geometry()
            novo = limitar_posicao(self.x(), self.y(), tela, self.width(), self.height(), self._regiao)
            if novo != (self.x(), self.y()):
                self.move(*novo)
        elif self.isVisible() and self.modo == "rodape":
            # a base da janela é a base do núcleo: mantém colada no rodapé mesmo mudando de tamanho
            tela = (QGuiApplication.screenAt(QPoint(self.x() + self._regiao.center().x(), self.y()))
                    or self.screen()).availableGeometry()
            novo = limitar_posicao(self.x(), tela.top() + tela.height() - self.height(),
                                   tela, self.width(), self.height(), self._regiao)
            if novo != (self.x(), self.y()):
                self.move(*novo)

    # ----- ciclo de vida -----
    def showEvent(self, event):
        self.ponte.iniciar()
        super().showEvent(event)
        alvo = self.view.focusProxy()
        if alvo is not None and alvo is not self._filtro_soltar:
            alvo.installEventFilter(self)          # arquivos soltos na ilha vão para a prateleira
            self._filtro_soltar = alvo

    def eventFilter(self, objeto, evento):
        tipo = evento.type()
        if self.ponte.vista_atual != "compacto":
            return super().eventFilter(objeto, evento)
        if tipo in (QEvent.Type.DragEnter, QEvent.Type.DragMove, QEvent.Type.Drop):
            dados = evento.mimeData()
            caminhos = [u.toLocalFile() for u in dados.urls() if u.isLocalFile()] if dados.hasUrls() else []
            if caminhos:
                evento.setDropAction(Qt.DropAction.CopyAction)
                evento.accept()
                if tipo == QEvent.Type.DragEnter:
                    self.compacta.arquivos_chegando.emit()
                elif tipo == QEvent.Type.Drop:
                    self.compacta.adicionar_arquivos(caminhos)
                return True
        return super().eventFilter(objeto, evento)

    def hideEvent(self, event):
        self.ponte.parar()
        super().hideEvent(event)

    def anunciar(self, texto, tom="calmo", origem="pet"):
        """Balão do pet no topo da ilha."""
        self.ponte.anunciar(texto, tom, origem)

    def shutdown(self):
        """Para estado, narrador, áudio, Ollama e voz; chamado ao sair do app."""
        self.compacta.parar()
        self.ponte.shutdown()
        if self.whatsapp_web is not None:
            self.whatsapp_web.shutdown()

    def closeEvent(self, event):
        self.shutdown()
        super().closeEvent(event)


def criar_ilha(app):
    """A ilha em WebEngine (padrão, perm `ilha_web`) quando disponível; senão a ilha nativa Qt."""
    return WebIlha(app) if WEB_OK and app.perms.get("ilha_web", True) else Ilha(app)
