"""Ilha de altura fixa: cresce para os lados, com a barra de abas do lado de fora."""
import json

import pytest
from PySide6.QtCore import QEventLoop, QTimer

from tests.test_web_island import FakeApp, _js, _js_pagina, _qt, web_island

pytestmark = pytest.mark.skipif(not web_island.WEB_OK, reason="PySide6-WebEngine não instalado")


def _esperar(ms=700):
    laco = QEventLoop()
    QTimer.singleShot(ms, laco.quit)
    laco.exec()


MEDIR = """(() => {
  const n = document.querySelector('#nucleo').getBoundingClientRect();
  const barra = document.querySelector('#cp-abas');
  const b = barra.getBoundingClientRect();
  return JSON.stringify({ w: Math.round(n.width), h: Math.round(n.height), base: n.bottom,
    fora: !document.querySelector('#nucleo').contains(barra), topoBarra: b.top, baseBarra: b.bottom,
    visivel: getComputedStyle(barra).visibility === 'visible', tela: innerHeight });
})()"""


def test_todas_as_abas_tem_a_mesma_altura_e_a_barra_fica_fora(tmp_path):
    _qt()
    ilha = web_island.WebIlha(FakeApp(tmp_path))
    ilha.show()
    _js(ilha, "nucleoDebug.abrir(true); nucleoDebug.mostrarVista('compacto'); 1")
    larguras = {}
    for aba in ("busca", "tradutor", "chat", "grade", "controles", "monitor"):
        _js_pagina(ilha, f"window.nucleoCompacta.mostrarAba('{aba}'); 1")
        _esperar()
        d = json.loads(_js_pagina(ilha, MEDIR))
        larguras[aba] = d["w"]
        assert d["h"] == 460, (aba, d)
        assert d["fora"] and d["visivel"], d
        assert d["topoBarra"] >= d["base"] and d["baseBarra"] <= d["tela"], d
    assert larguras["grade"] > larguras["chat"] > larguras["busca"]
    assert ilha._regiao.bottom() >= d["baseBarra"] - 2        # a barra é clicável
    _js_pagina(ilha, "nucleoDebug.abrir(false); 1")
    _esperar()
    assert json.loads(_js_pagina(ilha, MEDIR))["visivel"] is False
    ilha.shutdown()
    ilha.close()
