"""Letras sincronizadas (tempo por linha) do LRCLIB, opcionais.

Lógica adaptada do PixelPerch (src/music/lyrics.rs, MIT © 2026 Rover1218): formato LRC,
limpeza de títulos e a busca exata seguida da busca aproximada pela duração.
Só envia título, artista, álbum e duração ao lrclib.net, uma vez por faixa, quando a opção
`letras_online` está ligada. Nada sobre o usuário é enviado.
"""

import re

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


def _json(sessao, url, params):
    resposta = sessao.get(url, params=params, timeout=TIMEOUT_S)
    if resposta.status_code == 404:
        return None
    resposta.raise_for_status()
    return resposta.json()


def _buscar(sessao, titulo, artista, duracao_s):
    itens = _json(sessao, f"{BASE}/search", {"artist_name": artista, "track_name": titulo}) or []
    for item in itens if isinstance(itens, list) else []:
        d = float(item.get("duration") or 0)
        if duracao_s and abs(d - duracao_s) > FOLGA_DURACAO_S:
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
    linhas = _sincronizada(exata) if isinstance(exata, dict) else None
    if linhas:
        return linhas
    linhas = _buscar(sessao, titulo, artista, duracao_s)
    if linhas:
        return linhas
    t, a = limpar_termos(titulo, artista)
    if not t or (t, a) == (titulo, artista):
        return []
    return _buscar(sessao, t, a, duracao_s)
