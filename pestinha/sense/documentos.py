"""Texto de documentos (PDF e Word) para o Núcleo ler: tudo em memória, sem gravar nada em disco."""

import io

EXTENSOES = {".pdf", ".docx"}
TEXTO_MAX = 40_000


def extensao_suportada(nome):
    return any(str(nome).casefold().endswith(ext) for ext in EXTENSOES)


def extrair_texto(nome, dados):
    """Texto do PDF ou Word (até TEXTO_MAX caracteres); None se não der para ler."""
    nome = str(nome).casefold()
    try:
        if nome.endswith(".pdf"):
            from pypdf import PdfReader
            leitor = PdfReader(io.BytesIO(dados))
            texto = "\n".join((pagina.extract_text() or "") for pagina in leitor.pages)
        elif nome.endswith(".docx"):
            import docx
            documento = docx.Document(io.BytesIO(dados))
            texto = "\n".join(paragrafo.text for paragrafo in documento.paragraphs)
        else:
            return None
    except Exception:          # arquivo corrompido ou protegido: o chat avisa, o app segue
        return None
    texto = texto.strip()
    return texto[:TEXTO_MAX] if texto else None
