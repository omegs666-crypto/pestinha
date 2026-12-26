"""Ilha compacta: lembretes, busca, prateleira, clipboard, tempo de tela, tarefas, wallpapers e a vista."""
import json
import sys
from datetime import date, datetime
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import pytest  # noqa: E402
from PySide6.QtCore import QEventLoop, QTimer  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from pestinha.compacta import lembretes as lem  # noqa: E402
from pestinha.compacta import wallpapers  # noqa: E402
from pestinha.compacta.busca import Busca  # noqa: E402
from pestinha.compacta.clipboard import Historico  # noqa: E402
from pestinha.compacta.prateleira import Prateleira  # noqa: E402
from pestinha.compacta.tarefas import Tarefas  # noqa: E402
from pestinha.compacta.tempo_tela import TempoTela  # noqa: E402

AGORA = datetime(2026, 12, 10, 14, 0)     # uma quinta-feira


@pytest.mark.parametrize("texto, esperado, quando", [
    ("ligar pra mãe 18h", "ligar pra mãe", datetime(2026, 12, 10, 18, 0)),
    ("dentista amanhã 9:30", "dentista", datetime(2026, 12, 11, 9, 30)),
    ("relatório sexta 10h", "relatório", datetime(2026, 12, 11, 10, 0)),
    ("chá em 5 min", "chá", datetime(2026, 12, 10, 14, 5)),
    ("call mum 6pm", "call mum", datetime(2026, 12, 10, 18, 0)),
    ("water the plants at 7 pm", "water the plants", datetime(2026, 12, 10, 19, 0)),
    ("reunião 25/12 às 15", "reunião", datetime(2026, 12, 25, 15, 0)),
    ("tomar remédio 8h", "tomar remédio", datetime(2026, 12, 11, 8, 0)),     # já passou hoje: amanhã
    ("show depois de amanhã 21:00", "show", datetime(2026, 12, 12, 21, 0)),
])
def test_lembrete_entende_linguagem_natural(texto, esperado, quando):
    assert lem.entender(texto, AGORA) == {"texto": esperado, "quando": quando}


def test_lembrete_sem_hora_nao_vira_lembrete_e_dia_escolhido_vale():
    assert lem.entender("comprar pão", AGORA) is None
    assert lem.entender("", AGORA) is None
    assert lem.entender("pagar conta 10h", AGORA, date(2026, 12, 20))["quando"] == datetime(2026, 12, 20, 10, 0)


def test_lembretes_persistem_e_avisam_uma_vez(tmp_path):
    lista = lem.Lembretes(tmp_path / "l.json")
    item = lista.adicionar("chá em 5 min", AGORA)
    assert item and lem.Lembretes(tmp_path / "l.json").itens[0]["texto"] == "chá"
    assert lista.vencidos(datetime(2026, 12, 10, 14, 4)) == []
    assert [i["id"] for i in lista.vencidos(datetime(2026, 12, 10, 14, 6))] == [item["id"]]
    assert lista.vencidos(datetime(2026, 12, 10, 15, 0)) == []
    assert lista.remover(item["id"]) and not lista.itens


def test_busca_lista_apps_configuracoes_e_lembra_recentes(tmp_path):
    menu = tmp_path / "ProgramData" / "Microsoft" / "Windows" / "Start Menu" / "Programs"
    menu.mkdir(parents=True)
    (menu / "Spotify.lnk").write_text("x")
    (menu / "Desinstalar Spotify.lnk").write_text("x")
    busca = Busca(tmp_path / "rec.json", ambiente={"ProgramData": str(tmp_path / "ProgramData")})
    nomes = [r["nome"] for r in busca.buscar("spot")]
    assert nomes == ["Spotify"]
    assert [r["tipo"] for r in busca.buscar("blue")] == ["config"]
    achado = busca.buscar("spoti")[0]
    assert busca.item(achado["id"]) is achado and busca.item("inventado") is None
    busca.lembrar(achado)
    assert [r["nome"] for r in Busca(tmp_path / "rec.json", ambiente={}).buscar("")] == ["Spotify"]
    busca.esquecer()
    assert busca.buscar("") == []


def test_prateleira_lembra_caminhos_existentes(tmp_path):
    foto = tmp_path / "foto.png"
    foto.write_bytes(b"\x89PNG")
    prateleira = Prateleira(tmp_path / "p.json")
    assert prateleira.adicionar([str(foto), str(foto), str(tmp_path / "nao-existe.txt")]) == 1
    item = prateleira.listar()[0]
    assert item["imagem"] and item["url"].startswith("file:")
    foto.unlink()
    assert prateleira.listar() == []


