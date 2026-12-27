"""Abrir coisas do PC pelo nome falado: programas e jogos do Menu Iniciar, atalhos da Área de Trabalho,
pastas conhecidas e arquivos. Também deixa uma mensagem pronta no WhatsApp (quem envia é você)."""

import json
import os
import re
import subprocess
import threading
import time
import unicodedata
from pathlib import Path
from urllib.parse import quote

_CACHE = {"quando": 0.0, "itens": []}
_CACHE_LOCK = threading.Lock()   # duas buscas ao mesmo tempo não disparam dois Get-StartApps
CACHE_S = 300.0
MAX_ARQUIVOS = 30000
IGNORAR = ("uninstall", "desinstalar", "remover", "readme", "leiame", "ajuda", "help", "manual")
SOBRAS = {"o", "a", "os", "as", "um", "uma", "meu", "minha", "jogo", "programa", "aplicativo", "app",
          "arquivo", "pasta", "de", "do", "da", "para", "pra", "mim", "ai", "por", "favor"}


def _chave(texto):
    sem = unicodedata.normalize("NFD", str(texto or "").lower())
    sem = "".join(c for c in sem if unicodedata.category(c) != "Mn")
    return " ".join(re.sub(r"[^a-z0-9]+", " ", sem).split())


def _iniciar(alvo):
    os.startfile(alvo)


def _desktops():
    casa = Path.home()
    pastas = [casa / "Desktop", casa / "OneDrive" / "Desktop", casa / "OneDrive" / "Área de Trabalho",
              Path(os.environ.get("PUBLIC", r"C:\Users\Public")) / "Desktop"]
    return [p for p in pastas if p.is_dir()]


def pastas_conhecidas():
    casa = Path.home()
    area = (_desktops() or [casa / "Desktop"])[0]
    return {"downloads": casa / "Downloads", "documentos": casa / "Documents", "imagens": casa / "Pictures",
            "fotos": casa / "Pictures", "musicas": casa / "Music", "videos": casa / "Videos",
            "area de trabalho": area, "desktop": area}


