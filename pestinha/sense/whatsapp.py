"""Preparar mensagens no WhatsApp Desktop e enviar apenas após confirmação explícita.

Não lê a agenda nem mensagens. Contato e rascunho são verificados na UIA antes do envio.
"""

import os
import re
import sys
import time
import unicodedata

APP_ID_WHATSAPP = r"shell:AppsFolder\5319275A.WhatsAppDesktop_cv1g1gvanyjgm!App"
MAX_MENSAGEM = 4000
POLL_INTERVAL_S = 0.1
BUSCA_TIMEOUT_S = 4.0
UI_TIMEOUT_S = 3.0
RE_DATA_CONVERSA = re.compile(
    r"^(\d{1,2}:\d{2}|ontem|hoje|yesterday|today|\d{1,2}/\d{1,2}/\d{2,4}"
    r"|(segunda|terca|quarta|quinta|sexta)-feira|sabado|domingo"
    r"|monday|tuesday|wednesday|thursday|friday|saturday|sunday)$")
TIPO_LINHA_CONVERSA = 50029


def _contato_da_linha(titulo):
    """Tira a hora/dia do final do título da linha ('Ana Silva 06:12' -> 'Ana Silva')."""
    def simples(token):
        base = unicodedata.normalize("NFD", token.casefold())
        return "".join(c for c in base if unicodedata.category(c) != "Mn")

    partes = str(titulo or "").replace("\xa0", " ").split()
    if len(partes) >= 3 and simples(partes[-1]) in {"am", "pm"} and RE_DATA_CONVERSA.match(simples(partes[-2])):
        partes = partes[:-1]
    if len(partes) >= 2 and RE_DATA_CONVERSA.match(simples(partes[-1])):
        return " ".join(partes[:-1])
    return ""


def _recorte_avatar(r, dpr=1.0):
    """(x, y, lado) do avatar dentro da linha, em coordenadas lógicas do Qt.

    O UIA devolve pixels físicos; QScreen.grabWindow espera coordenadas lógicas (físico / dpr).
    Sem essa conversão, em telas com escala 125%/150% o recorte sai deslocado."""
    dpr = dpr if dpr and dpr > 0 else 1.0
    lado = max(24, min(44, r.bottom - r.top - 20))
    x = r.left + 14
    y = r.top + (r.bottom - r.top - lado) // 2
    return round(x / dpr), round(y / dpr), max(1, round(lado / dpr))


def _foto_do_contato(elemento):
    """Avatar da linha da conversa como data-URL PNG; None quando não dá para ler. Nunca levanta erro."""
    try:
        r = _retangulo(elemento)
        if r.right - r.left < 24 or r.bottom - r.top < 24:
            return None
        from PySide6.QtCore import QBuffer, QIODevice
        from PySide6.QtGui import QGuiApplication
        import base64
        tela = QGuiApplication.primaryScreen()
        if tela is None:
            return None
        x, y, lado = _recorte_avatar(r, tela.devicePixelRatio())
        imagem = tela.grabWindow(0, x, y, lado, lado).toImage()
        if imagem.isNull():
            return None
        buffer = QBuffer()
        buffer.open(QIODevice.OpenModeFlag.WriteOnly)
        if not imagem.save(buffer, "PNG"):
            return None
        return "data:image/png;base64," + base64.b64encode(bytes(buffer.data())).decode("ascii")
    except Exception:
        return None


def _retangulo(elemento):
    try:
        return elemento.CachedBoundingRectangle
    except Exception:
        return elemento.CurrentBoundingRectangle


def _codigos_utf16(texto):
    dados = str(texto).encode("utf-16-le")
    return [int.from_bytes(dados[i:i + 2], "little") for i in range(0, len(dados), 2)]


def _sem_controles(texto):
    return not any(ord(c) < 32 or ord(c) == 127 for c in str(texto))


