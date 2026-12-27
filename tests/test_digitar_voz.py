"""'digita <texto>' por voz: texto livre no cursor, sem IA e sem pré-salvar nada."""
import time

from pestinha.sense.comando_voz import acao_para, passos_voz
from pestinha.sense import tela


def test_digita_captura_o_resto_da_frase_com_acentos():
    assert acao_para("digita oi") == {"acao": "digitar_texto", "texto": "oi"}
    assert acao_para("digite reunião amanhã às dez")["texto"] == "reunião amanhã às dez"
    assert acao_para("escreva coração")["acao"] == "digitar_texto"
    assert acao_para("digita pra mim: lista de compras")["texto"] == "lista de compras"
    assert acao_para("digita") is None                                # sem texto, sem ação


def test_abre_e_digita_vira_dois_passos():
    passos = passos_voz("abre o bloco de notas e digita oi")
    assert len(passos) == 2
    assert acao_para(passos[0])["acao"] == "abrir_app"
    assert acao_para(passos[1]) == {"acao": "digitar_texto", "texto": "oi"}


def test_escrever_manda_o_texto_como_teclas_unicode():
    feitos = []
    assert tela.escrever("coração", _digitar=feitos.append, _frente=lambda: (7, "", ""), esperar_foco_s=0)
    assert feitos == ["coração"]
    assert not tela.escrever("   ", _digitar=feitos.append)


def test_escrever_espera_a_janela_nova_tomar_o_foco():
    """'abre X e digita Y': só digita quando uma janela NOVA segura o foco (a do app que abriu)."""
    janelas = iter([(1, "", ""), (1, "", ""), (2, "", ""), (2, "", ""), (2, "", ""), (2, "", "")])
    feitos = []
    ok = tela.escrever("oi", esperar_foco_s=5, saiu_de=1, _digitar=feitos.append,
                       _frente=lambda: next(janelas, (2, "", "")))
    assert ok and feitos == ["oi"]


def test_escrever_nao_digita_na_janela_errada_se_o_app_nao_vem():
    """O app abriu atrás: digitar no foco antigo jogava o texto na janela errada — melhor avisar."""
    feitos = []
    ok = tela.escrever("oi", esperar_foco_s=1, saiu_de=1, _digitar=feitos.append,
                       _frente=lambda: (1, "", ""))
    assert not ok and feitos == []


def test_escrever_sem_saiu_de_digita_no_foco_atual():
    """'digita X' sozinho não espera nada: escreve onde o cursor já está."""
    feitos = []
    assert tela.escrever("oi", _digitar=feitos.append, _frente=lambda: (9, "", ""))
    assert feitos == ["oi"]


def test_janela_nova_ignora_as_janelas_do_proprio_app(monkeypatch):
    """O balão 'Abrindo…' do próprio Núcleo aparece antes do app: não pode ser 'a janela nova'."""
    chamadas = iter([[1, 2], [1, 2, 3], [1, 2, 3, 4]])
    monkeypatch.setattr(tela, "_top_windows", lambda: next(chamadas, [1, 2, 3, 4]))
    trazidas = []
    monkeypatch.setattr(tela, "trazer_para_frente", trazidas.append)
    monkeypatch.setattr(tela, "_nosso_pid", lambda h, pid: h == 3)   # o balão é da nossa PID
    hwnd = tela.janela_nova({1, 2}, 5, excluir_pid=99)
    assert hwnd == 4 and trazidas == [4]          # pulou o balão (3) e trouxe o app (4)


def test_abrir_marca_a_janela_esperada_antes_de_abrir(tmp_path, monkeypatch):
    """Corrida real: pc.abrir leva segundos; o 'e digita' disparava junto e errava a janela."""
    from tests.test_jorge_voz import _ponte_com_fluxo
    from pestinha.automacao import pc
    app, ponte, _ = _ponte_com_fluxo(tmp_path)
    monkeypatch.setattr(pc, "abrir", lambda n: time.sleep(2) or "Abrindo Bloco de notas.")
    ponte._pc_acao_em_thread({"acao": "abrir_app", "app": "bloco de notas"}, "abre o bloco de notas")
    assert time.monotonic() < ponte._abriu_app_ate          # marcado já no despacho
    assert getattr(ponte, "_hwnds_antes_abrir", None) is not None
    ponte.shutdown()
