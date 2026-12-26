"""Hub por categorias e a aba Funções: um painel com cena para cada coisa que o app faz."""
import json

import pytest

from tests.test_web_island import FakeApp, _js, _js_pagina, _qt, web_island

pytestmark = pytest.mark.skipif(not web_island.WEB_OK, reason="PySide6-WebEngine não instalado")


def test_hub_por_categorias_com_painel_para_cada_funcao(tmp_path):
    from pestinha.ui.web_bridge import ABAS_COMPACTA, HUB_CHAVES
    from tests.test_ilha_abas_fora import _esperar
    from tests.test_hub_musica import _esperar_hub, _js_hub
    _qt()
    app = FakeApp(tmp_path)
    ilha = web_island.WebIlha(app)
    ilha.ponte._pedir_midia = lambda: None
    ilha.ponte._timer_midia.stop()
    ilha.show()
    _js(ilha, "1")
    _js_pagina(ilha, "document.querySelector('.dock button[data-vista=\"hub\"]').click(); 1")
    hub = _esperar_hub(ilha)
    _esperar()
    d = json.loads(_js_hub(hub, """(() => {
      [...document.querySelectorAll('#hub-lateral button')].find(b => b.textContent.includes('Funções')).click();
      const cartoes = [...document.querySelectorAll('.hub-page-card')];
      return JSON.stringify({
        categorias: [...document.querySelectorAll('#hub-lateral .hub-cat')].map(c => c.textContent),
        total: cartoes.length,
        semCena: cartoes.filter(c => !c.querySelector('.cena > *')).map(c => c.dataset.funcao),
        abas: window.HUB_FUNCOES.map(f => f.aba).filter(Boolean),
        chaves: window.HUB_FUNCOES.map(f => f.chave).filter(Boolean) });
    })()"""))
    assert {"Inteligência virtual", "Visual", "Bem-estar", "Conexões"} <= set(d["categorias"])
    assert d["total"] >= 35 and d["semCena"] == []
    assert set(ABAS_COMPACTA) <= set(d["abas"]), set(ABAS_COMPACTA) - set(d["abas"])
    assert set(d["chaves"]) <= HUB_CHAVES, set(d["chaves"]) - HUB_CHAVES
    d = json.loads(_js_hub(hub, """(() => {
      [...document.querySelectorAll('.fn-filtro')].find(b => b.textContent.startsWith('Canais')).click();
      const filtrados = [...document.querySelectorAll('.hub-page-card')].map(c => c.dataset.funcao);
      document.querySelector('.hub-page-card[data-funcao="telegram"]').click();
      const det = document.querySelector('.fn-detalhe');
      const texto = det.textContent;
      det.querySelector('[data-acao="chave"]').click();
      return JSON.stringify({ filtrados, texto });
    })()"""))
    assert "telegram" in d["filtrados"] and len(d["filtrados"]) < 8
    for trecho in ("O que dá para fazer", "Como pedir", "Cuidados"):
        assert trecho in d["texto"]
    _esperar(300)
    assert app.perms["telegram_ativo"] is True
    for grupo, esperado in (("Bem-estar", "Registrar minha rotina"), ("Privacidade", "Histórico do clipboard"),
                            ("Aparência", "Skins")):
        texto = _js_hub(hub, f"""(() => {{
          [...document.querySelectorAll('#hub-lateral button')].find(b => b.textContent.includes('{grupo}')).click();
          return document.querySelector('#hub-lista').textContent; }})()""")
        assert esperado in texto, grupo
    ilha.shutdown()
    ilha.close()
