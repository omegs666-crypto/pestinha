from pestinha.core.impulsos import aplicar


def test_impulso_valido_soma_na_intensidade_do_canal():
    intensidades, validos = aplicar({"POKE": 0.2}, {"POKE": (1.0, 10.0)}, agora=5.0)
    assert intensidades["POKE"] == 1.0
    assert "POKE" in validos


def test_impulso_vencido_sai_da_lista_e_nao_altera_o_canal():
    intensidades, validos = aplicar({}, {"CARESS": (1.0, 4.0)}, agora=5.0)
    assert intensidades == {}
    assert validos == {}


def test_canal_sem_impulso_fica_como_estava():
    intensidades, _ = aplicar({"MOTION": 0.4}, {"POKE": (1.0, 10.0)}, agora=1.0)
    assert intensidades == {"MOTION": 0.4, "POKE": 1.0}


def test_impulso_nao_reduz_um_sinal_real_mais_forte():
    intensidades, _ = aplicar({"POKE": 0.9}, {"POKE": (0.5, 10.0)}, agora=1.0)
    assert intensidades["POKE"] == 0.9
