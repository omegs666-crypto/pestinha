"""Leitura da janela ativa por UIA: o que está na tela (nomes e posições), sem clicar e sem captura de imagem.

Campos de senha nunca são lidos, regra do Freefall mantida aqui.
"""
import os
import sys
import threading

TIPOS_INTERATIVOS = {
    50000: "botão", 50002: "caixa de seleção", 50003: "lista suspensa", 50004: "campo de texto",
    50005: "link", 50007: "item de lista", 50011: "item de menu", 50013: "opção",
    50015: "controle deslizante", 50019: "aba", 50020: "texto", 50024: "item de árvore", 50030: "documento",
}


def janela_ativa():
    """(hwnd, título, processo) da janela em primeiro plano."""
    if sys.platform != "win32":
        return 0, "", ""
    import win32gui
    from ..plataforma.windows import processo_ativo
    hwnd = win32gui.GetForegroundWindow()
    if not hwnd:
        return 0, "", ""
    try:
        titulo = win32gui.GetWindowText(hwnd)
    except Exception:
        titulo = ""
    return hwnd, str(titulo or ""), processo_ativo()


_COM = threading.local()


def _com():
    """A thread do Piloto nasce sem COM: sem isto o UI Automation falha calado e a janela parece vazia."""
    if not getattr(_COM, "pronto", False):
        import comtypes
        try:
            comtypes.CoInitialize()
        except OSError:
            pass                      # a thread já tem COM noutro modo
        _COM.pronto = True


def ler_janela(hwnd, limite=40):
    """Elementos interativos da janela: tipo, nome e centro (x, y). Campos de senha são ignorados."""
    if sys.platform != "win32" or not hwnd:
        return []
    try:
        _com()
        from comtypes.client import CreateObject, GetModule
        GetModule(os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "System32", "UIAutomationCore.dll"))
        from comtypes.gen.UIAutomationClient import (CUIAutomation, IUIAutomation, TreeScope_Descendants,
                                                     UIA_ControlTypePropertyId, UIA_IsPasswordPropertyId)
        uia = CreateObject(CUIAutomation, interface=IUIAutomation)
        raiz = uia.ElementFromHandle(hwnd)
        elementos = []
        for tipo_id in sorted(TIPOS_INTERATIVOS):
            condicao = uia.CreatePropertyCondition(UIA_ControlTypePropertyId, tipo_id)
            achados = raiz.FindAll(TreeScope_Descendants, condicao)
            for i in range(achados.Length):
                elemento = achados.GetElement(i)
                try:
                    if elemento.GetCurrentPropertyValue(UIA_IsPasswordPropertyId):
                        continue
                except Exception:
                    continue   # dúvida em campo de texto = não lê, por segurança
                nome = str(elemento.CurrentName or "").strip()
                valor = _valor(elemento, tipo_id)
                if not nome and not valor:
                    continue
                try:
                    ret = elemento.CurrentBoundingRectangle
                    x, y = (ret.left + ret.right) // 2, (ret.top + ret.bottom) // 2
                except Exception:
                    continue
                elementos.append({"tipo": TIPOS_INTERATIVOS[tipo_id], "nome": nome[:80], "valor": valor[:600],
                                  "x": int(x), "y": int(y)})
                if len(elementos) >= limite:
                    return elementos
        return elementos
    except Exception:
        return []


def resumir(elementos, titulo="", processo=""):
    """Uma linha de texto com o que está na janela, para o Núcleo falar e o modelo ler."""
    if not elementos:
        return f"Não consegui ler a janela {titulo or 'ativa'}."
    linhas = []
    for e in elementos:
        rotulo = f"{e['tipo']} «{e['nome']}»" if e.get("nome") else e["tipo"]
        linhas.append(rotulo + (f": {e['valor']}" if e.get("valor") else ""))
    return (f"Janela {titulo or processo}: " + "; ".join(linhas))[:3000]


def nomes_parecidos(pedido, nome):
    """O nome pedido está dentro do nome do elemento (ignora maiúsculas)."""
    return str(pedido or "").casefold() in str(nome or "").casefold()


