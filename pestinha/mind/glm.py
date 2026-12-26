"""Cliente direto da API Z.ai, restrito aos modelos GLM publicados como gratuitos."""

import base64
import json
import os
import time
import urllib.error
import urllib.request

from .segredos import limpar_mensagens

URL = "https://api.z.ai/api/paas/v4/chat/completions"
MODELOS_TEXTO = ("glm-4.7-flash", "glm-4.6v-flash")
MODELO_VISAO = "glm-4.6v-flash"
MODELOS_GRATUITOS = frozenset((*MODELOS_TEXTO, MODELO_VISAO))
TENTATIVAS = 3
ESPERA_RETENTATIVA_S = 1.5
CODIGOS_SEM_RETENTATIVA = {"1113", "1112", "1308", "1309", "1310"}
CODIGOS_SEM_DIREITO = {"1113", "1112"}
MAX_IMAGENS = 4
MAX_IMAGEM_B64 = 8_000_000


class ErroGLM(RuntimeError):
    """Erro do provedor sem incluir chave, prompt ou corpo privado da resposta."""

    def __init__(self, mensagem, status=None):
        super().__init__(mensagem)
        self.status = status


def _codigo_erro(erro):
    """Código numérico da Z.ai (ex.: 1305), sem repetir texto da resposta nem dados do pedido."""
    try:
        codigo = json.loads(erro.read().decode("utf-8")).get("error", {}).get("code")
        return str(codigo) if codigo is not None else ""
    except Exception:
        return ""


def chave(perms):
    """Busca a chave local sem nunca a devolver à interface ou ao log."""
    salva = str((perms or {}).get("glm_api_key") or "").strip()
    return salva or os.environ.get("ZAI_API_KEY", "").strip() or os.environ.get("GLM_API_KEY", "").strip()


def modelo_texto(perms):
    escolhido = str((perms or {}).get("glm_modelo") or MODELOS_TEXTO[0]).strip().casefold()
    return escolhido if escolhido in MODELOS_TEXTO else MODELOS_TEXTO[0]


def modelo_visao(perms):
    escolhido = str((perms or {}).get("glm_visao") or MODELO_VISAO).strip().casefold()
    return escolhido if escolhido == MODELO_VISAO else MODELO_VISAO


def converter_imagens(mensagens):
    """Converte o campo local `images` do chat em blocos image_url compatíveis com Z.ai."""
    saida = []
    for mensagem in mensagens if isinstance(mensagens, list) else []:
        if not isinstance(mensagem, dict):
            continue
        item = {k: v for k, v in mensagem.items() if k != "images"}
        imagens = mensagem.get("images")
        if mensagem.get("role") == "user" and isinstance(imagens, list) and imagens:
            texto = item.get("content", "")
            blocos = [{"type": "text", "text": texto}] if isinstance(texto, str) and texto else []
            for imagem in imagens[:MAX_IMAGENS]:
                encoded = str(imagem or "").strip()
                if not encoded or len(encoded) > MAX_IMAGEM_B64:
                    raise ValueError("A imagem excede o limite permitido.")
                try:
                    base64.b64decode(encoded, validate=True)
                except (ValueError, TypeError):
                    raise ValueError("A imagem recebida é inválida.") from None
                blocos.append({"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{encoded}"}})
            item["content"] = blocos
        saida.append(item)
    return saida


def _texto_resposta(dados):
    escolhas = dados.get("choices") if isinstance(dados, dict) else None
    if not isinstance(escolhas, list) or not escolhas:
        raise ErroGLM("O GLM devolveu uma resposta vazia ou inválida.")
    mensagem = escolhas[0].get("message") if isinstance(escolhas[0], dict) else None
    conteudo = mensagem.get("content") if isinstance(mensagem, dict) else None
    if isinstance(conteudo, str):
        return conteudo.strip()
    if isinstance(conteudo, list):
        return " ".join(str(bloco.get("text", "")) for bloco in conteudo if isinstance(bloco, dict)).strip()
    raise ErroGLM("O GLM devolveu uma resposta em formato inesperado.")


def chat(mensagens, modelo, chave_api, timeout=90):
    """Uma resposta no endpoint oficial; `thinking` está sempre ligado para raciocínio."""
    modelo = str(modelo or "").strip().casefold()
    if modelo not in MODELOS_GRATUITOS:
        raise ValueError("Modelo GLM bloqueado: use somente um modelo gratuito permitido.")
    if not str(chave_api or "").strip():
        raise ErroGLM("A chave Z.ai não está cadastrada no Hub.")
    corpo = json.dumps({
        "model": modelo,
        "messages": limpar_mensagens(mensagens),
        "stream": False,
        "thinking": {"type": "enabled"},
    }).encode("utf-8")
    pedido = urllib.request.Request(URL, data=corpo, headers={
        "Content-Type": "application/json",
        "Authorization": f"Bearer {chave_api}",
    })
    for tentativa in range(TENTATIVAS):
        try:
            with urllib.request.urlopen(pedido, timeout=timeout) as resposta:
                dados = json.loads(resposta.read().decode("utf-8"))
            break
        except urllib.error.HTTPError as erro:
            codigo = _codigo_erro(erro)
            temporario = erro.code in {429, 500, 502, 503, 504} and codigo not in CODIGOS_SEM_RETENTATIVA
            if temporario and tentativa + 1 < TENTATIVAS:
                time.sleep(ESPERA_RETENTATIVA_S * (tentativa + 1))
                continue
            if erro.code in {401, 403}:
                raise ErroGLM("A chave Z.ai foi recusada. Confira a chave cadastrada no Hub.", erro.code) from None
            if codigo in CODIGOS_SEM_DIREITO:
                raise ErroGLM("A conta Z.ai não tem direito ou saldo para esse modelo. Nada foi cobrado; troque o provedor no menu do chat.",
                              erro.code) from None
            if erro.code == 429:
                raise ErroGLM("O GLM gratuito está sobrecarregado ou limitado agora (Z.ai"
                              + (f" {codigo}" if codigo else "") + "). Tente de novo em instantes ou troque o provedor no menu do chat.",
                              429) from None
            raise ErroGLM(f"O GLM está indisponível (HTTP {erro.code}).", erro.code) from None
        except (urllib.error.URLError, TimeoutError):
            raise ErroGLM("Não consegui conectar à API Z.ai. Confira a internet e tente novamente.") from None
        except (json.JSONDecodeError, UnicodeDecodeError):
            raise ErroGLM("A API Z.ai devolveu uma resposta inválida.") from None
    return _texto_resposta(dados)


def visao(pergunta, imagem, chave_api, timeout=120):
    """Envia print/foto reduzida ao modelo gratuito de visão GLM-4.6V-Flash."""
    dados = bytes(imagem or b"")
    if not dados or len(dados) > 12_000_000:
        raise ValueError("A imagem está vazia ou excede o limite permitido.")
    mime = "image/jpeg" if dados[:2] == b"\xff\xd8" else "image/png"
    encoded = base64.b64encode(dados).decode("ascii")
    mensagens = [{"role": "user", "content": [
        {"type": "text", "text": str(pergunta or "")},
        {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{encoded}"}},
    ]}]
    return chat(mensagens, MODELO_VISAO, chave_api, timeout)
