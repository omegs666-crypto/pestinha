"""Helpers for local image conversion; source files are never overwritten."""

from pathlib import Path
import shutil
import subprocess
import tempfile


FORMATOS_IMAGEM = ("png", "jpg", "bmp", "tiff", "webp")
ALIAS_FORMATO = {"jpeg": "jpg", "tif": "tiff"}
AUDIO = {"mp3", "m4a", "wav", "flac", "wma", "aac", "ogg", "opus"}
VIDEO = {"mp4", "mov", "mkv", "avi", "wmv", "webm", "m4v", "3gp", "mts", "mpg"}


def formato_origem(caminho):
    extensao = Path(caminho).suffix.casefold().lstrip(".")
    return ALIAS_FORMATO.get(extensao, extensao)


def formatos_destino(caminho, suportados=FORMATOS_IMAGEM):
    atual = formato_origem(caminho)
    return [fmt for fmt in FORMATOS_IMAGEM if fmt in suportados and fmt != atual]


def formatos_disponiveis():
    from PySide6.QtGui import QImageWriter

    aceitos = {ALIAS_FORMATO.get(bytes(item).decode("ascii").casefold(),
                                 bytes(item).decode("ascii").casefold())
               for item in QImageWriter.supportedImageFormats()}
    return [fmt for fmt in FORMATOS_IMAGEM if fmt in aceitos]


def tipo_arquivo(caminho):
    extensao = formato_origem(caminho)
    if extensao in AUDIO:
        return "audio"
    if extensao in VIDEO:
        return "video"
    if extensao in FORMATOS_IMAGEM or extensao in {"jpeg", "tif"}:
        return "imagem"
    return "desconhecido"


def opcoes_conversao(caminho):
    tipo = tipo_arquivo(caminho)
    atual = formato_origem(caminho)
    if tipo == "imagem":
        return formatos_destino(caminho, formatos_disponiveis())
    if tipo == "audio" and shutil.which("ffmpeg"):
        return [f for f in ("mp3", "m4a", "wav", "flac") if f != atual]
    if tipo == "video" and shutil.which("ffmpeg"):
        return [f for f in ("mp4", "mp3", "wav") if f != atual]
    return []


def caminho_livre(pasta, nome, extensao, existe=Path.exists):
    base = Path(pasta) / f"{nome}.{extensao}"
    if not existe(base):
        return base
    for numero in range(2, 10_000):
        candidato = Path(pasta) / f"{nome} ({numero}).{extensao}"
        if not existe(candidato):
            return candidato
    raise FileExistsError("Não há nome de arquivo livre para salvar.")


def converter_imagem(origem, formato):
    from PySide6.QtCore import QByteArray, QBuffer, QIODevice
    from PySide6.QtGui import QImageReader, QImageWriter

    origem = Path(origem)
    formato = str(formato).casefold().lstrip(".")
    suportados = {bytes(item).decode("ascii").casefold() for item in QImageWriter.supportedImageFormats()}
    if formato not in FORMATOS_IMAGEM or formato not in suportados:
        raise ValueError("Este formato de imagem não está disponível.")
    if formato_origem(origem) == formato:
        raise ValueError("O arquivo já está nesse formato.")

    leitor = QImageReader(str(origem))
    leitor.setAutoTransform(True)
    imagem = leitor.read()
    if imagem.isNull():
        raise ValueError("Não foi possível abrir essa imagem.")

    dados = QByteArray()
    buffer = QBuffer(dados)
    if not buffer.open(QIODevice.OpenModeFlag.WriteOnly):
        raise OSError("Não foi possível preparar a conversão.")
    escritor = QImageWriter(buffer, formato.encode("ascii"))
    if formato == "jpg":
        escritor.setQuality(94)
    if not escritor.write(imagem):
        raise ValueError(escritor.errorString() or "Não foi possível converter a imagem.")
    conteudo = bytes(dados)
    buffer.close()

    destino = caminho_livre(origem.parent, origem.stem, formato)
    with destino.open("xb") as arquivo:
        try:
            arquivo.write(conteudo)
            arquivo.flush()
        except Exception:
            destino.unlink(missing_ok=True)
            raise
    return destino


def converter_arquivo(origem, formato):
    tipo = tipo_arquivo(origem)
    if tipo == "imagem":
        return converter_imagem(origem, formato)
    if tipo not in {"audio", "video"} or formato not in opcoes_conversao(origem):
        raise ValueError("Este arquivo não tem uma conversão disponível neste PC.")
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise ValueError("Para converter áudio ou vídeo, instale o FFmpeg e reinicie o Pestinha.")

    origem = Path(origem)
    formato = str(formato).casefold().lstrip(".")
    with tempfile.TemporaryDirectory(prefix="pestinha-conversao-") as pasta_temp:
        temporario = Path(pasta_temp) / f"resultado.{formato}"
        comando = [ffmpeg, "-nostdin", "-hide_banner", "-loglevel", "error", "-n", "-i", str(origem)]
        if formato in {"mp3", "m4a", "wav", "flac"}:
            codec = {"mp3": "libmp3lame", "m4a": "aac", "wav": "pcm_s16le", "flac": "flac"}[formato]
            comando.extend(["-vn", "-c:a", codec])
        else:
            comando.extend(["-c:v", "libx264", "-c:a", "aac", "-pix_fmt", "yuv420p", "-movflags", "+faststart"])
        comando.append(str(temporario))
        try:
            resultado = subprocess.run(comando, capture_output=True, timeout=1800, check=False)
        except subprocess.TimeoutExpired as erro:
            raise ValueError("A conversão excedeu 30 minutos.") from erro
        if resultado.returncode or not temporario.is_file():
            raise ValueError("FFmpeg não conseguiu converter este arquivo.")

        destino = caminho_livre(origem.parent, origem.stem, formato)
        with temporario.open("rb") as entrada, destino.open("xb") as saida:
            try:
                shutil.copyfileobj(entrada, saida, length=1024 * 1024)
            except Exception:
                destino.unlink(missing_ok=True)
                raise
    return destino
