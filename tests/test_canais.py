"""Canais remotos (Telegram/WhatsApp): mensagens que chegam de fora viram turnos do Núcleo."""

import json

import pytest

from tests.test_jorge_voz import _ponte_com_fluxo                    # noqa: E402


# ---------------------------------------------------------------------------
# sense/telegram.py — TelegramCanal
# ---------------------------------------------------------------------------

class _Resp:
    def __init__(self, dados, status=200, texto=""):
        self._dados, self.status_code, self.text = dados, status, texto

    def json(self):
        return self._dados


class _Sessao:
    def __init__(self, fila_get=None, fila_post=None):
        self.fila_get = list(fila_get or [])
        self.fila_post = list(fila_post or [])
        self.posts = []
        self.gets = []

    def get(self, url, params=None, timeout=None):
        self.gets.append((url, params))
        item = self.fila_get.pop(0) if self.fila_get else {"ok": True, "result": []}
        return _Resp(item)

    def post(self, url, json=None, data=None, files=None, timeout=None):
        self.posts.append((url, json or data, files))
        item = self.fila_post.pop(0) if self.fila_post else {"ok": True, "result": {"message_id": 1}}
        return _Resp(item)


def _canal(chats="", fila_get=None):
    from pestinha.sense.telegram import TelegramCanal
    recebidas = []
    c = TelegramCanal("TOKEN", chats=chats, ao_mensagem=lambda *a: recebidas.append(a),
                      _sessao=_Sessao(fila_get))
    return c, recebidas


def _update(mid, chat, texto=None, nome="Ana", voz=None):
    msg = {"message_id": mid, "chat": {"id": chat}, "from": {"first_name": nome}}
    if texto is not None:
        msg["text"] = texto
    if voz is not None:
        msg["voice"] = {"file_id": voz}
    return {"update_id": mid, "message": msg}


def test_telegram_texto_vira_mensagem_e_offset_avanca():
    canal, recebidas = _canal(fila_get=[{"ok": True, "result": [_update(41, 7, "oi núcleo")]}])
    offset = canal._uma_rodada(0)
    assert recebidas == [("telegram", "Ana", "7", "oi núcleo", False)]
    assert offset == 42


def test_telegram_allow_list_ignora_chat_estranho():
    canal, recebidas = _canal(chats="7, 9", fila_get=[{"ok": True, "result": [_update(1, 8, "hackear")]}])
    canal._uma_rodada(0)
    assert recebidas == []


def test_telegram_allow_list_vazia_aceita_todos():
    canal, recebidas = _canal(fila_get=[{"ok": True, "result": [_update(1, 8, "oi")]}])
    canal._uma_rodada(0)
    assert recebidas[0][2] == "8"


def test_telegram_voz_transcreve_e_marca_quer_voz():
    canal, recebidas = _canal(fila_get=[{"ok": True, "result": [_update(5, 7, voz="F1")]}])
    canal._baixar_voz = lambda fid: b"OGG"
    canal._para_amostras = lambda audio: audio        # dublê: devolve algo não-None
    canal._transcrever = lambda audio: "que horas são"
    canal._uma_rodada(0)
    assert recebidas == [("telegram", "Ana", "7", "que horas são", True)]


def test_telegram_voz_sem_stt_avisa_em_texto():
    canal, recebidas = _canal(fila_get=[{"ok": True, "result": [_update(5, 7, voz="F1")]}])
    canal._baixar_voz = lambda fid: b"OGG"
    canal._transcrever = None          # STT indisponível: responde pedindo texto
    canal._uma_rodada(0)
    assert recebidas == []
    url, payload, _ = canal._sessao.posts[-1]
    assert "sendMessage" in url and "áudio" in payload["text"].lower()


def test_telegram_enviar_quebra_mensagens_longas():
    canal, _ = _canal()
    canal.enviar("7", "x" * 5000)
    textos = [p[1]["text"] for p in canal._sessao.posts if "sendMessage" in p[0]]
    assert len(textos) == 2 and textos[0] == "x" * 4096 and len(textos[1]) == 904


def test_telegram_enviar_sem_token_recusa():
    from pestinha.sense.telegram import TelegramCanal
    c = TelegramCanal("", ao_mensagem=lambda *a: None, _sessao=_Sessao())
    assert c.enviar("7", "oi") is False and c._sessao.posts == []


def test_telegram_ogg_para_amostras_16k():
    import io
    import numpy as np
    import soundfile as sf
    buf = io.BytesIO()
    sf.write(buf, np.sin(np.linspace(0, 100, 24000)).astype(np.float32), 24000, format="OGG")
    from pestinha.sense.telegram import _para_amostras
    amostras = _para_amostras(buf.getvalue())
    assert amostras is not None and amostras.dtype == np.float32 and 15_000 < len(amostras) < 17_000


# ---------------------------------------------------------------------------
# sense/whatsapp_canal.py — WhatsAppCanal (Baileys)
# ---------------------------------------------------------------------------

def test_whatsapp_eventos_disparam_callbacks():
    from pestinha.sense.whatsapp_canal import WhatsAppCanal
    msgs, qrs, status = [], [], []
    c = WhatsAppCanal(pasta="x", chats="55", ao_mensagem=lambda *a: msgs.append(a),
                      ao_qr=lambda *a: qrs.append(a), ao_status=status.append)
    c._tratar_evento({"type": "qr", "data": "QRD", "ascii": "███"})
    c._tratar_evento({"type": "status", "status": "connected"})
    c._tratar_evento({"type": "message", "jid": "55@s.whatsapp.net", "sender": "João", "text": "eae"})
    assert qrs == [("QRD", "███")] and status == ["connected"]
    assert msgs == [("whatsapp", "João", "55@s.whatsapp.net", "eae", False)]


