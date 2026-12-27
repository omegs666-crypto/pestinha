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
