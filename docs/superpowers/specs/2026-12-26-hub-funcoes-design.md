# Hub: aba "Funções"

Substitui a aba "Páginas". Objetivo: ver tudo o que o app faz, com um exemplo de uso de cada coisa.

## Tela
- Filtros no topo: Tudo, Novos, Conversar, Controlar o PC, Canais, Organizar, Mídia e visual, Pet e automação.
  A busca lateral também filtra os painéis.
- Grade com dois painéis por linha: cena animada, nome, selo (NOVO, Ativa, Desligada) e uma frase.
- Clicar abre o detalhe: cena grande, "o que dá para fazer", frases de exemplo, o que precisa
  (chave, permissão, programa), cuidados e os botões Abrir, Ligar/Desligar e Adicionar ao Início.

## Cenas
Desenhadas em HTML/CSS, sem vídeo nem imagem. Cada função tem o próprio roteiro, montado com poucas peças
(conversa, janela com cursor, celular, lista, barras, calendário). São ilustrações: não executam nada.
Animam só quando visíveis e ficam paradas se o Windows pedir menos movimento.

## Funções (um painel cada)
- Conversar: chat, voz "Ok Núcleo", Voice ID, provedores de IA, atalhos de IA, tradutor.
- Controlar o PC: comandos instantâneos, resumo do dia, ferramentas de tela, Modo Piloto, busca,
  controles rápidos, tarefas, ferramentas de captura e conversão.
- Canais: Telegram, canal WhatsApp, envio por WhatsApp.
- Organizar: calendário, notas, prateleira, clipboard, tempo de tela, notificações.
- Mídia e visual: música, wallpapers, monitor, gravador, widgets, ilha, dock.
- Pet e automação: pet, fluxos, cérebro, painel do pet, monitor neural.

## Código
- `hub-catalogo.js` (dados) e `hub-funcoes.js` + `hub-funcoes.css` (desenho); o `hub.js` só delega.
- Liga/desliga e "Início" usam os caminhos que o Hub já tem, sem permissão nova.
- Listas seguem o componente `.escolha`; cores vêm das variáveis atuais.

## Testes
Todo item de ABAS tem painel; filtros e detalhe funcionam na página real; a chave grava a permissão.
