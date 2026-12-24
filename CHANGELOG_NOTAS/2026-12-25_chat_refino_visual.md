# Chat do Jorge — refino visual

## O que mudou
- `TAM.chat` passou de 800×500 para **800×460**: mantém a largura horizontal pedida, com menos altura ocupada.
- A ficha lateral não repete mais o fantasma nem o nome Jorge. O cabeçalho dela agora é "Sessão", com estado "pronto"; permanecem contexto, modelo, voz, mensagens, atividade e ações.
- Removida a chamada que desenhava o segundo fantasma em `#ficha-avatar`; o avatar do cabeçalho da conversa permanece.
- A área vazia das mensagens agora mostra uma orientação curta de primeiro uso, sem adicionar outro mascote.
- Refinados espaçamento, bordas, contraste e tipografia da ficha, das sugestões, do histórico vazio e do composer em `compacta.css`.
- Cache-busters da compacta e do `ilha.js` atualizados para `2026-12-25-chat4`.

## Verificação
- Captura ao vivo via CDP: janela 800×460; painel de chat 776×364; mensagens 548×148; ficha 212×358; 1 fantasma no cabeçalho e nenhum `#ficha-avatar`; placeholder de conversa vazio presente.
- Teste de regressão `test_chat_limpo_mantem_um_so_fantasma_e_estado_vazio_util`: falhou antes por avatar duplicado e passou após a alteração.

## Testes
- `tests/test_web_island.py`, `tests/test_compacta.py`, `tests/test_hub_musica.py` executados após a mudança.
