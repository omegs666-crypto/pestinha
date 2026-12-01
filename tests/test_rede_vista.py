import pytest

from pestinha.ui.rede_vista import ZOOM_MAX, ZOOM_MIN, Vista


def vista_com_dois_nos():
    v = Vista()
    v.nos = {"a": (0.0, 0.0), "b": (300.0, 100.0)}
    v.tamanhos = {"a": (100.0, 40.0), "b": (100.0, 40.0)}
    v.ligacoes = [("a", "b")]
    return v


def test_expandir_guarda_tamanho_e_respeita_a_tela():
    v = Vista()
    assert v.alternar_expansao((600, 400), (1920, 1080)) == (1500, 900)
    assert v.expandida
    assert v.alternar_expansao((1500, 900), (1920, 1080)) == (600, 400)
    assert not v.expandida


def test_expandir_em_tela_pequena_cabe_na_area():
    v = Vista()
    w, h = v.alternar_expansao((600, 400), (1000, 600))
    assert w <= 960 and h <= 560


def test_zoom_escala_caixa_e_posicao_juntas():
    v = vista_com_dois_nos()
    antes = v.caixa_tela("b")
    v.ampliar((0, 0), para_cima=True)
    depois = v.caixa_tela("b")
    assert depois[2] == pytest.approx(antes[2] * v.zoom)
    assert depois[3] == pytest.approx(antes[3] * v.zoom)


def test_zoom_mantem_o_ponto_do_cursor_parado():
    v = vista_com_dois_nos()
    alvo = (250.0, 180.0)
    mundo_antes = v.para_mundo(*alvo)
    v.ampliar(alvo, para_cima=True)
    assert v.para_mundo(*alvo) == pytest.approx(mundo_antes)


def test_zoom_respeita_limites():
    v = vista_com_dois_nos()
    for _ in range(100):
        v.ampliar((0, 0), para_cima=True)
    assert v.zoom == ZOOM_MAX
    for _ in range(200):
        v.ampliar((0, 0), para_cima=False)
    assert v.zoom == ZOOM_MIN


def test_mover_no_livre_e_a_conexao_acompanha():
    v = vista_com_dois_nos()
    antes = v.conexao("a", "b")
    v.mover("b", 50.0, -30.0)
    depois = v.conexao("a", "b")
    assert depois[3] != antes[3]
    assert v.nos["b"] == pytest.approx((350.0, 70.0))


def test_mover_com_zoom_converte_para_mundo():
    v = vista_com_dois_nos()
    v.zoom = 2.0
    v.mover("a", 20.0, 0.0)
    assert v.nos["a"] == pytest.approx((10.0, 0.0))


def test_conexao_comeca_na_saida_e_termina_na_entrada():
    v = vista_com_dois_nos()
    (p0, _, _, p3) = v.conexao("a", "b")
    assert p0 == pytest.approx(v.para_tela(100.0, 20.0))
    assert p3 == pytest.approx(v.para_tela(300.0, 120.0))