def _uia():
    _com()
    from comtypes.client import CreateObject, GetModule
    GetModule(os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "System32", "UIAutomationCore.dll"))
    from comtypes.gen.UIAutomationClient import CUIAutomation, IUIAutomation
    return CreateObject(CUIAutomation, interface=IUIAutomation)


def _achar_elemento(uia, hwnd, tipos, nome, limite=300):
    """Primeiro elemento do tipo pedido cujo nome contém `nome`; senha nunca é devolvida."""
    from comtypes.gen.UIAutomationClient import (TreeScope_Descendants, UIA_ControlTypePropertyId,
                                                 UIA_IsPasswordPropertyId)
    raiz = uia.ElementFromHandle(hwnd)
    vistos = 0
    for tipo_id in tipos:
        achados = raiz.FindAll(TreeScope_Descendants, uia.CreatePropertyCondition(UIA_ControlTypePropertyId, tipo_id))
        for i in range(achados.Length):
            elemento = achados.GetElement(i)
            vistos += 1
            if vistos > limite:
                return None
            if elemento.GetCurrentPropertyValue(UIA_IsPasswordPropertyId):
                continue
            if nomes_parecidos(nome, elemento.CurrentName):
                return elemento
    return None


def clicar(hwnd, nome):
    """Invoca o elemento chamado `nome` (botão, aba, item) sem mexer o mouse. True se clicou."""
    if sys.platform != "win32" or not hwnd or not nome:
        return False
    try:
        from comtypes.gen.UIAutomationClient import UIA_InvokePatternId, IUIAutomationInvokePattern
        elemento = _achar_elemento(_uia(), hwnd,
                                   [t for t, n in TIPOS_INTERATIVOS.items() if n != "documento"], nome)
        if elemento is None:
            return False
        padrao = elemento.GetCurrentPattern(UIA_InvokePatternId).QueryInterface(IUIAutomationInvokePattern)
        padrao.Invoke()
        return True
    except Exception:
        return apontar(hwnd, nome)          # sem InvokePattern, o mouse real resolve


def digitar(hwnd, campo, texto):
    """Escreve `texto` no campo chamado `campo` pelo padrão de valor. Campos de senha são recusados."""
    if sys.platform != "win32" or not hwnd or not campo:
        return False
    try:
        from comtypes.gen.UIAutomationClient import (IUIAutomationValuePattern, UIA_EditControlTypeId,
                                                     UIA_DocumentControlTypeId, UIA_ValuePatternId)
        elemento = _achar_elemento(_uia(), hwnd, [UIA_EditControlTypeId, UIA_DocumentControlTypeId], campo)
        if elemento is None:
            return False
        padrao = elemento.GetCurrentPattern(UIA_ValuePatternId).QueryInterface(IUIAutomationValuePattern)
        if padrao.CurrentIsPassword or padrao.CurrentIsReadOnly:
            return False
        padrao.SetValue(str(texto))
        return True
    except Exception:
        return False


TECLAS = {
    "enter": 0x0D, "esc": 0x1B, "tab": 0x09, "espaco": 0x20, "backspace": 0x08,
    "cima": 0x26, "baixo": 0x28, "esquerda": 0x25, "direita": 0x27,
    "home": 0x24, "end": 0x23, "pageup": 0x21, "pagedown": 0x22,
    "f1": 0x70, "f2": 0x71, "f3": 0x72, "f4": 0x73, "f5": 0x74, "f6": 0x75,
    "f7": 0x76, "f8": 0x77, "f9": 0x78, "f10": 0x79, "f11": 0x7A, "f12": 0x7B,
    "ctrl": 0x11, "alt": 0x12, "shift": 0x10, "win": 0x5B, "delete": 0x2E,
    "igual": 0xBB, "menos": 0xBD,
}
MODIFICADORES = {"ctrl", "alt", "shift", "win"}
# combos com efeito irreversível ou fora da janela nunca saem pelo Núcleo
TECLAS_PROIBIDAS = {"alt+f4", "ctrl+alt+delete", "ctrl+alt+del", "shift+delete",
                    "win+l", "win+r", "alt+delete"}


def _vk(tecla):
    if tecla in TECLAS:
        return TECLAS[tecla]
    if len(tecla) == 1 and tecla.isalnum():
        return ord(tecla.upper())
    return None