def _enviar_teclas(codigos, vk=False, ctrl=False):
    """SendInput: caracteres Unicode (sem Enter) ou Ctrl+tecla; só roda com o foco verificado."""
    import ctypes
    from ctypes import wintypes

    class KI(ctypes.Structure):
        _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD), ("dwFlags", wintypes.DWORD),
                    ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.POINTER(ctypes.c_ulong))]

    class MI(ctypes.Structure):
        _fields_ = [("dx", wintypes.LONG), ("dy", wintypes.LONG), ("mouseData", wintypes.DWORD),
                    ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD),
                    ("dwExtraInfo", ctypes.POINTER(ctypes.c_ulong))]

    class U(ctypes.Union):
        _fields_ = [("ki", KI), ("mi", MI)]

    class INPUT(ctypes.Structure):
        _fields_ = [("type", wintypes.DWORD), ("u", U)]

    def evento(vk=0, scan=0, flags=0):
        item = INPUT(1, U(ki=KI(vk, scan, flags, 0, None)))
        ctypes.windll.user32.SendInput(1, ctypes.byref(item), ctypes.sizeof(INPUT))

    if ctrl:
        evento(0x11)
        evento(codigos[0])
        evento(codigos[0], 0, 2)
        evento(0x11, 0, 2)
        return
    if vk:
        for codigo in codigos:
            evento(codigo)
            evento(codigo, 0, 2)
        return
    for codigo in codigos:
        evento(0, codigo, 4)
        evento(0, codigo, 6)
        time.sleep(.012)


def normalizar(texto):
    base = unicodedata.normalize("NFD", str(texto or "").casefold())
    base = "".join(c for c in base if unicodedata.category(c) != "Mn")
    return " ".join(re.sub(r"[^a-z0-9]+", " ", base).split())


def _unicos_por_runtime_id(elementos):
    """Remove nós repetidos pelo provedor WebView sem colapsar controles/contactos distintos."""
    vistos = set()
    unicos = []
    for item in elementos:
        try:
            runtime_id = tuple(item[2].GetRuntimeId())
        except Exception:
            unicos.append(item)
            continue
        if runtime_id not in vistos:
            vistos.add(runtime_id)
            unicos.append(item)
    return unicos


