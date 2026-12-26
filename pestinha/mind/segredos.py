"""Scrub de segredos: chaves, senhas e tokens são removidos do texto antes de subir pra nuvem.

Os clientes GLM e OpenRouter passam as mensagens por `limpar_mensagens` na hora de montar
o corpo do pedido — um trecho de `.env` colado no chat ou no contexto não vaza mais.
Imagens (blocos `image_url`) passam intactas: não são texto.
"""

import re

MARCADOR = "[segredo removido]"

# Do mais específico ao mais genérico; cada padrão vira MARCADOR.
PADROES = (
    re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z0-9 ]*PRIVATE KEY-----"),
    re.compile(r"\b(sk-[A-Za-z0-9_-]{8,}|gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|"
               r"xox[baprs]-[A-Za-z0-9-]{10,}|AIza[0-9A-Za-z_-]{20,}|AKIA[0-9A-Z]{16}|"
               r"nvapi-[A-Za-z0-9_-]{10,}|"
               r"ya29\.[A-Za-z0-9_-]{10,}|"
               r"eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,})"),
    re.compile(r"(?i)\b(api[-_ ]?key|access[-_ ]?key|secret|token|senha|password|passwd|pwd|"
               r"bearer|authorization)\s*[:=]\s*['\"]?[^\s'\"]{4,}"),
    re.compile(r"(?im)^\s*[A-Z][A-Z0-9_]{2,}\s*=\s*\S{4,}\s*$"),
)


def limpar(texto):
    """Texto com credenciais trocadas pelo marcador; entrada não-texto volta intacta."""
    if not isinstance(texto, str):
        return texto
    for padrao in PADROES:
        texto = padrao.sub(MARCADOR, texto)
    return texto


def limpar_mensagens(mensagens):
    """Mesma lista de mensagens com os textos limpos; blocos de imagem passam como estão."""
    if not isinstance(mensagens, list):
        return mensagens
    saida = []
    for mensagem in mensagens:
        if not isinstance(mensagem, dict):
            saida.append(mensagem)
            continue
        conteudo = mensagem.get("content")
        if isinstance(conteudo, str):
            saida.append({**mensagem, "content": limpar(conteudo)})
        elif isinstance(conteudo, list):
            blocos = [
                {**bloco, "text": limpar(bloco.get("text", ""))}
                if isinstance(bloco, dict) and bloco.get("type") == "text" else bloco
                for bloco in conteudo
            ]
            saida.append({**mensagem, "content": blocos})
        else:
            saida.append(mensagem)
    return saida
