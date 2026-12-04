# Chat: um único Jorge que viaja da ilha para o chat

Referência: a tela de chat enviada como exemplo (cabeçalho com o personagem, nome e modelo; mensagens em coluna; entrada com onda e microfone).

Layout
- Cabeçalho: Jorge (espaço fixo), nome e modelo; menu ⋮ à direita.
- Mensagens em coluna única. O painel lateral (ficha) e a faixa de vibração ficaram ocultos. O markup da ficha continua no HTML, só escondido, porque outras funções ainda o atualizam.

Um único indicador do Jorge
- Removidos o mini-Jorge do cabeçalho e os indicadores repetidos. Fica só o da barra da ilha.
- O indicador da barra e o do chat são o mesmo elemento: ao abrir o chat, o elemento é movido (com uma transição curta de 520 ms) para o cabeçalho; ao sair, volta para a barra.
- No chat ele fica acordado; fora do chat, dorme na ilha. Mesmo tamanho nas duas posições.

Testes
- `test_um_so_jorge_que_viaja_da_ilha_para_o_chat`: confere que existe um único indicador e que ele muda de lugar ao abrir e fechar o chat.

Limites
- Não houve validação visual da aparência; as checagens são estruturais e de comportamento.
- A transição usa a API `animate` do navegador (Chromium/QWebEngine).