class _WhatsAppUI:
    """Adaptador UIA privado: sem coordenadas; digita só depois de provar janela ativa e campo focado."""

    def __init__(self):
        self.hwnd = 0
        self.uia = None
        self._cache_campo = (0.0, None)
        self._cache_linhas = (0.0, [])
        self._minimizado_antes = False

    def abrir(self):
        if sys.platform != "win32":
            return False
        self.hwnd = self._achar_janela()
        if self.hwnd:
            try:
                import win32gui
                self._minimizado_antes = bool(win32gui.IsIconic(self.hwnd))
            except Exception:
                self._minimizado_antes = False
            return True
        try:
            os.startfile(APP_ID_WHATSAPP)
        except OSError:
            return False
        limite = time.monotonic() + 20
        while time.monotonic() < limite:
            time.sleep(.4)
            self.hwnd = self._achar_janela()
            if self.hwnd:
                self._minimizado_antes = False   # quem abriu fomos nós: ele apareceu por nossa causa
                return True
        return False

    @staticmethod
    def _achar_janela():
        """Acha janela visível pelo título, nunca envia mensagens ou interage com conteúdo."""
        try:
            import win32gui
            import win32process
            import psutil
            achadas = []

            def visitar(hwnd, _):
                if win32gui.IsWindowVisible(hwnd):
                    titulo = str(win32gui.GetWindowText(hwnd) or "")
                    if "whatsapp" not in titulo.casefold():
                        return
                    _, pid = win32process.GetWindowThreadProcessId(hwnd)
                    try:
                        processo = psutil.Process(pid).name().casefold()
                    except psutil.Error:
                        return
                    if processo in {"whatsapp.exe", "whatsapp.root.exe"}:
                        achadas.append(hwnd)

            win32gui.EnumWindows(visitar, None)
            return achadas[0] if len(achadas) == 1 else 0
        except Exception:
            return 0

    def _elementos(self, tipos=()):
        from comtypes.gen.UIAutomationClient import TreeScope_Descendants, UIA_ControlTypePropertyId
        raiz = self.uia.ElementFromHandle(self.hwnd)
        condicao = self.uia.CreateTrueCondition()
        if tipos:
            condicoes = [self.uia.CreatePropertyCondition(UIA_ControlTypePropertyId, int(t)) for t in tipos]
            condicao = condicoes[0]
            for outra in condicoes[1:]:
                condicao = self.uia.CreateOrCondition(condicao, outra)
        from comtypes.gen.UIAutomationClient import (
            UIA_BoundingRectanglePropertyId, UIA_ControlTypePropertyId as TIPO, UIA_NamePropertyId,
            UIA_RuntimeIdPropertyId)
        cache = self.uia.CreateCacheRequest()
        for propriedade in (UIA_NamePropertyId, TIPO, UIA_BoundingRectanglePropertyId, UIA_RuntimeIdPropertyId):
            cache.AddProperty(propriedade)
        todos = raiz.FindAllBuildCache(TreeScope_Descendants, condicao, cache)
        resultado, vistos = [], set()
        for i in range(min(todos.Length, 2500)):
            try:
                item = todos.GetElement(i)
                runtime_id = tuple(item.GetCachedPropertyValue(UIA_RuntimeIdPropertyId) or ())
                if runtime_id in vistos:
                    continue
                vistos.add(runtime_id)
                resultado.append((int(item.CachedControlType), str(item.CachedName or "").strip(), item))
            except Exception:
                continue
        return resultado

    def _iniciar_uia(self):
        if not self.hwnd:
            self.hwnd = self._achar_janela()
        if not self.hwnd or not self._achar_janela():
            return False
        if self.uia is None:
            from . import tela
            self.uia = tela._uia()
        return True

    @staticmethod
    def _valor(elemento):
        from comtypes.gen.UIAutomationClient import IUIAutomationValuePattern, UIA_ValuePatternId
        try:
            pattern = elemento.GetCurrentPattern(UIA_ValuePatternId).QueryInterface(IUIAutomationValuePattern)
            return str(pattern.CurrentValue or "")
        except Exception:
            return ""

    @staticmethod
    def _set_value(elemento, texto):
        from comtypes.gen.UIAutomationClient import IUIAutomationValuePattern, UIA_ValuePatternId
        try:
            pattern = elemento.GetCurrentPattern(UIA_ValuePatternId).QueryInterface(IUIAutomationValuePattern)
            if pattern.CurrentIsPassword or pattern.CurrentIsReadOnly:
                return False
            pattern.SetValue(texto)
            return True
        except Exception:
            return False

    @staticmethod
    def _invocar(elemento):
        from comtypes.gen.UIAutomationClient import IUIAutomationInvokePattern, UIA_InvokePatternId
        try:
            elemento.GetCurrentPattern(UIA_InvokePatternId).QueryInterface(IUIAutomationInvokePattern).Invoke()
            return True
        except Exception:
            pass
        from comtypes.gen.UIAutomationClient import IUIAutomationLegacyIAccessiblePattern, UIA_LegacyIAccessiblePatternId
        try:
            elemento.GetCurrentPattern(UIA_LegacyIAccessiblePatternId).QueryInterface(
                IUIAutomationLegacyIAccessiblePattern).DoDefaultAction()
            return True
        except Exception:
            return False

    def _trazer_para_frente(self):
        """Coloca o WhatsApp em primeiro plano; só devolve True se o Windows realmente aceitou."""
        try:
            import ctypes
            import win32api
            import win32con
            import win32gui
            import win32process
            if win32gui.IsIconic(self.hwnd):
                win32gui.ShowWindow(self.hwnd, win32con.SW_RESTORE)
            atual = win32gui.GetForegroundWindow()
            if atual != self.hwnd:
                minha = win32api.GetCurrentThreadId()
                outra = win32process.GetWindowThreadProcessId(atual)[0] if atual else 0
                ligado = bool(outra and outra != minha and ctypes.windll.user32.AttachThreadInput(minha, outra, True))
                try:
                    win32gui.BringWindowToTop(self.hwnd)
                    win32gui.SetForegroundWindow(self.hwnd)
                finally:
                    if ligado:
                        ctypes.windll.user32.AttachThreadInput(minha, outra, False)
                time.sleep(.15)
            return win32gui.GetForegroundWindow() == self.hwnd
        except Exception:
            return False

    def _primeiro_plano_e_whatsapp(self):
        """A janela ativa é o WhatsApp ou o WebView2 filho dele (o foco do campo passa para ele)."""
        try:
            import psutil
            import win32gui
            import win32process
            ativa = win32gui.GetForegroundWindow()
            if ativa == self.hwnd:
                return True
            dono = win32process.GetWindowThreadProcessId(self.hwnd)[1]
            processo = psutil.Process(win32process.GetWindowThreadProcessId(ativa)[1])
            return processo.pid == dono or any(pai.pid == dono for pai in processo.parents())
        except Exception:
            return False

    def _ancora_de_foco(self):
        for tipo, nome, elemento in self._elementos((50000,)):
            if normalizar(nome) in {"anexar", "attach", "tudo", "all"}:
                return elemento
        return None

    def _clicar_no_centro(self, elemento):
        """Último recurso para dar foco DOM: clique no centro de um controle acessível dentro da janela."""
        try:
            import win32api
            import win32gui
            r = _retangulo(elemento)
            esq, topo, dir_, base = win32gui.GetWindowRect(self.hwnd)
            x, y = (r.left + r.right) // 2, (r.top + r.bottom) // 2
            if r.right <= r.left or not (esq <= x <= dir_ and topo <= y <= base) or not self._trazer_para_frente():
                return False
            antes = win32api.GetCursorPos()
            win32api.SetCursorPos((x, y))
            time.sleep(.05)
            win32api.mouse_event(2, 0, 0, 0, 0)
            win32api.mouse_event(4, 0, 0, 0, 0)
            time.sleep(.2)
            win32api.SetCursorPos(antes)
            return True
        except Exception:
            return False

    def _focar(self, elemento, estrategia="uia"):
        """Foco real no controle e prova disso (janela ativa + elemento focado) antes de qualquer tecla."""
        if estrategia == "clique" and not self._clicar_no_centro(elemento):
            return False
        for _ in range(4):
            if not self._trazer_para_frente():
                continue
            try:
                if estrategia == "ancora":
                    ancora = self._ancora_de_foco()
                    if ancora is not None:
                        ancora.SetFocus()
                        time.sleep(.15)
                elemento.SetFocus()
                for _ in range(4):
                    time.sleep(.04)
                    focado = self.uia.GetFocusedElement()
                    if (list(focado.GetRuntimeId()) == list(elemento.GetRuntimeId())
                            and self._primeiro_plano_e_whatsapp()):
                        time.sleep(.25)
                        focado = self.uia.GetFocusedElement()
                        if (list(focado.GetRuntimeId()) == list(elemento.GetRuntimeId())
                                and self._primeiro_plano_e_whatsapp()):
                            return True
                        break
            except Exception:
                continue
        return False

    def _digitar(self, elemento, texto, confirmou=None):
        """Substitui o conteúdo digitando (o WhatsApp ignora ValuePattern); confere a leitura e nunca envia Enter."""
        if not _sem_controles(texto):
            return False
        for estrategia in ("uia", "ancora", "clique"):
            if not self._focar(elemento, estrategia):
                continue
            _enviar_teclas([0x41], ctrl=True)
            time.sleep(.1)
            if texto:
                _enviar_teclas(_codigos_utf16(texto))
            else:
                _enviar_teclas([0x08], vk=True)
            if confirmou is None:
                return True
            limite = time.monotonic() + 1.5
            while time.monotonic() < limite:
                if confirmou():
                    return True
                time.sleep(.1)
        return False

    def _campo_busca(self):
        """Campo de busca: com texto digitado o nome acessível some, então vale o único Edit que não é o composer."""
        if not self._iniciar_uia():
            return None
        termos = ("search", "pesquisar", "pesquise", "buscar", "procurar", "nova conversa",
                  "iniciar conversa", "new chat", "start a new chat")
        mensagem = ("type a message", "digite uma mensagem", "escreva uma mensagem", "mensagem", "compose")
        edits = [(normalizar(nome), e) for tipo, nome, e in self._elementos((50004,))]
        por_nome = [e for nome, e in edits if any(t in nome for t in termos)]
        if len(por_nome) == 1:
            return por_nome[0]
        sem_nome = [e for nome, e in edits if not any(t in nome for t in mensagem)]
        return sem_nome[0] if len(sem_nome) == 1 else None

    def buscar_contatos(self, pedido):
        limite = time.monotonic() + BUSCA_TIMEOUT_S
        campo = None
        while campo is None and time.monotonic() < limite:
            campo = self._campo_busca()
            if campo is None:
                time.sleep(POLL_INTERVAL_S)
        if campo is None:
            return None
        if not self._digitar(campo, pedido, lambda: self._valor(campo) == pedido):
            visiveis = [c for c, _ in self._contatos_que_contem(pedido)]
            return visiveis or None
        return self._esperar_resultados(pedido)

    def _linhas_conversa(self):
        """Linhas da lista: (nome do contato, linha clicável). Casa só o título, nunca o texto da prévia."""
        brutos = []
        for tipo, nome, elemento in self._elementos((TIPO_LINHA_CONVERSA,)):
            if tipo != TIPO_LINHA_CONVERSA or not nome:
                continue
            try:
                r = _retangulo(elemento)
                brutos.append((nome, elemento, r.left, r.top, r.right, r.bottom))
            except Exception:
                continue
        linhas = []
        for nome, _elemento, esq, topo, dir_, base in brutos:
            contato = _contato_da_linha(nome)
            if not contato or base - topo > 45:
                continue
            linha = [(e2, (b2 - t2) * (r2 - l2)) for n2, e2, l2, t2, r2, b2 in brutos
                     if l2 <= esq and t2 <= topo and r2 >= dir_ and b2 - t2 > 55
                     and normalizar(n2).startswith(normalizar(contato))]
            if linha:
                linhas.append((contato, max(linha, key=lambda x: x[1])[0]))
        self._cache_linhas = (time.monotonic(), linhas)
        return linhas

    def _contatos_que_contem(self, pedido):
        needle = normalizar(pedido)
        return [(c, e) for c, e in self._linhas_conversa() if needle in normalizar(c)]

    def foto_contato(self, contato):
        nome = normalizar(contato)
        try:
            for c, e in self._linhas_conversa():
                if normalizar(c) == nome:
                    return _foto_do_contato(e)
        except Exception:
            pass
        return None

    def fotos_contatos(self, nomes):
        mapa = {str(n): None for n in nomes}
        try:
            alvo = {normalizar(n): str(n) for n in nomes}
            for c, e in self._linhas_conversa():
                chave = alvo.get(normalizar(c))
                if chave and mapa[chave] is None:
                    mapa[chave] = _foto_do_contato(e)
        except Exception:
            pass
        return mapa

    def _resultados_busca(self, pedido):
        return [c for c, _ in self._contatos_que_contem(pedido)]

    def _esperar_resultados(self, pedido, timeout=BUSCA_TIMEOUT_S):
        """A UIA do WebView leva segundos por consulta: a primeira leitura com resultado já é estável."""
        time.sleep(.4)
        limite = time.monotonic() + timeout
        while True:
            atuais = self._resultados_busca(pedido)
            if atuais or time.monotonic() >= limite:
                return atuais
            time.sleep(POLL_INTERVAL_S)

    def selecionar_contato(self, contato):
        if not self._iniciar_uia():
            return False
        nome = normalizar(contato)
        quando, linhas = self._cache_linhas
        if time.monotonic() - quando > 15:
            linhas = self._linhas_conversa()
        alvos = [e for c, e in linhas if normalizar(c) == nome]
        self._cache_campo = (0.0, None)
        return len(alvos) == 1 and self._invocar(alvos[0])

    def contato_atual(self, esperado=""):
        if not self._iniciar_uia():
            return ""
        from comtypes.gen.UIAutomationClient import UIA_ButtonControlTypeId, UIA_TextControlTypeId
        try:
            import win32gui
            esquerda, topo, direita, _ = win32gui.GetWindowRect(self.hwnd)
        except Exception:
            return ""
        alvo = normalizar(esperado)
        nomes = set()
        for tipo, nome, elemento in self._elementos((50000, 50020)):
            if tipo not in (UIA_ButtonControlTypeId, UIA_TextControlTypeId) or not nome:
                continue
            try:
                ret = _retangulo(elemento)
                na_area_do_chat = ret.left >= esquerda + (direita - esquerda) * .35
                no_cabecalho = topo <= ret.top <= topo + 180
                if na_area_do_chat and no_cabecalho and ret.right - ret.left > 0:
                    chave = normalizar(nome)
                    if chave == alvo or (not alvo and chave):
                        nomes.add(nome)
            except Exception:
                continue
        return next(iter(nomes)) if len(nomes) == 1 else ""

    def _campo_mensagem(self):
        if not self._iniciar_uia():
            return None
        quando, guardado = self._cache_campo
        if guardado is not None and time.monotonic() - quando < 20:
            try:
                guardado.GetRuntimeId()
                return guardado
            except Exception:
                pass
        from comtypes.gen.UIAutomationClient import UIA_EditControlTypeId, UIA_DocumentControlTypeId
        termos = ("type a message", "digite uma mensagem", "escreva uma mensagem", "mensagem", "compose")
        achados = [e for tipo, nome, e in self._elementos((50004, 50030))
                   if tipo in (UIA_EditControlTypeId, UIA_DocumentControlTypeId)
                   and any(t in normalizar(nome) for t in termos)]
        campo = achados[0] if len(achados) == 1 else None
        self._cache_campo = (time.monotonic(), campo)
        return campo

    def rascunho_atual(self):
        campo = self._campo_mensagem()
        if campo is None:
            return None
        valor = self._valor(campo)
        return valor[:-1] if valor.endswith(chr(10)) else valor

    def definir_rascunho(self, mensagem):
        campo = self._campo_mensagem()
        return campo is not None and self._digitar(
            campo, mensagem, lambda: (self._valor(campo) or "").removesuffix(chr(10)) == mensagem)

    def enviar(self):
        if not self._iniciar_uia():
            return False
        from comtypes.gen.UIAutomationClient import UIA_ButtonControlTypeId
        nomes_enviar = {"enviar", "send"}
        botao = _aguardar_unico(
            lambda: [e for tipo, nome, e in self._elementos((50000,))
                     if tipo == UIA_ButtonControlTypeId and normalizar(nome) in nomes_enviar])
        return botao is not None and self._invocar(botao)