def test_whatsapp_self_chat_sempre_responde():
    """Sem lista, só o chat "Você" passa: o dono comanda, ninguém mais."""
    from pestinha.sense.whatsapp_canal import WhatsAppCanal
    msgs = []
    c = WhatsAppCanal(pasta="x", ao_mensagem=lambda *a: msgs.append(a))
    c._tratar_evento({"type": "me", "jid": "55@s.whatsapp.net"})
    c._tratar_evento({"type": "message", "jid": "55@s.whatsapp.net", "self": True,
                      "sender": "", "text": "que horas são"})
    assert msgs == [("whatsapp", "Você", "55@s.whatsapp.net", "que horas são", False)]


def test_whatsapp_estranho_bloqueado_sem_lista():
    from pestinha.sense.whatsapp_canal import WhatsAppCanal
    msgs = []
    c = WhatsAppCanal(pasta="x", ao_mensagem=lambda *a: msgs.append(a))
    c._tratar_evento({"type": "message", "jid": "99@s.whatsapp.net", "sender": "Golpe", "text": "oi"})
    assert msgs == []


def test_whatsapp_enviar_escreve_linha_json():
    from pestinha.sense.whatsapp_canal import WhatsAppCanal
    import io
    c = WhatsAppCanal(pasta="x")
    c._processo = type("P", (), {"stdin": io.StringIO()})()
    assert c.enviar("55@s.whatsapp.net", "oi") is True
    assert json.loads(c._processo.stdin.getvalue()) == {"type": "send", "jid": "55@s.whatsapp.net", "text": "oi"}


def test_whatsapp_enviar_sem_processo_recusa():
    from pestinha.sense.whatsapp_canal import WhatsAppCanal
    assert WhatsAppCanal(pasta="x").enviar("j", "oi") is False


# ---------------------------------------------------------------------------
# web_bridge — mensagem remota vira turno e a resposta volta ao canal
# ---------------------------------------------------------------------------

class _CanalFalso:
    def __init__(self):
        self.enviadas = []
        self.rodando = False

    def iniciar(self):
        self.rodando = True

    def parar(self):
        self.rodando = False

    def enviar(self, alvo, texto):
        self.enviadas.append((alvo, texto))
        return True


def test_mensagem_remota_acao_responde_no_canal(tmp_path):
    app, ponte, _avisos = _ponte_com_fluxo(tmp_path)
    ponte._canais["telegram"] = _CanalFalso()
    ponte._canal_mensagem("telegram", "Ana", "7", "que horas são")
    destino, texto = ponte._canais["telegram"].enviadas[-1]
    assert destino == "7" and ":" in texto          # resposta real: a hora
    ponte.shutdown()


def test_mensagem_remota_modelo_responde_no_canal(tmp_path):
    app, ponte, _ = _ponte_com_fluxo(tmp_path)
    ponte._canais["telegram"] = _CanalFalso()
    ponte._modelos = ["modelo-falso"]
    ponte._ollama.chat_stream_async = lambda m, msgs: (ponte.token.emit("olá do modelo"),
                                                     ponte.chat_fim.emit())
    ponte._canal_mensagem("telegram", "Ana", "7", "me conta uma piada rápida e boa demais")
    assert ponte._canais["telegram"].enviadas[-1] == ("7", "olá do modelo")
    ponte.shutdown()


def test_mensagem_remota_sim_confirma_pendente(tmp_path):
    app, ponte, _ = _ponte_com_fluxo(tmp_path)
    ponte._canais["whatsapp"] = _CanalFalso()
    ponte._pendente_voz = ({"acao": "hora"}, "que horas são")   # ação inofensiva de teste
    ponte._canal_mensagem("whatsapp", "Ana", "55@s.whatsapp.net", "sim")
    assert ponte._pendente_voz is None
    assert ponte._canais["whatsapp"].enviadas                    # o resultado foi ao canal
    ponte.shutdown()


def test_sincronizar_canais_liga_e_desliga_por_perms(tmp_path):
    app, ponte, _ = _ponte_com_fluxo(tmp_path)
    app.perms["telegram_ativo"] = True
    app.perms["telegram_token"] = "TK"
    iniciados = []
    ponte._novo_canal_telegram = lambda: (iniciados.append(True) or _CanalFalso())
    ponte._sincronizar_canais()
    assert "telegram" in ponte._canais and iniciados
    app.perms["telegram_ativo"] = False
    ponte._sincronizar_canais()
    assert "telegram" not in ponte._canais
    ponte.shutdown()


def test_hub_aceita_chaves_dos_canais(tmp_path):
    app, ponte, _ = _ponte_com_fluxo(tmp_path)
    ponte._sincronizar_canais = lambda: None
    ponte.hub_definir("telegram_token", " 123:ABC ")
    assert app.perms["telegram_token"] == "123:ABC"
    ponte.hub_definir("telegram_chats", "7, 9")
    assert app.perms["telegram_chats"] == "7, 9"
    ponte.shutdown()
