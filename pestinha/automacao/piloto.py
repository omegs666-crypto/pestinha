"""PILOTO - o Núcleo dirige a tela sozinho: olha a janela → o modelo escolhe UM passo → executa → repete.

Roda numa thread própria, um passo por vez (estilo agente, mas com o estado da tela a cada
iteração). Para por: o modelo declarar fim/"parar", Esc duas vezes (evento PARADA), a frase
"para o piloto" ou o limite de passos.

Segurança: dentro do laço só saem ferramentas que não exigem confirmação humana (livre e
pergunta_uma_vez) mais as três de toque na tela — clicar, digitar e apontar são o trabalho
do piloto. Desligar o PC, fechar apps, encerrar processos, enviar Telegram e chamadas HTTP
continuam exigindo uma confirmação sua e são negadas aqui.
"""

import json
import re
import threading

from .ferramentas_agente import PARADA, executar_plano

PASSOS_MAX = 14
HISTORICO_MAX = 8
TELA_DIRETA = {"tela_clicar", "tela_digitar", "tela_apontar"}


def permitida(nome, nivel):
    """O piloto dirige a janela: libera o que não pede confirmação + o toque na tela."""
    return nivel != "sempre" or nome in TELA_DIRETA


def passo_do_modelo(texto):
    """JSON de UM passo: {"ferramenta","args"} | {"fim": "resumo"} | {"parar": "motivo"}; None se inválido."""
    bruto = str(texto or "").strip()
    if "```" in bruto:
        bruto = re.sub(r"```[a-zA-Z]*", "", bruto).strip()
    if not bruto.startswith("{"):
        ini, fim = bruto.find("{"), bruto.rfind("}")
        bruto = bruto[ini:fim + 1] if 0 <= ini < fim else ""
    try:
        dados = json.loads(bruto)
    except (ValueError, TypeError):
        return None
    if not isinstance(dados, dict):
        return None
    if dados.get("fim"):
        return {"tipo": "fim", "resumo": str(dados["fim"])[:400]}
    if dados.get("parar"):
        return {"tipo": "parar", "motivo": str(dados["parar"])[:400]}
    if isinstance(dados.get("ferramenta"), str):
        args = dados.get("args") if isinstance(dados.get("args"), dict) else {}
        return {"tipo": "passo", "ferramenta": dados["ferramenta"], "args": args}
    return None


def prompt_passo(objetivo, estado, historico, registro):
    """Mensagens para o modelo escolher o próximo passo do piloto."""
    linhas = [f'- {nome}: {registro.obter(nome)["descricao"]}'
              for nome in registro.nomes()
              if permitida(nome, registro.obter(nome)["nivel"])]
    sistema = (
        "Você é o Piloto do Pestinha e dirige a tela do PC sozinho, um passo por vez. "
        "Responda somente JSON, numa das formas:\n"
        '- {"ferramenta": "nome", "args": {...}} — o próximo passo\n'
        '- {"fim": "frase dizendo o que concluiu"} — quando o objetivo estiver cumprido\n'
        '- {"parar": "por que não dá para continuar"} — se estiver preso ou for perigoso\n'
        "Regras: um passo por resposta; prefira tela_ler quando a tela mudar; não repita um "
        "passo que já falhou igual; ferramentas que faltam na lista não podem ser usadas.\n"
        "Ferramentas:\n" + "\n".join(linhas))
    ultimos = "\n".join(historico[-HISTORICO_MAX:]) or "(nenhum passo ainda)"
    usuario = f"Objetivo: {objetivo}\n\nA janela ativa agora:\n{estado}\n\nÚltimos passos:\n{ultimos}"
    return [{"role": "system", "content": sistema}, {"role": "user", "content": usuario}]


class Piloto(threading.Thread):
    """Laço observa→pergunta→executa numa thread daemon; callbacks são chamados de dentro dela."""

    def __init__(self, objetivo, registro, observar, perguntar, executar=None,
                 ao_passo=None, ao_fim=None, passos_max=PASSOS_MAX):
        super().__init__(name="piloto", daemon=True)
        self.objetivo = str(objetivo or "").strip()[:300]
        self._registro = registro
        self._observar = observar
        self._perguntar = perguntar
        self._executar = executar
        self._ao_passo = ao_passo or (lambda *a: None)
        self._ao_fim = ao_fim or (lambda r: None)
        self._passos_max = passos_max
        self._parar = threading.Event()

    def parar(self):
        self._parar.set()

    def _interrompido(self):
        return self._parar.is_set() or PARADA.is_set()

    def _passo(self, passo):
        if self._executar is not None:
            return self._executar(passo)
        nome, nivel = passo["ferramenta"], (self._registro.obter(passo["ferramenta"]) or {}).get("nivel")
        if not permitida(nome, nivel or ""):
            return f"{nome} precisa de confirmação humana — sem permissão no Piloto."
        resultados = executar_plano(self._registro, [passo], pedir_permissao=lambda n, v: permitida(n, v))
        r = resultados[0] if resultados else {}
        return str(r.get("resultado") or r.get("motivo") or "sem resposta")

    def run(self):
        historico, invalidas = [], 0
        try:
            for _ in range(self._passos_max):
                if self._interrompido():
                    return self._ao_fim("Piloto interrompido.")
                estado = self._observar()
                passo = passo_do_modelo(self._perguntar(prompt_passo(
                    self.objetivo, estado, historico, self._registro)))
                if self._interrompido():          # pararam enquanto o modelo pensava
                    return self._ao_fim("Piloto interrompido.")
                if passo is None:
                    invalidas += 1
                    historico.append("o modelo respondeu algo que não era um passo válido")
                    if invalidas >= 2:
                        return self._ao_fim("O modelo não devolveu passos válidos duas vezes. Piloto encerrado.")
                    continue
                invalidas = 0
                if passo["tipo"] == "fim":
                    return self._ao_fim(passo["resumo"] or "Piloto concluiu.")
                if passo["tipo"] == "parar":
                    return self._ao_fim(f"Piloto parou: {passo['motivo']}")
                resultado = self._passo(passo)
                self._ao_passo(passo["ferramenta"], passo["args"], resultado)
                historico.append(f"{passo['ferramenta']} {passo['args']} → {resultado}")
            self._ao_fim(f"Cheguei no limite de {self._passos_max} passos sem concluir; Piloto encerrado.")
        except Exception as erro:      # o piloto nunca derruba o app
            self._ao_fim(f"O Piloto quebrou: {type(erro).__name__} {str(erro)[:120]}")
