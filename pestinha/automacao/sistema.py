"""Ações diretas do PC para o Núcleo: hora, volume, brilho, bloqueio, energia, status e o resumo do dia.

Cada função recebe as dependências do sistema injetadas (``_ler``, ``_ajustar``, ``_rodar``, ``_clima``...)
para os testes trocarem por dublês — nada aqui roda efeito colateral sem ser pedido.
"""

import subprocess
import sys
from datetime import datetime
from pathlib import Path

SEM_JANELA = 0x08000000

# Ações que o executor do Núcleo responde direto, sem passar pelo diagrama de Fluxos.
ACOES = {"hora", "resumo_dia", "status_pc", "volume", "brilho", "bloquear", "energia"}
COMANDOS_ENERGIA = {"desligar", "reiniciar", "cancelar"}
COMANDOS_VOLUME = {"subir", "descer", "definir", "mudo", "desmudo", "ver"}
COMANDOS_BRILHO = {"subir", "descer", "definir", "ver"}

DIAS_SEMANA = ["segunda-feira", "terça-feira", "quarta-feira", "quinta-feira",
               "sexta-feira", "sábado", "domingo"]
MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho",
         "julho", "agosto", "setembro", "outubro", "novembro", "dezembro"]


def hora_agora(agora=None):
    agora = agora or datetime.now()
    return (f"São {agora:%H:%M} de {DIAS_SEMANA[agora.weekday()]}, "
            f"{agora.day} de {MESES[agora.month - 1]} de {agora.year}.")


def _pct(nivel):
    return max(0, min(100, int(nivel)))


def volume(comando="ver", nivel=None, _ler=None, _ajustar=None):
    """Volume mestre do Windows; 'ver' só conta como está. nivel 0-100 quando definir."""
    from ..compacta import controles
    ler = _ler or controles.ler_volume
    ajustar = _ajustar or controles.ajustar_volume
    atual = ler()
    if comando == "mudo":
        return "Mudo." if ajustar(mudo=True) else "Não consegui tirar o som."
    if comando == "desmudo":
        return "Som de volta." if ajustar(mudo=False) else "Não consegui voltar o som."
    if comando == "definir" and nivel is not None:
        alvo = _pct(nivel)
        return f"Volume em {alvo}%." if ajustar(valor=alvo / 100) else "Não consegui mexer no volume."
    if comando in {"subir", "descer"}:
        if atual is None:
            return "Não consegui ler o volume."
        passo = _pct(nivel if nivel is not None else 10) / 100
        alvo = max(0.0, min(1.0, atual["volume"] + (passo if comando == "subir" else -passo)))
        return f"Volume em {round(alvo * 100)}%." if ajustar(valor=alvo) else "Não consegui mexer no volume."
    if atual is None:
        return "Não consegui ler o volume."
    return f"Volume em {round(atual['volume'] * 100)}%." + (" Está mudo." if atual["mudo"] else "")


def brilho(comando="ver", nivel=None, _ler=None, _ajustar=None):
    """Brilho da tela; o Windows só expõe em notebooks (WmiMonitorBrightness)."""
    from ..compacta import controles
    ler = _ler or controles.ler_brilho
    ajustar = _ajustar or controles.ajustar_brilho
    atual = ler()
    if comando == "definir" and nivel is not None:
        alvo = _pct(nivel)
    elif comando in {"subir", "descer"}:
        if atual is None:
            return "Esse PC não deixa eu ver o brilho (só funciona em notebook)."
        alvo = _pct(atual + _pct(nivel if nivel is not None else 10) * (1 if comando == "subir" else -1))
    elif atual is not None:
        return f"Brilho em {atual}%."
    else:
        return "Esse PC não deixa eu ver o brilho (só funciona em notebook)."
    return f"Brilho em {alvo}%." if ajustar(alvo) else "Não consegui mexer no brilho."


def bloquear(_travar=None):
    """LockWorkStation: trava a tela na hora."""
    if sys.platform != "win32":
        return "Só sei bloquear no Windows."
    travar = _travar or (lambda: __import__("ctypes").windll.user32.LockWorkStation())
    travar()
    return "Tela bloqueada."


def energia(comando="desligar", _rodar=None):
    """Desliga ou reinicia com 30s de margem; 'cancelar' aborta pelo shutdown /a."""
    if sys.platform != "win32":
        return "Só sei mexer na energia no Windows."
    rodar = _rodar or (lambda args: subprocess.run(args, creationflags=SEM_JANELA))
    if comando not in COMANDOS_ENERGIA:
        return "Diga desligar, reiniciar ou cancelar."
    if comando == "cancelar":
        rodar(["shutdown", "/a"])
        return "Desligamento cancelado."
    if comando == "reiniciar":
        rodar(["shutdown", "/r", "/t", "30"])
        return "Reiniciando em 30 segundos — fala 'cancela o desligamento' se mudar de ideia."
    rodar(["shutdown", "/s", "/t", "30"])
    return "Desligando em 30 segundos — fala 'cancela o desligamento' se mudar de ideia."


def status_pc(_psutil=None):
    """Uso do PC em uma frase: CPU, memória, disco e bateria (se houver)."""
    import psutil as real
    psutil = _psutil or real
    cpu = psutil.cpu_percent(interval=0.2)
    mem = psutil.virtual_memory().percent
    disco = psutil.disk_usage("C:\\" if sys.platform == "win32" else "/").percent
    texto = f"CPU {cpu:.0f}%, memória {mem:.0f}%, disco {disco:.0f}%."
    bateria = psutil.sensors_battery()
    if bateria is not None:
        carga = f"{bateria.percent:.0f}%"
        texto += f" Bateria {carga}{' (na tomada)' if bateria.power_plugged else ''}."
    return texto


def resumo_dia(memoria, cidade="", agora=None, _clima=None, _noticias=None):
    """Resumo falado do dia: saudação e hora, lembretes de hoje, tempo de tela, clima e manchetes."""
    from . import apis_externas
    from ..compacta.lembretes import Lembretes
    from ..compacta.tempo_tela import TempoTela
    agora = agora or datetime.now()
    hoje = agora.date()
    saudacao = "Bom dia" if agora.hour < 12 else ("Boa tarde" if agora.hour < 18 else "Boa noite")
    partes = [f"{saudacao}! {hora_agora(agora)}"]
    do_dia = []
    for item in Lembretes(Path(memoria) / "lembretes.json").itens:
        try:
            quando = datetime.fromisoformat(item["quando"])
        except (TypeError, ValueError, KeyError):
            continue
        if quando.date() == hoje:
            do_dia.append(f"{quando:%H:%M} {item.get('texto', '')}")
    partes.append("Lembretes de hoje: " + "; ".join(do_dia) + "." if do_dia else "Nenhum lembrete para hoje.")
    uso = TempoTela(Path(memoria) / "tempo_tela.json").resumo(hoje)
    if uso["apps"]:
        topo = uso["apps"][0]
        partes.append(f"Até agora {uso['hoje'] // 60} min na tela, mais em {topo['nome']} ({topo['segundos'] // 60} min).")
    clima_fn = _clima or apis_externas.clima
    if cidade:
        try:
            partes.append(clima_fn(cidade))
        except Exception:
            pass
    noticias_fn = _noticias or apis_externas.noticias
    try:
        partes.append(noticias_fn())
    except Exception:
        pass
    return " ".join(partes)