def _janela_em_frente(excluir=0):
    """Hwnd da janela em primeiro plano agora; None se for o próprio WhatsApp."""
    try:
        import win32gui
        hwnd = win32gui.GetForegroundWindow()
        return None if not hwnd or hwnd == excluir else hwnd
    except Exception:
        return None


def _devolver_tela(ui, anterior):
    """Devolve a janela anterior ao primeiro plano e re-minimiza o WhatsApp se já estava assim."""
    try:
        import ctypes
        import win32api
        import win32con
        import win32gui
        import win32process
        if getattr(ui, "_minimizado_antes", False) and ui.hwnd:
            win32gui.ShowWindow(ui.hwnd, win32con.SW_MINIMIZE)
            time.sleep(.1)
        if not anterior or not win32gui.IsWindow(anterior):
            return
        atual = win32gui.GetForegroundWindow()
        if atual == anterior:
            return
        minha = win32api.GetCurrentThreadId()
        outra = win32process.GetWindowThreadProcessId(atual)[0] if atual else 0
        ligado = bool(outra and outra != minha and ctypes.windll.user32.AttachThreadInput(minha, outra, True))
        try:
            win32gui.SetForegroundWindow(anterior)
        finally:
            if ligado:
                ctypes.windll.user32.AttachThreadInput(minha, outra, False)
    except Exception:
        pass


