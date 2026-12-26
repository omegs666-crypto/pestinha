"""Ferramentas de tela: teclas, rolagem e clique com mouse real (inspirado no OpenUltron)."""
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import pytest  # noqa: E402

from pestinha.sense import tela  # noqa: E402
from pestinha.automacao import ferramentas_agente as fa  # noqa: E402


def test_teclas_combo_chama_pressionar_com_mods_e_taps():
    chamadas = []
    assert tela.teclas("ctrl+c", _pressionar=lambda m, t: chamadas.append((m, t)))
    assert chamadas == [([0x11], [ord("C")])]
    chamadas.clear()
    assert tela.teclas("alt+tab", _pressionar=lambda m, t: chamadas.append((m, t)))
    assert chamadas == [([0x12], [0x09])]
    assert tela.teclas("enter", _pressionar=lambda m, t: chamadas.append((m, t)))
    assert chamadas[-1] == ([], [0x0D])


def test_teclas_recusa_combos_perigosos_e_desconhecidos():
    for proibido in ("alt+f4", "ctrl+alt+delete", "shift+delete", "win+l",
                     "formatar", "ctrl+alt+del", "", "   ", "ctrl++"):
        assert not tela.teclas(proibido, _pressionar=lambda m, t: 1 / 0)


def test_rolar_cai_no_pagedown_quando_nao_ha_scrollpattern():
    teclado = []
    ok = tela.rolar(0, "baixo", _scroll=lambda hwnd, baixo: False,
                    _teclas_f=lambda s: teclado.append(s) or True)
    assert ok and teclado == ["pagedown"]
    teclado.clear()
    assert tela.rolar(0, "cima", _scroll=lambda h, b: False,
                      _teclas_f=lambda s: teclado.append(s) or True)
    assert teclado == ["pageup"]


def test_rolar_prefere_scrollpattern_quando_existe():
    scroll, teclado = [], []
    ok = tela.rolar(99, "baixo", _scroll=lambda hwnd, baixo: scroll.append((hwnd, baixo)) or True,
                    _teclas_f=lambda s: teclado.append(s) or True)
    assert ok and scroll == [(99, True)] and teclado == []


def test_apontar_sem_elemento_retorna_falso(monkeypatch):
    if sys.platform != "win32":
        pytest.skip("UIA só existe no Windows")
    monkeypatch.setattr(tela, "_achar_elemento", lambda *a, **k: None)
    monkeypatch.setattr(tela, "_uia", lambda: object())
    assert not tela.apontar(1, "qualquer", _mouse=lambda x, y: 1 / 0)


def test_apontar_clica_no_centro_do_elemento(monkeypatch):
    if sys.platform != "win32":
        pytest.skip("UIA só existe no Windows")
    ret = SimpleNamespace(left=10, top=20, right=110, bottom=60)
    elemento = SimpleNamespace(CurrentBoundingRectangle=ret)
    monkeypatch.setattr(tela, "_achar_elemento", lambda *a, **k: elemento)
    monkeypatch.setattr(tela, "_uia", lambda: object())
    pos = []
    assert tela.apontar(1, "salvar", _mouse=lambda x, y: pos.append((x, y)))
    assert pos == [(60, 40)]          # centro do retângulo


def test_agente_ganha_as_tres_ferramentas():
    for nome, cfg_esperado in (
        ("tela_teclas", {"acao": "tela_teclas", "sequencia": "ctrl+c"}),
        ("tela_rolar", {"acao": "tela_rolar", "direcao": "cima"}),
        ("tela_apontar", {"acao": "tela_apontar", "nome": "Salvar"}),
    ):
        nome_acao, _desc, _nivel, montar = fa.MAPA_ACOES[nome]
        cfg = montar({"sequencia": "ctrl+c", "direcao": "cima", "nome": "Salvar"})
        assert cfg == cfg_esperado and nome_acao == cfg["acao"]
