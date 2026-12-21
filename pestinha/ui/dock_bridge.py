"""DockPonte — ponte entre a página do dock e o núcleo.

Mesmo desenho da Ponte da ilha, mas menor: o WebDock só precisa da lista de
apps (fixados + janelas abertas), dos widgets (hora/data/mídia) e das ações de
clique. Mídia é lida do snapshot que a Ponte da ilha já mantém — sem segunda
sessão de leitura.
"""
import json
import time

from PySide6.QtCore import QObject, QTimer, Signal, Slot

from .. import plataforma
from ..log import log
from ..sense import janelas

DOCK_POSICOES = ("rodape", "rodape-cheio", "lateral")
DOCK_DEFINIVEIS = {"dock_posicao", "dock_esconder_taskbar", "dock_zoom", "dock_widgets"}
POLL_MS = 1500


def _fixados_de_perms(perms):
    try:
        dados = json.loads(perms.get("dock_fixados") or "[]")
        return [f for f in dados if isinstance(f, dict) and f.get("caminho")]
    except Exception:
        return []


def _bool_str(valor):
    return str(valor).lower() in {"1", "true", "sim"}


class DockPonte(QObject):
    apps = Signal(str)                # {"fixados": [...], "janelas": [...]}
    widgets = Signal(str)             # {"hora","data","midia"|null}
    redimensionar_pedido = Signal(int, int)

    def __init__(self, app):
        super().__init__()
        self.app = app
        self._ultimo_apps = ""
        self._timer = QTimer(self)
        self._timer.setInterval(POLL_MS)
        self._timer.timeout.connect(self._poll)

    def iniciar(self):
        self._timer.start()
        self._poll()

    def reemitir(self):
        """Força nova emissão (a página recalcula e pede o tamanho da janela)."""
        self._ultimo_apps = ""
        self._poll()

    def shutdown(self):
        self._timer.stop()

    # ----------------------------------------------------------- coleta

    def _coletar_apps(self):
        fixados = [{
            "caminho": f["caminho"],
            "nome": f.get("nome") or janelas._nome_do_exe(f["caminho"]),
            "icone": janelas.icone_do_exe(f["caminho"]),
        } for f in _fixados_de_perms(self.app.perms)]
        try:
            abertas = janelas.listar_para_dock(set())
        except Exception as error:
            log(f"[dock] coleta falhou: {error}")
            abertas = []
        return {"fixados": fixados, "janelas": abertas, "cfg": {
            "posicao": self.app.perms.get("dock_posicao", "rodape"),
            "zoom": bool(self.app.perms.get("dock_zoom", True)),
        }}

    def _coletar_widgets(self):
        agora = time.localtime()
        midia = None
        try:
            dados = getattr(getattr(getattr(self.app, "ilha", None), "ponte", None),
                            "_midia_dados", None)
            if dados:
                midia = {"titulo": dados.get("titulo") or dados.get("title") or "",
                         "artista": dados.get("artista") or dados.get("artist") or "",
                         "tocando": bool(dados.get("tocando"))}
        except Exception:
            midia = None
        return {"hora": time.strftime("%H:%M", agora),
                "data": time.strftime("%d/%m", agora),
                "midia": midia}

    def _poll(self):
        try:
            texto = json.dumps(self._coletar_apps(), ensure_ascii=False)
        except Exception as error:
            log(f"[dock] poll falhou: {error}")
            return
        if texto != self._ultimo_apps:
            self._ultimo_apps = texto
            self.apps.emit(texto)
        if self.app.perms.get("dock_widgets", True):
            try:
                self.widgets.emit(json.dumps(self._coletar_widgets(), ensure_ascii=False))
            except Exception:
                pass

    # ------------------------------------------------------------- slots

    @Slot(int)
    def focar(self, hwnd):
        janelas.focar_janela(int(hwnd))

    @Slot(str)
    def abrir_app(self, caminho):
        janelas.abrir_app(str(caminho))

    @Slot(str, str)
    def fixar(self, caminho, nome):
        fixados = _fixados_de_perms(self.app.perms)
        caminho = str(caminho)
        if not caminho or any(f["caminho"] == caminho for f in fixados):
            return
        fixados.append({"caminho": caminho, "nome": str(nome)[:80]})
        self.app.apply_perms({"dock_fixados": json.dumps(fixados, ensure_ascii=False)})
        self._ultimo_apps = ""
        self._poll()

    @Slot(str)
    def desafixar(self, caminho):
        fixados = [f for f in _fixados_de_perms(self.app.perms)
                   if f["caminho"] != str(caminho)]
        self.app.apply_perms({"dock_fixados": json.dumps(fixados, ensure_ascii=False)})
        self._ultimo_apps = ""
        self._poll()

    @Slot(str, str)
    def definir(self, chave, valor):
        if chave not in DOCK_DEFINIVEIS:
            return
        if chave == "dock_posicao":
            posicao = str(valor) if str(valor) in DOCK_POSICOES else "rodape"
            self.app.apply_perms({"dock_posicao": posicao})
            return
        ligado = _bool_str(valor)
        self.app.apply_perms({chave: ligado})
        if chave == "dock_esconder_taskbar":
            if ligado:
                plataforma.esconder_taskbar()
            else:
                plataforma.restaurar_taskbar()

    @Slot(int, int)
    def redimensionar(self, largura, altura):
        self.redimensionar_pedido.emit(int(largura), int(altura))