def teclas(sequencia, _pressionar=None):
    """Pressiona "enter", "ctrl+c", "alt+tab" na janela em foco. Só a whitelist passa."""
    partes = [p.strip().lower() for p in str(sequencia or "").split("+") if p.strip()]
    if not partes or any(set(c.split("+")) <= set(partes) for c in TECLAS_PROIBIDAS):
        return False
    vks = [_vk(p) for p in partes]
    if None in vks:
        return False
    mods = [v for p, v in zip(partes, vks) if p in MODIFICADORES]
    taps = [v for p, v in zip(partes, vks) if p not in MODIFICADORES]
    if not taps:
        return False
    (_pressionar or _pressionar_real)(mods, taps)
    return True


def _pressionar_real(mods, taps):
    """keydown dos modificadores, tap das teclas, solta tudo — keybd_event do Windows."""
    import ctypes
    import time
    u32 = ctypes.windll.user32
    for vk in mods:
        u32.keybd_event(vk, 0, 0, 0)
    for vk in taps:
        u32.keybd_event(vk, 0, 0, 0)
        u32.keybd_event(vk, 0, 2, 0)
        time.sleep(0.02)
    for vk in reversed(mods):
        u32.keybd_event(vk, 0, 2, 0)


def escrever(texto, esperar_foco_s=0.0, saiu_de=None, _digitar=None, _frente=None):
    """Digita `texto` livre no cursor da janela em foco (SendInput UTF-16: acento e emoji saem).
    `saiu_de`+`esperar_foco_s` cobrem o 'abre X e digita Y': só digita quando o foco vai para
    uma janela diferente da que tinha antes do app abrir; se ela não vier, False — digitar no
    foco antigo jogaria o texto na janela errada."""
    if sys.platform != "win32" or not str(texto).strip():
        return False
    if esperar_foco_s > 0 and saiu_de and not _esperar_foco_novo(esperar_foco_s, _frente or janela_ativa, saiu_de):
        return False
    (_digitar or _digitar_real)(str(texto))
    return True


def _esperar_foco_novo(limite_s, frente, saiu_de):
    """True quando uma janela diferente de `saiu_de` segura o foco duas medidas seguidas."""
    import time
    igual, fim = 0, time.monotonic() + limite_s
    while time.monotonic() < fim:
        try:
            atual = frente()[0]
        except Exception:
            return False
        if atual and atual != saiu_de:
            igual += 1
            if igual >= 2:
                return True
        else:
            igual = 0
        time.sleep(0.25)
    return False


def _top_windows():
    import win32gui
    hwnds = []
    win32gui.EnumWindows(lambda h, _: hwnds.append(h) if win32gui.IsWindowVisible(h) and win32gui.GetWindowText(h) else None, None)
    return hwnds


def janela_nova(antes, limite_s=8.0, excluir_pid=None):
    """Primeira janela visível criada depois do conjunto `antes`, fora do nosso processo;
    traz pra frente e devolve o hwnd. `excluir_pid` pula os balões do próprio app."""
    import time
    fim = time.monotonic() + limite_s
    while time.monotonic() < fim:
        for hwnd in _top_windows():
            if hwnd not in antes and not _nosso_pid(hwnd, excluir_pid):
                trazer_para_frente(hwnd)
                return hwnd
        time.sleep(0.3)
    return None


def _nosso_pid(hwnd, pid):
    if not pid:
        return False
    try:
        import win32process
        _, dono = win32process.GetWindowThreadProcessId(hwnd)
        return dono == pid
    except Exception:
        return False


