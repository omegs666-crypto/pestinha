"""FALAR - voz fixa local do Núcleo: Kokoro multi-lang via sherpa-onnx, 100% offline.

- O pacote (~330 MB compactado) só é baixado quando você pede na ficha do chat. Vem do
  release oficial do sherpa-onnx no GitHub e fica em %LOCALAPPDATA%\\Pestinha\\Models
  (fora do OneDrive). Depois do download nada sai do PC: síntese em CPU, ~0,3-0,7 s
  por frase.
- Vozes pt-BR do pacote: pf_dora (sid 42), pm_alex (43), pm_santa (44).
- Vozes online (Edge TTS/Microsoft, EDGE_VOZES): pt-BR nativo e natural, leve no PC
  mas cada fala precisa de internet; sem net ou sem a lib, cai para o Kokoro.
"""

import hashlib
import importlib.util
import io
import os
import sys
import tarfile
import threading
import wave
from pathlib import Path, PurePosixPath

import numpy as np
import requests
from PySide6.QtCore import QThread, Signal

from ..log import log

NOME_PASTA = "kokoro-multi-lang-v1_0"
URL = f"https://github.com/k2-fsa/sherpa-onnx/releases/download/tts-models/{NOME_PASTA}.tar.bz2"

VOZES = {"dora": 42, "alex": 43, "santa": 44}   # pt-BR: pf_dora, pm_alex, pm_santa
VOZ = VOZES["alex"]                            # masculina — combina com o Jorge (coach)
GENERO = {"masculina": VOZES["alex"], "feminina": VOZES["dora"]}


def sid_para(genero):
    """'masculina'|'feminina' → sid do pacote; qualquer outra coisa cai na masculina."""
    return GENERO.get(str(genero).lower(), GENERO["masculina"])

# Vozes Edge TTS (Microsoft): pt-BR nativo e natural, mas cada fala precisa de internet.
# "feminina" é a Francisca: a do Kokoro soa espanholada e fica só de reserva sem internet ("francisca": escolha antiga)
EDGE_VOZES = {"feminina": "pt-BR-FranciscaNeural", "francisca": "pt-BR-FranciscaNeural",
              "antonio": "pt-BR-AntonioNeural"}
EDGE_RATE = "-6%"


def edge_disponivel():
    # só procura o pacote: importar o edge_tts aqui travava a interface por 0,6 s (carrega certificados)
    return importlib.util.find_spec("edge_tts") is not None


def motor_pronto(escolha):
    """A voz escolhida consegue falar agora? Edge: basta a lib (a net falha na hora e cai
    para o Kokoro); Kokoro: precisa do modelo baixado."""
    if escolha in EDGE_VOZES:
        return edge_disponivel()
    return disponivel() and pronto()


def sintetizar_edge(texto, voz="pt-BR-FranciscaNeural", rate=EDGE_RATE):
    """Texto → bytes WAV via Edge TTS. Precisa de internet; erros sobem para o chamador."""
    import asyncio
    import edge_tts
    import soundfile as sf

    async def baixar():
        buf = b""
        async for bloco in edge_tts.Communicate(str(texto).strip(), voz, rate=rate).stream():
            if bloco["type"] == "audio":
                buf += bloco["data"]
        return buf

    dados, taxa = sf.read(io.BytesIO(asyncio.run(baixar())), dtype="float32")
    if dados.ndim > 1:
        dados = dados.mean(axis=1)
    if taxa <= 0 or not len(dados):
        raise RuntimeError("a Edge TTS devolveu áudio vazio")
    return _wav_bytes(dados, taxa)


def sintetizar_escolha(texto, escolha):
    """Voz salva → WAV. Voz Edge sem internet cai para o Kokoro (que cai para a voz do sistema no chamador)."""
    if escolha in EDGE_VOZES:
        try:
            return sintetizar_edge(texto, EDGE_VOZES[escolha])
        except Exception as erro:
            log(f"[voz] Edge TTS falhou, usando a voz offline: {type(erro).__name__} {str(erro)[:80]}")
    return sintetizar(texto, sid_para("feminina" if escolha == "francisca" else escolha))
NECESSARIOS = ("model.onnx", "voices.bin", "tokens.txt", "espeak-ng-data")
TAMANHO_MB = 330                               # compactado; ~400 MB extraídos
MAX_DOWNLOAD_BYTES = 450_000_000
MAX_EXTRAIDO_BYTES = 1_000_000_000
MAX_MEMBROS_TAR = 5_000
ARQUIVOS_CRITICOS = {
    "model.onnx": (325_560_556, "b40f62b166ac8164b0627ef48a0b358eda0985e272fb03ef5252e7206305da11"),
    "voices.bin": (28_200_960, "1c5a5b983d3d50d8586d437a51f3faa2da7919ce76a013c081e65671a3447c29"),
    "tokens.txt": (687, "6ebb6bb288f20f3ae8d004d3c2ca27697da27c037d75e81a60e2a6a663f95425"),
}


def pasta_modelo():
    """Onde o Kokoro fica: fora da pasta do projeto (que pode estar no OneDrive)."""
    if sys.platform == "win32":
        base = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
    else:
        base = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")
    return base / "Pestinha" / "Models" / NOME_PASTA


