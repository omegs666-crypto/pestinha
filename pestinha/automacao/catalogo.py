"""Catálogo do diagrama de Automações: gatilhos, ações e campos permitidos, e o exemplo inicial.

Gatilhos locais: 'horario' e 'intervalo' (relógio), 'pasta' (arquivo novo numa pasta sua), 'voz' (o que
você fala) e 'email'/'mensagem' (simulados por enquanto; as fontes reais entram depois, em docs/AUTOMACOES.md).
"""

from ..grafos.motor import Especificacao, Motor
from ..grafos.persona import TONS
from . import midia

GATILHOS = {"manual": "Teste manual", "horario": "Horário (cada minuto)", "intervalo": "A cada 5 minutos",
            "pasta": "Arquivo novo na pasta", "voz": "Você falou (voz)",
            "email": "E-mail chegou (simulado)", "mensagem": "Mensagem chegou (simulado)"}
CAMPOS = {"texto": "Texto recebido", "evento": "Tipo de evento", "hora": "Hora (HH:MM)"}
CAMPO_TEXTO = {"chave": "texto", "rotulo": "Texto", "tipo": "texto", "padrao": "", "max": 200}
ACOES = {
    "notificar": {"nome": "Mostrar aviso", "campos": [
        {"chave": "titulo", "rotulo": "Título", "tipo": "texto", "padrao": "Pestinha", "max": 60},
        {"chave": "texto", "rotulo": "Texto", "tipo": "texto", "padrao": "Chegou algo novo", "max": 200}]},
    "falar": {"nome": "Falar no balão", "campos": [CAMPO_TEXTO, {"chave": "tom", "rotulo": "Tom", "tipo": "opcao",
                                                              "opcoes": TONS, "padrao": "calmo"}]},
    "falar_voz": {"nome": "Falar no balão e em voz", "campos": [CAMPO_TEXTO, {"chave": "tom", "rotulo": "Tom",
                                                                            "tipo": "opcao", "opcoes": TONS,
                                                                            "padrao": "calmo"}]},
    "musica": {"nome": "Controlar música", "campos": [
        {"chave": "comando", "rotulo": "Comando", "tipo": "opcao", "opcoes": midia.COMANDOS, "padrao": "tocar_pausar"}]},
    "abrir_app": {"nome": "Abrir aplicativo", "campos": [{"chave": "app", "rotulo": "Aplicativo", "tipo": "app", "padrao": ""}]},
    "fechar_app": {"nome": "Fechar aplicativo", "campos": [{"chave": "app", "rotulo": "Aplicativo", "tipo": "app", "padrao": ""}]},
}
EXEMPLO = {
    "versao": 2, "ativo": False,
    "nos": [
        {"id": "ex-email", "tipo": "gatilho", "nome": "", "x": 60, "y": 60, "config": {"evento": "email", "filtro": ""}},
        {"id": "ex-urgente", "tipo": "condicao", "nome": "", "x": 330, "y": 60,
         "config": {"campo": "texto", "operador": "contem", "valor": "urgente"}},
        {"id": "ex-voz-urg", "tipo": "acao", "nome": "", "x": 600, "y": 10,
         "config": {"acao": "falar_voz", "texto": "Tem e-mail urgente chegando!", "tom": "alerta"}},
        {"id": "ex-fim1", "tipo": "fim", "nome": "", "x": 860, "y": 10, "config": {}},
        {"id": "ex-fim2", "tipo": "fim", "nome": "", "x": 600, "y": 150, "config": {}},
        {"id": "ex-voz", "tipo": "gatilho", "nome": "", "x": 60, "y": 290, "config": {"evento": "voz", "filtro": "tocar música"}},
        {"id": "ex-musica", "tipo": "acao", "nome": "", "x": 330, "y": 290, "config": {"acao": "musica", "comando": "tocar_pausar"}},
        {"id": "ex-fim3", "tipo": "fim", "nome": "", "x": 600, "y": 290, "config": {}},
    ],
    "arestas": [
        {"id": "ex-a1", "origem": "ex-email", "porta": "saida", "destino": "ex-urgente"},
        {"id": "ex-a2", "origem": "ex-urgente", "porta": "sim", "destino": "ex-voz-urg"},
        {"id": "ex-a3", "origem": "ex-voz-urg", "porta": "saida", "destino": "ex-fim1"},
        {"id": "ex-a4", "origem": "ex-urgente", "porta": "nao", "destino": "ex-fim2"},
        {"id": "ex-a5", "origem": "ex-voz", "porta": "saida", "destino": "ex-musica"},
        {"id": "ex-a6", "origem": "ex-musica", "porta": "saida", "destino": "ex-fim3"},
    ],
}


def especificacao():
    return Especificacao(GATILHOS, ACOES, CAMPOS)


def criar_automacao(caminho, executar, agendar, contexto):
    return Motor(caminho, especificacao(), lambda: dict(EXEMPLO), executar, agendar, contexto)