def _resultado(status, *, contato="", mensagem="", texto="", opcoes=None):
    resultado = {"status": status, "contato": contato, "mensagem": mensagem, "texto": texto}
    if opcoes is not None:
        resultado["opcoes"] = list(opcoes)
    return resultado


def _aguardar_correspondencia(leitor, esperado, timeout=UI_TIMEOUT_S, *, comparar_normalizado=True):
    """Espera a UIA refletir uma mudança antes de validar o estado exato."""
    limite = time.monotonic() + timeout
    while True:
        atual = str(leitor() or "")
        corresponde = (normalizar(atual) == normalizar(esperado) if comparar_normalizado
                       else atual == esperado)
        if corresponde:
            return True
        if time.monotonic() >= limite:
            return False
        time.sleep(POLL_INTERVAL_S)


def _aguardar_valor_disponivel(leitor, timeout=UI_TIMEOUT_S):
    limite = time.monotonic() + timeout
    while True:
        valor = leitor()
        if valor is not None:
            return valor
        if time.monotonic() >= limite:
            return None
        time.sleep(POLL_INTERVAL_S)


def _aguardar_unico(leitor, timeout=UI_TIMEOUT_S):
    limite = time.monotonic() + timeout
    while True:
        valores = list(leitor() or [])
        if len(valores) == 1:
            return valores[0]
        if len(valores) > 1 or time.monotonic() >= limite:
            return None
        time.sleep(POLL_INTERVAL_S)


