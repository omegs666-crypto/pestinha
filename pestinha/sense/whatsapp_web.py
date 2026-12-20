"""Sessão opcional do WhatsApp Web; validações puras não dependem do Qt."""

from pathlib import Path
from urllib.parse import urlsplit
import json

from PySide6.QtCore import QObject, QTimer, QUrl, Signal, Slot
from PySide6.QtWidgets import QDialog, QLabel, QVBoxLayout

MAX_MENSAGEM = 4000
LOGIN_URL = "https://web.whatsapp.com/"


def origem_confiavel(url):
    """Só permite executar ações na origem HTTPS oficial do WhatsApp Web."""
    try:
        partes = urlsplit(str(url or ""))
        return (partes.scheme.casefold() == "https"
                and (partes.hostname or "").casefold() == "web.whatsapp.com"
                and partes.username is None and partes.password is None
                and partes.port in (None, 443))
    except (TypeError, ValueError):
        return False


def validar_pedido(contato, mensagem):
    """Normaliza entrada para a automação; nenhuma entrada parcial pode seguir."""
    contato = str(contato or "").strip()
    mensagem = str(mensagem or "").strip()
    if not contato:
        return {"status": "contato_invalido", "texto": "Diga o nome de um contato do WhatsApp."}
    if (not mensagem or len(mensagem) > MAX_MENSAGEM
            or any(ord(char) < 32 or ord(char) == 127 for char in mensagem)):
        return {
            "status": "mensagem_invalida",
            "texto": f"A mensagem precisa ter de 1 a {MAX_MENSAGEM} caracteres, em uma única linha.",
        }
    return {"status": "pronto", "contato": contato, "mensagem": mensagem}


