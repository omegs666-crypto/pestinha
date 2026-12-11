"""Letras sincronizadas (tempo por linha) do LRCLIB, opcionais.

Lógica adaptada do PixelPerch (src/music/lyrics.rs, MIT © 2026 Rover1218): formato LRC,
limpeza de títulos e a busca exata seguida da busca aproximada pela duração.
Só envia título, artista, álbum e duração ao lrclib.net, uma vez por faixa, quando a opção
`letras_online` está ligada. Nada sobre o usuário é enviado.
"""

import re
import unicodedata

import requests

BASE = "https://lrclib.net/api"
FOLGA_DURACAO_S = 3.0
TIMEOUT_S = 6
USER_AGENT = "Pestinha (https://github.com/omegs666-crypto/pestinha)"
RUIDO_TITULO = ("official", "video", "audio", "lyric", "visuali", "remaster", "hd", "4k", "mv")
_CARIMBO = re.compile(r"^\s*(\d+)\s*:\s*(\d{1,2})(?:\.(\d+))?\s*$")


def _carimbo_ms(texto):
    m = _CARIMBO.match(texto)
    if not m:
        return None
    minutos, segundos, fracao = int(m.group(1)), int(m.group(2)), m.group(3) or ""
    if segundos >= 60:
        return None
    fracao_ms = int((fracao + "00")[:3]) if fracao else 0
    return (minutos * 60 + segundos) * 1000 + fracao_ms


def parse_lrc(texto):
    """'[mm:ss.xx]linha' → [(ms, linha)] ordenado; aceita vários carimbos por linha e ignora tags."""
    saida = []
    for bruta in str(texto or "").splitlines():
        resto, carimbos = bruta.lstrip(), []
        while resto.startswith("["):
            fim = resto.find("]")
            if fim < 0:
                break
            ms = _carimbo_ms(resto[1:fim])
            if ms is None:
                break
            carimbos.append(ms)
            resto = resto[fim + 1:]
        saida.extend((ms, resto.strip()) for ms in carimbos)
    saida.sort(key=lambda item: item[0])
    return saida


def linha_atual(tempos_ms, posicao_ms):
    """Índice da última linha que já começou; -1 antes da primeira."""
    indice = -1
    for i, ms in enumerate(tempos_ms):
        if ms > posicao_ms:
            break
        indice = i
    return indice


def _sem_ruido(texto):
    def trocar(m):
        return "" if any(p in m.group(0).casefold() for p in RUIDO_TITULO) else m.group(0)
    return " ".join(re.sub(r"[\(\[][^\)\]]*[\)\]]", trocar, texto).split())


def limpar_termos(titulo, artista):
    """'Artista - Música (Official Video)' → ('Música', 'Artista') para a segunda busca."""
    t = _sem_ruido(str(titulo or ""))
    t = t.split(" | ", 1)[0].strip()
    a = str(artista or "").strip()
    if a.endswith(" - Topic"):
        a = a[:-8].strip()
    if a.casefold().endswith("vevo"):
        a = a[:-4].strip()
    for sep in (" - ", " \u2013 ", " \u2014 "):
        if sep in t:
            a, t = (p.strip() for p in t.split(sep, 1))
            break
    return t, a


def _sincronizada(item):
    linhas = parse_lrc((item or {}).get("syncedLyrics") or "")
    return linhas or None


def _normalizar_comparacao(texto):
    texto = unicodedata.normalize("NFKD", str(texto or "").casefold())
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    return " ".join(re.sub(r"[^\w]+", " ", texto).split())


def _titulo_compativel(escolhido, retornado, artista):
    alvo = {_normalizar_comparacao(escolhido),
            _normalizar_comparacao(limpar_termos(escolhido, artista)[0])}
    titulo, _ = limpar_termos(retornado, artista)
    return bool(alvo & {_normalizar_comparacao(retornado), _normalizar_comparacao(titulo)})


def _artista_compativel(escolhido, retornado):
    escolhido = _normalizar_comparacao(escolhido)
    retornado = _normalizar_comparacao(retornado)
    if not escolhido or not retornado:
        return False
    if escolhido == retornado:
        return True
    # LRCLIB may append guest artists that Spotify lists separately.
    base = re.split(r"\b(?:feat|ft|featuring)\b", retornado, maxsplit=1)[0].strip()
    return escolhido == base


def _corresponde_faixa(item, titulo, artista, duracao_s):
    if not isinstance(item, dict):
        return False
    titulo_lrc = str(item.get("trackName") or "").strip()
    artista_lrc = str(item.get("artistName") or "").strip()
    if not titulo_lrc or not artista_lrc:
        return False
    if not _titulo_compativel(titulo, titulo_lrc, artista):
        return False
    if not _artista_compativel(artista, artista_lrc):
        return False
    if duracao_s:
        try:
            duracao_lrc = float(item.get("duration"))
        except (TypeError, ValueError):
            return False
        if abs(duracao_lrc - float(duracao_s)) > FOLGA_DURACAO_S:
            return False
    return True


def _json(sessao, url, params):
    resposta = sessao.get(url, params=params, timeout=TIMEOUT_S)
    if resposta.status_code == 404:
        return None
    resposta.raise_for_status()
    return resposta.json()


def _buscar(sessao, titulo, artista, duracao_s):
    itens = _json(sessao, f"{BASE}/search", {"artist_name": artista, "track_name": titulo}) or []
    for item in itens if isinstance(itens, list) else []:
        if not _corresponde_faixa(item, titulo, artista, duracao_s):
            continue
        linhas = _sincronizada(item)
        if linhas:
            return linhas
    return []


def buscar_letras(titulo, artista, album="", duracao_s=0.0, sessao=None):
    """[(ms, linha)] da faixa, ou [] sem letra sincronizada. Exceções de rede sobem para o chamador."""
    titulo, artista = str(titulo or "").strip(), str(artista or "").strip()
    if not titulo:
        return []
    sessao = sessao or requests.Session()
    sessao.headers.setdefault("User-Agent", USER_AGENT)
    exata = _json(sessao, f"{BASE}/get", {"artist_name": artista, "track_name": titulo,
                                          "album_name": album or "", "duration": int(duracao_s or 0)})
    linhas = _sincronizada(exata) if _corresponde_faixa(exata, titulo, artista, duracao_s) else None
    if linhas:
        return linhas
    linhas = _buscar(sessao, titulo, artista, duracao_s)
    if linhas:
        return linhas
    t, a = limpar_termos(titulo, artista)
    if not t or (t, a) == (titulo, artista):
        return []
    return _buscar(sessao, t, a, duracao_s)
