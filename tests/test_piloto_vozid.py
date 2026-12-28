"""Piloto (laço autônomo de tela) e Voice ID (só a sua voz acorda o Núcleo)."""

import json

import numpy as np
import pytest

TAXA = 16_000


def _tom(freq, formante=700, dur=1.2, taxa=TAXA):
    """'Voz' sintética: fundamental + harmônicos com um formante — o envelope espectral
    (formante) é o que distingue locutores de verdade, então variamos ele entre 'pessoas'."""
    t = np.arange(int(dur * taxa)) / taxa
    s = sum(0.4 / k * np.sin(2 * np.pi * freq * k * t) for k in range(1, 8))
    freqs = np.fft.rfftfreq(s.size, 1 / taxa)
    env = 1.0 + 3.0 * np.exp(-((freqs - formante) / 300.0) ** 2)
    return (np.fft.irfft(np.fft.rfft(s) * env) * 0.2).astype(np.float32)


def _sopro(dur=1.2, taxa=TAXA, seed=7):
    """'Voz' bem diferente: ruído modulado, espectro largo sem pente harmônico (≈ sussurro)."""
    rng = np.random.default_rng(seed)
    t = np.arange(int(dur * taxa)) / taxa
    env = 0.5 + 0.5 * np.sin(2 * np.pi * 3 * t)
    return (rng.standard_normal(t.size) * env * 0.15).astype(np.float32)


# ---------------------------------------------------------------------------
# sense/vozid.py — voiceprint MFCC
# ---------------------------------------------------------------------------

def test_caracteristicas_curto_demais_devolve_none():
    from pestinha.sense import vozid
    assert vozid.caracteristicas(np.zeros(int(0.1 * TAXA), dtype=np.float32)) is None


def test_aprender_e_verificar_mesma_voz(tmp_path):
    from pestinha.sense import vozid
    arq = tmp_path / "vozid.json"
    assert not vozid.enrolado(arq)
    for _ in range(3):
        assert vozid.aprender(arq, _tom(140))
    assert vozid.enrolado(arq)
    score, ok = vozid.verificar(arq, _tom(145))
    assert score is not None and ok


def test_verificar_voz_diferente_pontua_menos(tmp_path):
    from pestinha.sense import vozid
    arq = tmp_path / "vozid.json"
    for _ in range(3):
        vozid.aprender(arq, _tom(140))
    mesmo, _ = vozid.verificar(arq, _tom(145))
    outro, _ = vozid.verificar(arq, _sopro())
    assert mesmo > outro


def test_verificar_fala_curta_nao_bloqueia(tmp_path):
    from pestinha.sense import vozid
    arq = tmp_path / "vozid.json"
    vozid.aprender(arq, _tom(140))
    score, ok = vozid.verificar(arq, np.zeros(int(0.1 * TAXA), dtype=np.float32))
    assert score is None and ok                       # indeterminado: fail-open


def test_esquecer_remove_o_modelo(tmp_path):
    from pestinha.sense import vozid
    arq = tmp_path / "vozid.json"
    vozid.aprender(arq, _tom(140))
    vozid.esquecer(arq)
    assert not vozid.enrolado(arq)


# ---------------------------------------------------------------------------
# automacao/piloto.py — laço autônomo
# ---------------------------------------------------------------------------

def test_passo_do_modelo_formatos():
    from pestinha.automacao import piloto
    assert piloto.passo_do_modelo('{"ferramenta": "tela_clicar", "args": {"nome": "Salvar"}}') == \
        {"tipo": "passo", "ferramenta": "tela_clicar", "args": {"nome": "Salvar"}}
    assert piloto.passo_do_modelo('{"fim": "terminei de escrever"}') == \
        {"tipo": "fim", "resumo": "terminei de escrever"}
    assert piloto.passo_do_modelo('{"parar": "não achei o botão"}') == \
        {"tipo": "parar", "motivo": "não achei o botão"}
    assert piloto.passo_do_modelo("texto sem json") is None


def test_permitida_niveis():
    from pestinha.automacao import piloto
    assert piloto.permitida("tela_ler", "livre")
    assert piloto.permitida("tela_teclas", "pergunta_uma_vez")
    assert piloto.permitida("tela_clicar", "sempre")          # toque na tela é o trabalho do piloto
    assert not piloto.permitida("pc_energia", "sempre")       # desligar o PC nunca sai pelo piloto
    assert not piloto.permitida("telegram_enviar", "sempre")


class _RegistroFalso:
    def obter(self, nome):
        niveis = {"tela_clicar": "sempre", "tela_ler": "livre", "pc_energia": "sempre"}
        if nome not in niveis:
            return None
        return {"descricao": nome, "nivel": niveis[nome],
                "executar": lambda **kw: f"{nome} ok"}

    def nomes(self):
        return ["pc_energia", "tela_clicar", "tela_ler"]


def _piloto(respostas, executar_extra=None):
    from pestinha.automacao import piloto
    fila = list(respostas)
    passos, fins = [], []
    p = piloto.Piloto(
        "teste", _RegistroFalso(),
        observar=lambda: "janela do bloco de notas",
        perguntar=lambda msgs: fila.pop(0) if fila else '{"parar": "acabaram as respostas"}',
        executar=executar_extra,
        ao_passo=lambda *a: passos.append(a), ao_fim=lambda r: fins.append(r))
    p.run()
    return p, passos, fins


def test_piloto_executa_passos_ate_o_fim():
    _p, passos, fins = _piloto([
        '{"ferramenta": "tela_ler", "args": {}}',
        '{"ferramenta": "tela_clicar", "args": {"nome": "Arquivo"}}',
        '{"fim": "escrevi o texto"}'])
    assert [s[0] for s in passos] == ["tela_ler", "tela_clicar"]
    assert fins == ["escrevi o texto"]


