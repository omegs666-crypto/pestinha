"""Canal WhatsApp (receber e responder) via protocolo Baileys.

Um subprocesso Node.js (`baileys_bridge/`, vendored do OpenUltron com ajuste de QR em
ASCII) fala o protocolo WhatsApp Web; este módulo troca eventos JSON por stdin/stdout.

Primeiro uso: `npm install` + `npm run build` dentro da pasta de runtime (memory/),
uma única vez — precisa de Node.js 22+ no PATH. Sem Node, o canal fica desligado e o
resto do app segue normal.
"""

import json
import os
import shutil
import subprocess
import threading
from pathlib import Path

PONTE_FONTE = Path(__file__).resolve().parent / "baileys_bridge"
TIMEOUT_JOIN_S = 5
SEM_JANELA = getattr(subprocess, "CREATE_NO_WINDOW", 0)


class WhatsAppCanal:
    """Subprocesso `node dist/bridge.js --auth-dir <pasta>` com protocolo JSON por linha.

    `ao_mensagem(canal, remetente, alvo, texto, quer_voz)` recebe cada mensagem que
    chega; `ao_qr(dados, ascii)` dispara quando é preciso parear (o ASCII vai pro chat);
    `ao_status("connected"/"disconnected")` acompanha a sessão.
    """

    def __init__(self, pasta, chats="", ao_mensagem=None, ao_qr=None, ao_status=None,
                 ao_erro=None, _spawn=None):
        self._pasta = Path(pasta)
        self._chats = {c.strip() for c in str(chats or "").split(",") if c.strip()}
        self._meu_jid = ""
        self._ao_mensagem = ao_mensagem or (lambda *a: None)
        self._ao_qr = ao_qr or (lambda *a: None)
        self._ao_status = ao_status or (lambda *a: None)
        self._ao_erro = ao_erro or (lambda m: None)
        self._spawn = _spawn or subprocess.Popen
        self._processo = None
        self._parar = threading.Event()
        self._leitor = None
        self._status = "disconnected"

    # -- ciclo de vida ---------------------------------------------------------

    def iniciar(self):
        if self._processo is not None or (self._leitor is not None and self._leitor.is_alive()):
            return
        self._parar.clear()
        # npm install/build leva minutos na primeira vez: nunca na thread da interface
        self._leitor = threading.Thread(target=self._subir, daemon=True, name="canal-whatsapp")
        self._leitor.start()

    def _subir(self):
        try:
            ponte_js = self._preparar_bridge()
            if self._parar.is_set():
                return
            self._processo = self._spawn(
                ["node", str(ponte_js), "--auth-dir", str(self._pasta / "auth")],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                text=True, encoding="utf-8", errors="replace", bufsize=1, creationflags=SEM_JANELA)
        except RuntimeError as erro:
            return self._ao_erro(str(erro))
        except Exception as erro:
            return self._ao_erro(f"WhatsApp: {type(erro).__name__}")
        self._ler()

    def parar(self):
        self._parar.set()
        if self._processo is not None and self._processo.stdin:
            try:
                self._processo.stdin.write(json.dumps({"type": "disconnect"}) + "\n")
                self._processo.stdin.flush()
            except Exception:
                pass
            try:
                self._processo.terminate()
                self._processo.wait(timeout=TIMEOUT_JOIN_S)
            except Exception:
                pass
        self._processo = None
        self._status = "disconnected"

    def status(self):
        return self._status

    # -- bridge -----------------------------------------------------------------

    def _preparar_bridge(self):
        """Copia a ponte vendored para a pasta de runtime e instala/compila uma vez."""
        if shutil.which("node") is None:
            raise RuntimeError("WhatsApp precisa de Node.js 22+ no PATH.")
        pasta = self._pasta
        pasta.mkdir(parents=True, exist_ok=True)
        for nome in ("package.json", "package-lock.json", "tsconfig.json"):
            origem, destino = PONTE_FONTE / nome, pasta / nome
            if not destino.exists() or destino.stat().st_mtime < origem.stat().st_mtime:
                shutil.copy2(origem, destino)
        src_dst = pasta / "src"
        if (PONTE_FONTE / "src").exists():
            if src_dst.exists():
                shutil.rmtree(src_dst)
            shutil.copytree(PONTE_FONTE / "src", src_dst)
        compilado = pasta / "dist" / "bridge.js"
        fontes = [*PONTE_FONTE.glob("src/*.ts"), PONTE_FONTE / "package.json"]
        velho = not compilado.exists() or compilado.stat().st_mtime < max(f.stat().st_mtime for f in fontes)
        if velho or not (pasta / "node_modules").exists():
            npm = shutil.which("npm.cmd" if os.name == "nt" else "npm") or "npm"
            subprocess.run([npm, "install"], cwd=str(pasta), check=True, capture_output=True, creationflags=SEM_JANELA)
            subprocess.run([npm, "run", "build"], cwd=str(pasta), check=True, capture_output=True, creationflags=SEM_JANELA)
        ponte_js = pasta / "dist" / "bridge.js"
        if not ponte_js.exists():
            raise RuntimeError("A ponte do WhatsApp não compilou (dist/bridge.js ausente).")
        return ponte_js

    # -- protocolo --------------------------------------------------------------

    def _ler(self):
        proc = self._processo
        if proc is None or proc.stdout is None:
            return
        try:
            for linha in proc.stdout:
                if self._parar.is_set():
                    return
                linha = linha.strip()
                if not linha:
                    continue
                try:
                    self._tratar_evento(json.loads(linha))
                except ValueError:
                    continue
        except Exception:
            if not self._parar.is_set():
                self._status = "disconnected"
                self._ao_status("disconnected")

    def _permitido(self, jid, self_chat):
        """Quem pode dar comandos: o chat "Você" sempre; a lista só amplia."""
        if self_chat:
            return True
        numero = str(jid).split("@")[0]
        return bool(self._chats) and (str(jid) in self._chats or numero in self._chats)

    def _tratar_evento(self, evento):
        tipo = evento.get("type", "")
        if tipo == "status":
            self._status = str(evento.get("status", "disconnected"))
            self._ao_status(self._status)
        elif tipo == "me":
            self._meu_jid = str(evento.get("jid", ""))
        elif tipo == "qr":
            self._ao_qr(str(evento.get("data", "")), str(evento.get("ascii", "")))
        elif tipo == "message":
            jid = str(evento.get("jid", ""))
            texto = str(evento.get("text", "")).strip()
            self_chat = bool(evento.get("self")) or (self._meu_jid and jid == self._meu_jid)
            if not jid or not texto or not self._permitido(jid, self_chat):
                return
            remetente = "Você" if self_chat else str(evento.get("sender", "")).split("@")[0] or jid
            self._ao_mensagem("whatsapp", remetente[:60], jid, texto[:800], False)
        elif tipo == "error":
            self._ao_erro(f"WhatsApp: {evento.get('message', 'erro')[:200]}")

    def enviar(self, jid, texto):
        if self._processo is None or self._processo.stdin is None or not str(texto or "").strip():
            return False
        try:
            self._processo.stdin.write(
                json.dumps({"type": "send", "jid": str(jid), "text": str(texto)},
                           ensure_ascii=False) + "\n")
            self._processo.stdin.flush()
            return True
        except Exception:
            return False


def canal_das_perms(perms, pasta, ao_mensagem, ao_qr=None, ao_status=None, ao_erro=None):
    """Monta o canal se a perm `whatsapp_canal` estiver ligada; senão None."""
    if not perms.get("whatsapp_canal"):
        return None
    return WhatsAppCanal(pasta, chats=str(perms.get("whatsapp_chats") or ""),
                         ao_mensagem=ao_mensagem, ao_qr=ao_qr,
                         ao_status=ao_status, ao_erro=ao_erro)


__all__ = ["WhatsAppCanal", "canal_das_perms"]