def test_clipboard_fixa_e_limpa(tmp_path):
    hist = Historico(tmp_path / "c.json")
    assert hist.adicionar("um") and hist.adicionar("dois") and not hist.adicionar("   ")
    hist.adicionar("um")
    assert [i["texto"] for i in hist.itens] == ["um", "dois"]
    hist.fixar(hist.itens[1]["id"])
    hist.limpar()
    assert [i["texto"] for i in hist.itens] == ["dois"]


def test_tempo_de_tela_soma_por_dia(tmp_path):
    tempo = TempoTela(tmp_path / "t.json")
    hoje = date(2026, 12, 10)
    tempo.somar("Spotify", 600, hoje)
    tempo.somar("Code", 1200, hoje)
    tempo.somar("Spotify", 60, hoje)
    resumo = tempo.resumo(hoje)
    assert resumo["hoje"] == 1860 and resumo["apps"][0] == {"nome": "Code", "segundos": 1200}
    assert len(resumo["semana"]) == 7 and resumo["semana"][-1]["segundos"] == 1860
    tempo.salvar()
    assert (tmp_path / "t.json").exists()
    apagado = TempoTela(tmp_path / "apagado" / "t.json")
    apagado.somar("Code", 5, hoje)
    apagado.salvar()
    assert not (tmp_path / "apagado").exists()          # pasta de dados apagada não é recriada


def test_tarefas_nao_encerra_o_proprio_app_nem_o_sistema():
    import os
    tarefas = Tarefas()
    assert tarefas.protegido(os.getpid(), "python.exe")
    assert tarefas.protegido(1234, "explorer.exe")
    assert not tarefas.encerrar(os.getpid())
    assert "processos" in tarefas.listar()


def test_conversor_separa_formatos_e_nunca_reutiliza_o_nome_existente(tmp_path):
    from pestinha.compacta.ferramentas import caminho_livre, formatos_destino, opcoes_conversao

    original = tmp_path / "foto.png"
    original.write_bytes(b"orig")
    (tmp_path / "foto.jpg").write_bytes(b"existente")
    assert "png" not in formatos_destino(original)
    assert caminho_livre(tmp_path, "foto", "jpg").name == "foto (2).jpg"
    assert original.read_bytes() == b"orig"
    assert opcoes_conversao(original) == formatos_destino(original, opcoes_conversao(original))


def test_conversor_real_mantem_original_e_cria_a_imagem_de_destino(tmp_path):
    from PySide6.QtGui import QImage
    from pestinha.compacta.ferramentas import converter_imagem

    original = tmp_path / "foto.png"
    imagem = QImage(8, 8, QImage.Format.Format_RGB32)
    imagem.fill(0xFF336699)
    assert imagem.save(str(original), "PNG")
    bytes_originais = original.read_bytes()
    destino = converter_imagem(original, "jpg")
    assert destino.suffix == ".jpg" and destino.is_file()
    assert original.read_bytes() == bytes_originais


def test_wallpapers_urls_livres_e_wallpaper_engine_local(tmp_path):
    assert wallpapers.url_picsum("ps-1015", 1920, 1080) == "https://picsum.photos/id/1015/1920/1080"
    assert wallpapers.url_picsum("diario", 800, 600, date(2026, 12, 10)).endswith("/seed/pestinha-2026-12-10/800/600")
    assert wallpapers.url_picsum("../../x", 1, 1) is None
    item = tmp_path / "steamapps" / "workshop" / "content" / "431960" / "123"
    item.mkdir(parents=True)
    (item / "project.json").write_text(json.dumps({"title": "Lago", "type": "Video", "preview": "preview.gif"}), "utf-8")
    (item / "preview.gif").write_bytes(b"GIF89a")
    exe = tmp_path / "steamapps" / "common" / "wallpaper_engine"
    exe.mkdir(parents=True)
    (exe / "wallpaper64.exe").write_bytes(b"")
    itens, executavel = wallpapers.wallpaper_engine([tmp_path])
    assert itens[0]["autor"] == "Lago" and itens[0]["tipo"] == "video" and executavel.endswith("wallpaper64.exe")


def test_ponte_compacta_so_abre_o_que_listou(tmp_path, monkeypatch):
    QApplication.instance() or QApplication([])
    from pestinha.ui import compacta_bridge as cb
    abertos = []
    app = SimpleNamespace(paths=SimpleNamespace(memory=tmp_path), perms={})
    ponte = cb.Compacta(app)
    monkeypatch.setattr(ponte, "_abrir_url", abertos.append)
    ponte.abrir_ia("claude")
    ponte.abrir_ia("https://malicioso")
    ponte.abrir_atalho("wifi")
    ponte.abrir_atalho("cmd.exe")
    assert abertos == ["https://claude.ai/", "ms-settings:network-wifi"]
    ias = json.loads(ponte.listar_ias())
    assert len(ias) == 14 and ias[0]["logo"] == "marcas/chatgpt.svg"
    assert json.loads(ponte.adicionar_lembrete("chá em 5 min", ""))["texto"] == "chá"
    ponte.salvar_notas("oi")
    assert ponte.ler_notas() == "oi"
    ponte.abrir_resultado("r999", False)          # id desconhecido: nada acontece
    ponte.parar()


