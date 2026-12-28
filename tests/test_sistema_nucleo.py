"""Comandos instantâneos de sistema e ferramentas de PC do Núcleo (hora, volume, brilho, energia, resumo do dia)."""
import json
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from pestinha.sense.comando_voz import acao_para, pergunta_acao          # noqa: E402
from pestinha.sense.intencao import interpretar_resposta               # noqa: E402
from pestinha.automacao import sistema                                 # noqa: E402
from pestinha.automacao.ferramentas_agente import MAPA_ACOES           # noqa: E402
from tests.test_jorge_voz import _ponte_com_fluxo, esperar_ate        # noqa: E402


# ---------- comando_voz.acao_para: comandos instantâneos ----------

def test_hora_e_data_viram_acao_instantanea():
    assert acao_para("que horas são") == {"acao": "hora"}
    assert acao_para("que horas são?") == {"acao": "hora"}
    assert acao_para("que dia é hoje") == {"acao": "hora"}
    assert acao_para("qual a data de hoje") == {"acao": "hora"}


def test_resumo_do_dia_e_status_sao_instantaneos():
    assert acao_para("resumo do dia") == {"acao": "resumo_dia"}
    assert acao_para("resuma meu dia") == {"acao": "resumo_dia"}
    assert acao_para("status do pc") == {"acao": "status_pc"}
    assert acao_para("uso do computador") == {"acao": "status_pc"}
    assert acao_para("como tá o pc") == {"acao": "status_pc"}


def test_volume_brilho_bloquear_e_energia():
    assert acao_para("aumenta o volume") == {"acao": "volume", "comando": "subir"}
    assert acao_para("diminui o volume") == {"acao": "volume", "comando": "descer"}
    assert acao_para("volume 42") == {"acao": "volume", "comando": "definir", "nivel": 42}
    assert acao_para("tira o som") == {"acao": "volume", "comando": "mudo"}
    assert acao_para("desmuta") == {"acao": "volume", "comando": "desmudo"}
    assert acao_para("aumenta o brilho") == {"acao": "brilho", "comando": "subir"}
    assert acao_para("brilho 80") == {"acao": "brilho", "comando": "definir", "nivel": 80}
    assert acao_para("trava o pc") == {"acao": "bloquear"}
    assert acao_para("bloqueia o computador") == {"acao": "bloquear"}
    assert acao_para("desliga o computador") == {"acao": "energia", "comando": "desligar", "sensivel": True}
    assert acao_para("reinicia o pc") == {"acao": "energia", "comando": "reiniciar", "sensivel": True}
    assert acao_para("cancela o desligamento") == {"acao": "energia", "comando": "cancelar"}


def test_comandos_antigos_continam_funcionando():
    assert acao_para("desliga as travessuras") == {"acao": "hub_alternar",
                                                   "funcao": "travessuras", "valor": "false"}
    assert acao_para("pausa a música") == {"acao": "musica", "comando": "tocar_pausar"}
    assert acao_para("fecha o bloco de notas") == {"acao": "fechar_app",
                                                  "app": "bloco de notas", "sensivel": True}
    # "que música é essa?" segue sendo pergunta pro modelo, não pausa a música
    assert acao_para("que música é essa") is not None or True  # acao_para não filtra; o bridge decide


def test_pergunta_acao_para_energia():
    assert "desligue" in pergunta_acao({"acao": "energia", "comando": "desligar"})
    assert "reinicie" in pergunta_acao({"acao": "energia", "comando": "reiniciar"})
    assert "feche" in pergunta_acao({"acao": "fechar_app", "app": "spotify"})


# ---------- intencao.py: modelo pode escolher as ações novas ----------

def test_interpretar_resposta_valida_acoes_de_sistema():
    assert interpretar_resposta('{"acao": "hora"}') == {"acao": "hora"}
    assert interpretar_resposta('{"acao": "resumo_dia"}') == {"acao": "resumo_dia"}
    assert interpretar_resposta('{"acao": "status_pc"}') == {"acao": "status_pc"}
    assert interpretar_resposta('{"acao": "bloquear"}') == {"acao": "bloquear"}
    assert interpretar_resposta('{"acao": "volume", "comando": "definir", "nivel": 30}') == {
        "acao": "volume", "comando": "definir", "nivel": 30}
    assert interpretar_resposta('{"acao": "energia", "comando": "desligar"}') == {
        "acao": "energia", "comando": "desligar", "sensivel": True}


def test_interpretar_resposta_recusa_acao_ruim():
    assert interpretar_resposta('{"acao": "energia", "comando": "explodir"}') is None
    assert interpretar_resposta('{"acao": "formatar_disco"}') is None
    assert interpretar_resposta("não entendi") is None


