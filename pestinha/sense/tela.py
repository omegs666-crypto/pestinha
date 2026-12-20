"""Leitura da janela ativa por UIA: o que está na tela (nomes e posições), sem clicar e sem captura de imagem.

Campos de senha nunca são lidos, regra do Freefall mantida aqui.
"""
import os
import sys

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


def ler_janela(hwnd, limite=40):
    """Elementos interativos da janela: tipo, nome e centro (x, y). Campos de senha são ignorados."""
    if sys.platform != "win32" or not hwnd:
        return []
    try:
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
        return False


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
    from ..mind.ollama_local import OLLAMA_HOST
    corpo = json.dumps({"model": modelo, "stream": False, "keep_alive": "10m", "messages": [
        {"role": "user", "content": pergunta, "images": [base64.b64encode(png).decode("ascii")]}]}).encode("utf-8")
    pedido = urllib.request.Request(f"{OLLAMA_HOST}/api/chat", data=corpo, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(pedido, timeout=120) as resposta:
        return json.loads(resposta.read().decode("utf-8")).get("message", {}).get("content", "").strip()
