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
                if not nome:
                    continue
                try:
                    ret = elemento.CurrentBoundingRectangle
                    x, y = (ret.left + ret.right) // 2, (ret.top + ret.bottom) // 2
                except Exception:
                    continue
                elementos.append({"tipo": TIPOS_INTERATIVOS[tipo_id], "nome": nome[:80], "x": int(x), "y": int(y)})
                if len(elementos) >= limite:
                    return elementos
        return elementos
    except Exception:
        return []


def resumir(elementos, titulo="", processo=""):
    """Uma linha de texto com o que está na janela, para o Núcleo falar e o modelo ler."""
    if not elementos:
        return f"Não consegui ler a janela {titulo or 'ativa'}."
    linhas = [f"{e['tipo']} «{e['nome']}»" for e in elementos]
    return (f"Janela {titulo or processo}: " + "; ".join(linhas))[:900]
