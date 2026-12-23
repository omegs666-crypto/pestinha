"""A reação de escuta do Jorge amarelo: anel de atenção, mãos às orelhas, olhos pulsando e luz de gravação."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ILHA = (ROOT / "pestinha" / "ui" / "web" / "ilha.js").read_text(encoding="utf-8")


def test_escuta_tem_marcadores_de_animacao_proprios():
    assert ILHA.count("escutando") >= 6  # estado, mãos, anel, luz, olhos e o humor


def test_escuta_mao_sobe_para_a_orelha_e_luz_de_gravacao():
    assert "alvoEsq.y = 27" in ILHA and "alvoDir.y = 27" in ILHA
    assert "#ff5a6e" in ILHA


def test_cache_do_ilha_js_foi_atualizado():
    html = (ROOT / "pestinha" / "ui" / "web" / "index.html").read_text(encoding="utf-8")
    assert "ilha.js?v=2026-12-21-escuta-oknucleo" in html


def test_faixa_de_escuta_fica_dentro_da_ilha_e_liga_com_o_microfone():
    css = (ROOT / "pestinha" / "ui" / "web" / "ilha.css").read_text(encoding="utf-8")
    inicio = css.index("#nucleo-ondas {")
    bloco = css[inicio:css.index("}", inicio)]
    assert "left: calc(50% + 44px)" in bloco and "width: 60px" in bloco
    assert "background:" not in bloco and "inset: 0" not in bloco   # deixa o orbe central visível
    assert ".nucleo.ouvindo #orbe" in css and "left: 50%" in css
    # a escuta acende só com a palavra "Ok Núcleo" (humor 'escutando'): a escuta contínua
    # deixa o microfone sempre aberto, então animar por volume ligava com qualquer fala
    assert "micFalaAte" not in ILHA and "atualizarOuvindo" in ILHA and "ouvindoNucleo" in ILHA
    html = (ROOT / "pestinha" / "ui" / "web" / "index.html").read_text(encoding="utf-8")
    segmento = html[html.index('id="nucleo-ondas"'):html.index("</span>", html.index('id="nucleo-ondas"'))]
    assert segmento.count("<i></i>") == 11