def trazer_para_frente(hwnd):
    """SetForegroundWindow nu é negado a processo sem foco; AttachThreadInput na thread da janela
    em frente libera a troca (é o truque que a barra de tarefas usa)."""
    if sys.platform != "win32" or not hwnd:
        return
    try:
        import ctypes
        u32 = ctypes.windll.user32
        frente = u32.GetForegroundWindow()
        tid_frente = u32.GetWindowThreadProcessId(frente, None)
        tid_nossa = ctypes.windll.kernel32.GetCurrentThreadId()
        u32.ShowWindow(hwnd, 9)                      # SW_RESTORE (janela minimizada não recebe foco)
        anexou = False
        if tid_frente and tid_frente != tid_nossa:
            anexou = bool(u32.AttachThreadInput(tid_nossa, tid_frente, True))
        try:
            u32.BringWindowToTop(hwnd)
            u32.SetForegroundWindow(hwnd)
            u32.SetFocus(hwnd)
        finally:
            if anexou:
                u32.AttachThreadInput(tid_nossa, tid_frente, False)
    except Exception:
        pass


def _digitar_real(texto):
    """Cada unidade UTF-16 vira um SendInput com KEYEVENTF_UNICODE — cobre acentos e emoji."""
    import ctypes
    import time
    from ctypes import wintypes

    class KEYBDINPUT(ctypes.Structure):
        _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD), ("dwFlags", wintypes.DWORD),
                    ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t)]

    class INPUT(ctypes.Structure):
        class _U(ctypes.Union):
            _fields_ = [("ki", KEYBDINPUT), ("_tam", ctypes.c_byte * 32)]  # união do MOUSEINPUT: INPUT tem 40 B no x64
        _anonymous_ = ("u",)
        _fields_ = [("type", wintypes.DWORD), ("u", _U)]

    assert ctypes.sizeof(INPUT) == 40, ctypes.sizeof(INPUT)

    entradas = []
    dados = texto.encode("utf-16-le", errors="ignore")
    for i in range(0, len(dados), 2):
        codigo = dados[i] | (dados[i + 1] << 8)
        entradas.append(INPUT(type=1, ki=KEYBDINPUT(0, codigo, 0x0004, 0, 0)))
        entradas.append(INPUT(type=1, ki=KEYBDINPUT(0, codigo, 0x0004 | 0x0002, 0, 0)))
    u32 = ctypes.windll.user32
    lote_t = INPUT * 32
    for ini in range(0, len(entradas), 32):
        lote = lote_t(*entradas[ini:ini + 32])
        u32.SendInput(len(lote), lote, ctypes.sizeof(INPUT))
        time.sleep(0.015)


def rolar(hwnd, direcao="baixo", _scroll=None, _teclas_f=teclas):
    """Rola a janela ativa: ScrollPattern do UIA quando existe, senão PageDown/PageUp real."""
    baixo = str(direcao or "baixo").strip().lower() not in {"cima", "up", "acima"}
    if sys.platform == "win32" and hwnd and (_scroll or _tentar_scroll)(hwnd, baixo):
        return True
    return bool(_teclas_f("pagedown" if baixo else "pageup"))


def _tentar_scroll(hwnd, baixo):
    """ScrollPattern do primeiro controle rolável verticalmente; False se não há."""
    try:
        from comtypes.gen.UIAutomationClient import (IUIAutomationScrollPattern, TreeScope_Descendants,
                                                     UIA_IsScrollPatternAvailablePropertyId,
                                                     UIA_ScrollPatternId)
        uia = _uia()
        raiz = uia.ElementFromHandle(hwnd)
        achados = raiz.FindAll(TreeScope_Descendants,
                               uia.CreatePropertyCondition(UIA_IsScrollPatternAvailablePropertyId, True))
        for i in range(min(achados.Length, 6)):
            padrao = achados.GetElement(i).GetCurrentPattern(UIA_ScrollPatternId).QueryInterface(
                IUIAutomationScrollPattern)
            if getattr(padrao, "CurrentVerticallyScrollable", False):
                padrao.Scroll(2, 3 if baixo else 0)   # ScrollAmount: NoAmount=2, LargeDecrement=0, LargeIncrement=3
                return True
    except Exception:
        pass
    return False


