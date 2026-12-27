"""Cliente Devin (mind/devin.py): ACP por stdio + routing do provedor "devin" na ponte."""

import json
import subprocess
import sys
import threading
import time

FAKE_ACP = '''
import json, sys, os
PEDE = os.environ.get("FAKE_PEDE_PERMISSAO") == "1"
def out(o):
    sys.stdout.write(json.dumps(o) + "\\n")
    sys.stdout.flush()
for linha in sys.stdin:
    try:
        d = json.loads(linha)
    except ValueError:
        continue
    rid, m = d.get("id"), d.get("method")
    if m == "initialize":
        out({"jsonrpc": "2.0", "id": rid, "result": {"protocolVersion": 1, "agentCapabilities": {}}})
    elif m == "session/new":
        out({"jsonrpc": "2.0", "id": rid, "result": {"sessionId": "fake-sess",
             "modes": {"currentModeId": "accept-edits", "availableModes": []},
             "configOptions": [
                 {"id": "mode", "type": "select", "currentValue": "accept-edits",
                  "options": [{"value": "accept-edits", "name": "Code"},
                              {"value": "plan", "name": "Plan"},
                              {"value": "ask", "name": "Ask"}]},
                 {"id": "model", "type": "select", "currentValue": "swe-2-high",
                  "options": [{"value": "swe-2-high", "name": "SWE-2 High"},
                              {"value": "gpt-6", "name": "GPT-6"}]}]}})
    elif m == "session/set_mode":
        out({"jsonrpc": "2.0", "id": rid, "result": {}})
        out({"jsonrpc": "2.0", "method": "session/update", "params": {"sessionId": "fake-sess",
             "update": {"sessionUpdate": "current_mode_update",
                        "currentModeId": d["params"]["modeId"]}}})
    elif m == "session/set_config_option":
        out({"jsonrpc": "2.0", "id": rid, "result": {}})
        out({"jsonrpc": "2.0", "method": "session/update", "params": {"sessionId": "fake-sess",
             "update": {"sessionUpdate": "config_option_update",
                        "configOptions": [{"id": d["params"]["configId"], "type": "select",
                                           "currentValue": d["params"]["value"],
                                           "options": [{"value": "gpt-6", "name": "GPT-6"},
                                                       {"value": "swe-2-high", "name": "SWE-2 High"}]}]}}})
    elif m == "session/prompt":
        def chunk(t):
            out({"jsonrpc": "2.0", "method": "session/update", "params": {"sessionId": "fake-sess",
                 "update": {"sessionUpdate": "agent_message_chunk",
                            "content": {"type": "text", "text": t}}}})
        def ferr(u):
            out({"jsonrpc": "2.0", "method": "session/update",
                 "params": {"sessionId": "fake-sess", "update": u}})
        if os.environ.get("FAKE_FERRAMENTA") == "1":
            ferr({"sessionUpdate": "plan", "entries": [
                {"content": "ler arquivo", "status": "completed"},
                {"content": "editar codigo", "status": "in_progress"}]})
            ferr({"sessionUpdate": "tool_call", "toolCallId": "c1",
                  "title": "npm test", "kind": "execute", "status": "in_progress"})
            ferr({"sessionUpdate": "tool_call_update", "toolCallId": "c1", "status": "completed",
                  "content": [{"type": "diff", "path": "src/app.ts",
                               "oldText": "const x=1", "newText": "const x=2"},
                              {"type": "content", "content": {"type": "text", "text": "Tests: 48 passed"}}]})
        if PEDE:
            chunk("antes:")
            out({"jsonrpc": "2.0", "id": 999, "method": "session/request_permission",
                 "params": {"sessionId": "fake-sess",
                            "toolCall": {"title": "Rodar comando", "kind": "execute",
                                         "locations": [{"path": "C:/x"}]},
                            "options": [{"optionId": "a1", "name": "Permitir uma vez", "kind": "allow_once"},
                                        {"optionId": "r1", "name": "Negar", "kind": "reject_once"}]}})
            while True:
                d2 = json.loads(sys.stdin.readline())
                if d2.get("id") == 999:
                    o = d2.get("result", {}).get("outcome", {})
                    chunk("depois:" + str(o.get("optionId") or o.get("outcome")))
                    break
        else:
            for c in ("RES", "PON", "STA"):
                chunk(c)
        out({"jsonrpc": "2.0", "id": rid, "result": {"stopReason": "end_turn"}})
    elif m == "session/cancel":
        pass
'''


