# Escolha de contato WhatsApp ambíguo

## Goal
Quando o nome falado encontrar vários contatos, mostrar opções acessíveis e permitir escolher um antes de preparar a prévia de envio.

## Design
- A UI Automation devolve os nomes exibidos, sem telefones, para contatos distintos que casam com a busca.
- O chat mostra cartões/botões clicáveis com os nomes, por exemplo “Qual Gabriel?” seguido de cada opção.
- A lista abre o chat automaticamente; também é possível dizer exatamente um dos nomes exibidos.
- Clicar numa opção inicia nova busca pelo nome escolhido; só uma correspondência exata pode preparar o rascunho.
- Após a escolha, exibir a prévia integral e manter o envio bloqueado até clique explícito em Confirmar.
- Nomes idênticos sem outro atributo seguro permanecem ambíguos e pedem mais detalhes; não adivinhar.

## Constraints
- Sem envio durante testes ou ao escolher um contato.
- Sem números, IDs ou dados de agenda em logs.
- Seleções expiradas ou substituídas por outro pedido são ignoradas.
- Reusar o estilo escuro do chat e criar elementos DOM via `textContent`, sem HTML vindo do contato.
