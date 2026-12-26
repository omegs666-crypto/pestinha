"""Música na ilha, leitura do conteúdo, pet fora da tela, pasta do Obsidian e lembretes de bem-estar."""
import json

import pytest

from pestinha.compacta.bem_estar import Pausas
from tests.test_web_island import FakeApp, _js, _js_pagina, _qt, web_island

MIDIA = {"app": "Spotify", "titulo": "Idol", "artista": "YOASOBI", "tocando": True, "duracao": 210,
         "posicao": 30, "volume": .6, "letras": ["primeira", "segunda linha"], "letra_atual": 1}


def test_pausas_so_contam_uso_continuo():
    perms = {"lembrete_agua": True, "lembrete_pausa": True, "lembrete_olhos": False}
    p = Pausas()
    assert p.tick(0, 0, perms) == []
    avisos = [a for minuto in range(1, 61) for a in p.tick(minuto * 60, 0, perms)]
    assert sum("água" in a for a in avisos) == 1 and sum("pausa" in a for a in avisos) == 1
    p.tick(61 * 60, 600, perms)                       # saiu da mesa: zera a contagem
    assert [a for minuto in range(62, 100) for a in p.tick(minuto * 60, 0, perms)] == []


def test_ilha_musica_texto_e_volume(tmp_path):
    if not web_island.WEB_OK:
        pytest.skip("PySide6-WebEngine não instalado")
    from tests.test_ilha_abas_fora import _esperar
    _qt()
    app = FakeApp(tmp_path)
    app.perms["escuta_jorge"] = False
    ilha = web_island.WebIlha(app)
    ilha.ponte._pedir_midia = lambda: None
    ilha.ponte._timer_midia.stop()
    ilha.show()
    _js(ilha, "1")
    _esperar(1200)
    ilha.ponte.midia.emit(json.dumps(MIDIA))
    _esperar(900)
    faixa = _js_pagina(ilha, "document.querySelector('#faixa-musica').offsetParent ? document.querySelector('#faixa-musica').textContent : ''")
    assert "Idol" in faixa and "segunda linha" in faixa
    alturas = json.loads(_js_pagina(ilha, """(() => {
      for (let i = 0; i < 6; i++) window.nucleoDebug.niveis({ rms: .2, pico: .8,
        bandas: Array.from({ length: 24 }, (_, n) => n % 6 === 0 ? .9 : .55) });
      return JSON.stringify([...document.querySelectorAll('#faixa-musica .balao-vibra i')]
        .map(b => Number(b.style.getPropertyValue('--nivel')))); })()"""))
    assert max(alturas) - min(alturas) > .25, alturas
    _js_pagina(ilha, "window.nucleoDebug.abrir(true); window.nucleoDebug.mostrarVista('musica'); 1")
    _esperar(900)
    assert _js_pagina(ilha, "document.querySelector('#mus-volume').offsetParent ? document.querySelector('#mus-volume').value : ''") == "60"
    _js_pagina(ilha, "window.nucleoDebug.mostrarVista('compacto'); window.nucleoCompacta.mostrarAba('calendario'); 1")
    _esperar(900)
    assert float(_js_pagina(ilha, "getComputedStyle(document.querySelector('.cp-painel[data-aba=\"calendario\"]')).zoom")) >= 1.2
    _js_pagina(ilha, "window.nucleoIlha.abrir ? 1 : 1; window.nucleoDebug.abrir(false); window.nucleoIlha.abertura(); 1")
    _esperar(500)
    assert _js_pagina(ilha, "document.querySelector('#abertura').hidden") is False
    _esperar(3500)
    assert _js_pagina(ilha, "document.querySelector('#abertura').hidden") is True
    ilha.shutdown()
    ilha.close()


def test_hub_tem_pet_fora_da_tela_rede_neural_e_vault(tmp_path):
    if not web_island.WEB_OK:
        pytest.skip("PySide6-WebEngine não instalado")
    from pestinha.ui.web_bridge import HUB_CHAVES
    from tests.test_hub_musica import _esperar_hub, _js_hub
    from tests.test_ilha_abas_fora import _esperar
    _qt()
    assert {"pet_na_tela", "lembrete_agua", "lembrete_pausa", "lembrete_olhos"} <= HUB_CHAVES
    app = FakeApp(tmp_path)
    app.perms["escuta_jorge"] = False
    ilha = web_island.WebIlha(app)
    ilha.ponte._pedir_midia = lambda: None
    ilha.ponte._timer_midia.stop()
    ilha.show()
    _js(ilha, "1")
    _js_pagina(ilha, "document.querySelector('.dock button[data-vista=\"hub\"]').click(); 1")
    hub = _esperar_hub(ilha)
    _esperar()
    texto = _js_hub(hub, """(() => {
      [...document.querySelectorAll('#hub-lateral button')].find(b => b.querySelector('b').textContent === 'Bryan').click();
      return document.querySelector('#hub-lista').textContent; })()""")
    for esperado in ("Bryan na tela", "Mostrar a rede neural do meu pet", "Sair da ilha", "Emoções e fluxos",
                     "Escolher pasta"):
        assert esperado in texto, esperado
    ilha.shutdown()
    ilha.close()
