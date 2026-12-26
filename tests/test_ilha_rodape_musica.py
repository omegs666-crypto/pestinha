"""Ilha no rodapé abre com um clique, a música cabe na ilha e o pet volta para dormir pelo menu."""
import json

import pytest

from tests.test_30_bugs import mundo  # noqa: F401
from tests.test_web_island import FakeApp, _js, _js_pagina, _qt, web_island

CAPA = ("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='300' height='300'>"
        "<rect width='300' height='300' fill='yellow'/></svg>")


def test_voltar_a_dormir_na_ilha(mundo, monkeypatch):
    b = mundo.b
    monkeypatch.setattr(b, "_ilha_solo_ativa", lambda: True)
    b._solo_livre, b._voltando = True, False
    b.voltar_a_dormir_na_ilha()
    assert b._voltando and b.pet.body.held


def test_clique_na_capsula_abre_e_capa_fica_dentro(tmp_path):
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
    _js_pagina(ilha, "document.querySelector('#barra .meio').click(); 1")
    _esperar(900)
    assert "aberto" in _js_pagina(ilha, "document.querySelector('#nucleo').className")
    ilha.ponte.midia.emit(json.dumps({"app": "Spotify", "titulo": "Idol", "artista": "YOASOBI", "tocando": True,
                                      "duracao": 210, "posicao": 30, "volume": .6, "capa": CAPA,
                                      "letras": ["um", "dois"], "letra_atual": 1}))
    _js_pagina(ilha, "window.nucleoDebug.mostrarVista('musica'); 1")
    _esperar(900)
    for passo in ("", "document.querySelector('#mus-exp').click();"):
        _js_pagina(ilha, passo + " 1")
        _esperar(900)
        d = json.loads(_js_pagina(ilha, """(() => {
          const r = s => document.querySelector(s).getBoundingClientRect();
          return JSON.stringify({ barra: r('#barra').bottom, ilha: r('#nucleo'), capa: r('#mus-capa'), vol: r('#mus-volume') });
        })()"""))
        assert d["capa"]["top"] >= d["barra"] - 1, d
        assert d["vol"]["bottom"] <= d["ilha"]["bottom"] - 8, d
        sobra_cima, sobra_baixo = d["capa"]["top"] - d["barra"], d["ilha"]["bottom"] - d["vol"]["bottom"]
        assert abs(sobra_cima - sobra_baixo) < 40, d
    ilha.shutdown()
    ilha.close()
