# Hub de páginas e atalhos do Início

## O que mudou

- Removida a página separada "Segundaio", que reunia atalhos redundantes. O botão que antes era "+" agora abre diretamente o Hub e exibe o nome "Hub".
- O mesmo acesso ao Hub foi atualizado na faixa da ilha compacta.
- Criado no Hub o grupo "Páginas", com prévias visuais compactas para Monitor, Gravador, Widgets, Fluxos, Cérebro, Controles, Monitor neural, Chat, Música e as funções da ilha compacta.
- Cada prévia oferece "Abrir" e "Adicionar ao Início"/"Remover do Início". O controle de adição é independente dos interruptores de ativação das funções.
- Os atalhos escolhidos são persistidos na permissão `home_atalhos` e publicados no estado da ponte.
- A tela principal Clássica mantém os cartões existentes e acrescenta os novos atalhos em uma coluna vertical, com rolagem quando a lista ultrapassa o espaço.
- Funções que já eram implementadas continuam disponíveis; as abas exclusivas da Compacta podem ser abertas a partir da prévia no Hub ou do atalho no Início.

## Decisões e limites

- A prévia é uma miniatura construída em HTML/CSS no estilo de wireframe, não uma captura ou cópia do Coucou/Figma.
- A primeira visita ao Hub abre no grupo "Páginas" para tornar o catálogo e a opção "Adicionar ao Início" imediatamente visíveis.
- Nenhuma função antiga foi removida além da página intermediária "Segundaio".

## Verificação

- Adicionada cobertura para o novo destino do dock, a ausência da vista "segundaio", as prévias e a inclusão de um atalho na tela principal.
- Testada a sanitização e persistência da lista de atalhos pela ponte.
- Verificações de sintaxe JS/Python e `git diff --check` passaram; os dois testes focados no Hub passaram.
- Nos módulos completos de ilha/Hub, 68 testes passaram e 1 teste de arraste da grade falhou ao ler um iframe vazio. O log do QtWebEngine mostrou perda de contexto gráfico D3D; esse teste não toca no Hub e também falha isolado neste ambiente.
