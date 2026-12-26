"""Canal Telegram: o Núcleo recebe e responde mensagens pelo bot (Bot API, long polling).

Sem dependência nova: `requests` já é do projeto. Texto entra como turno normal da mente;
voice notes (OGG/Opus) são decodificadas para 16 kHz e transcritas pelo STT local — a
resposta volta como áudio quando a pergunta veio em áudio.

O token e os chats autorizados ficam nas permissões (Hub), nunca no código.
"""

import threading

import requests

API = "https://api.telegram.org/bot{token}/{metodo}"
ARQUIVO = "https://api.telegram.org/file/bot{token}/{caminho}"
LIMITE = 4096                      # máximo por sendMessage do Telegram
POLL_TIMEOUT_S = 25                # long polling: o servidor segura até 25 s
ESPERA_ERRO_S = 5.0                # pausa entre falhas de rede consecutivas
TAXA_STT = 16_000                  # o Parakeet local ouve 16 kHz mono float32


def _para_amostras(ogg_bytes):
    """OGG/Opus → float32 mono a 16 kHz para o `ouvir.transcrever`. None se não decodifica."""
    import io
    import numpy as np
    import soundfile as sf
    try:
        dados, taxa = sf.read(io.BytesIO(ogg_bytes), dtype="float32", always_2d=True)
    except Exception:
        return None
    mono = dados.mean(axis=1)
    if taxa != TAXA_STT and len(mono):
        idx = np.linspace(0, len(mono) - 1, int(len(mono) * TAXA_STT / taxa))
        mono = np.interp(idx, np.arange(len(mono)), mono).astype(np.float32)
    return np.asarray(mono, dtype=np.float32)


def _para_ogg(wav_bytes):
    """WAV (qualquer taxa) → OGG/Opus para sendVoice. None se a lib não souber Opus."""
    import io
    import numpy as np
    import soundfile as sf
    try:
        dados, taxa = sf.read(io.BytesIO(wav_bytes), dtype="float32")
        if getattr(dados, "ndim", 1) > 1:
            dados = dados.mean(axis=1)
        buf = io.BytesIO()
        sf.write(buf, np.asarray(dados, dtype=np.float32), int(taxa), format="OGG", subtype="OPUS")
        return buf.getvalue()
    except Exception:
        return None


