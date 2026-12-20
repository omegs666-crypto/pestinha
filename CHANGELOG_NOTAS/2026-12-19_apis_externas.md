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

## Melhorias após o uso real

- Frases de tela ("veja minha tela", "o que está na tela") agora usam `tela_ver` (modelo
  com visão, resposta em prosa) por padrão. A lista crua de elementos (`tela_ler`) só sai
  quando você pede estrutura: "leia os botões da janela", "quais campos tem na tela".
- Sem nenhum modelo de visão disponível, `tela_ver` não devolve mais erro: lê a estrutura
  da janela e pede ao modelo de conversa um resumo em duas frases, que chega no chat.
- `web_pesquisar`: quando a resposta instantânea não acha nada, o Núcleo repassa o termo
  ao modelo de conversa e a resposta chega no chat (em vez de ficar sem resposta).
- Hub → Núcleo: campo novo "Modelo de visão" (`openrouter_visao`), com placeholder
  `qwen/qwen3-vl-8b-instruct`. Vazio = usa o modelo local.
- "leia" entrou no conjunto de verbos das frases diretas.

## Seletores com o padrão do app e modelo correto

- As listas do Hub (`<select>` nativo, cujo menu abria com o tema do Windows) viraram o
  componente `.escolha` — botão + lista própria, igual ao seletor de modelo do chat.
  Vale para: Cérebro do Núcleo, permissão de cada ferramenta e Personagem. Helper
  `escolhaMenu()` em hub.js é o padrão para listas novas (regra em AGENTS.md).
- `input.hub-nivel` ganha cursor de texto; `.escolha-lista` no Hub abre alinhada à direita.
- Modelo da nuvem corrigido: `nvidia/nemotron-3.5-decision-8b` não serve para conversa
  (só responde pela Decisions API). Permissões passaram a `meta-llama/llama-3.3-70b-instruct:free`.
- Cache: `hub.js?v=2026-12-19-escolha`, `hub.css?v=2026-12-19-escolha`.

## Modelos ajustados para velocidade (sempre grátis)

- `openrouter_modelo`: `qwen/qwen3-next-80b-a3b-instruct:free` — 80B MoE com ~3B ativos,
  modo instruct (sem etapa de raciocínio) = respostas rápidas e JSON de plano limpo.
- `openrouter_visao`: `google/gemma-4-31b-it:free` — multimodal (texto+imagem+vídeo),
  sem raciocínio obrigatório = descrição de tela mais rápida.
- Alternativas rápidas e grátis anotadas para teste: `nvidia/nemotron-3.5-lightning:free`
  (agentes, 3B ativos) e `openrouter/free` (o roteador escolhe um grátis por pedido).
