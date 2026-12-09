"""Leitura local das letras já expostas na interface de acessibilidade do Spotify."""

import ctypes
from ctypes import wintypes
import os
import sys


def _janela_spotify():
    import psutil

    pids = {p.pid for p in psutil.process_iter(("name",))
            if (p.info.get("name") or "").casefold() == "spotify.exe"}
    if not pids:
        return None
    janelas = []
    callback_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def callback(hwnd, _):
        pid = wintypes.DWORD()
        ctypes.windll.user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if pid.value in pids and ctypes.windll.user32.IsWindowVisible(hwnd):
            tamanho = ctypes.windll.user32.GetWindowTextLengthW(hwnd)
            titulo = ctypes.create_unicode_buffer(tamanho + 1)
            ctypes.windll.user32.GetWindowTextW(hwnd, titulo, tamanho + 1)
            if titulo.value:
                janelas.append(hwnd)
        return True

    ctypes.windll.user32.EnumWindows(callback_type(callback), 0)
    return janelas[0] if janelas else None


def _indice_destaque(cores):
    destacados = [i for i, cor in enumerate(cores) if cor is not None and cor >= 0xE0E0E0]
    return destacados[0] if len(destacados) == 1 else -1


def ler_letras_spotify():
    """Retorna linhas e linha destacada, sem API externa, áudio, OCR ou escrita em disco."""
    vazio = {"letras": [], "letra_atual": -1, "letras_estado": "indisponivel"}
    if sys.platform != "win32":
        return vazio
    try:
        from comtypes.client import CreateObject, GetModule
        caminho = os.path.join(os.environ.get("WINDIR", r"C:\Windows"),
                               "System32", "UIAutomationCore.dll")
        GetModule(caminho)
        from comtypes.gen.UIAutomationClient import (
            CUIAutomation, IUIAutomation, IUIAutomationTextPattern,
            TreeScope_Descendants, UIA_AutomationIdPropertyId,
            UIA_ControlTypePropertyId, UIA_ForegroundColorAttributeId,
            UIA_TextControlTypeId, UIA_TextPatternId,
        )

        hwnd = _janela_spotify()
        if hwnd is None:
            return vazio
        uia = CreateObject(CUIAutomation, interface=IUIAutomation)
        raiz = uia.ElementFromHandle(hwnd)
        condicao_painel = uia.CreatePropertyCondition(UIA_AutomationIdPropertyId, "Desktop_PanelContainer_Id")
        painel = raiz.FindFirst(TreeScope_Descendants, condicao_painel) or raiz
        condicao_texto = uia.CreatePropertyCondition(UIA_ControlTypePropertyId, UIA_TextControlTypeId)
        textos = painel.FindAll(TreeScope_Descendants, condicao_texto)
        nomes = []
        cores = []
        dentro_da_letra = False
        for i in range(textos.Length):
            elemento = textos.GetElement(i)
            nome = str(elemento.CurrentName or "").strip()
            if not dentro_da_letra:
                if nome == "Letra":
                    dentro_da_letra = True
                continue
            if nome.startswith("Letra disponibilizada"):
                break
            if not nome:
                continue
            cor = None
            try:
                padrao = elemento.GetCurrentPattern(UIA_TextPatternId).QueryInterface(IUIAutomationTextPattern)
                cor = int(padrao.DocumentRange.GetAttributeValue(UIA_ForegroundColorAttributeId))
            except Exception:
                pass
            nomes.append(nome)
            cores.append(cor)

        if not nomes:
            return {**vazio, "letras_estado": "sem_letra"}
        ativo = _indice_destaque(cores)
        return {"letras": nomes[:240], "letra_atual": ativo, "letras_estado": "disponiveis"}
    except Exception:
        return vazio