def test_piloto_nega_acao_sempre_perigosa():
    _p, passos, fins = _piloto([
        '{"ferramenta": "pc_energia", "args": {"comando": "desligar"}}',
        '{"fim": "desisti"}'])
    nome, _args, resultado = passos[0]
    assert nome == "pc_energia" and "permiss" in resultado.lower()


def test_piloto_para_no_limite_e_na_parada():
    from pestinha.automacao import piloto
    p, _passos, fins = _piloto(['{"ferramenta": "tela_ler", "args": {}}'] * 30)
    assert fins and "limite" in fins[0].lower()
    p2 = piloto.Piloto("x", _RegistroFalso(), observar=lambda: "tela",
                       perguntar=lambda m: '{"fim": "x"}', ao_fim=lambda r: fins.append(r))
    p2.parar()
    p2.run()
    assert fins[-1] == "Piloto interrompido."


def test_piloto_resposta_invalida_duas_vezes_para():
    _p, _passos, fins = _piloto(["não sei", "continuo sem saber"])
    assert fins


# ---------------------------------------------------------------------------
# comando_voz — padrões piloto e vozid
# ---------------------------------------------------------------------------

def test_objetivo_piloto():
    from pestinha.sense.comando_voz import objetivo_piloto, eh_piloto_parar
    assert objetivo_piloto("piloto, abre o chrome") == "abre o chrome"
    assert objetivo_piloto("modo piloto fecha tudo") == "fecha tudo"
    assert objetivo_piloto("piloto") == ""
    assert objetivo_piloto("pausa a música") is None
    assert eh_piloto_parar("para o piloto") and eh_piloto_parar("cancela piloto")
    assert not eh_piloto_parar("para a música")


def test_pedido_vozid():
    from pestinha.sense.comando_voz import pedido_vozid
    assert pedido_vozid("aprende minha voz") == "aprender"
    assert pedido_vozid("esquece minha voz") == "esquecer"
    assert pedido_vozid("que horas são") is None


# ---------------------------------------------------------------------------
# ponte — fioamento vozid e piloto
# ---------------------------------------------------------------------------

def test_piloto_desligado_avisa_o_hub(tmp_path):
    from tests.test_jorge_voz import _ponte_com_fluxo
    app, ponte, _avisos = _ponte_com_fluxo(tmp_path)
    assert "Hub" in ponte._iniciar_piloto("abre o chrome")
    ponte.shutdown()


def test_piloto_roda_um_objetivo_e_termina(tmp_path):
    from tests.test_jorge_voz import _ponte_com_fluxo
    app, ponte, _avisos = _ponte_com_fluxo(tmp_path)
    app.perms["piloto"] = True
    respostas = iter(['{"ferramenta": "hora_agora", "args": {}}', '{"fim": "disse as horas"}'])
    ponte._chamar_llm = lambda msgs: next(respostas, '{"fim": "fim"}')
    ponte._piloto_observar = lambda: "relógio na tela"
    ponte._iniciar_piloto("diz as horas")
    import time
    from PySide6.QtWidgets import QApplication
    fim = time.monotonic() + 10           # as ferramentas rodam na interface: bombeia os eventos
    while ponte._piloto is not None and time.monotonic() < fim:
        QApplication.processEvents()
    assert any(r["acao"] == "hora" for r in ponte._auditoria)
    ponte.shutdown()


def test_piloto_parar_por_voz(tmp_path):
    from tests.test_jorge_voz import _ponte_com_fluxo
    app, ponte, _avisos = _ponte_com_fluxo(tmp_path)
    app.perms["piloto"] = True
    ponte._chamar_llm = lambda msgs: '{"parar": "parei"}'
    ponte._piloto_observar = lambda: "tela"
    ponte._iniciar_piloto("qualquer coisa")
    ponte._executar_comando_voz("para o piloto")
    assert ponte._piloto is None or not ponte._piloto.is_alive()
    ponte.shutdown()


def test_vozid_aprender_por_voz(tmp_path):
    from tests.test_jorge_voz import _ponte_com_fluxo
    app, ponte, avisos = _ponte_com_fluxo(tmp_path)
    ponte._executar_comando_voz("aprende minha voz")
    assert ponte._vozid_capturando == []
    for _ in range(3):
        ponte._vozid_amostras = _tom(140)
        ponte._ouvir_fala("ok núcleo, qualquer frase")
    assert ponte._vozid_capturando is None
    assert app.perms["vozid"] is True
    assert (tmp_path / "vozid.json").exists()
    ponte.shutdown()


def test_vozid_barra_voz_estranha(tmp_path):
    from pestinha.sense import vozid
    from tests.test_jorge_voz import _ponte_com_fluxo
    arq = tmp_path / "vozid.json"
    for _ in range(3):
        vozid.aprender(arq, _tom(140))
    app, ponte, avisos = _ponte_com_fluxo(tmp_path)
    app.perms["vozid"] = True
    ponte._vozid_amostras = _sopro()
    ponte._voz_para_automacao("Ok Nucleo, que horas são")
    assert any("voz" in a["texto"].lower() for a in avisos)
    ponte._vozid_avisou = 0.0
    ponte._vozid_amostras = _tom(140)
    ponte._voz_para_automacao("Ok Nucleo, que horas são")
    from tests.test_jorge_voz import esperar_ate
    assert esperar_ate(lambda: "horas" in avisos[-1]["texto"].lower() or ":" in avisos[-1]["texto"])
    ponte.shutdown()
