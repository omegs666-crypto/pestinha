"""Cliente do Devin CLI (agente da Cognition): o Núcleo usa quando o provedor é "devin".

Caminho principal (ACP): `devin acp` num subprocesso, JSON-RPC por stdio —
initialize -> session/new -> session/prompt; a resposta chega em notifications
`session/update` (streaming de texto) e o turno fecha quando o response do
session/prompt volta. Pedidos de permissão do agente chegam como requests
`session/request_permission` e são respondidos pela UI do chat.

Fallback simples: `devin -p "texto"` one-shot, sem streaming, quando o ACP não sobe.

O executável não fica no PATH: vive dentro do Devin Desktop em
%LOCALAPPDATA%\\Programs\\Devin\\resources\\app\\extensions\\windsurf\\devin\\bin\\devin.exe.
Configurável em perms: devin_caminho (exe), devin_modelo (--model), devin_modo
(modo da sessão ACP: accept-edits/smart/ask/plan/bypass; default accept-edits).
"""

import json
import os
import queue
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from urllib.parse import unquote, urlparse

_PROTOCOLO = 1
# console oculto, herdado pelos programas que o Devin abre: sem janela de cmd a cada sessão
_SEM_JANELA = getattr(subprocess, "CREATE_NO_WINDOW", 0)
_OCIOSO_MAX_S = 300          # segundos sem nenhuma linha do processo -> desiste do turno
_INICIO_MAX_S = 60           # tempo para initialize + session/new
_PROMPT_MAX_S = 1800         # teto absoluto de um turno


def caminho_devin(perms=None):
    """Localiza o devin.exe: perms["devin_caminho"] > PATH > instalação conhecida do Devin Desktop."""
    salvo = str((perms or {}).get("devin_caminho") or "").strip()
    if salvo and os.path.isfile(salvo):
        return salvo
    no_path = shutil.which("devin") or shutil.which("devin.exe")
    if no_path:
        return no_path
    local = os.environ.get("LOCALAPPDATA", "")
    if local:
        conhecido = os.path.join(local, "Programs", "Devin", "resources", "app",
                                 "extensions", "windsurf", "devin", "bin", "devin.exe")
        if os.path.isfile(conhecido):
            return conhecido
    return salvo or None


def disponivel(perms=None):
    return caminho_devin(perms) is not None


def pastas_recentes(limite=8, base=None):
    """Pastas abertas no Devin Desktop (ou no Windsurf, cuja pasta de dados ele herda), da mais recente."""
    base = Path(base or os.environ.get("APPDATA") or Path.home())
    arquivos = [a for app in ("Devin", "Windsurf")
                for a in (base / app / "User" / "workspaceStorage").glob("*/workspace.json")]
    achadas = []
    for arq in sorted(arquivos, key=lambda a: a.stat().st_mtime, reverse=True):
        try:
            caminho = unquote(urlparse(json.loads(arq.read_text(encoding="utf-8"))["folder"]).path)
        except (OSError, ValueError, KeyError, TypeError):
            continue
        if os.name == "nt":
            caminho = caminho.lstrip("/")
        pasta = os.path.normpath(caminho)
        if os.path.isdir(pasta) and pasta.lower() not in (p.lower() for p in achadas):
            achadas.append(pasta)
        if len(achadas) >= limite:
            break
    return achadas


def subpastas(pasta, limite=25):
    """Subpastas diretas de um projeto, sem as ocultas e as de dependências."""
    try:
        nomes = sorted(e.name for e in os.scandir(pasta) if e.is_dir()
                       and not e.name.startswith((".", "__")) and e.name not in ("node_modules", "venv"))
    except OSError:
        return []
    return [os.path.join(pasta, n) for n in nomes[:limite]]


def blocos_prompt(texto, imagens=()):
    """Conteúdo do turno no formato ACP: o texto e as fotos do chat (base64 de JPEG)."""
    return [{"type": "text", "text": texto}] + [
        {"type": "image", "mimeType": "image/jpeg", "data": i} for i in imagens]