def preparar(contato, mensagem, ui=None):
    """Abre exatamente um contato e deixa o texto em rascunho. Nunca chama enviar()."""
    contato = str(contato or "").strip()
    mensagem = str(mensagem or "").strip()
    if not contato:
        return _resultado("contato_invalido", texto="Diga o nome de um contato do WhatsApp.")
    if not mensagem or len(mensagem) > MAX_MENSAGEM or not _sem_controles(mensagem):
        return _resultado("mensagem_invalida", texto=f"A mensagem precisa ter de 1 a {MAX_MENSAGEM} caracteres, em uma única linha.")
    ui = ui or _WhatsAppUI()
    anterior = None
    try:
        if not ui.abrir():
            return _resultado("whatsapp_indisponivel", texto="Não encontrei uma janela acessível do WhatsApp Desktop.")
        anterior = _janela_em_frente(excluir=getattr(ui, "hwnd", 0))
        encontrados = ui.buscar_contatos(contato)
        if encontrados is None:
            return _resultado("interface_indisponivel", texto="Não encontrei o campo de busca do WhatsApp.")
        candidatos = [str(c).strip() for c in encontrados if str(c).strip()]
        needle = normalizar(contato)
        elegiveis = [c for c in candidatos if needle in normalizar(c)]
        if not elegiveis:
            return _resultado("nao_encontrado", texto=f"Não achei um contato chamado {contato}.")
        if len(elegiveis) != 1:
            opcoes = list(dict.fromkeys(elegiveis))[:5]
            if len(opcoes) < 2:
                return _resultado(
                    "ambiguo", contato=contato, mensagem=mensagem, opcoes=[],
                    texto="Encontrei contatos com o mesmo nome. Diga outro detalhe para diferenciar.",
                )
            resultado = _resultado(
                "ambiguo", contato=contato, mensagem=mensagem, opcoes=opcoes,
                texto=f"Qual {contato}?",
            )
            resultado["fotos"] = getattr(ui, "fotos_contatos", lambda _n: {})(opcoes)
            return resultado
        resolvido = elegiveis[0]
        if not ui.selecionar_contato(resolvido):
            return _resultado("selecao_falhou", texto="Não consegui abrir o contato com segurança.")
        if not _aguardar_correspondencia(lambda: ui.contato_atual(resolvido), resolvido):
            return _resultado("conversa_alterada", texto="A conversa aberta não corresponde exatamente ao contato encontrado.")
        foto = getattr(ui, "foto_contato", lambda _c: None)(resolvido)
        rascunho = _aguardar_valor_disponivel(ui.rascunho_atual)
        if rascunho is None:
            return _resultado("campo_indisponivel", texto="Não consigo verificar o campo de mensagem do WhatsApp.")
        if rascunho.strip():
            return _resultado("rascunho_existente", texto="Há um rascunho nessa conversa. Não o sobrescrevi.")
        if not ui.definir_rascunho(mensagem) or not _aguardar_correspondencia(
                ui.rascunho_atual, mensagem, comparar_normalizado=False):
            return _resultado("rascunho_falhou", texto="Não consegui preparar o texto. Nada foi enviado.")
        resultado = _resultado("pronto", contato=resolvido, mensagem=mensagem,
                               texto=f"Destinatário: {resolvido}\nMensagem: {mensagem}")
        resultado["foto"] = foto
        return resultado
    except Exception:
        return _resultado("erro", texto="A interface do WhatsApp mudou ou está indisponível. Nada foi enviado.")
    finally:
        if getattr(ui, "hwnd", 0):
            _devolver_tela(ui, anterior)