@pytest.mark.skipif(not __import__("pestinha.ui.web_island", fromlist=["WEB_OK"]).WEB_OK, reason="sem QtWebEngine")
def test_ilha_compacta_abre_pequena_e_mostra_as_abas(tmp_path):
    from pestinha.ui import web_island
    from tests.test_web_island import FakeApp, _js, _js_pagina
    QApplication.instance() or QApplication([])
    app = FakeApp(tmp_path)
    app.perms["ilha_estilo"] = "compacta"
    ilha = web_island.WebIlha(app)
    ilha.show()
    _js(ilha, "1")
    ilha.ponte._emitir_estado()
    _js_pagina(ilha, "window.nucleoDebug.abrir(true); 1")
    espera = QEventLoop()
    QTimer.singleShot(900, espera.quit)
    espera.exec()
    dados = json.loads(_js_pagina(ilha, """JSON.stringify({
        vista: document.querySelector('#nucleo').dataset.vista,
        largura: document.querySelector('#nucleo').getBoundingClientRect().width,
        abas: document.querySelectorAll('.cp-abas button[data-aba]').length,
        dock: getComputedStyle(document.querySelector('#dock')).display,
        musica: !document.querySelector('.cp-painel[data-aba="musica"]').hidden })"""))
    assert dados["vista"] == "compacto" and dados["abas"] == 21 and dados["musica"]
    assert _js_pagina(ilha, """(() => {
      window.nucleoCompacta.abrirBusca();
      return document.querySelector('#nucleo').dataset.vista === 'compacto'
        && document.querySelector('.cp-painel[data-aba="busca"]').hidden === false
        && window.nucleoCompacta.aba() === 'busca';
    })()""") is True
    assert dados["largura"] == 680 and dados["dock"] == "none"
    _js_pagina(ilha, "window.nucleoCompacta.mostrarAba('calendario'); 1")
    dias = _js_pagina(ilha, "document.querySelectorAll('#cp-cal-grade button').length")
    assert dias == 42
    ilha.close()


@pytest.mark.skipif(not __import__("pestinha.ui.web_island", fromlist=["WEB_OK"]).WEB_OK, reason="sem QtWebEngine")
def test_vistas_antigas_viraram_abas_da_compacta(tmp_path):
    """monitor/som/painel/grade/fluxos/cerebro eram vistas grandes; agora são abas da compacta."""
    from pestinha.ui import web_island
    from tests.test_web_island import FakeApp, _js, _js_pagina
    QApplication.instance() or QApplication([])
    ilha = web_island.WebIlha(FakeApp(tmp_path))
    ilha.show()
    _js(ilha, "1")
    _js_pagina(ilha, "window.nucleoDebug.abrir(true); 1")
    espera = QEventLoop()
    QTimer.singleShot(900, espera.quit)
    espera.exec()
    for nome in ("monitor", "som", "painel", "grade", "fluxos", "cerebro"):
        dados = json.loads(_js_pagina(ilha, f"""JSON.stringify((() => {{
            window.nucleoDebug.mostrarVista('{nome}');
            return {{ vista: document.querySelector('#nucleo').dataset.vista,
                aba: window.nucleoCompacta.aba(),
                visivel: !document.querySelector('.cp-painel[data-aba="{nome}"]').hidden }};
        }})())"""))
        assert dados == {"vista": "compacto", "aba": nome, "visivel": True}, nome
    # os seis painéis aparecem como toggles no Hub, no grupo "Abas da compacta"
    from tests.test_hub_musica import _esperar_hub, _js_hub
    _js_pagina(ilha, "document.querySelector('.dock button[data-vista=\"hub\"]').click(); 1")
    vista_hub = _esperar_hub(ilha)
    _js_hub(vista_hub, """[...document.querySelectorAll('#hub-lateral button')]
        .find(b => b.textContent.includes('Abas')).click(); 1""")
    espera = QEventLoop()
    QTimer.singleShot(400, espera.quit)
    espera.exec()
    titulos = json.loads(_js_hub(vista_hub,
        "JSON.stringify([...document.querySelectorAll('.hub-item-titulo b')].map(e => e.textContent))"))
    for rotulo in ("Monitor", "Gravador", "Painel do pet", "Widgets", "Fluxos", "Cérebro"):
        assert rotulo in titulos, rotulo
    ilha.close()