class DevinACP:
    """Um processo `devin acp` + uma sessão. Tudo por callback (chamados de threads internas)."""

    def __init__(self, perms=None, cwd=None, ao_token=None, ao_pensamento=None,
                 ao_fim=None, ao_erro=None, ao_permissao=None, ao_config=None,
                 ao_ferramenta=None, log=None, argv_test=None):
        self.perms = perms or {}
        self.cwd = cwd or os.getcwd()
        self.ao_token = ao_token or (lambda t: None)
        self.ao_pensamento = ao_pensamento or (lambda t: None)
        self.ao_fim = ao_fim or (lambda stop: None)
        self.ao_erro = ao_erro or (lambda msg: None)
        self.ao_permissao = ao_permissao      # (descricao, options, responder) ou None
        self.ao_config = ao_config            # (snapshot) ou None — modo/modelo da sessão mudou
        self.ao_ferramenta = ao_ferramenta    # (update dict) tool_call/tool_call_update/plan
        self.log = log or (lambda m: None)
        self._argv_test = argv_test           # gancho de teste: argv completo em vez de [exe, "acp"]
        self._proc = None
        self._sessao = None
        self._inicializado = False
        self.opcoes = {}                      # configId -> {currentValue, options:[{value,name}]}
        self._lock_w = threading.Lock()
        self._lock_sessao = threading.RLock()   # opções e prompt podem pedir a sessão ao mesmo tempo
        self._turno = 0
        self._rid = 0
        self._pendentes = {}                  # id -> queue.Queue da resposta
        self._permissoes = {}                 # id do request -> dados para a UI responder
        self._cancelado = False
        self._ultima_atividade = 0.0
        self._erro_notificado = False

    # ---------- processo ----------

    def _spawn(self):
        exe = caminho_devin(self.perms)
        argv = self._argv_test or ([exe, "acp"] if exe else None)
        if not argv:
            raise RuntimeError("devin.exe não encontrado neste PC")
        modelo = str(self.perms.get("devin_modelo") or "").strip()
        if modelo and not self._argv_test:
            argv = argv + ["--model", modelo]
        stderr = open(os.path.join(tempfile.gettempdir(), "pestinha-devin-acp.log"), "ab")
        self._proc = subprocess.Popen(argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                      stderr=stderr, cwd=self.cwd, creationflags=_SEM_JANELA)
        self._sessao = None
        self._inicializado = False
        self._cancelado = False
        self._erro_notificado = False
        threading.Thread(target=self._ler, daemon=True).start()
        self.log("[devin] acp spawnado")

    def _ler(self):
        for linha in self._proc.stdout:
            self._ultima_atividade = time.monotonic()
            try:
                d = json.loads(linha.decode("utf-8", "replace"))
            except ValueError:
                continue
            self._despachar(d)
        # stdout fechou: processo morreu
        self._sessao = None
        for q in list(self._pendentes.values()):
            q.put(None)
        if not self._cancelado and not self._erro_notificado:
            self._erro_notificado = True
            self.ao_erro("O processo do Devin encerrou.")

    def _despachar(self, d):
        metodo = d.get("method")
        if metodo is None:
            q = self._pendentes.pop(d.get("id"), None)
            if q is not None:
                q.put(d)
            return
        if metodo == "session/update":
            self._update(d.get("params", {}).get("update", {}))
        elif metodo == "session/request_permission":
            self._pedir_permissao(d)
        elif d.get("id") is not None:
            # agente pedindo algo que não implementamos (fs, terminal): responde erro e segue
            self._escrever({"jsonrpc": "2.0", "id": d["id"],
                            "error": {"code": -32601, "message": "not implemented"}})

    def _update(self, u):
        tipo = u.get("sessionUpdate")
        if tipo == "agent_message_chunk":
            texto = (u.get("content") or {}).get("text", "")
            if texto and not self._cancelado:
                self.ao_token(texto)
        elif tipo == "agent_thought_chunk":
            texto = (u.get("content") or {}).get("text", "")
            if texto:
                self.ao_pensamento(texto)
        elif tipo in ("tool_call", "tool_call_update", "plan"):
            if self.ao_ferramenta:
                self.ao_ferramenta(u)
        elif tipo == "config_option_update":
            self._guardar_opcoes(u.get("configOptions") or [])
        elif tipo == "current_mode_update":
            modo = self.opcoes.get("mode")
            if modo is not None:
                modo["currentValue"] = u.get("currentModeId")
                self._emitir_config()

    def _guardar_opcoes(self, lista):
        """Guarda configOptions (mode/model/...) que a sessão anuncia; avisa a UI."""
        for o in lista:
            if isinstance(o, dict) and o.get("id"):
                self.opcoes[o["id"]] = o
        self._emitir_config()

    def _emitir_config(self):
        if self.ao_config:
            self.ao_config({"sessionId": self._sessao, "cwd": self.cwd,
                            "opcoes": self.opcoes})

    def _pedir_permissao(self, d):
        params = d.get("params", {})
        opcoes = params.get("options") or []
        chamada = params.get("toolCall") or {}
        titulo = (chamada.get("title") or chamada.get("kind") or "ação").strip()
        locais = [str(l.get("path") or l.get("name") or "") for l in (chamada.get("locations") or [])]
        desc = titulo + (": " + ", ".join(x for x in locais if x) if locais else "")

        def responder(option_id):
            outcome = {"outcome": "cancelled"} if option_id is None else \
                      {"outcome": "selected", "optionId": option_id}
            self._escrever({"jsonrpc": "2.0", "id": d["id"], "result": {"outcome": outcome}})
            self._permissoes.pop(d["id"], None)

        if self.ao_permissao is None:
            responder(None)                      # sem UI ligada: recusa por segurança
            return
        self._permissoes[d["id"]] = responder
        self.ao_permissao(desc, opcoes, responder)

    def _escrever(self, obj):
        with self._lock_w:
            self._proc.stdin.write((json.dumps(obj) + "\n").encode("utf-8"))
            self._proc.stdin.flush()

    def _pedir(self, metodo, params, timeout):
        self._rid += 1
        rid = self._rid
        q = queue.Queue()
        self._pendentes[rid] = q
        self._escrever({"jsonrpc": "2.0", "id": rid, "method": metodo, "params": params})
        try:
            resp = q.get(timeout=timeout)
        except queue.Empty:
            self._pendentes.pop(rid, None)
            raise TimeoutError(f"{metodo} sem resposta em {timeout}s")
        if resp is None:
            raise RuntimeError("processo do Devin morreu")
        if "error" in resp:
            raise RuntimeError(str(resp["error"].get("message") or resp["error"])[:300])
        return resp.get("result") or {}

    # ---------- API ----------

    def garantir(self):
        """Sobe o processo e abre a sessão se necessário. Roda de uma thread de trabalho."""
        with self._lock_sessao:
            self._garantir()

    def preparar(self):
        """Abre a sessão em segundo plano: modo e modelo aparecem antes da primeira mensagem."""
        def trabalhar():
            try:
                self.garantir()
            except Exception as exc:
                if not self._cancelado:
                    self.ao_erro(f"Não consegui abrir a sessão do Devin: {exc}")
        threading.Thread(target=trabalhar, daemon=True).start()

    def _garantir(self):
        if self._proc is None or self._proc.poll() is not None:
            self._spawn()
        if not self._inicializado:
            self._pedir("initialize", {
                "protocolVersion": _PROTOCOLO,
                "clientCapabilities": {"fs": {"readTextFile": False, "writeTextFile": False},
                                       "terminal": False},
                "clientInfo": {"name": "pestinha", "version": "1.0"}}, _INICIO_MAX_S)
            self._inicializado = True
        if self._sessao:
            return
        r = self._pedir("session/new", {"cwd": self.cwd, "mcpServers": []}, _INICIO_MAX_S)
        self._sessao = r.get("sessionId")
        if not self._sessao:
            raise RuntimeError("session/new não devolveu sessionId")
        self._guardar_opcoes(r.get("configOptions") or [])
        modo = str(self.perms.get("devin_modo") or "").strip()
        if modo:
            self._aplicar_opcao("mode", modo)

    def definir_opcao(self, config_id, valor):
        """Troca modo (Code/Ask/Plan/...) ou modelo ao vivo, na mesma sessão."""
        def trabalhar():
            try:
                self.garantir()
                self._aplicar_opcao(config_id, valor)
            except Exception as exc:
                if not self._cancelado:
                    self.ao_erro(f"Não consegui trocar {config_id} no Devin: {exc}")
        threading.Thread(target=trabalhar, daemon=True).start()

    def _aplicar_opcao(self, config_id, valor):
        if config_id == "mode":
            self._pedir("session/set_mode", {"sessionId": self._sessao, "modeId": valor}, 30)
            r = {}
        else:
            r = self._pedir("session/set_config_option",
                            {"sessionId": self._sessao, "configId": config_id, "value": valor}, 30)
        if r.get("configOptions"):
            self._guardar_opcoes(r["configOptions"])
        elif config_id in self.opcoes:       # aceito sem eco: a barra mostra o valor novo mesmo assim
            self.opcoes[config_id]["currentValue"] = valor
            self._emitir_config()

    @property
    def sessao_id(self):
        return self._sessao

    def abrir_no_devin(self):
        """Abre a mesma sessão num terminal novo (`devin -r`), na pasta da sessão."""
        exe = caminho_devin(self.perms)
        if not exe or not self._sessao:
            return False
        subprocess.Popen([exe, "-r", self._sessao], cwd=self.cwd,
                         creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0))
        return True

    def abrir_ide(self):
        """Abre o Devin Desktop: a sessão desta conversa aparece na lista do diretório."""
        local = os.environ.get("LOCALAPPDATA", "")
        ide = os.path.join(local, "Programs", "Devin", "Devin.exe") if local else ""
        if ide and os.path.isfile(ide):
            os.startfile(ide)
            return True
        return False

    def perguntar(self, texto, imagens=()):
        """Dispara um turno numa thread de trabalho; chunks saem por ao_token."""
        self._turno += 1
        turno = self._turno

        def trabalhar():
            self._cancelado = False
            try:
                self.garantir()
                self._ultima_atividade = time.monotonic()
                self._pedir("session/prompt", {"sessionId": self._sessao,
                                               "prompt": blocos_prompt(texto, imagens)}, _PROMPT_MAX_S)
                if turno == self._turno and not self._cancelado:   # turno parado já foi encerrado na UI
                    self.ao_fim("end_turn")
            except (TimeoutError, RuntimeError) as exc:
                if not self._cancelado:
                    self.ao_erro(str(exc) if "devin" in str(exc).lower() or "processo" in str(exc)
                                 else "O Devin não respondeu a tempo. Tente de novo.")
                    self.ao_fim("error")
            except Exception as exc:
                if not self._cancelado:
                    self.ao_erro(f"Falha no Devin: {type(exc).__name__}")
                    self.ao_fim("error")
        threading.Thread(target=trabalhar, daemon=True).start()

    def cancelar(self):
        """Cancela o turno em curso (botão parar do chat)."""
        self._cancelado = True
        if self._proc and self._proc.poll() is None and self._sessao:
            try:
                with self._lock_w:
                    self._proc.stdin.write((json.dumps({
                        "jsonrpc": "2.0", "method": "session/cancel",
                        "params": {"sessionId": self._sessao}}) + "\n").encode())
                    self._proc.stdin.flush()
            except (BrokenPipeError, OSError):
                pass
        for responder in list(self._permissoes.values()):
            responder(None)

    def fechar(self):
        self._cancelado = True
        proc, self._proc = self._proc, None
        if proc:
            try:
                proc.terminate()
                proc.wait(5)
            except Exception:
                try:
                    proc.kill()
                except Exception:
                    pass


def perguntar_simples(texto, perms=None, timeout=600):
    """Fallback K2: `devin -p` one-shot. Devolve (texto, erro)."""
    exe = caminho_devin(perms)
    if not exe:
        return "", "devin.exe não encontrado neste PC."
    argv = [exe, "-p", texto, "--permission-mode", "accept-edits"]
    modelo = str((perms or {}).get("devin_modelo") or "").strip()
    if modelo:
        argv += ["--model", modelo]
    try:
        r = subprocess.run(argv, capture_output=True, timeout=timeout, creationflags=_SEM_JANELA,
                           cwd=os.path.expanduser("~"))
    except subprocess.TimeoutExpired:
        return "", "O Devin (-p) não respondeu a tempo."
    saida = (r.stdout or b"").decode("utf-8", "replace").strip()
    if not saida:
        saida = (r.stderr or b"").decode("utf-8", "replace").strip()[:400]
    return saida, "" if saida else "O Devin devolveu uma resposta vazia."
