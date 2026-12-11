# Interruptores do Hub

## Análise e alterações

- O clique dos interruptores já chegava à ponte e a permissão era salva, mas a tela dependia do snapshot de estado de volta para refletir o novo valor. O Hub agora atualiza o interruptor imediatamente e reconcilia o estado quando a ponte responde.
- Cliques feitos antes da conexão do QWebChannel não são mais descartados: ficam em fila e são enviados assim que a ponte fica pronta.
- Ligar/desligar letras online pelo Hub agora invalida a consulta/cache anterior e reemite a sessão de mídia para aplicar a escolha sem esperar a próxima faixa.
- Removido um segundo atalho duplicado para o Hub na barra de ícones da ilha compacta.
- Atualizadas as versões dos scripts para evitar que o WebEngine reutilize JavaScript em cache.

## Validação

- Teste de integração clica no interruptor do Hub, confirma o retorno visual imediato e verifica a permissão persistida.
- Teste da ponte confirma que o controle de letras online dispara a atualização da mídia.
- Suíte `tests/test_hub_musica.py`: 8 testes passaram. `node --check`, compilação Python e `git diff --check` passaram.