class TelegramCanal:
    """Long polling do bot numa thread; mensagens autorizadas vão para `ao_mensagem`.

    `ao_mensagem(canal, remetente, alvo, texto, quer_voz)`: `alvo` é o chat id para
    responder; `quer_voz` marca que a pergunta chegou em áudio (responder em voz).
    """

    def __init__(self, token, chats="", ao_mensagem=None, ao_erro=None, _sessao=None,
                 _transcrever="padrao"):
        self._token = str(token or "").strip()
        self._chats = {c.strip() for c in str(chats or "").split(",") if c.strip()}
        self._ao_mensagem = ao_mensagem or (lambda *a: None)
        self._ao_erro = ao_erro or (lambda msg: None)
        self._sessao = _sessao or requests.Session()
        self._transcrever = _transcrever if _transcrever != "padrao" else self._transcrever_local
        self._baixar_voz = self._baixar_voz_http
        self._para_amostras = _para_amostras
        self._parar = threading.Event()
        self._thread = None

    # -- ciclo de vida ---------------------------------------------------------

    def iniciar(self):
        if self._thread or not self._token:
            return
        self._parar.clear()
        self._thread = threading.Thread(target=self._loop, daemon=True, name="canal-telegram")
        self._thread.start()

    def parar(self):
        self._parar.set()      # sem join: o long poll segura até 35 s e travaria a interface
        self._thread = None

    # -- API -------------------------------------------------------------------

    def _url(self, metodo):
        return API.format(token=self._token, metodo=metodo)

    def _uma_rodada(self, offset):
        """Um getUpdates longo; devolve o próximo offset. Erros de rede mantêm o offset."""
        try:
            resp = self._sessao.get(self._url("getUpdates"),
                                    params={"offset": offset, "timeout": POLL_TIMEOUT_S},
                                    timeout=POLL_TIMEOUT_S + 10)
            dados = resp.json() if resp.status_code == 200 else None
        except Exception:
            dados = None
        if not isinstance(dados, dict):
            self._parar.wait(ESPERA_ERRO_S)     # sem rede ou token ruim: não martela a API
            return offset
        if self._parar.is_set():
            return offset
        for upd in dados.get("result", []):
            offset = max(offset, int(upd.get("update_id", 0)) + 1)
            self._processar(upd.get("message") or {})
        return offset

    def _loop(self):
        offset = 0
        while not self._parar.is_set():
            try:
                offset = self._uma_rodada(offset)
            except Exception as erro:
                self._ao_erro(f"Telegram: {type(erro).__name__}")
                self._parar.wait(ESPERA_ERRO_S)

    def _permitido(self, chat_id):
        return str(chat_id) in self._chats

    def _processar(self, msg):
        chat = msg.get("chat") or {}
        chat_id = str(chat.get("id", ""))
        if not chat_id:
            return
        if not self._permitido(chat_id):
            if not self._chats:      # sem lista ninguém comanda o PC; o dono descobre o próprio id aqui
                self.enviar(chat_id, f"Ainda não obedeço este chat. Para autorizar, cole o ID {chat_id} "
                                     "no Hub → Canais → Chats autorizados.")
            return
        remetente = str((msg.get("from") or {}).get("first_name")
                        or (msg.get("from") or {}).get("username") or chat_id)[:60]
        texto = str(msg.get("text") or "").strip()
        if texto:
            self._ao_mensagem("telegram", remetente, chat_id, texto[:800], False)
            return
        voz = msg.get("voice") or msg.get("audio")
        if not voz:
            return
        if self._transcrever is None:
            self.enviar(chat_id, "Recebi seu áudio, mas ainda não consigo ouvir — manda em texto?")
            return
        try:
            audio = self._baixar_voz(str(voz.get("file_id", "")))
            amostras = self._para_amostras(audio) if audio else None
            texto_voz = self._transcrever(amostras) if amostras is not None else ""
        except Exception:
            texto_voz = ""
        if texto_voz:
            self._ao_mensagem("telegram", remetente, chat_id, texto_voz[:800], True)
        else:
            self.enviar(chat_id, "Não consegui entender o áudio. Pode repetir em texto?")

    # -- envio -----------------------------------------------------------------

    def enviar(self, alvo, texto):
        """sendMessage com quebra em blocos de 4096; Markdown cai para texto puro se recusado."""
        if not self._token or not str(texto or "").strip():
            return False
        restante = str(texto)
        try:
            while restante:
                pedaco, restante = restante[:LIMITE], restante[LIMITE:]
                payload = {"chat_id": str(alvo), "text": pedaco}
                resp = self._sessao.post(self._url("sendMessage"), json=payload, timeout=15)
                if resp.status_code >= 300 and "can't parse entities" in getattr(resp, "text", "").lower():
                    resp = self._sessao.post(self._url("sendMessage"), json=payload, timeout=15)
                if resp.status_code >= 300:
                    return False
            return True
        except Exception:
            return False

    def enviar_voz(self, alvo, wav_bytes):
        """Voz de resposta: sendVoice com Opus; se a lib não encoda, sendAudio com o WAV."""
        if not self._token or not wav_bytes:
            return False
        ogg = _para_ogg(wav_bytes)
        try:
            if ogg:
                resp = self._sessao.post(self._url("sendVoice"), data={"chat_id": str(alvo)},
                                         files={"voice": ("voz.ogg", ogg, "audio/ogg")}, timeout=30)
                if resp.status_code < 300:
                    return True
            resp = self._sessao.post(self._url("sendAudio"), data={"chat_id": str(alvo)},
                                     files={"audio": ("voz.wav", wav_bytes, "audio/wav")}, timeout=30)
            return resp.status_code < 300
        except Exception:
            return False

    # -- voz recebida ----------------------------------------------------------

    def _baixar_voz_http(self, file_id):
        """file_id do Telegram → bytes do áudio (getFile + download)."""
        resp = self._sessao.get(self._url("getFile"), params={"file_id": file_id}, timeout=15)
        caminho = (resp.json().get("result") or {}).get("file_path", "")
        if not caminho:
            return b""
        dados = self._sessao.get(ARQUIVO.format(token=self._token, caminho=caminho), timeout=30)
        return dados.content if dados.status_code == 200 else b""

    def _transcrever_local(self, amostras):
        from . import ouvir
        return ouvir.transcrever(amostras)


def canal_das_perms(perms, ao_mensagem, ao_erro=None):
    """Monta o canal a partir das permissões; None se desligado ou sem token."""
    if not perms.get("telegram_ativo"):
        return None
    token = str(perms.get("telegram_token") or "").strip()
    if not token:
        return None
    return TelegramCanal(token, chats=str(perms.get("telegram_chats") or ""),
                         ao_mensagem=ao_mensagem, ao_erro=ao_erro)


__all__ = ["TelegramCanal", "canal_das_perms"]
