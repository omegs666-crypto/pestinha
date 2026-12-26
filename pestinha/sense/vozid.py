"""VOZID - reconhece a sua voz: voiceprint por MFCC em numpy puro, sem modelo novo nem nuvem.

"aprende minha voz" guarda 3 amostras em memory/vozid.json; depois disso, com a perm `vozid`
ligada, cada fala é comparada ao seu timbre e só a sua voz acorda o Núcleo.
É um discriminador leve (mesma pessoa pontua alto, voz diferente pontua menos) — não é
prova biométrica, é um filtro para o "Ok Núcleo" de estranhos no ambiente.
"""

import json
from pathlib import Path

import numpy as np

TAXA = 16_000
QUADRO = 400                     # 25 ms
SALTO = 160                      # 10 ms
NFFT = 512
N_MEL = 26
N_MFCC = 13
MAX_VETORES = 12                 # a assinatura guarda no máx. 12 amostras (janela deslizante)
MIN_FALA_S = 0.4
LIMIAR = 0.80                    # cosseno mínimo para "é você"
F_MIN, F_MAX = 300.0, 8000.0

_JANELA = np.hamming(QUADRO)


def _hz_mel(f):
    return 2595.0 * np.log10(1.0 + f / 700.0)


def _mel_hz(m):
    return 700.0 * (10.0 ** (m / 2595.0) - 1.0)


def _banco_mel():
    """Filtros triangulares espaçados em mel entre F_MIN e F_MAX → matriz N_MEL x (NFFT/2+1)."""
    freqs = np.fft.rfftfreq(NFFT, 1.0 / TAXA)
    pontos = np.linspace(_hz_mel(F_MIN), _hz_mel(min(F_MAX, TAXA / 2)), N_MEL + 2)
    centros = _mel_hz(pontos)
    banco = np.zeros((N_MEL, freqs.size))
    for i in range(N_MEL):
        a, b, c = centros[i:i + 3]
        sub = (freqs - a) / (b - a)
        desc = (c - freqs) / (c - b)
        banco[i] = np.maximum(0.0, np.minimum(sub, desc))
    return banco


_BANCO = _banco_mel()
_DCT = np.cos(np.pi / N_MEL * (np.arange(N_MEL) + 0.5)[:, None] * np.arange(N_MFCC)[None, :]) * np.sqrt(2.0 / N_MEL)


def caracteristicas(amostras, taxa=TAXA):
    """Vetor de timbre (13 médias + 13 desvios de MFCC); None quando a fala é curta demais."""
    x = np.asarray(amostras, dtype=np.float64)
    if x.size < int(MIN_FALA_S * taxa):
        return None
    x = np.append(x[0], x[1:] - 0.97 * x[:-1])            # pré-ênfase
    n = 1 + (x.size - QUADRO) // SALTO
    frames = np.stack([x[i * SALTO:i * SALTO + QUADRO] * _JANELA for i in range(n)])
    energia = frames.std(axis=1)
    frames = frames[energia > energia.max() * 0.1]        # só quadros com fala
    if not frames.size:
        return None
    poder = np.abs(np.fft.rfft(frames, n=NFFT, axis=1)) ** 2
    mfcc = np.log(poder @ _BANCO.T + 1e-10) @ _DCT
    return np.concatenate([mfcc.mean(axis=0), mfcc.std(axis=0) + 1e-6]).tolist()


def _caminho(caminho):
    return Path(caminho)


def carregar(caminho):
    try:
        dados = json.loads(_caminho(caminho).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return dados if isinstance(dados.get("centro"), list) else {}


def enrolado(caminho):
    return bool(carregar(caminho))


def aprender(caminho, amostras, taxa=TAXA):
    """Adiciona uma amostra à assinatura (janela de MAX_VETORES); devolve False se a fala era curta."""
    vetor = caracteristicas(amostras, taxa)
    if vetor is None:
        return False
    dados = carregar(caminho)
    vetores = (dados.get("vetores") or [])[-(MAX_VETORES - 1):] + [vetor]
    centro = np.asarray(vetores).mean(axis=0).tolist()
    _caminho(caminho).write_text(json.dumps({"vetores": vetores, "centro": centro}), encoding="utf-8")
    return True


def verificar(caminho, amostras, limiar=LIMIAR, taxa=TAXA):
    """(score, ok): cosseno contra a assinatura. score None = fala curta demais (não bloqueia)."""
    centro = carregar(caminho).get("centro")
    if not centro:
        return None, True
    vetor = caracteristicas(amostras, taxa)
    if vetor is None:
        return None, True
    a, b = np.asarray(vetor), np.asarray(centro)
    score = float(a @ b / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-12))
    return score, score >= limiar


def esquecer(caminho):
    _caminho(caminho).unlink(missing_ok=True)
