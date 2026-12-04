"""Mensagens de erro da captura de voz: um AssertionError sem texto não pode chegar à ilha como nome cru."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from pestinha.sense.ouvir import mensagem_de_erro  # noqa: E402


def test_assertion_vira_explicacao_util():
    texto = mensagem_de_erro(AssertionError())
    assert "AssertionError" not in texto
    assert "formato de áudio" in texto


def test_outros_erros_mantem_a_mensagem_original():
    assert mensagem_de_erro(RuntimeError("microfone ausente")) == "Não consegui ouvir: microfone ausente"


def test_erro_sem_texto_usa_o_nome_da_classe():
    assert mensagem_de_erro(OSError()) == "Não consegui ouvir: OSError"


def test_blocos_informam_o_volume_sem_guardar_nada():
    import numpy as np
    from pestinha.sense import ouvir

    class FluxoFalso:
        def __init__(self):
            self.n = 0

        def read(self, _n):
            self.n += 1
            return np.full((ouvir.BLOCO, 1), 0.2 if self.n == 1 else 0.0, dtype=np.float32), False

    niveis = []
    gerador = ouvir._blocos(FluxoFalso(), niveis.append)
    next(gerador)
    next(gerador)
    assert len(niveis) == 2
    assert abs(niveis[0] - 0.2) < 1e-6 and niveis[1] == 0.0


def test_gravar_fica_so_na_memoria_e_para_no_fim_da_fala(monkeypatch):
    """O áudio do microfone nunca abre arquivo para escrita; a captura para quando a fala termina."""
    import builtins
    import numpy as np
    from pestinha.sense import ouvir

    abertos_para_escrita = []
    real_open = builtins.open

    def espiao(arquivo, modo="r", *args, **kwargs):
        if any(c in modo for c in "wax+"):
            abertos_para_escrita.append(arquivo)
        return real_open(arquivo, modo, *args, **kwargs)

    monkeypatch.setattr(builtins, "open", espiao)
    silencio = np.zeros(ouvir.BLOCO, dtype=np.float32)
    fala = np.full(ouvir.BLOCO, 0.3, dtype=np.float32)
    blocos = iter([silencio] * 5 + [fala] * 15 + [silencio] * 15 + [silencio] * 30)
    recorte = ouvir.gravar(blocos, lambda: False, ouvir.Recorte())
    sobras = sum(1 for _ in blocos)
    assert recorte.falando and len(recorte.fala()) > 0
    assert sobras > 0                                    # parou antes de consumir tudo: a fala acabou
    assert abertos_para_escrita == []
