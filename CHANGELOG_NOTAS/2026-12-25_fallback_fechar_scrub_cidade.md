# Fechar app por nome, scrub de segredos e cidade do clima no Hub

Pacote de segurança e polish fechando pendências do pacote anterior (comandos de sistema).

## Fechar app fora do catálogo

- `abrir_app` já caía na busca do PC (Menu Iniciar/atalhos) quando o app não estava
  cadastrado nos Fluxos; `fechar_app` agora espelha isso: cai no encerramento de
  processo por nome (`_tarefa_agente`, que respeita a lista de protegidos).
- Vale nos dois caminhos: voz (`_agir_voz`) e ferramenta do agente (`_executar_cfg_plano`).
- App não cadastrado não cria nó inútil no Fluxos (igual `abrir_app`); cadastrados
  seguem pelo diagrama como antes.
- Testes antigos de confirmação por voz/botão foram atualizados: a execução agora se
  prova pelo texto do aviso ("Não encontrei um programa chamado X"), não pelo nó.

## Scrub de segredos (`mind/segredos.py`)

- Todo texto enviado à nuvem passa por `limpar_mensagens()` dentro de `glm.chat` e
  `nuvem.chat` — único ponto de saída, cobre todos os caminhos (chat, visão, contexto).
- Remove: chaves conhecidas (`sk-`, `ghp_`, `github_pat_`, `xox*`, `AIza`, `AKIA`,
  `ya29.`, JWT `eyJ...`), blocos `PRIVATE KEY`, `senha/token/api_key...: valor` ou
  `= valor`, e linhas de `.env` (`CHAVE=valor`).
- Blocos de imagem (`image_url`) passam intactos — scrub só toca texto.
- Novo: ao colar um `.env` ou uma chave no chat, o modelo recebe `[segredo removido]`.

## Cidade do clima no Hub

- Grupo "Outras" ganha o campo de texto **Cidade do clima** (`clima_cidade`) —
  primeiro item `tipo: 'texto'` do Hub, com renderer `linhaTexto` (`.hub-item` +
  `input.hub-nivel`, padrão `linhaModeloNuvem`) e ícone de pin próprio.
- `hub_definir` aceita a chave (máx. 80 chars); o snapshot expõe `clima_cidade`.
- Usada por: `resumo_dia` (clima entra na fala) e pela ferramenta `clima` quando
  você pergunta o tempo sem dizer onde.
- Cache-buster do `hub.js` atualizado (`?v=2026-12-25-texto`).

## Testes

- `test_sistema_nucleo.py`: +8 testes — fallback de fechar (executor e voz),
  `segredos.limpar`/`limpar_mensagens`, corpo HTTP do GLM/OpenRouter sem segredo,
  `hub_definir`/`resumo_dia` com `clima_cidade`, item texto no `hub.js`.
- `test_jorge_voz.py`: 2 asserções de confirmação atualizadas para o novo fluxo.
