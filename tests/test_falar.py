"""Voz fixa Kokoro: validação local do modelo, do tar e do cancelamento do download."""
import hashlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import pytest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from pestinha.sense import falar  # noqa: E402


def _app():
    return QApplication.instance() or QApplication([])


def _modelo_teste(pasta, monkeypatch):
    arquivos = {"model.onnx": b"modelo", "voices.bin": b"vozes", "tokens.txt": b"tokens"}
    manifesto = {}
    for nome, conteudo in arquivos.items():
        (pasta / nome).write_bytes(conteudo)
        manifesto[nome] = (len(conteudo), hashlib.sha256(conteudo).hexdigest())
    (pasta / "espeak-ng-data").mkdir()
    monkeypatch.setattr(falar, "ARQUIVOS_CRITICOS", manifesto)


def test_pronto_e_validar_modelo_rejeitam_arquivo_alterado(tmp_path, monkeypatch):
    _app()
    _modelo_teste(tmp_path, monkeypatch)
    assert falar.pronto(tmp_path)
    assert falar.validar_modelo(tmp_path)

    (tmp_path / "model.onnx").write_bytes(b"modElo")
    assert falar.pronto(tmp_path)  # mesmo tamanho; o hash detecta corrupção
    assert not falar.validar_modelo(tmp_path)


def test_pronto_exige_diretorio_espeak(tmp_path, monkeypatch):
    _app()
    _modelo_teste(tmp_path, monkeypatch)
    (tmp_path / "espeak-ng-data").rmdir()
    (tmp_path / "espeak-ng-data").write_bytes(b"nao e diretorio")
    assert not falar.pronto(tmp_path)


def test_validar_membros_tar_rejeita_traversal_e_expansao_excessiva(monkeypatch):
    _app()
    caminho = f"{falar.NOME_PASTA}/model.onnx"
    arquivo = falar.tarfile.TarInfo(caminho)
    arquivo.size = 10
    assert falar.validar_membros_tar([arquivo]) == 10

    traversal = falar.tarfile.TarInfo(f"{falar.NOME_PASTA}/../../fora.txt")
    with pytest.raises(RuntimeError, match="caminho inválido"):
        falar.validar_membros_tar([traversal])

    monkeypatch.setattr(falar, "MAX_EXTRAIDO_BYTES", 9)
    with pytest.raises(RuntimeError, match="limite de extração"):
        falar.validar_membros_tar([arquivo])


def test_cancelar_baixador_fecha_resposta_ativa(tmp_path):
    _app()

    class Resposta:
        fechada = False

        def close(self):
            self.fechada = True

    baixador = falar.Baixador(pasta=tmp_path / falar.NOME_PASTA)
    resposta = Resposta()
    baixador._set_response(resposta)
    baixador.cancel()
    assert resposta.fechada
