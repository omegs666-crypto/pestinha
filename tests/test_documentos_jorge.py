"""PDF e Word viram texto para o Jorge (anexos do chat e leitura)."""
import io
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from pestinha.sense.documentos import extrair_texto, extensao_suportada  # noqa: E402


def test_extensoes_de_documento_suportadas():
    assert extensao_suportada("relatorio.pdf") and extensao_suportada("contrato.DOCX")
    assert not extensao_suportada("planilha.xlsx")


def test_word_vira_texto(tmp_path):
    import docx
    doc = docx.Document()
    doc.add_paragraph("Fechar contrato até sexta.")
    buffer = io.BytesIO()
    doc.save(buffer)
    assert "Fechar contrato até sexta." in extrair_texto("notas.docx", buffer.getvalue())


def test_arquivo_corrompido_nao_derruba_a_leitura():
    assert extrair_texto("ruim.pdf", b"nao sou pdf") is None
    assert extrair_texto("ruim.docx", b"nao sou docx") is None
    assert extrair_texto("qualquer.xlsx", b"x") is None


def test_ponte_extrai_documento_enviado_pelo_chat(tmp_path):
    import base64
    import json
    import docx
    from PySide6.QtWidgets import QApplication
    from pestinha.ui.web_bridge import Ponte
    from tests.test_web_island import FakeApp
    QApplication.instance() or QApplication([])
    documento = docx.Document()
    documento.add_paragraph("Reunião na segunda.")
    buffer = io.BytesIO()
    documento.save(buffer)
    ponte = Ponte(FakeApp(tmp_path))
    recebidos = []
    ponte.documento_extraido.connect(lambda s: recebidos.append(json.loads(s)))
    ponte.extrair_documento("ata.docx", base64.b64encode(buffer.getvalue()).decode("ascii"))
    assert recebidos == [{"nome": "ata.docx", "texto": "Reunião na segunda."}]
    ponte.shutdown()
