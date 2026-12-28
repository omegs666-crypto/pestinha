"""Canal Qt↔página da ilha: ping de vida, vigia que recarrega quando ele morre
e comandos de PC que não congelam a thread de interface."""
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import pytest  # noqa: E402

from pestinha.automacao import pc  # noqa: E402
from pestinha.ui import web_island  # noqa: E402
from tests.test_web_island import FakeApp, _js, _js_pagina, _qt  # noqa: E402
from tests.test_jorge_voz import _ponte_com_fluxo, esperar_ate  # noqa: E402

ILHA_JS = ROOT / "pestinha" / "ui" / "web" / "ilha.js"


def _nova_ilha(tmp_path):
    if not web_island.WEB_OK:
        pytest.skip("PySide6-WebEngine não instalado")
    _qt()
    app = FakeApp(tmp_path)
    app.perms["escuta_jorge"] = False
    return web_island.WebIlha(app)


def test_ponte_tem_sinal_de_vida_da_pagina(tmp_path):
    app, ponte, _ = _ponte_com_fluxo(tmp_path)
    ponte.ping_web.emit()
    ponte.shutdown()


def test_pagina_marca_que_os_sinais_chegam(tmp_path):
    """O ping do vigia vira window.__hb_vivo na página: prova de que o canal entrega sinais."""
    ilha = _nova_ilha(tmp_path)
    _js(ilha, "1")
    assert esperar_ate(lambda: (_js_pagina(ilha, "window.__hb_vivo || 0") or 0) > 0, s=15)
    ilha.shutdown()
    ilha.close()


def test_vigia_recarrega_quando_a_pagina_para_de_receber(tmp_path, monkeypatch):
    """Página viva (responde JS) mas surda aos sinais: o vigia recarrega a ilha."""
    ilha = _nova_ilha(tmp_path)
    _js(ilha, "1")
    ilha._pagina_ok = True
    # marca velha e congelada: nem o ping emitido agora pode atualizá-la — simula o canal morto
    _js_pagina(ilha, "Object.defineProperty(window, '__hb_vivo', {value: 1, writable: false}); 1")
    recargas = []
    monkeypatch.setattr(ilha.view, "reload", lambda: recargas.append(1))
    ilha._vigiar_canal()
    assert esperar_ate(lambda: ilha._canal_surdo_desde is not None)   # primeira suspeita
    ilha._canal_surdo_desde = time.monotonic() - 20                   # suspeita antiga: hora de agir
    ilha._vigiar_canal()
    assert esperar_ate(lambda: bool(recargas))
    ilha.shutdown()
    ilha.close()


def test_modo_escuta_tem_teto_e_ping_marcado_no_js():
    fonte = ILHA_JS.read_text(encoding="utf-8")
    assert "ping_web.connect" in fonte and "__hb_vivo" in fonte
    assert "limiteOuvindo" in fonte and "60000" in fonte


def test_abrir_app_vai_para_thread_e_responde_depois(tmp_path, monkeypatch):
    """pc.abrir rodava na thread de interface: Get-StartApps/os.walk congelavam a ilha por segundos."""
    app, ponte, avisos = _ponte_com_fluxo(tmp_path)
    chamou = threading.Event()

    def abrir_lento(nome):
        time.sleep(0.3)
        chamou.set()
        return f"Abrindo {nome.title()}."

    monkeypatch.setattr(pc, "abrir", abrir_lento)
    inicio = time.monotonic()
    ponte._agir_voz({"acao": "abrir_app", "app": "treco"}, "abre o treco")
    assert time.monotonic() - inicio < 0.25        # a interface não espera a busca
    assert chamou.wait(3)                          # a busca rodou em segundo plano
    assert esperar_ate(lambda: any(a["texto"] == "Abrindo Treco." for a in avisos))
    assert ponte._ultima_resposta_acao == "Abrindo Treco."
    ponte.shutdown()


def test_fechar_app_tambem_vai_para_thread(tmp_path, monkeypatch):
    app, ponte, avisos = _ponte_com_fluxo(tmp_path)
    monkeypatch.setattr(ponte, "_tarefa_agente", lambda cfg: f"Encerrei {cfg['nome']}.")
    ponte._agir_voz({"acao": "fechar_app", "app": "treco"}, "fecha o treco")
    assert esperar_ate(lambda: avisos and avisos[-1]["texto"] == "Encerrei treco.")
    ponte.shutdown()


def test_busca_vazia_segue_para_os_fluxos(tmp_path):
    """Busca que não acha nada cai no caminho normal (nó do Fluxos), como antes."""
    app, ponte, _ = _ponte_com_fluxo(tmp_path)
    ponte._agir_voz({"acao": "abrir_app", "app": "coisa rara"}, "abre a coisa rara")  # dublê devolve None
    assert esperar_ate(lambda: any(
        n["config"].get("acao") == "abrir_app" for n in app.automacao.grafo["nos"]))
    ponte.shutdown()


