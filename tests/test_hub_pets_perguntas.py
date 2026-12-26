"""Hub: pet no banner (arrastável), "Pergunte ao Núcleo" e ícones de app."""
import json
from pathlib import Path

import pytest

from tests.test_web_island import FakeApp, _js, _js_pagina, _qt, web_island

pytestmark = pytest.mark.skipif(not web_island.WEB_OK, reason="PySide6-WebEngine não instalado")

RAIZ = Path(__file__).resolve().parents[1]


def _abrir_aba(hub, js_hub, nome):
    js_hub(hub, f"""[...document.querySelectorAll('#hub-lateral button')]
      .find(b => b.querySelector('b').textContent === '{nome}').click(); 1""")


def test_cores_dos_pets_no_hub_seguem_os_arquivos():
    js = (RAIZ / "pestinha/ui/web/hub-pets.js").read_text(encoding="utf-8")
    aparencia = json.loads((RAIZ / "pets/jorge.json").read_text(encoding="utf-8"))["aparencia"]
    for chave in ("moldura", "casca", "tela", "olho", "brilho"):
        assert aparencia[chave] in js, chave


def test_banner_perguntas_e_icones(tmp_path):
    from tests.test_hub_musica import _esperar_hub, _js_hub
    from tests.test_ilha_abas_fora import _esperar
    _qt()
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

    categoria = json.loads(_js_hub(hub, """(() => {
      const mapa = {}; let atual = '';
      for (const n of document.querySelector('#hub-lateral').children)
        if (n.classList.contains('hub-cat')) atual = n.textContent; else mapa[n.querySelector('b').textContent] = atual;
      return JSON.stringify(mapa); })()"""))
    assert categoria["Bryan"] == categoria["Jorge"] == "Meu pet"
    assert "gradient" in _js_hub(hub, "document.querySelector('#hub-lateral .hub-ico').style.backgroundImage")

    elenco = "JSON.stringify(window.hubFantasma.elenco())"
    _abrir_aba(hub, _js_hub, "Bryan")
    _esperar(400)
    antes = json.loads(_js_hub(hub, elenco))
    assert [p["nome"] for p in antes] == ["bryan"]

    _js_hub(hub, """(() => {
      const tela = document.querySelector('.hero-troupe'), r = tela.getBoundingClientRect();
      const p = window.hubFantasma.elenco()[0];
      const solta = (tipo, x, y) => tela.dispatchEvent(new PointerEvent(tipo,
        { bubbles: true, pointerId: 1, clientX: r.left + x, clientY: r.top + y }));
      solta('pointerdown', p.x, p.y); solta('pointermove', 200, 60);
      return 1; })()""")
    _esperar(150)
    preso = json.loads(_js_hub(hub, elenco))[0]
    assert abs(preso["x"] - 200) < 40 and preso["preso"]
    _js_hub(hub, "document.querySelector('.hero-troupe').dispatchEvent(new PointerEvent('pointerup', {bubbles: true, pointerId: 1})); 1")

    _abrir_aba(hub, _js_hub, "Música")
    _esperar(300)
    assert [p["nome"] for p in json.loads(_js_hub(hub, elenco))] == ["fantasma"] * 3
    d = json.loads(_js_hub(hub, """JSON.stringify({
      cta: document.querySelector('#hub-cta').textContent,
      itens: document.querySelectorAll('#hub-lista .hub-item').length,
      botoes: document.querySelectorAll('#hub-lista .hub-item .hub-perguntar').length })"""))
    assert d["cta"].startswith("Pergunte ao Núcleo")
    assert d["itens"] and d["botoes"] == d["itens"]

    _js_hub(hub, """[...document.querySelectorAll('#hub-lista .hub-item')]
      .find(i => i.textContent.includes('Cartão de música')).querySelector('.hub-perguntar').click(); 1""")
    _esperar(600)
    conversa = _js_pagina(ilha, "document.querySelector('#mensagens').textContent")
    assert "Cartão de música" in conversa and "O que dá para fazer" in conversa
    ilha.shutdown()
    ilha.close()
