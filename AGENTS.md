# Regras para o Devin neste projeto

## Git
- Nunca faça `git push` (para `main` ou qualquer outra branch) sem o usuário pedir explicitamente naquela mensagem.
- Commits locais podem ser feitos normalmente. Ao terminar um trabalho, diga que o commit está local e pergunte se deve subir.
- Não inclua o arquivo não rastreado `NUL` em commits.

## Design System — listas e seletores
- Listas/seletores na UI web (Hub, ilha, chat) usam o componente `.escolha`: botão `.escolha-botao` +
  `<ul class="escolha-lista">` com itens `<li>`. Em hub.js há o helper `escolhaMenu({itens, valor,
  aoEscolher, rotulo})` — use-o para qualquer lista nova.
- Nunca usar `<select>` nativo: o menu que ele abre é do Windows e não aceita o tema do app.
