# 2026-11-29 — Fluxograma local em modo grafo

## Alterações

- Adicionada a aba **Fluxograma** como terceiro modo de Diagramas, sem substituir
  as Reações do pet nem o editor linear Eslabón.
- Criado um canvas escuro de automação inspirado na organização da referência:
  grade, cartões de nós, portas e cabos, painel de configuração à direita,
  criação/remoção/renomeação de nós, arraste, conexão por arraste ou clique,
  navegação do canvas e controles de zoom.
- O editor inicia com um fluxo demonstrativo desativado. O botão **Ativo**
  controla os gatilhos automáticos; **Testar fluxo** executa explicitamente o
  gatilho configurado.
- Nós disponíveis: gatilho de evento/mensagem, condição Sim/Não, espera,
  ação local e fim. Ações: falar no balão, falar com voz, expressar emoção,
  ficar contente e abrir um dos painéis permitidos.
- Adicionado `pestinha/mind/fluxo_grafo.py` com esquema versionado,
  persistência isolada por pet, validação dos tipos/portas/configurações e
  limites de 100 nós, 200 arestas, 128 passos por execução e 12 execuções
  simultâneas. O runtime não avalia scripts nem executa comandos externos.
- Integrados os eventos do Pestinha, atenção/carinho e mensagens recebidas no
  chat. Condições podem consultar somente o snapshot local permitido.
- O estado do grafo é salvo em `fluxo_grafo.json`; os dados do Eslabón e as
  reações antigas mantêm seus caminhos e formatos existentes.
- Atualizados o plano `docs/PLANO_CHAT_DIAGRAMA.md` e a lista
  `docs/POSSIVEIS_ATUALIZACOES.md`; adicionados testes do runtime e da abertura
  do novo modo no WebEngine.
- Validação: suíte completa com 564 testes aprovados e 5 ignorados; compilação
  Python, sintaxe JavaScript e `git diff --check` aprovados. O aviso já conhecido
  de compatibilidade de versões do `requests` permaneceu sem bloquear os testes.

## Escopo desta primeira entrega

As integrações externas da imagem de referência (serviços de nuvem, bancos
vetoriais ou automações de terceiros) não foram adicionadas. O primeiro modo
mantém o mesmo modelo visual de canvas e usa apenas ações locais e explícitas,
coerentes com o funcionamento privado do Pestinha.