def pronto(pasta=None):
    pasta = pasta or pasta_modelo()
    for nome, (tamanho, _) in ARQUIVOS_CRITICOS.items():
        arquivo = pasta / nome
        if not arquivo.is_file() or arquivo.stat().st_size != tamanho:
            return False
    return (pasta / "espeak-ng-data").is_dir()


def sha256(caminho):
    digest = hashlib.sha256()
    with open(caminho, "rb") as arquivo:
        for bloco in iter(lambda: arquivo.read(1 << 20), b""):
            digest.update(bloco)
    return digest.hexdigest()


def validar_modelo(pasta=None):
    """Confere tamanho e SHA-256 dos arquivos críticos após extrair o pacote."""
    pasta = pasta or pasta_modelo()
    if not pronto(pasta):
        return False
    return all(sha256(pasta / nome) == esperado
               for nome, (_, esperado) in ARQUIVOS_CRITICOS.items())


def validar_membros_tar(membros):
    """Limita expansão e rejeita caminhos fora do diretório esperado e tipos especiais."""
    if len(membros) > MAX_MEMBROS_TAR:
        raise RuntimeError("O pacote de voz contém arquivos demais.")
    prefixo = NOME_PASTA
    total = 0
    for membro in membros:
        caminho = PurePosixPath(membro.name)
        if ("\\" in membro.name or ":" in membro.name or caminho.is_absolute()
                or ".." in caminho.parts or not caminho.parts or caminho.parts[0] != prefixo):
            raise RuntimeError("O pacote de voz contém um caminho inválido.")
        if not (membro.isfile() or membro.isdir()):
            raise RuntimeError("O pacote de voz contém um tipo de arquivo não permitido.")
        total += max(0, membro.size)
        if total > MAX_EXTRAIDO_BYTES:
            raise RuntimeError("O pacote de voz excede o limite de extração.")
    return total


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

    def __init__(self, texto, escolha=VOZ, parent=None):
        super().__init__(parent)
        self.texto = str(texto).strip()[:2_000]
        self.escolha = escolha       # int = sid Kokoro; str = voz salva ('francisca', 'masculina'…)

    def run(self):
        try:
            if self.texto:
                if isinstance(self.escolha, str):
                    self.pronto.emit(sintetizar_escolha(self.texto, self.escolha))
                else:
                    self.pronto.emit(sintetizar(self.texto, self.escolha))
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
        self._response_lock = threading.Lock()
        self._response = None

    def _set_response(self, response):
        with self._response_lock:
            self._response = response

    def cancel(self):
        """Solicita interrupção e fecha a conexão de download para liberar a leitura."""
        self.requestInterruption()
        with self._response_lock:
            resposta = self._response
        if resposta is not None:
            try:
                resposta.close()
            except Exception:
                pass

    def run(self):
        arq = None
        try:
            raiz = self.pasta.parent
            raiz.mkdir(parents=True, exist_ok=True)
            arq = raiz / (NOME_PASTA + ".tar.bz2.part")
            sessao = requests.Session()
            sessao.trust_env = False
            resposta = sessao.get(URL, stream=True, timeout=(15, 20))
            self._set_response(resposta)
            try:
                if self.isInterruptionRequested():
                    resposta.close()
                    arq.unlink(missing_ok=True)
                    return
                with resposta:
                    resposta.raise_for_status()
                    total = int(resposta.headers.get("content-length") or 0)
                    if total > MAX_DOWNLOAD_BYTES:
                        raise RuntimeError("O pacote de voz excede o limite de download.")
                    feito = 0
                    with open(arq, "wb") as f:
                        for bloco in resposta.iter_content(1 << 20):
                            if self.isInterruptionRequested():
                                arq.unlink(missing_ok=True)
                                return
                            if not bloco:
                                continue
                            feito += len(bloco)
                            if feito > MAX_DOWNLOAD_BYTES:
                                raise RuntimeError("O pacote de voz excede o limite de download.")
                            f.write(bloco)
                            if total:
                                self.progresso.emit(min(89, feito * 89 // total))
            finally:
                self._set_response(None)
            if self.isInterruptionRequested():
                arq.unlink(missing_ok=True)
                return
            self.progresso.emit(92)
            # Valida caminhos, tipos e tamanho antes da extração.
            with tarfile.open(arq) as t:
                validar_membros_tar(t.getmembers())
                if self.isInterruptionRequested():
                    arq.unlink(missing_ok=True)
                    return
                t.extractall(raiz, filter="data")
            arq.unlink(missing_ok=True)
            if not validar_modelo(self.pasta):
                raise RuntimeError("O pacote está incompleto ou a verificação SHA-256 falhou.")
            self.progresso.emit(100)
            self.concluido.emit()
        except Exception as error:
            if not self.isInterruptionRequested():
                self.erro.emit(f"Download da voz fixa falhou: {str(error)[:200]}")
        finally:
            resposta = None
            with self._response_lock:
                resposta, self._response = self._response, None
            if resposta is not None:
                try:
                    resposta.close()
                except Exception:
                    pass
            if arq is not None:
                arq.unlink(missing_ok=True)
