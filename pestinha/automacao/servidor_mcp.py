"""Expõe o registro de ferramentas do agente como servidor MCP (SDK oficial `mcp`)."""
import json


def _ferramenta(executar):
    def chamar(args: dict) -> str:
        return json.dumps(executar(**(args or {})), ensure_ascii=False, default=str)
    return chamar


def criar_servidor(registro):
    from mcp.server.fastmcp import FastMCP

    servidor = FastMCP("pestinha")
    for nome in registro.nomes():
        ferramenta = registro.obter(nome)
        descricao = f"{ferramenta['descricao']} (permissão: {ferramenta['nivel']})"
        servidor.add_tool(_ferramenta(ferramenta["executar"]), name=nome, description=descricao)
    return servidor
