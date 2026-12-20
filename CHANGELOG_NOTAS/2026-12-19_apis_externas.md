# Integração de APIs externas (OpenRouter + dados públicos)

- `pestinha/mind/nuvem.py` (novo): cliente do OpenRouter no formato OpenAI
  (`chat/completions`, com `visao` por image_url base64). A chave vem de
  `openrouter_key` nas permissões ou da variável `OPENROUTER_API_KEY`; nunca vai
  para o log nem para a página.
- `pestinha/config.py`: novas permissões `provedor_llm` ("ollama"|"openrouter"),
  `openrouter_key`, `openrouter_modelo` (padrão `openrouter/auto`) e
  `openrouter_visao`.
- `web_bridge._consultar_modelo`: com provedor "openrouter" e chave salva, o plano
  e a escolha de ação rodam na nuvem; sem chave, cai no Ollama local.
- `web_bridge._ver_tela`: a visão da tela usa a nuvem quando provedor+chave+modelo
  estão definidos; senão segue no modelo local (qwen3-vl).
- `plano_do_modelo` aceita JSON embrulhado em cerca ```json ou com texto à volta
  (respostas típicas de modelos de nuvem).
- `pestinha/automacao/apis_externas.py` (novo) e ferramentas do agente:
  - `clima` (Open-Meteo, livre): "como está o clima em são paulo", "vai chover hoje".
  - `cotacao` (open.er-api.com, livre): "cotação do dólar", "quanto está o euro".
  - `noticias` (RSS do G1, livre): "quais as notícias".
  - `web_pesquisar` (DuckDuckGo instantâneo, livre): "pesquisa X na internet".
  - `http_pedir` (sempre pergunta): GET/POST em endereço http(s), resposta cortada
    em 4 KB; file:// e outros esquemas recusados.
- `ferramenta_direta` reconhece essas frases sem perguntar ao modelo.
- Hub, grupo Núcleo: linhas novas "Cérebro do Núcleo" (Ollama/OpenRouter),
  "Chave do OpenRouter" (campo senha + Salvar) e "Modelo da nuvem". O estado envia
  `openrouter_key_set` (bool) — a chave nunca é enviada à página.
  Cache: `hub.js?v=2026-12-19-nuvem`.
- Testes: `tests/test_apis_externas.py` (14 testes, rede simulada); suítes de voz,
  intenção, agente e ilha passam; só falha o teste de arrasto da grade (WebEngine).