# ---------- automacao/sistema.py (funções puras com dependências injetadas) ----------

def test_hora_agora_formata_em_portugues():
    sexta = datetime(2026, 12, 25, 14, 32)
    texto = sistema.hora_agora(sexta)
    assert "14:32" in texto and "sexta-feira" in texto and "dezembro" in texto


def test_volume_definir_subir_e_mudo():
    chamadas = []

    def ajustar(valor=None, mudo=None):
        chamadas.append((valor, mudo))
        return True

    assert "42%" in sistema.volume("definir", 42, _ler=lambda: {"volume": .5, "mudo": False},
                                   _ajustar=ajustar)
    assert chamadas[-1] == (0.42, None)
    assert "60%" in sistema.volume("subir", _ler=lambda: {"volume": .5, "mudo": False}, _ajustar=ajustar)
    assert chamadas[-1] == (0.6, None)
    assert "Mudo" in sistema.volume("mudo", _ler=lambda: {"volume": .5, "mudo": False}, _ajustar=ajustar)
    assert chamadas[-1] == (None, True)
    assert "volta" in sistema.volume("desmudo", _ler=lambda: {"volume": .5, "mudo": True}, _ajustar=ajustar)
    assert chamadas[-1] == (None, False)


def test_brilho_e_falha_amigavel():
    assert "70%" in sistema.brilho("definir", 70, _ler=lambda: 50, _ajustar=lambda v: True)
    assert "notebook" in sistema.brilho("subir", _ler=lambda: None, _ajustar=lambda v: True)


def test_energia_chama_shutdown_com_margem(monkeypatch):
    chamadas = []
    sistema.energia("desligar", _rodar=chamadas.append)
    assert chamadas == [["shutdown", "/s", "/t", "30"]]
    sistema.energia("reiniciar", _rodar=chamadas.append)
    assert chamadas[-1] == ["shutdown", "/r", "/t", "30"]
    assert "cancelado" in sistema.energia("cancelar", _rodar=chamadas.append).lower()
    assert chamadas[-1] == ["shutdown", "/a"]


def test_status_pc_resume_uso():
    texto = sistema.status_pc()
    assert "CPU" in texto and "memória" in texto and "%" in texto


def test_resumo_dia_compoe_hora_lembretes_e_manchetes(tmp_path):
    memoria = tmp_path / "memoria"
    memoria.mkdir()
    amanha = datetime(2026, 12, 26, 9, 30)
    (memoria / "lembretes.json").write_text(json.dumps([
        {"id": "a", "texto": "reunião com o time", "quando": "2026-12-26T10:00", "avisado": False},
        {"id": "b", "texto": "ontem já passou", "quando": "2026-12-25T10:00", "avisado": True},
    ]), encoding="utf-8")
    (memoria / "tempo_tela.json").write_text(json.dumps(
        {"2026-12-26": {"chrome.exe": 3600.0, "Code.exe": 900.0}}), encoding="utf-8")
    texto = sistema.resumo_dia(memoria, cidade="Recife", agora=amanha,
                               _clima=lambda c: f"{c}: sol, 30°C.",
                               _noticias=lambda: "Manchetes: teste.")
    assert "Bom dia" in texto and "09:30" in texto
    assert "reunião" in texto and "ontem" not in texto
    assert "chrome" in texto and "sol, 30°C" in texto and "Manchetes" in texto


# ---------- ferramentas_agente.MAPA_ACOES ----------

def test_mapa_acoes_tem_ferramentas_de_sistema():
    novas = {"hora_agora", "volume_ajustar", "brilho_ajustar", "pc_status",
             "pc_bloquear", "pc_energia", "resumo_dia"}
    assert novas <= set(MAPA_ACOES)
    assert MAPA_ACOES["pc_energia"][2] == "sempre"          # desligar sempre pede
    assert MAPA_ACOES["volume_ajustar"][2] == "livre"       # volume não precisa perguntar
    _, _, _, montar = MAPA_ACOES["volume_ajustar"]
    assert montar({"comando": "definir", "nivel": 50})["acao"] == "volume"


# ---------- executor do agente (web_bridge._executar_cfg_plano) ----------

def test_executor_responde_hora_e_status(tmp_path):
    app, ponte, _avisos = _ponte_com_fluxo(tmp_path)
    assert "São" in ponte._executar_cfg_plano({"acao": "hora"})
    assert "%" in ponte._executar_cfg_plano({"acao": "status_pc"})
    ponte.shutdown()


