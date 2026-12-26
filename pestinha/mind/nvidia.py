"""Cliente do NVIDIA NIM (build.nvidia.com, formato OpenAI): o Núcleo usa quando o provedor é "nvidia".

A chave fica em memory/permissions.json (nvidia_key) ou na variável NVIDIA_API_KEY.
Os modelos do catálogo build.nvidia.com são gratuitos com limite de requisições;
o padrão é o nemotron-3.5-lightning-30b-a3b que o OpenUltron recomenda como cérebro.
"""

import json
import os
import urllib.request

from .segredos import limpar_mensagens

URL = "https://integrate.api.nvidia.com/v1/chat/completions"
MODELO_PADRAO = "nvidia/nemotron-3.5-lightning-30b-a3b"


def chave(perms):
    """Chave salva nas permissões; se estiver vazia, tenta a variável de ambiente."""
    salva = str((perms or {}).get("nvidia_key") or "").strip()
    return salva or os.environ.get("NVIDIA_API_KEY", "").strip()


def modelo(perms):
    """Modelo NIM configurado; vazio cai no nemotron padrão."""
    return str((perms or {}).get("nvidia_modelo") or MODELO_PADRAO).strip() or MODELO_PADRAO


def chat(mensagens, modelo, chave_api, timeout=60):
    """Uma resposta de texto do modelo NIM, no formato OpenAI."""
    corpo = json.dumps({"model": modelo, "messages": limpar_mensagens(mensagens),
                        "stream": False, "temperature": 0.6, "top_p": 0.95,
                        "max_tokens": 4096}).encode("utf-8")
    pedido = urllib.request.Request(URL, data=corpo, headers={
        "Content-Type": "application/json",
        "Authorization": f"Bearer {chave_api}",
    })
    with urllib.request.urlopen(pedido, timeout=timeout) as resposta:
        dados = json.loads(resposta.read().decode("utf-8"))
    escolhas = dados.get("choices") or []
    if not escolhas:
        return ""
    # modelos "thinking" separam o raciocínio em reasoning_content — só a resposta volta
    return str((escolhas[0].get("message") or {}).get("content") or "").strip()
