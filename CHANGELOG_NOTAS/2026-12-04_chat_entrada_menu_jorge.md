# Chat: entrada limpa, menu ⋮ e Jorge interativo

Referência: o chat do Coucou (campo único com microfone, faixa de onda ao ouvir e menu de opções em três pontos).

Entrada (`index.html`, `ilha.js`, `ilha.css`)
- Removido o botão Enviar. Enter envia; Shift+Enter quebra a linha.
- Microfone dentro do campo, como ícone. Ao ouvir, uma faixa de 11 barras aparece no lugar do texto.
- Parar a resposta vira ícone no mesmo lugar, só enquanto o Jorge responde.

Cabeçalho
- Modelo, Atualizar, Ler respostas, Analisar resultados, Exportar e Limpar ficaram no menu ⋮ (`details.menu-chat`).
- Exportar e Limpar repetem os botões da ficha por `data-clicar`, então a lógica continua em um único lugar.
- Novo interruptor "Sons do Jorge" no menu, ligado por padrão.

Jorge (mini-mascote do chat)
- Os olhos seguem o cursor, com deslocamento de no máximo 1,2 px.
- Piscada ao acaso a cada 2,2 a 5,4 s, além da piscada regular que já existia.
- Bipe curto e baixo (WebAudio) ao clicar nele e ao enviar uma mensagem. Respeita o interruptor do menu.

Limites
- A janela da ilha tem tamanho fixo. A responsividade já existente (abaixo de 900 px, a ficha lateral some) continua valendo, mas não há um modo novo para janelas menores.
- Os bipes são sintetizados, não sons gravados. Se quiser um timbre diferente, é só me passar as referências.
- Não houve validação visual nesta sessão; as checagens são de estrutura e comportamento na página real.