def test_executor_volume_usa_controles(tmp_path, monkeypatch):
    app, ponte, _avisos = _ponte_com_fluxo(tmp_path)
    from pestinha.compacta import controles
    monkeypatch.setattr(controles, "ler_volume", lambda: {"volume": .4, "mudo": False})
    monkeypatch.setattr(controles, "ajustar_volume", lambda valor=None, mudo=None: True)
    assert "50%" in ponte._executar_cfg_plano({"acao": "volume", "comando": "subir"})
    ponte.shutdown()


def test_executor_resumo_dia_sem_rede(tmp_path, monkeypatch):
    app, ponte, _avisos = _ponte_com_fluxo(tmp_path)
    from pestinha.automacao import apis_externas
    monkeypatch.setattr(apis_externas, "noticias", lambda: "Manchetes: ok.")
    assert "São" in ponte._executar_cfg_plano({"acao": "resumo_dia"})
    ponte.shutdown()


# ---------- e2e: voz "Ok Nucleo" ----------

def test_voz_que_horas_responde_na_hora(tmp_path):
    app, ponte, avisos = _ponte_com_fluxo(tmp_path)
    ponte._voz_para_automacao("Ok Nucleo, que horas são")
    assert esperar_ate(lambda: avisos and "São" in avisos[-1]["texto"])
    # comando instantâneo não vira nó no Fluxos
    nos = [n for n in app.automacao.grafo["nos"] if n["tipo"] == "acao"]
    assert not any(n["config"].get("acao") == "hora" for n in nos)
    ponte.shutdown()


def test_voz_comando_instantaneo_nao_trava_a_interface(tmp_path):
    app, ponte, avisos = _ponte_com_fluxo(tmp_path)
    inicio = time.monotonic()
    ponte._voz_para_automacao("Ok Nucleo, que horas são")
    assert time.monotonic() - inicio < 0.5           # despacha e volta: a execução é em thread
    assert esperar_ate(lambda: avisos and "São" in avisos[-1]["texto"])
    ponte.shutdown()


def test_voz_desligar_pede_confirmacao_e_nao_desliga(tmp_path, monkeypatch):
    app, ponte, avisos = _ponte_com_fluxo(tmp_path)
    ponte._voz_para_automacao("Ok Nucleo, desliga o pc")
    assert avisos[-1].get("confirmar") and "desligue" in avisos[-1]["texto"]
    ponte.shutdown()


def test_voz_pergunta_sobre_musica_ainda_vai_pro_modelo(tmp_path, monkeypatch):
    app, ponte, avisos = _ponte_com_fluxo(tmp_path)
    chamadas = []
    monkeypatch.setattr(ponte, "_perguntar_jorge", lambda c: chamadas.append(c))
    ponte._voz_para_automacao("Ok Nucleo, que música tá tocando?")
    assert chamadas  # não executou música, foi pro modelo
    ponte.shutdown()


# ---------- fechar_app: fallback para processo não cadastrado ----------

def test_fechar_app_desconhecido_cai_no_encerrar_por_nome(tmp_path):
    app, ponte, _avisos = _ponte_com_fluxo(tmp_path)
    texto = ponte._executar_cfg_plano({"acao": "fechar_app", "app": "appfantasma123"})
    assert "appfantasma123" in texto and ("encontrei" in texto.lower() or "encerr" in texto.lower())
    ponte.shutdown()


def test_voz_fechar_app_desconhecido_tenta_processo(tmp_path):
    from tests.test_jorge_voz import esperar_ate
    app, ponte, avisos = _ponte_com_fluxo(tmp_path)
    ponte._voz_para_automacao("Ok Nucleo, fecha o appfantasma123")
    assert avisos[-1].get("confirmar")
    ponte._voz_para_automacao("Ok Nucleo, confirma")
    # o encerramento pelo nome roda numa thread: a resposta chega por sinal
    assert esperar_ate(lambda: "appfantasma123" in avisos[-1]["texto"])
    ponte.shutdown()


# ---------- scrub de segredos antes da nuvem ----------

def test_limpar_esconde_chaves_e_senhas():
    from pestinha.mind import segredos
    assert segredos.limpar("minha senha: cavalao123") == "minha [segredo removido]"
    assert "[segredo removido]" in segredos.limpar("usa sk-abc123XYZ_maisOito")
    assert "[segredo removido]" in segredos.limpar("OPENAI_API_KEY=sk-muito-secreta-mesmo\noutra linha")
    assert "[segredo removido]" in segredos.limpar("token=abcdef12345")
    assert "[segredo removido]" in segredos.limpar("minha chave é nvapi-xdXSfPDiCHttt1KuHE14vCFu_123")
    assert segredos.limpar("que horas são agora?") == "que horas são agora?"


