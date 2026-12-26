"""Cliente do OpenRouter (formato OpenAI): o Núcleo usa a nuvem quando o provedor é "openrouter".

A chave fica em memory/permissions.json (openrouter_key) ou na variável OPENROUTER_API_KEY.
Ela nunca vai para o log nem para a página da ilha.
"""

import base64
import json
import os
import urllib.request

from .segredos import limpar_mensagens

URL = "https://openrouter.ai/api/v1/chat/completions"


def chave(perms):
    """Chave salva nas permissões; se estiver vazia, tenta a variável de ambiente."""
    salva = str((perms or {}).get("openrouter_key") or "").strip()
    return salva or os.environ.get("OPENROUTER_API_KEY", "").strip()


def modelo_gratuito(modelo):
    """Permite somente a rota pública gratuita ou IDs explicitamente marcados :free."""
    nome = str(modelo or "").strip().casefold()
    return nome == "openrouter/free" or nome.endswith(":free")


def chat(mensagens, modelo, chave_api, timeout=60):
    """Uma resposta de texto do modelo da nuvem, no formato OpenAI."""
    if not modelo_gratuito(modelo):
        raise ValueError("OpenRouter bloqueado: use openrouter/free ou um modelo gratuito com sufixo :free.")
    corpo = json.dumps({"model": modelo, "messages": limpar_mensagens(mensagens),
                        "stream": False}).encode("utf-8")
    pedido = urllib.request.Request(URL, data=corpo, headers={
        "Content-Type": "application/json",
        "Authorization": f"Bearer {chave_api}",
        "HTTP-Referer": "https://pestinha.local",
        "X-Title": "Pestinha",
    })
    with urllib.request.urlopen(pedido, timeout=timeout) as resposta:
        dados = json.loads(resposta.read().decode("utf-8"))
    escolhas = dados.get("choices") or []
    if not escolhas:
        return ""
    return str((escolhas[0].get("message") or {}).get("content") or "").strip()


def visao(pergunta, png, modelo, chave_api, timeout=120):
    """Manda um print (PNG em bytes) a um modelo da nuvem com visão e devolve a descrição."""
    imagem = base64.b64encode(png).decode("ascii")
    mime = "image/jpeg" if png[:2] == b"\xff\xd8" else "image/png"
    return chat([{"role": "user", "content": [
        {"type": "text", "text": pergunta},
        {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{imagem}"}}]}],
        modelo, chave_api, timeout)