class WhatsAppWebSession(QObject):
    """Perfil persistente isolado do site WhatsApp Web, com QR visível a pedido."""

    estado_conexao = Signal(bool)
    prepare_requested = Signal(int, str, str)
    send_requested = Signal(int, str, str)
    preparation_done = Signal(int, str)
    sending_done = Signal(int, str)

    def __init__(self, parent_widget, profile_dir):
        super().__init__(parent_widget)
        try:
            from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineProfile
            from PySide6.QtWebEngineWidgets import QWebEngineView
        except ImportError as exc:
            raise RuntimeError("QtWebEngine não está disponível.") from exc
        self._QWebEnginePage = QWebEnginePage
        self._QWebEngineProfile = QWebEngineProfile
        self._QWebEngineView = QWebEngineView

        self.parent_widget = parent_widget
        self.profile_dir = Path(profile_dir)
        self._profile = None
        self._page = None
        self._view = None

        self._dialog = None
        self._estado_label = None
        self._carregou = False
        self._checando = False
        self._encerrada = False
        self._js_origin_guard = "location.origin === 'https://web.whatsapp.com'"
        self._timer = QTimer(self)
        self._timer.setInterval(1500)
        self._timer.timeout.connect(self._verificar_estado)
        self.prepare_requested.connect(self._prepare_slot)
        self.send_requested.connect(self._send_slot)

    def _ensure_engine(self):
        """Cria perfil/página só quando o transporte Web é usado; evita locks em memory/."""
        if self._page is not None:
            return self._page
        import hashlib

        class _PaginaConfiavel(self._QWebEnginePage):
            def acceptNavigationRequest(self, url, tipo, frame_principal):
                if frame_principal and url.scheme() not in {"data", "about"} and not origem_confiavel(url.toString()):
                    return False
                return super().acceptNavigationRequest(url, tipo, frame_principal)

        self.profile_dir.mkdir(parents=True, exist_ok=True)
        cache_dir = self.profile_dir / "cache"
        cache_dir.mkdir(parents=True, exist_ok=True)
        nome = "pestinha-wa-" + hashlib.sha1(str(self.profile_dir).casefold().encode()).hexdigest()[:10]
        self._profile = self._QWebEngineProfile(nome, self)
        self._profile.setPersistentStoragePath(str(self.profile_dir))
        self._profile.setCachePath(str(cache_dir))
        self._profile.setPersistentCookiesPolicy(
            self._QWebEngineProfile.PersistentCookiesPolicy.ForcePersistentCookies)
        self._page = _PaginaConfiavel(self._profile)
        self._view = self._QWebEngineView(self.parent_widget)
        self._view.setPage(self._page)
        self._view.hide()
        self._page.loadFinished.connect(self._ao_carregar)
        return self._page

    @property
    def page(self):
        return self._ensure_engine()

    @property
    def view(self):
        self._ensure_engine()
        return self._view

    @property
    def profile(self):
        self._ensure_engine()
        return self._profile

    @Slot(int, str, str)
    def _prepare_slot(self, operacao, contato, mensagem):
        self.prepare(contato, mensagem, lambda resultado: self.preparation_done.emit(
            operacao, json.dumps(resultado, ensure_ascii=False)))

    @Slot(int, str, str)
    def _send_slot(self, operacao, contato, mensagem):
        self.send(contato, mensagem, lambda resultado: self.sending_done.emit(
            operacao, json.dumps(resultado, ensure_ascii=False)))

    @Slot()
    def connect_requested(self):
        """Abre a tela visível do QR; fechar a janela mantém a sessão carregada e oculta."""
        if self._encerrada:
            return
        if self._dialog is None:
            dialog = QDialog(self.parent_widget.window())
            dialog.setWindowTitle("Conectar WhatsApp Web")
            dialog.resize(900, 680)
            layout = QVBoxLayout(dialog)
            label = QLabel("Carregando WhatsApp Web…")
            layout.addWidget(label)
            self.view.setParent(dialog)
            layout.addWidget(self.view)
            dialog.finished.connect(self._ao_fechar_dialogo)
            self._dialog = dialog
            self._estado_label = label
        self._dialog.show()
        self._dialog.raise_()
        self._dialog.activateWindow()
        self._timer.start()
        if not self._carregou:
            self._carregou = True
            self.page.load(QUrl(LOGIN_URL))
        else:
            self._verificar_estado()

    def _ao_fechar_dialogo(self, _resultado):
        if self._dialog is None:
            return
        self._timer.stop()
        if self._view is not None:
            self._view.setParent(self.parent_widget)
            self._view.hide()
        self._dialog.deleteLater()
        self._dialog = None
        self._estado_label = None

    def _ao_carregar(self, sucesso):
        if not sucesso and self._estado_label is not None:
            self._estado_label.setText("Não consegui carregar WhatsApp Web. Confira a conexão e tente novamente.")
        else:
            self._verificar_estado()

    def _verificar_estado(self):
        if self._encerrada or self._checando or self._page is None:
            return
        url = self._page.url().toString()
        if not origem_confiavel(url):
            if self._estado_label is not None:
                self._estado_label.setText("Aguardando o carregamento seguro de web.whatsapp.com…")
            return
        self._checando = True
        script = f"""(() => {{
          if (!({self._js_origin_guard})) return false;
          const painel = document.querySelector('#pane-side, #side, [data-testid="chat-list"]');
          const qr = document.querySelector('canvas[aria-label*="QR"], [data-testid*="qr"]');
          return Boolean(painel && !qr);
        }})()"""
        self._page.runJavaScript(script, self._estado_recebido)

    def _estado_recebido(self, autenticada):
        self._checando = False
        autenticada = bool(autenticada)
        if self._estado_label is not None:
            self._estado_label.setText(
                "WhatsApp Web conectado. Pode fechar esta janela."
                if autenticada else "Escaneie o QR code em Aparelhos conectados no WhatsApp do celular.")
        self.estado_conexao.emit(autenticada)

    def is_authenticated(self, callback):
        """Consulta o estado apenas na origem confiável; não altera a página."""
        if self._encerrada or self._page is None or not self._origin_current():
            callback(False)
            return
        self._page.runJavaScript(
            f"Boolean({self._js_origin_guard}"
            " && document.querySelector('#pane-side, #side, [data-testid=\"chat-list\"]')"
            " && !document.querySelector('canvas[aria-label*=\"QR\"], [data-testid*=\"qr\"]'))",
            lambda value: callback(bool(value)),
        )

    def _origin_current(self):
        return self._page is not None and origem_confiavel(self._page.url().toString())

    @staticmethod
    def _resultado(status, *, contato="", mensagem="", texto="", opcoes=None):
        resultado = {"status": status, "contato": contato, "mensagem": mensagem, "texto": texto}
        if opcoes is not None:
            resultado["opcoes"] = list(opcoes)
        return resultado

    def _ler_contatos_busca(self, callback):
        self.page.runJavaScript(
            f"""(() => {{
              if (!({self._js_origin_guard})) return JSON.stringify({{status: 'origem_nao_confiavel'}});
              const root = document.querySelector('#pane-side, #side, [data-testid="chat-list"]');
              if (!root) return JSON.stringify({{status: 'nao_conectado'}});
              const nomes = [...root.querySelectorAll('[title]')]
                .map(el => (el.getAttribute('title') || '').trim())
                .filter(Boolean);
              return JSON.stringify({{status: 'ok', nomes}});
            }})()""",
            lambda valor: callback(_parse_json(valor)),
        )

    def prepare(self, contato, mensagem, callback):
        """Encontra contato exato/único e escreve rascunho verificado; nunca envia."""
        pedido = validar_pedido(contato, mensagem)
        if pedido["status"] != "pronto":
            callback(pedido)
            return
        contato, mensagem = pedido["contato"], pedido["mensagem"]
        if self._encerrada:
            callback(self._resultado("erro", texto="A sessão do WhatsApp Web foi encerrada."))
            return
        if not self._origin_current():
            atual = self._page.url().toString() if self._page is not None else ""
            if not atual or atual == "about:blank" or atual.startswith("data:"):
                self.connect_requested()
                callback(self._resultado("nao_conectado",
                                         texto="Conecte o WhatsApp Web pelo QR code e repita o pedido."))
                return
            callback(self._resultado("origem_nao_confiavel",
                                     texto="A sessão do WhatsApp Web não está carregada com segurança."))
            return

        def autenticada(ok):
            if self._encerrada:
                return
            if not ok:
                self.connect_requested()
                callback(self._resultado("nao_conectado",
                                         texto="Conecte o WhatsApp Web pelo QR code e tente novamente."))
                return
            busca = json.dumps(contato, ensure_ascii=False)
            self.page.runJavaScript(f"""(() => {{
              if (!({self._js_origin_guard})) return false;
              const campos = [...document.querySelectorAll(
                '[role="searchbox"], input[type="search"], [contenteditable="true"][aria-label*="Search input textbox"], [contenteditable="true"][aria-label*="Pesquisar"]'
              )];
              const campo = campos.find(el => el.getClientRects().length);
              if (!campo) return false;
              campo.focus();
              if (campo.isContentEditable) {{
                if (!document.execCommand('insertText', false, {busca})) return false;
              }} else {{
                const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value')?.set;
                if (!setter) return false;
                setter.call(campo, {busca});
              }}
              campo.dispatchEvent(new InputEvent('input', {{bubbles: true, inputType: 'insertText', data: {busca}}}));
              const atual = campo.isContentEditable ? campo.innerText : campo.value;
              return (atual || '').trim() === {busca};
            }})()""", lambda ok: iniciou_busca(bool(ok)))

        def iniciou_busca(ok):
            if self._encerrada:
                return
            if not ok:
                callback(self._resultado("campo_indisponivel",
                                         texto="Não encontrei a busca de contatos do WhatsApp Web."))
                return
            QTimer.singleShot(450, lambda: self._ler_contatos_busca(
                lambda resultado: resultados_carregados(resultado)))

        def resultados_carregados(resultado):
            if self._encerrada:
                return
            if not isinstance(resultado, dict) or resultado.get("status") != "ok":
                callback(self._resultado("nao_conectado",
                                         texto="A sessão do WhatsApp Web expirou. Conecte novamente."))
                return
            needle = _normalizar(contato)
            nomes = [str(nome).strip() for nome in resultado.get("nomes", [])
                     if needle in _normalizar(nome)]
            if not nomes:
                callback(self._resultado("nao_encontrado", texto=f"Não achei {contato} no WhatsApp Web."))
                return
            if len(nomes) != 1:
                opcoes = list(dict.fromkeys(nomes))[:5]
                callback(self._resultado("ambiguo", contato=contato, mensagem=mensagem,
                                         texto=f"Qual {contato}?", opcoes=opcoes if len(opcoes) > 1 else []))
                return
            resolvido = nomes[0]
            alvo = json.dumps(resolvido, ensure_ascii=False)
            self.page.runJavaScript(f"""(() => {{
              if (!({self._js_origin_guard})) return false;
              const root = document.querySelector('#pane-side, #side, [data-testid="chat-list"]');
              if (!root) return false;
              const label = [...root.querySelectorAll('[title]')]
                .find(el => (el.getAttribute('title') || '').trim() === {alvo});
              const row = label && label.closest('[role="listitem"], [role="button"], button, [tabindex]');
              if (!row) return false;
              row.click();
              return true;
            }})()""", lambda clicou: contato_clicado(bool(clicou), resolvido))

        def contato_clicado(clicou, resolvido):
            if self._encerrada:
                return
            if not clicou:
                callback(self._resultado("selecao_falhou",
                                         texto="Não consegui selecionar esse contato com segurança."))
                return
            QTimer.singleShot(450, lambda: self.page.runJavaScript(f"""(() => {{
              if (!({self._js_origin_guard})) return JSON.stringify({{titulos: [], composer: false, texto: null}});
              const header = document.querySelector('header');
              const titulos = header ? [...header.querySelectorAll('[title], [dir="auto"]')]
                .map(el => (el.getAttribute('title') || el.innerText || '').trim()).filter(Boolean) : [];
              const composers = [...document.querySelectorAll(
                'footer [contenteditable="true"], [data-testid="conversation-compose-box-input"]'
              )];
              const composer = composers.length === 1 ? composers[0] : null;
              const texto = composer ? (composer.innerText || composer.textContent || '').replace(/\\\\n+$/, '') : null;
              return JSON.stringify({{titulos, composer: !!composer, texto}});
            }})()""", lambda estado: conversa_aberta(_parse_json(estado), resolvido)))

        def conversa_aberta(estado, resolvido):
            if self._encerrada:
                return
            titulos = estado.get("titulos", []) if isinstance(estado, dict) else []
            if not any(_normalizar(nome) == _normalizar(resolvido) for nome in titulos):
                callback(self._resultado("conversa_alterada",
                                         texto="A conversa aberta não corresponde ao contato escolhido."))
                return
            if not estado.get("composer"):
                callback(self._resultado("campo_indisponivel",
                                         texto="Não encontrei o campo de mensagem do WhatsApp Web."))
                return
            if estado.get("texto", "").strip():
                callback(self._resultado("rascunho_existente",
                                         texto="Já existe um rascunho nessa conversa; não o sobrescrevi."))
                return
            texto_json = json.dumps(mensagem, ensure_ascii=False)
            self.page.runJavaScript(f"""(() => {{
              if (!({self._js_origin_guard})) return JSON.stringify({{ok: false}});
              const campos = [...document.querySelectorAll(
                'footer [contenteditable="true"], [data-testid="conversation-compose-box-input"]'
              )];
              if (campos.length !== 1) return JSON.stringify({{ok: false}});
              const campo = campos[0];
              campo.focus();
              const inserido = document.execCommand('insertText', false, {texto_json});
              const atual = (campo.innerText || campo.textContent || '').replace(/\\\\n+$/, '');
              return JSON.stringify({{ok: Boolean(inserido) && atual === {texto_json}, atual}});
            }})()""", lambda escrito: rascunho_escrito(_parse_json(escrito), resolvido))

        def rascunho_escrito(escrito, resolvido):
            if self._encerrada:
                return
            if not isinstance(escrito, dict) or not escrito.get("ok"):
                callback(self._resultado("rascunho_falhou", texto="Não consegui verificar o texto; nada foi enviado."))
                return
            callback(self._resultado("pronto", contato=resolvido, mensagem=mensagem,
                                     texto=f"Destinatário: {resolvido}\nMensagem: {mensagem}"))

        self.is_authenticated(autenticada)

    def send(self, contato, mensagem, callback):
        """Revalida sessão, conversa e rascunho; só esta chamada invoca o botão Enviar."""
        pedido = validar_pedido(contato, mensagem)
        if pedido["status"] != "pronto":
            callback(pedido)
            return
        contato, mensagem = pedido["contato"], pedido["mensagem"]
        if self._encerrada or not self._origin_current():
            callback(self._resultado("origem_nao_confiavel",
                                     texto="Não enviei: a origem da sessão não é confiável."))
            return

        def autenticada(ok):
            if self._encerrada:
                return
            if not ok:
                callback(self._resultado("nao_conectado",
                                         texto="Não enviei: a sessão do WhatsApp Web expirou."))
                return
            contato_json = json.dumps(contato, ensure_ascii=False)
            mensagem_json = json.dumps(mensagem, ensure_ascii=False)
            self.page.runJavaScript(f"""(() => {{
              if (!({self._js_origin_guard})) return JSON.stringify({{status: 'origem_nao_confiavel'}});
              const header = document.querySelector('header');
              const titulos = header ? [...header.querySelectorAll('[title], [dir="auto"]')]
                .map(el => (el.getAttribute('title') || el.innerText || '').trim()).filter(Boolean) : [];
              if (!titulos.some(nome => nome === {contato_json})) return JSON.stringify({{status: 'conversa_alterada'}});
              const campos = [...document.querySelectorAll(
                'footer [contenteditable="true"], [data-testid="conversation-compose-box-input"]'
              )];
              if (campos.length !== 1) return JSON.stringify({{status: 'campo_indisponivel'}});
              const atual = (campos[0].innerText || campos[0].textContent || '').replace(/\\\\n+$/, '');
              if (atual !== {mensagem_json}) return JSON.stringify({{status: 'texto_alterado'}});
              const botoes = [...document.querySelectorAll(
                'footer button[aria-label], footer button[title], footer [data-testid="send"]'
              )].filter(el => /^(enviar|send)$/i.test((el.getAttribute('aria-label') || el.title || el.innerText || '').trim()));
              if (botoes.length !== 1) return JSON.stringify({{status: 'botao_indisponivel'}});
              botoes[0].click();
              return JSON.stringify({{status: 'enviado'}});
            }})()""", lambda resultado: envio_validado(_parse_json(resultado)))

        def envio_validado(resultado):
            if self._encerrada:
                return
            status = resultado.get("status") if isinstance(resultado, dict) else "erro"
            mensagens = {
                "conversa_alterada": "Não enviei: a conversa atual mudou.",
                "campo_indisponivel": "Não enviei: o campo da mensagem não está acessível.",
                "texto_alterado": "Não enviei: o texto mudou depois da confirmação.",
                "botao_indisponivel": "Não encontrei um botão Enviar verificável. Nada foi enviado.",
            }
            if status != "enviado":
                callback(self._resultado(status or "erro", texto=mensagens.get(status, "Não confirmei o envio; nada foi enviado.")))
            else:
                callback(self._resultado("enviado", contato=contato, texto=f"Mensagem enviada para {contato}."))

        self.is_authenticated(autenticada)

    def shutdown(self):
        if self._encerrada:
            return
        self._encerrada = True
        self._timer.stop()
        if self._dialog is not None:
            self._dialog.close()
        if self._page is None:
            return
        self._page.triggerAction(self._page.WebAction.Stop)
        self._view.deleteLater()
        self._page.deleteLater()
        self._profile.deleteLater()


def _normalizar(texto):
    import unicodedata

    base = unicodedata.normalize("NFD", str(texto or "").casefold())
    base = "".join(char for char in base if unicodedata.category(char) != "Mn")
    return " ".join(base.split())


def _parse_json(valor):
    if isinstance(valor, dict):
        return valor
    try:
        resultado = json.loads(str(valor))
    except (TypeError, ValueError):
        return None
    return resultado if isinstance(resultado, dict) else None
