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
    """Adaptador UIA privado. Sem coordenadas ou teclas globais: só padrões e nomes acessíveis."""

    def __init__(self):
        self.hwnd = 0
        self.uia = None

    def abrir(self):
        if sys.platform != "win32":
            return False
        self.hwnd = self._achar_janela()
        if self.hwnd:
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

    def _elementos(self):
        from comtypes.gen.UIAutomationClient import TreeScope_Descendants
        raiz = self.uia.ElementFromHandle(self.hwnd)
        todos = raiz.FindAll(TreeScope_Descendants, self.uia.CreateTrueCondition())
        resultado = []
        for i in range(min(todos.Length, 1200)):
            try:
                item = todos.GetElement(i)
                resultado.append((int(item.CurrentControlType), str(item.CurrentName or "").strip(), item))
            except Exception:
                continue
        return _unicos_por_runtime_id(resultado)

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
            return False

    def _campo_busca(self):
        if not self._iniciar_uia():
            return None
        from comtypes.gen.UIAutomationClient import UIA_EditControlTypeId, UIA_DocumentControlTypeId
        termos = ("search", "pesquisar", "pesquise", "buscar", "procurar", "nova conversa",
                  "iniciar conversa", "new chat", "start a new chat")
        encontrados = [e for tipo, nome, e in self._elementos()
                       if tipo in (UIA_EditControlTypeId, UIA_DocumentControlTypeId)
                       and any(t in normalizar(nome) for t in termos)]
        return encontrados[0] if len(encontrados) == 1 else None

    def buscar_contatos(self, pedido):
        limite = time.monotonic() + BUSCA_TIMEOUT_S
        campo = None
        while campo is None and time.monotonic() < limite:
            campo = self._campo_busca()
            if campo is None:
                time.sleep(POLL_INTERVAL_S)
        if campo is None or not self._set_value(campo, pedido):
            return None
        return self._esperar_resultados(pedido)

    def _resultados_busca(self, pedido):
        from comtypes.gen.UIAutomationClient import UIA_ButtonControlTypeId, UIA_ListItemControlTypeId
        needle = normalizar(pedido)
        itens = [(tipo, nome, elemento) for tipo, nome, elemento in self._elementos()
                 if tipo == UIA_ListItemControlTypeId and needle in normalizar(nome)]
        if itens:
            return [nome for _, nome, _ in itens]
        return [nome for tipo, nome, _ in self._elementos()
                if tipo == UIA_ButtonControlTypeId and needle in normalizar(nome)]

    def _esperar_resultados(self, pedido, timeout=BUSCA_TIMEOUT_S):
        """Aguarda resultados estáveis: WhatsApp WebView atualiza a busca de forma assíncrona."""
        limite = time.monotonic() + timeout
        anterior = None
        estavel = 0
        while True:
            atuais = self._resultados_busca(pedido)
            if atuais == anterior:
                estavel += 1
            else:
                anterior = atuais
                estavel = 1
            if atuais and estavel >= 2:
                return atuais
            if time.monotonic() >= limite:
                return atuais
            time.sleep(POLL_INTERVAL_S)

    def selecionar_contato(self, contato):
        if not self._iniciar_uia():
            return False
        from comtypes.gen.UIAutomationClient import UIA_ButtonControlTypeId, UIA_ListItemControlTypeId
        nome = normalizar(contato)
        elementos = self._elementos()
        alvos = [e for tipo, label, e in elementos
                 if tipo == UIA_ListItemControlTypeId and normalizar(label) == nome]
        if not alvos:
            alvos = [e for tipo, label, e in elementos
                     if tipo == UIA_ButtonControlTypeId and normalizar(label) == nome]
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
        for tipo, nome, elemento in self._elementos():
            if tipo not in (UIA_ButtonControlTypeId, UIA_TextControlTypeId) or not nome:
                continue
            try:
                ret = elemento.CurrentBoundingRectangle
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
        from comtypes.gen.UIAutomationClient import UIA_EditControlTypeId, UIA_DocumentControlTypeId
        termos = ("type a message", "digite uma mensagem", "escreva uma mensagem", "mensagem", "compose")
        achados = [e for tipo, nome, e in self._elementos()
                   if tipo in (UIA_EditControlTypeId, UIA_DocumentControlTypeId)
                   and any(t in normalizar(nome) for t in termos)]
        return achados[0] if len(achados) == 1 else None

    def rascunho_atual(self):
        campo = self._campo_mensagem()
        return self._valor(campo) if campo is not None else None

    def definir_rascunho(self, mensagem):
        campo = self._campo_mensagem()
        return campo is not None and self._set_value(campo, mensagem)

    def enviar(self):
        if not self._iniciar_uia():
            return False
        from comtypes.gen.UIAutomationClient import UIA_ButtonControlTypeId
        nomes_enviar = {"enviar", "send"}
        botao = _aguardar_unico(
            lambda: [e for tipo, nome, e in self._elementos()
                     if tipo == UIA_ButtonControlTypeId and normalizar(nome) in nomes_enviar])
        return botao is not None and self._invocar(botao)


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
    if not mensagem or len(mensagem) > MAX_MENSAGEM:
        return _resultado("mensagem_invalida", texto=f"A mensagem precisa ter de 1 a {MAX_MENSAGEM} caracteres.")
    ui = ui or _WhatsAppUI()
    try:
        if not ui.abrir():
            return _resultado("whatsapp_indisponivel", texto="Não encontrei uma janela acessível do WhatsApp Desktop.")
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
            return _resultado(
                "ambiguo", contato=contato, mensagem=mensagem, opcoes=opcoes,
                texto=f"Qual {contato}?",
            )
        resolvido = elegiveis[0]
        if not ui.selecionar_contato(resolvido):
            return _resultado("selecao_falhou", texto="Não consegui abrir o contato com segurança.")
        if not _aguardar_correspondencia(lambda: ui.contato_atual(resolvido), resolvido):
            return _resultado("conversa_alterada", texto="A conversa aberta não corresponde exatamente ao contato encontrado.")
        rascunho = _aguardar_valor_disponivel(ui.rascunho_atual)
        if rascunho is None:
            return _resultado("campo_indisponivel", texto="Não consigo verificar o campo de mensagem do WhatsApp.")
        if rascunho.strip():
            return _resultado("rascunho_existente", texto="Há um rascunho nessa conversa. Não o sobrescrevi.")
        if not ui.definir_rascunho(mensagem) or not _aguardar_correspondencia(
                ui.rascunho_atual, mensagem, comparar_normalizado=False):
            return _resultado("rascunho_falhou", texto="Não consegui preparar o texto. Nada foi enviado.")
        return _resultado("pronto", contato=resolvido, mensagem=mensagem,
                          texto=f"Destinatário: {resolvido}\nMensagem: {mensagem}")
    except Exception:
        return _resultado("erro", texto="A interface do WhatsApp mudou ou está indisponível. Nada foi enviado.")


def enviar(contato, mensagem, ui=None):
    """Confere janela, contato e rascunho novamente; só então invoca o botão Enviar."""
    contato = str(contato or "").strip()
    mensagem = str(mensagem or "")
    ui = ui or _WhatsAppUI()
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
