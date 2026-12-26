# Varredura de bugs nos lançamentos do dia

Cada item tem um teste em `tests/test_varredura_bugs.py` que falhava antes da correção.

## Canais
- WhatsApp: no chat "Você" a resposta do Núcleo voltava como comando (laço infinito). A ponte ignora
  o que ela mesma enviou e o histórico atrasado ("append"); o self-chat por LID também é reconhecido.
- WhatsApp: a saída do Node é lida em UTF-8; npm install/build saiu da thread da interface e falha
  dele não vira exceção solta; a ponte recompila quando a fonte muda; sem janela de console.
- Telegram: **lista de chats vazia agora não obedece ninguém** (antes obedecia qualquer um que achasse
  o bot). O bot responde o ID do chat para você colar no Hub.
- Telegram: sem rede ou com token errado girava sem pausa; desligar travava a interface por 5 s e
  ainda processava a resposta atrasada.
- Com o provedor Ollama, mensagem remota para o modelo falhava ("Escolha um modelo").
- Conversa feita no PC não é mais encaminhada ao canal remoto.

## Piloto
- "Para o piloto" enquanto o modelo pensava ainda executava o passo.
- O fim de um piloto parado apagava a referência do novo (ficava impossível parar).
- Ferramentas rodavam fora da thread da interface.
- Objetivo perdia acentos, maiúsculas e pontuação.
- Digitar "piloto, …" ou "aprende minha voz" no chat não fazia nada.
- Pedido remoto demorado não recebia o resultado.

## Segurança e outros
- `alt+f4`, `win+l` etc. passavam se escritos em outra ordem (`f4+alt`).
- "Apontar" em elemento fora da tela clicava no canto (0,0).
- Fechar app por nome encerrava qualquer processo que contivesse o trecho; agora é nome exato.
- O filtro de segredos apagava linhas comuns de código (`nome = input()`).
- Tradutor falhava acima de 500 caracteres; agora traduz em partes (até 4000).
- Depois de Esc duas vezes os planos ficavam bloqueados até reiniciar (bug anterior a hoje).
- Hub: o botão do Modo Piloto não desligava; campos de texto cortavam em 80 caracteres.
