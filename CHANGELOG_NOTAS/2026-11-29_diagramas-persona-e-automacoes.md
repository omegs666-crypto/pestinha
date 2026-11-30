# 2026-11-29 — Dois diagramas: Persona do pet e Automações

## Mudanças

- **Motor de grafos compartilhado** (`pestinha/grafos/motor.py`): valida nós, portas e
  configurações contra um catálogo e executa só ações permitidas. Suporta espera por tempo e
  **espera por reação** (sim se você reagir a tempo, não se o tempo acabar).
- **Persona do pet** (`pestinha/grafos/persona.py`, `docs/PERSONA.md`): substitui as "Reações do pet".
  - Gatilhos de emoção, eventos do pet e suas interações (cutucada e carinho).
  - Ações: falar, falar com voz, expressar emoção, ficar feliz e gesto dos braços.
  - Dois modelos prontos, incluindo reação adversa ("Bronca por cutucadas").
  - Migração automática de `reacoes.json` para `persona_grafo.json`. O arquivo antigo é mantido.
- **Automações** (`pestinha/automacao/`, `docs/AUTOMACOES.md`): diagrama de comandos, desligado por padrão.
  - Gatilhos: teste manual, horário (cada minuto), a cada 5 minutos, arquivo novo na pasta
    `memory/automacao/entrada`, voz (o que você falou), e-mail e mensagem (simulados).
  - Ações: aviso do Windows, falar no balão ou em voz, controle de música por teclas de mídia,
    abrir e fechar apps da lista **Apps permitidos**.
  - Filtro opcional por texto nos gatilhos (ex.: "tocar música" pela voz).
  - Exemplo inicial com e-mail urgente em voz e comando de música por voz.
- **Tela cheia**: botão para abrir o editor de cada diagrama numa janela própria, ligada à mesma ponte.
- **Editor genérico** (`pestinha/ui/web/moxen/grafo/`): uma só página para os dois diagramas, com o
  catálogo vindo do Python. Inclui Modelos, Apps permitidos e Testar com texto de teste.
- **Interface**: as abas agora são "Persona do pet" e "Automações". Removidos "Diagrama livre" (Eslabón),
  "+ Nova reação" e a lista antiga de reações.
- **Removido**: editor linear Eslabón (`pestinha/ui/web/moxen/eslabon/`), o MVP `mind/fluxo_grafo.py` e
  seus testes. Estão no histórico do Git caso precisem voltar.
- **Caminhos**: `Paths.automacoes*` centraliza os arquivos das automações (exigência do teste de arquitetura).
- **Dados mantidos**: `web_diagrama.json` (Eslabón) e `reacoes.json` continuam no disco sem uso.

## Comportamento que mudou

- Uma reação da Persona que casa com o gatilho substitui a fala padrão do pet. Antes, uma regra sem
  texto deixava a fala padrão aparecer; agora ela só dispara o diagrama.
- A fala "Falas com IA local" passou para o topo do editor da Persona.
- O chat não dispara mais automações; o gatilho de voz usa a transcrição.

## Testes

- Novo `tests/test_grafos.py` (23 casos): normalização, portas, limites, condição, espera por reação,
  ciclos, erros de ação, migração, modelos, exemplo de automações, filtro de voz, mídia, apps (validação,
  abrir e fechar sem shell) e persistência.
- `tests/test_web_island.py`: editor de Automações abre no WebEngine, mostra 8 blocos e o botão Testar
  envia o gatilho certo.
- `tests/test_convivencia.py`: testes da classe antiga de reações removidos; normalização mantida.
- Bug encontrado pelo teste e corrigido: tipo de nó não textual (lista) quebrava a validação.

## Não incluído

- E-mail, mensagens e agenda reais (ver `docs/POSSIVEIS_ATUALIZACOES.md`, seção G).
- Nó de IA local dentro das automações.