def _apps_do_iniciar():
    """Tudo o que o Menu Iniciar lista (inclui apps da Loja, como o WhatsApp, e jogos com atalho)."""
    try:
        saida = subprocess.run(
            ["powershell", "-NoProfile", "-Command", "Get-StartApps | ConvertTo-Json -Compress"],
            capture_output=True, timeout=15, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        dados = json.loads(saida.stdout.decode("utf-8", "replace") or "[]")
    except (OSError, ValueError, subprocess.SubprocessError):
        return []
    dados = [dados] if isinstance(dados, dict) else dados
    return [(str(d.get("Name", "")), "shell:AppsFolder\\" + str(d.get("AppID", ""))) for d in dados if d.get("AppID")]


def catalogo():
    """Lista (nome, alvo) de tudo que dá para abrir pelo nome; refeita a cada 5 minutos."""
    if _CACHE["itens"] and time.monotonic() - _CACHE["quando"] < CACHE_S:
        return _CACHE["itens"]
    with _CACHE_LOCK:
        agora = time.monotonic()
        if _CACHE["itens"] and agora - _CACHE["quando"] < CACHE_S:
            return _CACHE["itens"]
        itens = _montar_catalogo()
        _CACHE.update(quando=agora, itens=itens)
        return itens


def _montar_catalogo():
    itens = []
    for pasta in _desktops():                      # atalhos da Área de Trabalho primeiro: é onde ficam os jogos
        for arq in pasta.iterdir():
            if arq.suffix.lower() in (".lnk", ".url", ".exe"):
                itens.append((arq.stem, str(arq)))
    itens.extend(_apps_do_iniciar())
    return [(n, a) for n, a in itens if n and not any(p in _chave(n) for p in IGNORAR)]


def limpar_pedido(nome):
    palavras = [p for p in _chave(nome).split() if p not in SOBRAS]
    return " ".join(palavras)


def achar(nome):
    """(nome, alvo) do melhor programa/jogo para o pedido; None se nada parecido."""
    pedido = limpar_pedido(nome)
    if not pedido:
        return None
    melhor, nota_melhor = None, 0
    for rotulo, alvo in catalogo():
        chave = _chave(rotulo)
        if chave == pedido:
            nota = 100
        elif chave.startswith(pedido) or pedido.startswith(chave):
            nota = 70
        elif re.search(r"" + re.escape(pedido), chave):      # começo de palavra: "site" não é "website"
            nota = 50
        elif all(p in chave.split() for p in pedido.split()):
            nota = 40
        else:
            continue
        nota -= min(20, abs(len(chave) - len(pedido)) // 2)
        if nota > nota_melhor:
            melhor, nota_melhor = (rotulo, alvo), nota
    return melhor


PASTAS_WINDOWS = ("windows", "windowsapps")
# lista fechada: no PATH também há logoff.exe, que encerra a sessão só de ser aberto
EXES_WINDOWS = {"notepad", "calc", "mspaint", "explorer", "taskmgr", "control", "snippingtool"}


def _exe_do_windows(pedido):
    """Executável do próprio Windows para um pedido em inglês (notepad, calc, mspaint)."""
    import shutil
    if pedido not in EXES_WINDOWS:
        return None
    exe = shutil.which(pedido)
    if exe and Path(exe).suffix.lower() == ".exe"             and any(p in {pasta.casefold() for pasta in Path(exe).parts} for p in PASTAS_WINDOWS):
        return exe
    return None


def achar_arquivo(nome):
    """Primeiro arquivo ou pasta cujo nome contém o pedido, em Área de Trabalho, Documentos e Downloads."""
    pedido = limpar_pedido(nome)
    if len(pedido) < 3:
        return None
    casa = Path.home()
    vistos = 0
    for raiz in [*_desktops(), casa / "Documents", casa / "Downloads", casa / "Pictures", casa / "Videos"]:
        if not raiz.is_dir():
            continue
        base = len(raiz.parts)
        for atual, pastas, arquivos in os.walk(raiz):
            if len(Path(atual).parts) - base >= 3:
                pastas[:] = []
            pastas[:] = [p for p in pastas if not p.startswith((".", "$")) and p not in ("node_modules", "__pycache__")]
            for item in [*pastas, *arquivos]:
                vistos += 1
                if vistos > MAX_ARQUIVOS:
                    return None
                if pedido in _chave(Path(item).stem) or pedido == _chave(item):
                    return Path(atual) / item
    return None


def abrir(nome):
    """Abre programa, jogo, pasta ou arquivo pelo nome. Devolve a frase para o Núcleo dizer."""
    pedido = limpar_pedido(nome)
    if not pedido:
        return "Diga o que eu devo abrir."
    try:
        pasta = pastas_conhecidas().get(pedido)
        if pasta is not None and pasta.is_dir():
            _iniciar(str(pasta))
            return f"Abri a pasta {pasta.name}."
        if not _chave(nome).startswith(("arquivo", "o arquivo", "pasta", "a pasta")):
            item = achar(nome)
            if item:
                _iniciar(item[1])
                return f"Abrindo {item[0]}."
            exe = _exe_do_windows(pedido)
            if exe:
                _iniciar(exe)
                return f"Abrindo {pedido}."
        caminho = achar_arquivo(nome)
        if caminho is not None:
            _iniciar(str(caminho))
            return f"Abri {caminho.name}."
    except OSError:
        return f"Achei {pedido}, mas o Windows não deixou abrir."
    return f"Não achei nada chamado {pedido} no seu PC."


VERBOS_ZAP = {"manda", "mande", "mandar", "envia", "envie", "enviar", "escreve", "escreva", "fala", "diz", "avisa"}
RE_MSG = re.compile(r"(?:dizendo|falando|escrito|escrevendo|avisando|que)\s*(?:que\s+)?:?\s*(.+)$|:\s*(.+)$", re.I)
RE_CONTATO = re.compile(r"\b(?:para|pra|pro)\s+(?:o\s+|a\s+)?(.+?)(?:\s+(?:no|pelo)\s+(?:whats\w*|zap\w*)|\s+(?:dizendo|falando|escrito|escrevendo|avisando|que)\b|:|$)", re.I)


OUTROS_APPS = {"email", "gmail", "sms", "discord", "telegram", "instagram", "facebook", "twitter", "carta", "arquivo"}
RE_MSG_A_MENSAGEM = re.compile(r"\b(?:a\s+mensagem|o\s+texto|o\s+recado)\s*:?\s*(.+)$", re.I)
RE_AVISA = re.compile(r"\b(?:avisa|avise)\s+(?:o\s+|a\s+|para\s+|pro\s+|pra\s+)?(.+?)\s+que\s+(.+)$", re.I)
RE_VERBO_CONTEUDO = re.compile(
    r"^\s*(?:manda|mande|mandar|envia|envie|enviar|escreve|escreva|fala|fale|diz|diga)\s+(.+?)\s+(?:para|pra|pro)\s+", re.I)
FILLERS_ZAP = {"um", "uma", "mensagem", "msg", "zap", "whatsapp", "wpp", "recado", "texto", "no", "pelo", "pra", "a", "o"}


def pedido_whatsapp(comando):
    """"manda mensagem no whatsapp para a Ana dizendo oi" -> {"contato": "Ana", "mensagem": "oi"}; None se não é.

    Sem a palavra whatsapp/zap também vale (é o único app de mensagens suportado), desde que haja contato e texto.
    """
    palavras = _chave(comando).split()
    menciona = any(p.startswith(("whats", "zap", "wpp")) for p in palavras)
    if not set(palavras) & (VERBOS_ZAP | {"avise", "fale", "diga"}):
        return None
    if not menciona and set(palavras) & OUTROS_APPS:
        return None
    msg = RE_MSG.search(comando)
    contato = RE_CONTATO.search(comando)
    nome = (contato.group(1).strip(" .,") if contato else "")
    if _chave(nome).startswith(("whats", "zap")):
        nome = ""
    texto = ((msg.group(1) or msg.group(2)) if msg else "").strip()
    if not texto:
        achada = RE_MSG_A_MENSAGEM.search(comando)
        texto = achada.group(1).strip() if achada else ""
        if achada and contato and achada.start() < contato.end():
            texto = ""
    if not texto and contato:
        conteudo = RE_VERBO_CONTEUDO.search(comando)
        if conteudo:
            sobra = [p for p in conteudo.group(1).split() if _chave(p) not in FILLERS_ZAP]
            texto = " ".join(sobra)
    if not menciona:
        avisa = RE_AVISA.search(comando)
        if avisa and not nome:
            nome, texto = avisa.group(1).strip(" .,"), avisa.group(2).strip()
        saudacao = _chave(texto) in {"oi", "ola", "bom dia", "boa tarde", "boa noite", "salve", "eai", "e ai"}
        pista = bool(set(palavras) & {"mensagem", "mensagens", "msg", "recado"}) or bool(msg) or saudacao
        if not (nome and texto and pista):
            return None
    elif not (set(palavras) & VERBOS_ZAP):
        return None
    return {"contato": nome, "mensagem": texto}


def whatsapp(mensagem="", contato=""):
    """Abre o WhatsApp com a mensagem já escrita. Não envia: você escolhe a conversa e aperta Enter."""
    sufixo = "?text=" + quote(mensagem) if mensagem else ""
    for alvo in ("whatsapp://send" + sufixo, "https://web.whatsapp.com/send" + sufixo):
        try:
            _iniciar(alvo)
            break
        except OSError:
            continue
    else:
        return "Não consegui abrir o WhatsApp."
    if not mensagem:
        return "Abri o WhatsApp."
    quem = f"a conversa com {contato}" if contato else "a conversa"
    return f"Abri o WhatsApp com a mensagem pronta. Escolha {quem} e aperte Enter para enviar."
