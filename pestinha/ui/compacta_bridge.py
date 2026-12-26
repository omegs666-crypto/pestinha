"""Ponte da ilha compacta (registrada no QWebChannel como `compacta`).

Cada aba chama slots daqui: lembretes, busca, atalhos de IA, notas, prateleira, wallpapers,
clipboard, controles rápidos, tempo de tela e gerenciador de tarefas. O que pode demorar
(rede, PowerShell, lista de processos) roda numa thread e volta por sinal.
A página só manda ids de itens que esta ponte listou; nunca um caminho ou comando livre.
"""

import json
import os
import subprocess
import sys
import threading
from datetime import date, datetime
from pathlib import Path

from PySide6.QtCore import QMimeData, QObject, QTimer, QUrl, Qt, Signal, Slot
from PySide6.QtGui import QDesktopServices, QDrag, QGuiApplication

from .. import log as log_module
from ..compacta import controles, ferramentas, notas, wallpapers
from ..compacta.busca import Busca
from ..compacta.clipboard import Historico
from ..compacta.lembretes import Lembretes, entender
from ..compacta.prateleira import Prateleira
from ..compacta.tarefas import Tarefas
from ..compacta.tempo_tela import TempoTela
from ..store import read_json, write_json
from ..sense import notificacoes_windows

LEMBRETES_MS = 15_000
TEMPO_TELA_MS = 5_000
IAS = [
    ("chatgpt", "ChatGPT", "https://chatgpt.com/"), ("claude", "Claude", "https://claude.ai/"),
    ("gemini", "Gemini", "https://gemini.google.com/"), ("perplexity", "Perplexity", "https://www.perplexity.ai/"),
    ("copilot", "Copilot", "https://copilot.microsoft.com/"), ("grok", "Grok", "https://grok.com/"),
    ("deepseek", "DeepSeek", "https://chat.deepseek.com/"), ("metaai", "Meta AI", "https://www.meta.ai/"),
    ("mistral", "Mistral", "https://chat.mistral.ai/"), ("qwen", "Qwen", "https://chat.qwen.ai/"),
    ("kimi", "Kimi", "https://www.kimi.com/"), ("notebooklm", "NotebookLM", "https://notebooklm.google.com/"),
    ("poe", "Poe", "https://poe.com/"), ("huggingface", "HuggingChat", "https://huggingface.co/chat/"),
]
MARCAS = Path(__file__).resolve().parent / "web" / "marcas"


def _json(dados):
    return json.dumps(dados, ensure_ascii=False)


def _programa_em_foco():
    if sys.platform != "win32":
        return ""
    try:
        import psutil
        import win32gui
        import win32process
        hwnd = win32gui.GetForegroundWindow()
        if not hwnd:
            return ""
        _tid, pid = win32process.GetWindowThreadProcessId(hwnd)
        nome = psutil.Process(pid).name()
        return nome[:-4] if nome.casefold().endswith(".exe") else nome
    except Exception:
        return ""