def enviar(contato, mensagem, ui=None):
    """Confere janela, contato e rascunho novamente; só então invoca o botão Enviar."""
    contato = str(contato or "").strip()
    mensagem = str(mensagem or "")
    ui = ui or _WhatsAppUI()
    anterior = _janela_em_frente(excluir=getattr(ui, "hwnd", 0))
    try:
        if not _aguardar_correspondencia(lambda: ui.contato_atual(contato), contato):
            return _resultado("conversa_alterada", texto="Não enviei: a conversa atual mudou.")
        rascunho = _aguardar_valor_disponivel(ui.rascunho_atual)
        if rascunho is None:
            return _resultado("campo_indisponivel", texto="Não enviei: o campo da mensagem não está acessível.")
        if rascunho != mensagem:
            return _resultado("texto_alterado", texto="Não enviei: o texto do rascunho mudou após a confirmação.")
        if not ui.enviar():
            return _resultado("botao_indisponivel", texto="Não encontrei um botão Enviar verificável. Nada foi enviado.")
        return _resultado("enviado", contato=contato, texto=f"Mensagem enviada para {contato}.")
    except Exception:
        return _resultado("erro", texto="Não confirmei o envio com segurança. A mensagem não foi enviada.")
    finally:
        if getattr(ui, "hwnd", 0):
            _devolver_tela(ui, anterior)