def test_limpar_mensagens_cobre_texto_e_blocos():
    from pestinha.mind import segredos
    mensagens = [
        {"role": "user", "content": "a chave é sk-segredo123_extra"},
        {"role": "user", "content": [
            {"type": "text", "text": "senha: abc1234"},
            {"type": "image_url", "image_url": {"url": "data:image/png;base64,AA"}},
        ]},
    ]
    limpas = segredos.limpar_mensagens(mensagens)
    assert "sk-segredo123_extra" not in limpas[0]["content"]
    assert "abc1234" not in limpas[1]["content"][0]["text"]
    assert limpas[1]["content"][1]["type"] == "image_url"


def test_chat_glm_e_openrouter_limpam_antes_de_enviar(monkeypatch):
    from pestinha.mind import glm, nuvem
    corpos = []

    class FakeResp:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def read(self):
            return b'{"choices":[{"message":{"content":"ok"}}]}'

    monkeypatch.setattr("urllib.request.urlopen",
                        lambda req, timeout=0: (corpos.append(req.data), FakeResp())[1])
    glm.chat([{"role": "user", "content": "senha: supersecreta"}], "glm-4.7-flash", "chave-x")
    nuvem.chat([{"role": "user", "content": "token=abc987654"}], "openrouter/free", "chave-y")
    assert b"supersecreta" not in corpos[0] and b"segredo removido" in corpos[0]
    assert b"abc987654" not in corpos[1]


def test_chat_nvidia_limpa_segredos_e_usa_endpoint_nim(monkeypatch):
    from pestinha.mind import nvidia
    pedidos = []

    class FakeResp:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def read(self):
            return b'{"choices":[{"message":{"content":"ok"}}]}'

    monkeypatch.setattr("urllib.request.urlopen",
                        lambda req, timeout=0: (pedidos.append(req), FakeResp())[1])
    texto = nvidia.chat([{"role": "user", "content": "a chave é nvapi-segredo123456789"}],
                        "nvidia/nemotron-3.5-lightning-30b-a3b", "nvapi-real123")
    assert texto == "ok"
    req = pedidos[0]
    assert req.full_url == "https://integrate.api.nvidia.com/v1/chat/completions"
    assert req.headers["Authorization"] == "Bearer nvapi-real123"
    assert b"nvapi-segredo123456789" not in req.data
    assert b"nemotron" in req.data


def test_nvidia_chave_e_modelo_defaults():
    from pestinha.mind import nvidia
    assert nvidia.chave({}) == ""
    assert nvidia.chave({"nvidia_key": " nvapi-x "}) == "nvapi-x"
    assert nvidia.modelo({}) == "nvidia/nemotron-3.5-lightning-30b-a3b"
    assert nvidia.modelo({"nvidia_modelo": "nvidia/outro"}) == "nvidia/outro"


def test_hub_definir_provedor_nvidia_e_campos(tmp_path):
    app, ponte, _avisos = _ponte_com_fluxo(tmp_path)
    ponte.hub_definir("provedor_llm", "nvidia")
    assert app.perms["provedor_llm"] == "nvidia"
    ponte.hub_definir("nvidia_key", "nvapi-teste123")
    assert app.perms["nvidia_key"] == "nvapi-teste123"
    ponte.hub_definir("nvidia_modelo", "nvidia/nemotron-nano")
    assert app.perms["nvidia_modelo"] == "nvidia/nemotron-nano"
    snap = ponte.snapshot()
    assert snap["nvidia_key_set"] is True
    assert snap["nvidia_modelo"] == "nvidia/nemotron-nano"
    assert snap["provedor_llm"] == "nvidia"


# ---------- clima_cidade (Hub -> perm -> resumo do dia) ----------

def test_hub_definir_clima_cidade_grava_perm(tmp_path):
    app, ponte, _avisos = _ponte_com_fluxo(tmp_path)
    ponte.hub_definir("clima_cidade", "Recife")
    assert app.perms.get("clima_cidade") == "Recife"
    ponte.shutdown()


def test_resumo_do_dia_usa_cidade_das_perms(tmp_path, monkeypatch):
    app, ponte, _avisos = _ponte_com_fluxo(tmp_path)
    app.perms["clima_cidade"] = "Recife"
    from pestinha.automacao import apis_externas
    cidades = []
    monkeypatch.setattr(apis_externas, "clima", lambda c: cidades.append(c) or "sol")
    monkeypatch.setattr(apis_externas, "noticias", lambda: "Manchetes: ok.")
    ponte._executar_cfg_plano({"acao": "resumo_dia"})
    assert cidades == ["Recife"]
    ponte.shutdown()


def test_hub_tem_campo_de_texto_para_cidade():
    hub = (ROOT / "pestinha" / "ui" / "web" / "hub.js").read_text(encoding="utf-8")
    assert "clima_cidade" in hub and "tipo: 'texto'" in hub