class Compacta(QObject):
    lembretes_mudaram = Signal(str)
    lembrete_aviso = Signal(str)
    prateleira_mudou = Signal(str)
    clipboard_mudou = Signal(str)
    wallpapers_prontos = Signal(str)
    wallpaper_estado = Signal(str)
    tarefas_prontas = Signal(str)
    controles_prontos = Signal(str)
    ferramentas_prontas = Signal(str)
    notificacoes_prontas = Signal(str)
    tradutor_pronto = Signal(str)
    arquivos_chegando = Signal()

    def __init__(self, app, ponte=None, parent=None):
        super().__init__(parent)
        self.app = app
        self.ponte = ponte
        memoria = Path(app.paths.memory)
        self._memoria = memoria
        self.lembretes = Lembretes(memoria / "lembretes.json")
        self.busca = Busca(memoria / "busca_recentes.json")
        self.prateleira_dados = Prateleira(memoria / "prateleira.json")
        self.historico = Historico(memoria / "clipboard.json")
        self.tempo_tela = TempoTela(memoria / "tempo_tela.json")
        self.tarefas_dados = Tarefas()
        self._config_arquivo = memoria / "compacta.json"
        cfg = read_json(self._config_arquivo, default={})
        self.config = cfg if isinstance(cfg, dict) else {}
        self._wallpapers = {}
        self._copiando = False
        self._foco_programa, self._foco_desde = "", datetime.now()
        self._arquivos_conversao = []
        self._captura_reabrir_ilha = False

        self._timer_lembretes = QTimer(self)
        self._timer_lembretes.setInterval(LEMBRETES_MS)
        self._timer_lembretes.timeout.connect(self._checar_lembretes)
        self._timer_tempo = QTimer(self)
        self._timer_tempo.setInterval(TEMPO_TELA_MS)
        self._timer_tempo.timeout.connect(self._amostrar_tempo)
        app_qt = QGuiApplication.instance()
        if app_qt is not None:
            app_qt.clipboard().dataChanged.connect(self._clipboard_mudou)

    def iniciar(self):
        self._timer_lembretes.start()
        self._timer_tempo.start()
        QTimer.singleShot(3000, self._checar_lembretes)       # avisos perdidos com o PC desligado
        QTimer.singleShot(5000, self._wallpaper_diario_se_preciso)

    def parar(self):
        self._timer_lembretes.stop()
        self._timer_tempo.stop()
        self.tempo_tela.salvar()

    def _salvar_config(self):
        write_json(self._config_arquivo, self.config, indent=1)

    # ----- ferramentas: capturas e conversao de imagens -----
    @Slot()
    def capturar_tela(self):
        ilha = getattr(self.app, "ilha", None)
        self._captura_reabrir_ilha = bool(ilha is not None and ilha.isVisible())
        if self._captura_reabrir_ilha:
            ilha.hide()
        QTimer.singleShot(120, self._salvar_captura_tela)

    def _salvar_captura_tela(self):
        try:
            tela = QGuiApplication.primaryScreen()
            if tela is None:
                raise RuntimeError("Não há tela disponível.")
            imagem = tela.grabWindow(0).toImage()
            if imagem.isNull():
                raise RuntimeError("A captura da tela falhou.")
            pasta = self._memoria / "capturas"
            pasta.mkdir(parents=True, exist_ok=True)
            nome = datetime.now().strftime("Captura %Y-%m-%d %H.%M.%S")
            destino = ferramentas.caminho_livre(pasta, nome, "png")
            if not imagem.save(str(destino), "PNG"):
                raise OSError("Não foi possível salvar a captura.")
            QGuiApplication.clipboard().setImage(imagem)
            self.ferramentas_prontas.emit(_json({"tipo": "captura", "ok": True, "arquivo": str(destino)}))
        except Exception as erro:
            self.ferramentas_prontas.emit(_json({"tipo": "captura", "ok": False, "erro": str(erro)}))
        finally:
            ilha = getattr(self.app, "ilha", None)
            if self._captura_reabrir_ilha and ilha is not None:
                ilha.show()
                ilha.raise_()
            self._captura_reabrir_ilha = False

    @Slot(result=str)
    def escolher_arquivos_conversao(self):
        from PySide6.QtWidgets import QFileDialog

        arquivos, _ = QFileDialog.getOpenFileNames(
            None, "Escolha arquivos para converter", str(Path.home()),
            "Arquivos compatíveis (*.png *.jpg *.jpeg *.bmp *.tif *.tiff *.webp *.mp3 *.m4a *.wav *.flac *.wma *.aac *.ogg *.opus *.mp4 *.mov *.mkv *.avi *.wmv *.webm *.m4v *.3gp *.mts *.mpg);;Todos os arquivos (*)",
        )
        self._arquivos_conversao = [str(Path(p)) for p in arquivos if Path(p).is_file()]
        formatos = ferramentas.opcoes_conversao(self._arquivos_conversao[0]) if self._arquivos_conversao else []
        for arquivo in self._arquivos_conversao[1:]:
            formatos = [fmt for fmt in formatos if fmt in ferramentas.opcoes_conversao(arquivo)]
        return _json({"arquivos": [Path(p).name for p in self._arquivos_conversao], "formatos": formatos})

    @Slot(str)
    def converter_imagens(self, formato):
        formato = str(formato).casefold().lstrip(".")
        if formato not in ferramentas.FORMATOS_IMAGEM or not self._arquivos_conversao:
            self.ferramentas_prontas.emit(_json({"tipo": "conversao", "ok": False,
                                                 "erro": "Escolha imagens e um formato de destino."}))
            return
        arquivos = tuple(self._arquivos_conversao)
        self._thread(self._converter_imagens, arquivos, formato)

    def _converter_imagens(self, arquivos, formato):
        feitos, falhas = [], []
        for arquivo in arquivos:
            try:
                feitos.append(str(ferramentas.converter_arquivo(arquivo, formato)))
            except Exception as erro:
                falhas.append(f"{Path(arquivo).name}: {erro}")
        self.ferramentas_prontas.emit(_json({"tipo": "conversao", "ok": bool(feitos),
                                             "arquivos": feitos, "falhas": falhas}))

    @Slot()
    def abrir_pasta_capturas(self):
        pasta = self._memoria / "capturas"
        pasta.mkdir(parents=True, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(pasta)))

    @Slot()
    def pedir_notificacoes(self):
        self._thread(self._emitir_notificacoes, notificacoes_windows.listar)

    @Slot(str)
    def dispensar_notificacao(self, identificador):
        self._thread(self._emitir_notificacoes, notificacoes_windows.dispensar, identificador)

    @Slot()
    def limpar_notificacoes(self):
        self._thread(self._emitir_notificacoes, notificacoes_windows.limpar)

    def _emitir_notificacoes(self, operacao, *args):
        resultado = operacao(*args)
        self.notificacoes_prontas.emit(_json(resultado))

    def _abrir_url(self, url):
        QDesktopServices.openUrl(QUrl(url))

    # ----- lembretes -----
    @Slot(result=str)
    def listar_lembretes(self):
        return _json(self.lembretes.itens)

    @Slot(str, str, result=str)
    def entender_lembrete(self, texto, dia):
        entendido = entender(texto, dia_escolhido=self._dia(dia))
        if not entendido:
            return ""
        return _json({"texto": entendido["texto"], "quando": entendido["quando"].isoformat(timespec="minutes")})

    @Slot(str, str, result=str)
    def adicionar_lembrete(self, texto, dia):
        item = self.lembretes.adicionar(texto, dia_escolhido=self._dia(dia))
        self.lembretes_mudaram.emit(self.listar_lembretes())
        return _json(item) if item else ""

    @Slot(str)
    def remover_lembrete(self, ident):
        if self.lembretes.remover(str(ident)):
            self.lembretes_mudaram.emit(self.listar_lembretes())

    @staticmethod
    def _dia(texto):
        try:
            return date.fromisoformat(str(texto)) if texto else None
        except ValueError:
            return None

    def _checar_lembretes(self):
        for item in self.lembretes.vencidos():
            self.lembrete_aviso.emit(_json(item))
            if self.ponte is not None:
                self.ponte.anunciar(f"⏰ {item['texto']}", "alerta", "sistema")
            self.lembretes_mudaram.emit(self.listar_lembretes())

    # ----- busca -----
    @Slot(str, result=str)
    def buscar(self, consulta):
        try:
            return _json(self.busca.buscar(consulta))
        except OSError as erro:
            log_module.log(f"[busca] {erro}")
            return "[]"

    @Slot(str, bool)
    def abrir_resultado(self, ident, mostrar_pasta):
        item = self.busca.item(str(ident))
        if not item:
            return
        try:
            if item["tipo"] == "config":
                self._abrir_url(item["alvo"])
            elif mostrar_pasta and sys.platform == "win32":
                subprocess.Popen(["explorer", "/select,", os.path.normpath(item["alvo"])])
            elif sys.platform == "win32":
                os.startfile(item["alvo"])
            else:
                self._abrir_url(QUrl.fromLocalFile(item["alvo"]).toString())
            self.busca.lembrar(item)
        except OSError as erro:
            log_module.log(f"[busca] não abriu: {erro}")

    @Slot(str)
    def esquecer_resultado(self, ident):
        self.busca.esquecer(str(ident) or None)

    # ----- IA -----
    @Slot(result=str)
    def listar_ias(self):
        """Logos coloridos vão como imagem; os monocromáticos (currentColor) vão como SVG embutido,
        para herdar a cor do texto e não sumirem no fundo escuro."""
        saida = []
        for i, n, _u in IAS:
            arquivo = MARCAS / f"{i}.svg"
            texto = arquivo.read_text(encoding="utf-8") if arquivo.exists() else ""
            embutir = "currentColor" in texto and "url(#" not in texto and texto.lstrip().startswith("<svg")
            saida.append({"id": i, "nome": n, "logo": f"marcas/{i}.svg" if texto else "",
                          "svg": texto if embutir else ""})
        return _json(saida)

    @Slot(str)
    def abrir_ia(self, ident):
        url = next((u for i, _n, u in IAS if i == ident), None)
        if url:
            self._abrir_url(url)

    # ----- notas -----
    @Slot(result=str)
    def ler_notas(self):
        return notas.ler(self._memoria / "notas.md")

    @Slot(str)
    def salvar_notas(self, texto):
        try:
            notas.gravar(self._memoria / "notas.md", texto)
        except OSError as erro:
            log_module.log(f"[notas] {erro}")

    # ----- prateleira -----
    @Slot(result=str)
    def listar_prateleira(self):
        return _json({"itens": self.prateleira_dados.listar(), "mover": bool(self.config.get("prateleira_mover"))})

    def adicionar_arquivos(self, caminhos):
        if self.prateleira_dados.adicionar(caminhos):
            self.prateleira_mudou.emit(self.listar_prateleira())

    @Slot()
    def escolher_arquivos(self):
        from PySide6.QtWidgets import QFileDialog
        caminhos, _ = QFileDialog.getOpenFileNames(None, "Guardar na prateleira", str(Path.home()))
        self.adicionar_arquivos(caminhos)

    @Slot(str, bool)
    def abrir_da_prateleira(self, ident, mostrar_pasta):
        item = self.prateleira_dados.item(str(ident))
        if not item or not Path(item["caminho"]).exists():
            return
        if mostrar_pasta and sys.platform == "win32":
            subprocess.Popen(["explorer", "/select,", os.path.normpath(item["caminho"])])
        else:
            self._abrir_url(QUrl.fromLocalFile(item["caminho"]).toString())

    @Slot(str)
    def remover_da_prateleira(self, ident):
        self.prateleira_dados.remover(str(ident))
        self.prateleira_mudou.emit(self.listar_prateleira())

    @Slot(bool)
    def prateleira_modo_mover(self, mover):
        self.config["prateleira_mover"] = bool(mover)
        self._salvar_config()

    @Slot(str)
    def arrastar_da_prateleira(self, ident):
        """Começa um arraste do sistema com o arquivo: soltar numa pasta copia (ou move)."""
        item = self.prateleira_dados.item(str(ident))
        janela = self.parent()
        if not item or janela is None or not Path(item["caminho"]).exists():
            return
        dados = QMimeData()
        dados.setUrls([QUrl.fromLocalFile(item["caminho"])])
        arraste = QDrag(janela)
        arraste.setMimeData(dados)
        mover = bool(self.config.get("prateleira_mover"))
        acao = arraste.exec(Qt.DropAction.MoveAction if mover else Qt.DropAction.CopyAction,
                            Qt.DropAction.CopyAction)
        if mover and acao == Qt.DropAction.MoveAction or not Path(item["caminho"]).exists():
            self.prateleira_dados.remover(item["id"])
        self.prateleira_mudou.emit(self.listar_prateleira())

    # ----- clipboard -----
    def _clipboard_mudou(self):
        if self._copiando or not self.app.perms.get("clipboard_historico", False):
            return
        texto = QGuiApplication.clipboard().text()
        if self.historico.adicionar(texto):
            self.clipboard_mudou.emit(self.listar_clipboard())

    @Slot(result=str)
    def listar_clipboard(self):
        return _json({"ligado": bool(self.app.perms.get("clipboard_historico", False)), "itens": self.historico.itens})

    @Slot(str)
    def copiar_do_clipboard(self, ident):
        item = self.historico.item(str(ident))
        if not item:
            return
        self._copiando = True
        QGuiApplication.clipboard().setText(item["texto"])
        self._copiando = False
        self.historico.adicionar(item["texto"])
        self.clipboard_mudou.emit(self.listar_clipboard())

    @Slot(str)
    def fixar_clipboard(self, ident):
        self.historico.fixar(str(ident))
        self.clipboard_mudou.emit(self.listar_clipboard())

    @Slot(str)
    def remover_clipboard(self, ident):
        self.historico.remover(str(ident))
        self.clipboard_mudou.emit(self.listar_clipboard())

    @Slot()
    def limpar_clipboard(self):
        self.historico.limpar()
        self.clipboard_mudou.emit(self.listar_clipboard())

    # ----- wallpapers -----
    def _thread(self, alvo, *args):
        threading.Thread(target=alvo, args=args, daemon=True).start()

    @Slot(str, int)
    def pedir_wallpapers(self, secao, pagina):
        self._thread(self._ler_wallpapers, str(secao), max(1, int(pagina)))

    def _ler_wallpapers(self, secao, pagina):
        executavel, itens, erro = None, [], ""
        try:
            if secao == "fotos":
                itens = wallpapers.picsum_lista(pagina)
            elif secao == "suas":
                pastas = [self.config.get("wallpaper_pasta") or "", str(wallpapers.pasta_imagens())]
                itens = wallpapers.suas_imagens([p for p in pastas if p])
            elif secao == "engine":
                itens, executavel = wallpapers.wallpaper_engine()
                if not itens:
                    erro = "Wallpaper Engine não encontrado (ou sem itens baixados do Workshop)."
        except Exception as falha:
            erro = f"Não deu para carregar: {type(falha).__name__}"
        self._wallpapers.update({i["id"]: i for i in itens})
        self._we_executavel = executavel or getattr(self, "_we_executavel", None)
        self.wallpapers_prontos.emit(_json({"secao": secao, "pagina": pagina, "itens": itens, "erro": erro,
                                            "diario": bool(self.config.get("wallpaper_diario"))}))

    def _tela(self):
        tela = QGuiApplication.primaryScreen()
        if tela is None:
            return 1920, 1080
        tamanho, escala = tela.size(), tela.devicePixelRatio()
        return int(tamanho.width() * escala), int(tamanho.height() * escala)

    @Slot(str)
    def aplicar_wallpaper(self, ident):
        ident = str(ident)
        item = self._wallpapers.get(ident)
        if ident != "diario" and item is None:
            return
        self.wallpaper_estado.emit("Aplicando…")
        self._thread(self._aplicar_wallpaper, ident, item, self._tela())

    def _aplicar_wallpaper(self, ident, item, tela):
        try:
            if item and item.get("fonte") == "Wallpaper Engine":
                exe = getattr(self, "_we_executavel", None)
                if not exe:
                    raise FileNotFoundError("wallpaper64.exe")
                subprocess.Popen([exe, "-control", "openWallpaper", "-file", item["projeto"]])
                ok = True
            elif item and item.get("caminho"):
                ok = wallpapers.aplicar_imagem(item["caminho"])
            else:
                url = wallpapers.url_picsum(ident, *tela)
                destino = self._memoria / "wallpapers" / f"{ident if ident != 'diario' else 'diario-' + date.today().isoformat()}.jpg"
                ok = wallpapers.aplicar_imagem(wallpapers.baixar(url, destino))
            self.wallpaper_estado.emit("Pronto" if ok else "O Windows recusou a imagem")
        except Exception as falha:
            log_module.log(f"[wallpaper] {falha}")
            self.wallpaper_estado.emit(f"Falhou: {type(falha).__name__}")

    @Slot(bool)
    def wallpaper_diario(self, ligado):
        self.config["wallpaper_diario"] = bool(ligado)
        self._salvar_config()
        if ligado:
            self._wallpaper_diario_se_preciso(forcar=True)

    def _wallpaper_diario_se_preciso(self, forcar=False):
        hoje = date.today().isoformat()
        if self.config.get("wallpaper_diario") and (forcar or self.config.get("wallpaper_dia") != hoje):
            self.config["wallpaper_dia"] = hoje
            self._salvar_config()
            self.aplicar_wallpaper("diario")

    @Slot()
    def escolher_pasta_wallpaper(self):
        from PySide6.QtWidgets import QFileDialog
        pasta = QFileDialog.getExistingDirectory(None, "Pasta com seus papéis de parede", str(Path.home()))
        if pasta:
            self.config["wallpaper_pasta"] = pasta
            self._salvar_config()
            self.pedir_wallpapers("suas", 1)

    # ----- controles rápidos -----
    @Slot()
    def pedir_controles(self):
        self._thread(lambda: self.controles_prontos.emit(_json({**(controles.ler_volume() or {}),
                                                                "brilho": controles.ler_brilho()})))

    @Slot(float)
    def ajustar_volume(self, valor):
        controles.ajustar_volume(valor=valor)

    @Slot(bool)
    def ajustar_mudo(self, mudo):
        controles.ajustar_volume(mudo=mudo)

    @Slot(int)
    def ajustar_brilho(self, valor):
        self._thread(controles.ajustar_brilho, int(valor))

    @Slot(str)
    def abrir_atalho(self, chave):
        if chave in controles.ATALHOS:
            self._abrir_url(controles.ATALHOS[chave])

    @Slot()
    def bloquear_tela(self):
        if sys.platform == "win32":
            import ctypes
            ctypes.windll.user32.LockWorkStation()

    # ----- tempo de tela e tarefas -----
    def _amostrar_tempo(self):
        agora = datetime.now()
        if self._foco_programa:
            self.tempo_tela.somar(self._foco_programa, (agora - self._foco_desde).total_seconds())
        self._foco_programa, self._foco_desde = _programa_em_foco(), agora

    @Slot(result=str)
    def resumo_tempo(self):
        return _json(self.tempo_tela.resumo())

    @Slot()
    def pedir_tarefas(self):
        self._thread(lambda: self.tarefas_prontas.emit(_json(self.tarefas_dados.listar())))

    @Slot(int, result=bool)
    def encerrar_tarefa(self, pid):
        return self.tarefas_dados.encerrar(pid)

    # ----- tradutor -----
    @Slot(str, str)
    def traduzir_aba(self, texto, destino):
        self._thread(lambda: self.tradutor_pronto.emit(_json({"texto": self._traduzir(texto, destino)})))

    @staticmethod
    def _traduzir(texto, destino):
        from ..automacao import apis_externas
        try:
            return apis_externas.traduzir(str(texto or ""), str(destino or ""))
        except Exception as erro:                       # nunca deixar a aba sem resposta
            log_module.log(f"[tradutor] {erro}")
            return "Não consegui traduzir agora."
