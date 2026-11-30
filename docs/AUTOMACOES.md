# Automações — diagrama de comandos

Diagrama separado da **Persona do pet**. Serve para o Pestinha reagir a coisas que acontecem
no seu computador e agir por você, com ações locais e explícitas.

Status: **MVP local**. As fontes reais (e-mail, WhatsApp, agenda) ainda não estão conectadas;
os gatilhos correspondentes são simulados pelo botão **Testar** e pelo campo de texto.

## Como funciona

- **Gatilho**: o evento que inicia o fluxo.
- **Condição**: verifica um dado (`texto`, `evento`, `hora`) com *é igual a*, *é diferente de* ou *contém*.
  A saída **Sim** segue quando for verdadeiro; **Não** caso contrário.
- **Esperar**: pausa o fluxo pelo tempo informado (até 120 s).
- **Ação**: efeito local da lista permitida (abaixo).
- **Fim**: encerra o caminho.

Um fluxo só começa se o diagrama estiver **Ativo**. O botão **Testar** roda o gatilho escolhido
mesmo com o diagrama desligado, usando o texto do campo de teste.

## Gatilhos

| Gatilho | De onde vem | Estado |
|---|---|---|
| Teste manual | botão Testar | pronto |
| Horário (cada minuto) | relógio do app; `texto` = `HH:MM` | pronto |
| A cada 5 minutos | relógio do app | pronto |
| Arquivo novo na pasta | pasta `memory/automacao/entrada`; `texto` = nome do arquivo | pronto |
| Você falou (voz) | transcrição de voz local; `texto` = o que você disse | pronto |
| E-mail chegou (simulado) | a fonte real virá depois | simulado |
| Mensagem chegou (simulado) | a fonte real virá depois | simulado |

Gatilhos com texto podem ter um **filtro** opcional: o fluxo só começa se o texto recebido
contiver o filtro (sem diferenciar maiúsculas de minúsculas).

## Ações

| Ação | O que faz |
|---|---|
| Mostrar aviso | notificação do Windows (título e texto) |
| Falar no balão | fala do pet no balão, com tom calmo ou alerta |
| Falar no balão e em voz | igual, com voz |
| Controlar música | tecla de mídia nativa: tocar/pausar, próxima, anterior, volume +/−, mudo |
| Abrir aplicativo | abre um app da sua lista de **Apps permitidos** |
| Fechar aplicativo | pede para fechar um app da lista (como o botão X; ele pode perguntar se quer salvar) |

## Apps permitidos

A automação nunca recebe um caminho digitado no diagrama. Ela só escolhe um app da lista
**Apps permitidos** (botão no editor). Para cadastrar, informe um nome e o caminho completo de um
`.exe`. Caminhos com `*` ou `?`, que não sejam `.exe` ou que não sejam absolutos são recusados.
Abrir usa o executável direto, sem shell. Fechar usa `taskkill` sem `/F` (encerramento normal).

## Segurança

- Não há execução de código, comandos do sistema ou scripts vindos do diagrama.
- Cada ação aceita só os campos declarados no catálogo, com tipo e limite.
- Nenhuma ação faz chamadas de rede.
- Limites: 100 blocos, 200 conexões, 128 passos por execução e 12 execuções simultâneas.
- Um diagrama novo começa **desligado**.

## Arquivos

- Diagrama: `memory/automacao/grafo.json`
- Apps permitidos: `memory/automacao/apps.json`
- Pasta observada: `memory/automacao/entrada/`
- Código: `pestinha/automacao/` (catálogo, apps, mídia) e `pestinha/grafos/motor.py` (motor compartilhado)

## Tela cheia

O botão **⤢ Tela cheia** abre o mesmo editor numa janela própria, ligada à mesma ponte. As alterações
são salvas da mesma forma.

## Próximos passos (fora deste MVP)

1. Conectar e-mail real (provavelmente pela API do provedor, com autorização sua).
2. Conectar agenda real.
3. Conectar mensagens. Veja as opções e os riscos em `docs/POSSIVEIS_ATUALIZACOES.md`, seção G.
4. Nó de IA local (pedir ao Jorge um resumo ou uma resposta e usar o resultado no fluxo).
5. Mais ações (abrir pasta ou site, enviar notificação para o celular).

Para adicionar um gatilho ou uma ação, edite `pestinha/automacao/catalogo.py`. Ações novas precisam
também de um ramo em `Pestinha._executar_acao_automacao` (em `pestinha/app.py`).