def _fake(tmp_path, pede=False):
    import os
    arq = tmp_path / "fake_acp.py"
    arq.write_text(FAKE_ACP, encoding="utf-8")
    if pede:
        os.environ["FAKE_PEDE_PERMISSAO"] = "1"   # o filho herda a env do processo
    else:
        os.environ.pop("FAKE_PEDE_PERMISSAO", None)
    return [sys.executable, str(arq)]


def test_stream_acp_entrega_chunks_e_fecha_o_turno(tmp_path):
    from pestinha.mind import devin
    argv = _fake(tmp_path)
    partes, fim = [], threading.Event()
    cli = devin.DevinACP(cwd=str(tmp_path), ao_token=partes.append,
                         ao_fim=lambda s: fim.set(), argv_test=argv)
    # o spawn precisa herdar a env de teste (sem permissão neste caso não faz diferença)
    cli.perguntar("oi")
    assert fim.wait(30), "turno não fechou em 30s"
    assert partes == ["RES", "PON", "STA"]
    cli.fechar()


def test_permissao_percorre_callback_e_volta_ao_agente(tmp_path):
    from pestinha.mind import devin
    argv = _fake(tmp_path, pede=True)
    partes, fim, chamada = [], threading.Event(), {}

    def permissao(desc, opcoes, responder):
        chamada["desc"] = desc
        chamada["opcoes"] = opcoes
        responder("a1")

    cli = devin.DevinACP(cwd=str(tmp_path), ao_token=partes.append,
                         ao_fim=lambda s: fim.set(), ao_permissao=permissao, argv_test=argv)
    cli.perguntar("rode")
    assert fim.wait(30)
    assert "Rodar comando" in chamada["desc"]
    assert [o["optionId"] for o in chamada["opcoes"]] == ["a1", "r1"]
    assert partes == ["antes:", "depois:a1"]
    cli.fechar()


def test_permissao_sem_callback_e_negada(tmp_path):
    from pestinha.mind import devin
    argv = _fake(tmp_path, pede=True)
    partes, fim = [], threading.Event()
    cli = devin.DevinACP(cwd=str(tmp_path), ao_token=partes.append,
                         ao_fim=lambda s: fim.set(), argv_test=argv)
    cli.perguntar("rode")
    assert fim.wait(30)
    assert partes == ["antes:", "depois:cancelled"]
    cli.fechar()


def test_config_modo_e_modelo_ao_vivo(tmp_path):
    from pestinha.mind import devin
    argv = _fake(tmp_path)
    cfgs, fim = [], threading.Event()
    cli = devin.DevinACP(cwd=str(tmp_path), ao_fim=lambda s: fim.set(),
                         ao_config=cfgs.append, argv_test=argv)
    cli.perguntar("oi")                       # abre a sessão: configOptions chegam
    assert fim.wait(30)
    assert cfgs and cfgs[-1]["opcoes"]["mode"]["currentValue"] == "accept-edits"
    assert cfgs[-1]["opcoes"]["model"]["currentValue"] == "swe-2-high"
    cli.definir_opcao("mode", "plan")
    cli.definir_opcao("model", "gpt-6")
    pronto = time.time() + 15
    while time.time() < pronto:
        ultimo = cfgs[-1]["opcoes"] if cfgs else {}
        if ultimo.get("mode", {}).get("currentValue") == "plan" \
                and ultimo.get("model", {}).get("currentValue") == "gpt-6":
            break
        time.sleep(0.1)
    ultimo = cfgs[-1]["opcoes"]
    assert ultimo["mode"]["currentValue"] == "plan"
    assert ultimo["model"]["currentValue"] == "gpt-6"
    cli.fechar()


def test_ponte_rota_mensagem_para_o_devin(tmp_path):
    from PySide6.QtWidgets import QApplication
    from pestinha.ui.web_bridge import Ponte
    from tests.test_web_island import FakeApp
    QApplication.instance() or QApplication([])
    app = FakeApp(tmp_path)
    app.perms["provedor_llm"] = "devin"
    app.perms["devin_caminho"] = sys.executable   # qualquer arquivo existente passa no disponivel()
    ponte = Ponte(app)
    chamadas = []

    class Stub:
        def perguntar(self, texto): chamadas.append(texto)
        def cancelar(self): chamadas.append("CANCEL")
        def fechar(self): chamadas.append("FECHAR")

    ponte._devin = Stub()
    texto = "por favor revise a estrutura do projeto " + "x" * 250   # longo: foge dos atalhos de comando local
    ponte.enviar_chat("", json.dumps([{"role": "user", "content": texto}]))
    assert chamadas == [texto[:8000]]

    ponte.cancelar_chat()
    assert chamadas[-1] == "CANCEL"
    ponte.shutdown()
    assert chamadas[-1] == "FECHAR"


