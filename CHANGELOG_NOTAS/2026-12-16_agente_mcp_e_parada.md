# Agente: servidor MCP do registro e parada de emergência

- `pestinha/automacao/servidor_mcp.py`: `criar_servidor(registro)` expõe cada ferramenta do registro
  como ferramenta MCP (SDK oficial `mcp`, já instalado: 1.27.2), com o nível de permissão na descrição.
- `pestinha/automacao/ferramentas_agente.py`: `parar_agente()` / `liberar_agente()` com um Event;
  enquanto parado, o laço não executa passos (todos voltam como "parado").
- Testes: `tests/test_servidor_mcp.py` (2), `tests/test_agente_ferramentas.py` (incluindo parada).
- Ainda não ligado: a parada ao Esc duas vezes na tela, e o servidor MCP não sobe como processo junto do app.
