"""FALAR - voz fixa local do Jorge: Kokoro multi-lang via sherpa-onnx, 100% offline.

- O pacote (~330 MB compactado) só é baixado quando você pede na ficha do chat. Vem do
  release oficial do sherpa-onnx no GitHub e fica em %LOCALAPPDATA%\\Pestinha\\Models
  (fora do OneDrive). Depois do download nada sai do PC: síntese em CPU, ~0,3-0,7 s
  por frase.
- Vozes pt-BR do pacote: pf_dora (sid 42), pm_alex (43), pm_santa (44).
"""

import io
import os
import sys
import tarfile
import threading
import wave
from pathlib import Path

import numpy as np
import requests
from PySide6.QtCore import QThread, Signal

NOME_PASTA = "kokoro-multi-lang-v1_0"
URL = f"https://github.com/k2-fsa/sherpa-onnx/releases/download/tts-models/{NOME_PASTA}.tar.bz2"

VOZES = {"dora": 42, "alex": 43, "santa": 44}   # pt-BR: pf_dora, pm_alex, pm_santa
VOZ = VOZES["alex"]                            # masculina — combina com o Jorge (coach)
GENERO = {"masculina": VOZES["alex"], "feminina": VOZES["dora"]}


def sid_para(genero):
    """'masculina'|'feminina' → sid do pacote; qualquer outra coisa cai na masculina."""
    return GENERO.get(str(genero).lower(), GENERO["masculina"])
NECESSARIOS = ("model.onnx", "voices.bin", "tokens.txt", "espeak-ng-data")
TAMANHO_MB = 330                               # compactado; ~1 GB extraído


def pasta_modelo():
    """Onde o Kokoro fica: fora da pasta do projeto (que pode estar no OneDrive)."""
    if sys.platform == "win32":
        base = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
    else:
        base = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")
    return base / "Pestinha" / "Models" / NOME_PASTA


def pronto(pasta=None):
    pasta = pasta or pasta_modelo()
    return all((pasta / nome).exists() for nome in NECESSARIOS)


def disponivel():
    try:
        import sherpa_onnx      # noqa: F401
        return True
    except Exception:
        return False


def _wav_bytes(amostras, taxa):
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(taxa)
        w.writeframes((np.clip(amostras, -1.0, 1.0) * 32767).astype(np.int16).tobytes())
    return buf.getvalue()


_motor = None
_trava = threading.Lock()


def _carregar(pasta=None):
    """Carrega o OfflineTts uma vez (~1-2 s) e reaproveita."""
    global _motor
    with _trava:
        if _motor is None:
            import sherpa_onnx
            pasta = pasta or pasta_modelo()
            cfg = sherpa_onnx.OfflineTtsConfig(
                model=sherpa_onnx.OfflineTtsModelConfig(
                    kokoro=sherpa_onnx.OfflineTtsKokoroModelConfig(
                        model=str(pasta / "model.onnx"),
                        voices=str(pasta / "voices.bin"),
                        tokens=str(pasta / "tokens.txt"),
                        data_dir=str(pasta / "espeak-ng-data"),
                        lang="pt",
                    ),
                    provider="cpu",
                    num_threads=max(1, min(4, (os.cpu_count() or 2) // 2)),
                ),
            )
            if not cfg.validate():
                raise RuntimeError("a configuração do Kokoro não validou")
            _motor = sherpa_onnx.OfflineTts(cfg)
        return _motor


def sintetizar(texto, sid=VOZ):
    """Texto → bytes WAV (24 kHz mono 16 bits). Erros sobem para o chamador."""
    audio = _carregar().generate(str(texto).strip(), sid=int(sid), speed=1.0)
    if audio.sample_rate <= 0 or not len(audio.samples):
        raise RuntimeError("o Kokoro devolveu áudio vazio")
    return _wav_bytes(audio.samples, audio.sample_rate)


# ---------------- threads (Qt) ----------------

class Sintetizador(QThread):
    """Gera o WAV da resposta num worker; sinais espelham o caminho do TTS do LLM."""

    pronto = Signal(bytes)
    erro = Signal(str)

    def __init__(self, texto, sid=VOZ, parent=None):
        super().__init__(parent)
        self.texto = str(texto).strip()[:2_000]
        self.sid = sid

    def run(self):
        try:
            if self.texto:
                self.pronto.emit(sintetizar(self.texto, self.sid))
        except Exception as error:
            self.erro.emit(f"Voz fixa indisponível: {str(error)[:160] or type(error).__name__}")


class Baixador(QThread):
    """Baixa e extrai o pacote do Kokoro com progresso; verifica a estrutura ao final."""

    progresso = Signal(int)         # 0..100
    concluido = Signal()
    erro = Signal(str)

    def __init__(self, parent=None, pasta=None):
        super().__init__(parent)
        self.pasta = pasta or pasta_modelo()

    def run(self):
        try:
            raiz = self.pasta.parent
            raiz.mkdir(parents=True, exist_ok=True)
            arq = raiz / (NOME_PASTA + ".tar.bz2.part")
            sessao = requests.Session()
            sessao.trust_env = False
            with sessao.get(URL, stream=True, timeout=(15, 120)) as resposta:
                resposta.raise_for_status()
                total = int(resposta.headers.get("content-length") or 0)
                feito = 0
                with open(arq, "wb") as f:
                    for bloco in resposta.iter_content(1 << 20):
                        if self.isInterruptionRequested():
                            return
                        f.write(bloco)
                        feito += len(bloco)
                        if total:
                            self.progresso.emit(min(89, feito * 89 // total))
            self.progresso.emit(92)
            # o tar já traz a pasta do modelo no topo; filter="data" bloqueia path traversal
            with tarfile.open(arq) as t:
                t.extractall(raiz, filter="data")
            arq.unlink(missing_ok=True)
            if not pronto(self.pasta):
                raise RuntimeError("o pacote chegou incompleto — faltam arquivos do modelo")
            self.progresso.emit(100)
            self.concluido.emit()
        except Exception as error:
            self.erro.emit(f"Download da voz fixa falhou: {str(error)[:200]}")
