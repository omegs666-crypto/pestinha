import asyncio
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from pestinha.automacao.ferramentas_agente import Registro  # noqa: E402
from pestinha.automacao.servidor_mcp import criar_servidor  # noqa: E402


def _registro():
    reg = Registro()
    reg.adicionar("somar", "Soma dois números.", "livre", lambda a=0, b=0: {"soma": a + b})
    reg.adicionar("apagar", "Apaga algo.", "sempre", lambda **kw: {"apagado": True})
    return reg


def test_servidor_expoe_as_ferramentas_com_nivel_na_descricao():
    servidor = criar_servidor(_registro())
    ferramentas = {t.name: t for t in asyncio.run(servidor.list_tools())}
    assert set(ferramentas) == {"somar", "apagar"}
    assert "permissão: sempre" in ferramentas["apagar"].description


def test_chamada_via_mcp_roda_a_ferramenta():
    servidor = criar_servidor(_registro())
    resposta = asyncio.run(servidor.call_tool("somar", {"args": {"a": 2, "b": 3}}))
    blocos = resposta[0] if isinstance(resposta, tuple) else resposta
    assert json.loads(blocos[0].text) == {"soma": 5}
