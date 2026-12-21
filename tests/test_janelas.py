"""Coleta de janelas e ícones para o dock (H1)."""
from types import SimpleNamespace

import pytest

from pestinha.sense import janelas as janelas_mod


@pytest.fixture
def janelas_stub(monkeypatch):
    monkeypatch.setattr(
        janelas_mod.plataforma, "janelas_visiveis",
        lambda excluir, escala=1.0, incluir_iconizadas=False:
        [(10, (0, 0, 800, 600), True), (20, (0, 0, 400, 300), False)])
    monkeypatch.setattr(janelas_mod, "_titulo",
                        lambda hwnd: {10: "Bloco de Notas", 20: ""}.get(hwnd, ""))
    monkeypatch.setattr(janelas_mod, "_exe_do_hwnd",
                        lambda hwnd: {10: r"C:\Apps\notepad.exe", 20: r"C:\Apps\app.exe"}.get(hwnd))
    monkeypatch.setattr(janelas_mod, "_iconizada", lambda hwnd: hwnd == 20)
    monkeypatch.setattr(janelas_mod, "icone_do_exe",
                        lambda caminho: "data:image/png;base64,x" if "notepad" in caminho else None)


def test_listar_para_dock_devolve_titulo_exe_icone(janelas_stub):
    apps = janelas_mod.listar_para_dock(set())
    assert [a["hwnd"] for a in apps] == [10, 20]
    notas = apps[0]
    assert notas["titulo"] == "Bloco de Notas"
    assert notas["nome"] == "Bloco de Notas"
    assert notas["exe"] == r"C:\Apps\notepad.exe"
    assert notas["icone"].startswith("data:image/png")
    assert notas["minimizada"] is False


def test_janela_sem_titulo_usa_nome_do_exe_e_marca_minimizada(janelas_stub):
    apps = janelas_mod.listar_para_dock(set())
    segunda = apps[1]
    assert segunda["nome"] == "app"          # nome vem do exe quando o título está vazio
    assert segunda["minimizada"] is True
    assert segunda["icone"] is None          # sem ícone embutido: a página desenha a inicial


def test_listar_para_dock_pede_iconizadas_a_plataforma(monkeypatch):
    chamadas = {}

    def espiar(excluir, escala=1.0, incluir_iconizadas=False):
        chamadas["incluir"] = incluir_iconizadas
        return []

    monkeypatch.setattr(janelas_mod.plataforma, "janelas_visiveis", espiar)
    janelas_mod.listar_para_dock(set())
    assert chamadas["incluir"] is True       # minimizadas também aparecem no dock


def test_focar_janela_restaura_e_traz_frente(monkeypatch):
    estados = {"shown": [], "fg": []}
    fake_gui = SimpleNamespace(
        IsIconic=lambda hwnd: True,
        ShowWindow=lambda hwnd, cmd: estados["shown"].append((hwnd, cmd)),
        SetForegroundWindow=lambda hwnd: estados["fg"].append(hwnd))
    monkeypatch.setattr(janelas_mod, "win32gui", fake_gui)
    assert janelas_mod.focar_janela(77) is True
    assert estados["fg"] == [77]
    assert estados["shown"] == [(77, janelas_mod.SW_RESTORE)]


def test_focar_janela_falha_devolve_false(monkeypatch):
    def boom(hwnd):
        raise RuntimeError("x")
    monkeypatch.setattr(
        janelas_mod, "win32gui",
        SimpleNamespace(IsIconic=lambda hwnd: False, SetForegroundWindow=boom))
    assert janelas_mod.focar_janela(1) is False


def test_abrir_app_inexistente_devolve_false(monkeypatch):
    monkeypatch.setattr(janelas_mod.os.path, "exists", lambda p: False)
    assert janelas_mod.abrir_app(r"C:\nao\existe.exe") is False