def apontar(hwnd, nome, _mouse=None):
    """Clique do mouse real no centro do elemento `nome` — cobre o que o InvokePattern não alcança."""
    if sys.platform != "win32" or not hwnd or not nome:
        return False
    try:
        elemento = _achar_elemento(_uia(), hwnd, list(TIPOS_INTERATIVOS), nome)
        if elemento is None:
            return False
        ret = elemento.CurrentBoundingRectangle
        if ret.right <= ret.left or ret.bottom <= ret.top:
            return False          # fora da tela: o centro cairia em (0, 0)
        (_mouse or _clicar_mouse)((ret.left + ret.right) // 2, (ret.top + ret.bottom) // 2)
        return True
    except Exception:
        return False


def clicar_aqui():
    """Um clique esquerdo onde o cursor já está (o usuário apontou e pediu por voz)."""
    if sys.platform != "win32":
        return False
    import ctypes
    u32 = ctypes.windll.user32
    u32.mouse_event(0x0002, 0, 0, 0, 0)
    u32.mouse_event(0x0004, 0, 0, 0, 0)
    return True


def _clicar_mouse(x, y):
    import ctypes
    u32 = ctypes.windll.user32
    u32.SetCursorPos(int(x), int(y))
    u32.mouse_event(0x0002, 0, 0, 0, 0)
    u32.mouse_event(0x0004, 0, 0, 0, 0)


PERGUNTA_TELA = ("Descreva o que está visível nesta tela em português do Brasil: a janela em foco, os textos escritos "
                 "(inclusive o conteúdo de editores e bloco de notas), botões e campos. Seja objetivo, sem markdown.")


def _valor(elemento, tipo_id):
    """Texto que o campo guarda (ValuePattern) ou o texto inteiro de um documento (TextPattern)."""
    try:
        from comtypes.gen.UIAutomationClient import (IUIAutomationTextPattern, IUIAutomationValuePattern,
                                                     UIA_TextPatternId, UIA_ValuePatternId)
        try:
            return str(elemento.GetCurrentPattern(UIA_ValuePatternId).QueryInterface(IUIAutomationValuePattern).CurrentValue or "")
        except Exception:
            pass
        if tipo_id == 50030:
            padrao = elemento.GetCurrentPattern(UIA_TextPatternId).QueryInterface(IUIAutomationTextPattern)
            return str(padrao.DocumentRange.GetText(1500) or "")
    except Exception:
        pass
    return ""


def capturar_png():
    """Print da tela principal em PNG (bytes). Precisa rodar na thread principal do Qt."""
    from PySide6.QtCore import QBuffer, QIODevice
    from PySide6.QtGui import QGuiApplication
    tela_principal = QGuiApplication.primaryScreen()
    if tela_principal is None:
        return b""
    imagem = tela_principal.grabWindow(0).toImage()
    buffer = QBuffer()
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    imagem.save(buffer, "PNG")
    return bytes(buffer.data())


def reduzir_imagem(png, max_lado=1280, qualidade=80):
    """Encolhe o print (tela cheia tem vários MB) para JPEG de ~100 KB: os modelos respondem bem mais rápido e
    os de nuvem grátis não rejeitam. Se não der para decodificar, devolve a imagem original."""
    try:
        from PySide6.QtCore import QBuffer, QIODevice, Qt
        from PySide6.QtGui import QImage
        imagem = QImage()
        if not imagem.loadFromData(png):
            return png
        if max(imagem.width(), imagem.height()) > max_lado:
            imagem = imagem.scaled(max_lado, max_lado, Qt.AspectRatioMode.KeepAspectRatio,
                                   Qt.TransformationMode.SmoothTransformation)
        buffer = QBuffer()
        buffer.open(QIODevice.OpenModeFlag.WriteOnly)
        imagem.save(buffer, "JPEG", qualidade)
        return bytes(buffer.data()) or png
    except Exception:
        return png


def descrever_com_visao(modelo, pergunta, png):
    """Manda a imagem ao modelo local com visão (Ollama, só na sua máquina) e devolve a descrição."""
    import base64
    import json
    import urllib.request
    from ..config import OLLAMA_HOST
    corpo = json.dumps({"model": modelo, "stream": False, "keep_alive": "10m", "messages": [
        {"role": "user", "content": pergunta, "images": [base64.b64encode(png).decode("ascii")]}]}).encode("utf-8")
    pedido = urllib.request.Request(f"{OLLAMA_HOST}/api/chat", data=corpo, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(pedido, timeout=120) as resposta:
        return json.loads(resposta.read().decode("utf-8")).get("message", {}).get("content", "").strip()
