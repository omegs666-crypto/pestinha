"""O que a IA fala aparece na ilha fechada, e o orbe não sai do centro para isso."""
import json
import time

from pestinha.ui import web_island
from tests.test_web_island import FakeApp, _js, _js_pagina, _qt

LONGA = " ".join(f"palavra{i}" for i in range(90)) + " fim."


def _espera(segundos):
    fim = time.monotonic() + segundos
    while time.monotonic() < fim:
        _qt().processEvents()
        time.sleep(.02)


def test_legenda_da_fala_passa_no_balao_e_orbe_fica_no_centro(tmp_path):
    _qt()
    app = FakeApp(tmp_path)
    app.perms["escuta_jorge"] = False
    ilha = web_island.WebIlha(app)
    ilha.show()
    _js(ilha, "1")
    _espera(2.5)
    centro = ("(() => { const n = document.querySelector('.nucleo').getBoundingClientRect(),"
              " o = document.querySelector('#orbe').getBoundingClientRect();"
              " return Math.abs((o.left + o.width / 2) - (n.left + n.width / 2)); })()")
    ilha.ponte.modo_jorge.emit(True)
    _espera(1.2)
    assert _js_pagina(ilha, centro) < 6

    ilha.ponte.envelope.emit(json.dumps({"duracao": 3.0, "valores": [.5] * 72, "texto": LONGA}))
    _espera(.8)
    texto = "document.querySelector('#balao-txt')"
    assert _js_pagina(ilha, "document.querySelector('#balao').classList.contains('ativo')")
    assert _js_pagina(ilha, f"{texto}.textContent") == LONGA
    assert _js_pagina(ilha, f"{texto}.clientHeight") < _js_pagina(ilha, f"{texto}.scrollHeight")     # cortado em poucas linhas
    inicio = _js_pagina(ilha, f"{texto}.scrollTop")
    _espera(2.0)
    assert _js_pagina(ilha, f"{texto}.scrollTop") > inicio                                     # e passando
    _espera(3.0)
    assert not _js_pagina(ilha, "document.querySelector('#balao').classList.contains('legenda')")
    ilha.ponte.shutdown()


def test_envelope_leva_o_texto_falado(tmp_path, monkeypatch):
    from pestinha.ui import web_bridge
    from tests.test_jorge_voz import _ponte_com_fluxo
    app, ponte, _ = _ponte_com_fluxo(tmp_path)
    monkeypatch.setattr(web_bridge, "envelope_wav", lambda dados: {"duracao": 1.0, "valores": [1.0]})
    recebidos = []
    ponte.envelope.connect(recebidos.append)
    ponte._ultimo_texto = "Olá, sou eu falando."
    ponte._envelope_fala(b"wav")
    assert json.loads(recebidos[-1])["texto"] == "Olá, sou eu falando."
    ponte.shutdown()
