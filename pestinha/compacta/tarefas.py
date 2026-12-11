"""Gerenciador de tarefas simples: os programas que mais usam CPU e memória, com opção de encerrar."""

import os

import psutil

PROTEGIDOS = {"system", "registry", "smss.exe", "csrss.exe", "wininit.exe", "winlogon.exe", "services.exe",
              "lsass.exe", "svchost.exe", "dwm.exe", "explorer.exe", "fontdrvhost.exe", "memory compression",
              "system idle process", "secure system", "lsaiso.exe", "audiodg.exe", "spoolsv.exe"}


class Tarefas:
    def __init__(self):
        self._processos = {}

    def listar(self, limite=14):
        vivos, saida = {}, []
        nucleos = max(1, psutil.cpu_count() or 1)
        for proc in psutil.process_iter(["pid", "name", "memory_info"]):
            pid, nome = proc.info["pid"], str(proc.info["name"] or "")
            antigo = self._processos.get(pid)
            alvo = antigo if antigo is not None and antigo.info.get("name") == nome else proc
            vivos[pid] = alvo
            if pid <= 4 or not nome:
                continue
            try:
                cpu = alvo.cpu_percent(None) / nucleos
                memoria = proc.info["memory_info"]
                mem = (memoria.rss if memoria else 0) / 1_048_576
            except (psutil.Error, AttributeError):
                continue
            saida.append({"pid": pid, "nome": nome, "cpu": round(cpu, 1), "mem": round(mem),
                          "protegido": self.protegido(pid, nome)})
        self._processos = vivos
        saida.sort(key=lambda p: (p["cpu"], p["mem"]), reverse=True)
        return {"processos": saida[:limite], "cpu": psutil.cpu_percent(None),
                "mem": psutil.virtual_memory().percent, "discos": self.discos()}

    @staticmethod
    def protegido(pid, nome):
        return pid in {0, 4, os.getpid(), os.getppid()} or str(nome).casefold() in PROTEGIDOS

    @staticmethod
    def discos():
        saida = []
        for parte in psutil.disk_partitions(all=False):
            try:
                uso = psutil.disk_usage(parte.mountpoint)
            except OSError:
                continue
            saida.append({"nome": parte.device.rstrip("\\"), "uso": round(uso.percent),
                          "livre_gb": round(uso.free / 1_073_741_824, 1)})
        return saida[:6]

    def encerrar(self, pid):
        try:
            proc = psutil.Process(int(pid))
            if self.protegido(proc.pid, proc.name()):
                return False
            proc.terminate()
            return True
        except (psutil.Error, ValueError, TypeError):
            return False
