# Correções do Devin, voz, histórico do chat e aba Telegram e WhatsApp

## Devin
- Causa da troca que "não pegava": `provedor_llm = "devin"` era recusado e virava `glm`. Agora é salvo
  e aparece também no Hub (Cérebro do Núcleo e botão "Usar no chat" em IAs e modelos).
- Modo e modelo carregam antes da primeira mensagem; lista de modelos ganhou filtro.
- Novo seletor de pasta: pastas abertas no Devin, subpastas e "Escolher pasta…".
- Com o Devin escolhido, o que se digita vai para ele (comandos do PC continuam por voz).
- Uma sessão só mesmo com pedidos simultâneos; parar um turno não encerra o seguinte;
  uso de ferramentas não dispara mais "demorou demais".

## Núcleo falando sozinho
- Depois de responder, ele ouvia 2 min sem "Ok Núcleo" e cada resposta reabria a janela.
  Agora isso é a opção "Conversa contínua" (Hub → Jorge), desligada por padrão. Se ele fizer uma
  pergunta, uma resposta sem "Ok Núcleo" ainda vale.
- A voz Francisca passa a ser usada de fato (a voz do modelo local tinha prioridade).

## Chat
- Conversa salva em `memory/web_chat.json` (até 300 mensagens) e restaurada ao abrir.
- "Limpar conversa" pede dois cliques.

## Telegram e WhatsApp
- Aba no Hub com passo a passo, situação, QR do WhatsApp e último erro; atalho no menu ⋮ do chat.
- Não testado com bot ou celular reais.