def test_catalogo_em_duas_threads_roda_a_busca_uma_vez(tmp_path, monkeypatch):
    """O lock do cache evita dois Get-StartApps quando duas buscas colidem."""
    montagens = []
    monkeypatch.setattr(pc, "_CACHE", {"quando": 0.0, "itens": []})

    def montar_lento():
        time.sleep(0.2)
        montagens.append(1)
        return [("App", "alvo")]

    monkeypatch.setattr(pc, "_montar_catalogo", montar_lento)
    fios = [threading.Thread(target=pc.catalogo) for _ in range(2)]
    [t.start() for t in fios]
    [t.join(5) for t in fios]
    assert montagens == [1]
    assert pc.catalogo() == [("App", "alvo")]


def test_ligacao_morta_que_a_recarga_nao_cura_ganha_pagina_nova(tmp_path):
    """Como no log: recarregar não devolve os sinais; a segunda tentativa recria a página e a ligação."""
    ilha = _nova_ilha(tmp_path)
    _js(ilha, "1")
    antiga = ilha.view.page()
    antiga.setWebChannel(None)                      # canal morto: recarregar a mesma página não resolve
    ilha._recarregar_canal("teste")
    ilha._recarregar_canal("teste")
    assert ilha.view.page() is not antiga

    def chegou():
        ilha.ponte.ping_web.emit()
        return (_js_pagina(ilha, "window.__hb_vivo || 0") or 0) > 0

    assert esperar_ate(chegou, s=20)
    ilha.shutdown()
    ilha.close()


def test_comandos_de_sistema_nao_congelam_a_interface(tmp_path, monkeypatch):
    """volume/brilho/energia usam PowerShell (segundos): não podem rodar na thread da ilha."""
    from pestinha.automacao import sistema as sistema_mod
    app, ponte, avisos = _ponte_com_fluxo(tmp_path)

    def volume_lento(comando="ver", nivel=None, **kw):
        time.sleep(0.3)
        return "Volume em 50%."

    monkeypatch.setattr(sistema_mod, "volume", volume_lento)
    inicio = time.monotonic()
    ponte._agir_voz({"acao": "volume", "comando": "ver"}, "como tá o volume")
    assert time.monotonic() - inicio < 0.25              # a interface não espera o PowerShell
    assert esperar_ate(lambda: any("Volume em 50" in str(a.get("texto", "")) for a in avisos))
    assert ponte._ultima_resposta_acao == "Volume em 50%."
    ponte.shutdown()


def test_plano_livre_roda_fora_da_interface(tmp_path, monkeypatch):
    """executar_plano síncrono na UI congelava a ilha (UIA, rede, pc.abrir); agora é worker."""
    import pestinha.ui.web_bridge as wb
    app, ponte, avisos = _ponte_com_fluxo(tmp_path)
    chamou = threading.Event()

    def plano_lento(registro, passos, pedir_permissao, limite=8):
        time.sleep(0.3)
        chamou.set()
        return [{"ferramenta": "musica_atual", "ok": True, "resultado": "Tocando nada."}]

    monkeypatch.setattr(wb, "executar_plano", plano_lento)
    inicio = time.monotonic()
    ponte._plano_recebido("que música tá", '{"passos":[{"ferramenta":"musica_atual","args":{}}]}')
    assert time.monotonic() - inicio < 0.25
    assert chamou.wait(3)
    assert esperar_ate(lambda: any("Tocando nada" in str(a.get("texto", "")) for a in avisos))
    ponte.shutdown()


def test_continuar_plano_confirmado_tambem_sai_da_interface(tmp_path, monkeypatch):
    """O plano aprovado no balão também não pode rodar síncrono na UI."""
    import pestinha.ui.web_bridge as wb
    from tests.test_agente_ferramentas import PLANO_MUSICA_E_FECHAR
    app, ponte, avisos = _ponte_com_fluxo(tmp_path)
    chamou = threading.Event()

    def plano_lento(registro, passos, pedir_permissao, limite=8):
        chamou.set()
        time.sleep(0.3)
        return [{"ferramenta": "fechar_app", "ok": True, "resultado": "Fechei."}]

    monkeypatch.setattr(wb, "executar_plano", plano_lento)
    ponte._plano_recebido("pula e fecha", PLANO_MUSICA_E_FECHAR)
    inicio = time.monotonic()
    ponte.confirmar_voz(True)
    assert time.monotonic() - inicio < 0.25
    assert chamou.wait(3)
    assert esperar_ate(lambda: any("Fechei." in str(a.get("texto", "")) for a in avisos))
    ponte.shutdown()


def test_ferramenta_qt_do_plano_volta_para_a_interface(tmp_path):
    """No worker do plano, ação que toca Qt (abrir_aba) é devolvida à thread da interface."""
    app, ponte, _ = _ponte_com_fluxo(tmp_path)
    resultado = []
    fio = threading.Thread(target=lambda: resultado.append(
        ponte._executar_cfg_em_thread({"acao": "abrir_aba", "aba": "notas"})))
    fio.start()
    assert esperar_ate(lambda: bool(resultado), s=5)
    fio.join(3)
    assert resultado == ["Abri a aba notas."]
    ponte.shutdown()
