"""APIs externas de dados para o Núcleo: clima, cotação, notícias, pesquisa e chamada genérica.

Tudo sem chave (serviços públicos e gratuitos). Cada função aceita _buscar injetado,
para os testes não saírem para a internet de verdade.
"""

import json
import re
import urllib.parse
import urllib.request

LIMITE_RESPOSTA = 4000

_TEMPO = {0: "céu limpo", 1: "quase limpo", 2: "parcialmente nublado", 3: "nublado",
          45: "nevoeiro", 48: "nevoeiro", 51: "garoa", 53: "garoa", 55: "garoa",
          61: "chuva fraca", 63: "chuva", 65: "chuva forte", 66: "chuva congelante",
          67: "chuva congelante", 71: "neve", 73: "neve", 75: "neve forte", 77: "neve",
          80: "pancadas de chuva", 81: "pancadas de chuva", 82: "pancadas fortes",
          85: "neve", 86: "neve", 95: "trovoadas", 96: "trovoadas com granizo",
          99: "trovoadas com granizo"}


def buscar(url, timeout=15, dados=None, metodo=None):
    pedido = urllib.request.Request(url, data=dados, method=metodo,
                                    headers={"User-Agent": "Pestinha/1.0"})
    with urllib.request.urlopen(pedido, timeout=timeout) as resposta:
        return resposta.read().decode("utf-8", "replace")


def clima(cidade, _buscar=buscar):
    """Tempo agora numa cidade, pelo Open-Meteo (sem chave)."""
    nome = str(cidade or "").strip()
    if not nome:
        return "Diga a cidade."
    achados = json.loads(_buscar(
        "https://geocoding-api.open-meteo.com/v1/search?" + urllib.parse.urlencode(
            {"name": nome, "count": 1, "language": "pt", "format": "json"}))).get("results") or []
    if not achados:
        return f"Não achei a cidade {nome}."
    lugar = achados[0]
    agora = json.loads(_buscar(
        "https://api.open-meteo.com/v1/forecast?" + urllib.parse.urlencode(
            {"latitude": lugar["latitude"], "longitude": lugar["longitude"],
             "current": "temperature_2m,weather_code,wind_speed_10m",
             "timezone": "auto"}))).get("current") or {}
    tempo = _TEMPO.get(agora.get("weather_code"), "tempo desconhecido")
    return (f"{lugar['name']}: {tempo}, {agora.get('temperature_2m')}°C, "
            f"vento de {agora.get('wind_speed_10m')} km/h.")


def cotacao(moeda="USD", _buscar=buscar):
    """Quanto vale uma moeda em reais (open.er-api.com, sem chave)."""
    base = str(moeda or "USD").strip().upper()[:6]
    dados = json.loads(_buscar(f"https://open.er-api.com/v6/latest/{urllib.parse.quote(base)}"))
    valor = (dados.get("rates") or {}).get("BRL")
    if valor is None:
        return f"Não achei a cotação de {base}."
    return f"1 {base} vale R$ {valor:.2f}."


def noticias(_buscar=buscar):
    """Manchetes do G1 (RSS público)."""
    import xml.etree.ElementTree as ET
    raiz = ET.fromstring(_buscar("https://g1.globo.com/rss/g1/"))
    titulos = [t for t in (i.findtext("title", "").strip() for i in raiz.iter("item")) if t][:5]
    return "Manchetes do G1: " + " | ".join(titulos) if titulos else "Não achei manchetes agora."


def pesquisar(termo, _buscar=buscar):
    """Resposta instantânea do DuckDuckGo (sem chave; cobre pouco em português)."""
    dados = json.loads(_buscar("https://api.duckduckgo.com/?" + urllib.parse.urlencode(
        {"q": str(termo or "")[:200], "format": "json", "no_html": "1", "skip_disambig": "1"})))
    resposta = dados.get("AbstractText") or dados.get("Answer") or ""
    if not resposta:
        topicos = [t.get("Text", "") for t in dados.get("RelatedTopics") or [] if isinstance(t, dict)]
        resposta = " | ".join(t for t in topicos if t)[:600]
    return resposta or "A pesquisa instantânea não achou nada. Tente de outro jeito."


IDIOMAS = {"pt": "Português", "en": "Inglês", "es": "Espanhol", "fr": "Francês",
           "de": "Alemão", "it": "Italiano", "ja": "Japonês", "ko": "Coreano", "zh": "Chinês"}


def traduzir(texto, destino, origem="Autodetect", _buscar=buscar):
    """Traduz um texto pela MyMemory (sem chave). Segredos saem do texto antes de ir pra nuvem."""
    from ..mind import segredos
    limpo = segredos.limpar(str(texto or "")).strip()
    if not limpo:
        return ""
    destino = str(destino or "").strip().lower()
    if destino not in IDIOMAS:
        return f"Não conheço o idioma {destino or '?'}."
    partes = []
    try:
        for pedaco in _em_partes(limpo[:4000]):
            dados = json.loads(_buscar("https://api.mymemory.translated.net/get?" + urllib.parse.urlencode(
                {"q": pedaco.strip(), "langpair": f"{origem}|{destino}"}), timeout=15))
            saida = (dados.get("responseData") or {}).get("translatedText") or ""
            if "QUERY LENGTH LIMIT" in saida.upper():
                return "O texto é longo demais para a tradução rápida."
            if not saida or str(dados.get("responseStatus", 200)) != "200":
                return "A tradução rápida está indisponível agora (limite diário?)."
            partes.append(saida + pedaco[len(pedaco.rstrip()):])     # mantém as quebras de linha
    except (OSError, ValueError):
        return "Sem internet agora — tente de novo."
    return "".join(partes).strip()


def _em_partes(texto, limite=480):
    """A MyMemory aceita 500 bytes por pedido: corta no fim de frase, ou entre palavras."""
    atual = ""
    for frase in re.findall(r"[^.!?\n]*[.!?\n]+\s*|[^.!?\n]+$", texto):
        for trecho in [frase] if len(frase.encode()) <= limite else re.findall(r"\S{1,120}\s*", frase):
            if atual and len((atual + trecho).encode()) > limite:
                yield atual
                atual = ""
            atual += trecho
    if atual:
        yield atual


def http_pedir(url, metodo="GET", corpo="", _buscar=buscar):
    """Chamada genérica a uma API http(s). Só GET e POST; resposta cortada em LIMITE_RESPOSTA."""
    url = str(url or "").strip()
    if not url.lower().startswith(("http://", "https://")):
        return "Só chamo endereços http:// ou https://."
    metodo = str(metodo or "GET").upper()
    if metodo not in {"GET", "POST"}:
        return "Só faço GET ou POST."
    dados = str(corpo).encode("utf-8") if metodo == "POST" and corpo else None
    try:
        texto = _buscar(url, timeout=20, dados=dados, metodo=metodo)
        return f"Resposta: {texto[:LIMITE_RESPOSTA]}"
    except Exception as erro:
        return f"A chamada falhou: {type(erro).__name__}."