def test_eventos_de_ferramenta_chegam_por_callback(tmp_path):
    import os
    from pestinha.mind import devin
    os.environ["FAKE_FERRAMENTA"] = "1"
    try:
        argv = _fake(tmp_path)
        partes, ferramentas, fim = [], [], threading.Event()
        cli = devin.DevinACP(cwd=str(tmp_path), ao_token=partes.append,
                             ao_fim=lambda s: fim.set(), ao_ferramenta=ferramentas.append,
                             argv_test=argv)
        cli.perguntar("faça")
        assert fim.wait(30)
    finally:
        os.environ.pop("FAKE_FERRAMENTA", None)
    tipos = [u["sessionUpdate"] for u in ferramentas]
    assert tipos == ["plan", "tool_call", "tool_call_update"]
    diff = ferramentas[2]["content"][0]
    assert diff["type"] == "diff" and diff["newText"] == "const x=2"
    cli.fechar()


def test_ponte_config_estado_e_transferir(tmp_path, monkeypatch):
    from PySide6.QtWidgets import QApplication
    from pestinha.ui.web_bridge import Ponte
    from tests.test_web_island import FakeApp
    QApplication.instance() or QApplication([])
    app = FakeApp(tmp_path)
    ponte = Ponte(app)
    chamadas, cfgs = [], []
    ponte.devin_cfg.connect(lambda s: cfgs.append(json.loads(s)))

    class Stub:
        sessao_id = "fake-sess"
        cwd = str(tmp_path)
        opcoes = {"mode": {"currentValue": "accept-edits"}}
        def definir_opcao(self, k, v): chamadas.append(("cfg", k, v))
        def abrir_no_devin(self): chamadas.append("terminal"); return True
        def abrir_ide(self): chamadas.append("ide"); return True

    ponte._devin = Stub()
    ponte.devin_config("mode", "plan")
    assert chamadas == [("cfg", "mode", "plan")]
    ponte.devin_estado()
    assert cfgs[-1]["sessionId"] == "fake-sess"
    ponte.devin_transferir("terminal")
    ponte.devin_transferir("ide")
    assert chamadas[-2:] == ["terminal", "ide"]
    # sem sessão/subcliente: transferir avisa em vez de quebrar
    ponte._devin = None
    ponte.devin_transferir("terminal")          # não lança


def test_ponte_permite_via_slot_com_token(tmp_path):
    from PySide6.QtWidgets import QApplication
    from pestinha.ui.web_bridge import Ponte
    from tests.test_web_island import FakeApp
    QApplication.instance() or QApplication([])
    app = FakeApp(tmp_path)
    ponte = Ponte(app)
    bolhas = []
    ponte.chat_voz.connect(lambda s: bolhas.append(json.loads(s)))
    respondido = []
    ponte._devin_permissao("Rodar comando: C:/x",
                           [{"optionId": "a1", "name": "Permitir"}, {"optionId": "r1", "name": "Negar"}],
                           respondido.append)
    assert bolhas and bolhas[-1]["devin_opcoes"] == ["Permitir", "Negar"]
    tok = bolhas[-1]["devin_token"]
    ponte.devin_permitir(tok, 0)
    assert respondido == ["a1"]
    ponte.devin_permitir(tok, 1)   # token consumido: segunda vez não faz nada
    assert respondido == ["a1"]


def test_foto_anexada_chega_ao_agente_como_imagem(tmp_path):
    from PySide6.QtWidgets import QApplication
    from pestinha.ui.web_bridge import Ponte
    from tests.test_web_island import FakeApp
    QApplication.instance() or QApplication([])
    app = FakeApp(tmp_path)
    app.perms.update(provedor_llm="devin", devin_caminho=sys.executable)
    ponte = Ponte(app)
    chamadas = []

    class Stub:
        def perguntar(self, texto, imagens=()): chamadas.append((texto, list(imagens)))
        def fechar(self): pass

    ponte._devin = Stub()
    ponte.enviar_chat("", json.dumps([{"role": "user", "content": "o que aparece?", "images": ["QUJD"]}]))
    assert chamadas == [("o que aparece?", ["QUJD"])]
    ponte.shutdown()


def test_prompt_leva_bloco_de_imagem():
    from pestinha.mind import devin
    blocos = devin.blocos_prompt("veja", ["QUJD"])
    assert blocos == [{"type": "text", "text": "veja"},
                      {"type": "image", "mimeType": "image/jpeg", "data": "QUJD"}]
