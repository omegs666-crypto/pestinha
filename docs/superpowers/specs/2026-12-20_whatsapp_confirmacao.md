# WhatsApp: selecionar contato e enviar após confirmação

## Intenção

Permitir que o Núcleo prepare uma mensagem no WhatsApp para um contato mencionado por nome e a envie somente
depois que a pessoa revisar o destinatário e o texto e clicar em Confirmar. Isso reduz passos manuais sem
permitir envios silenciosos ou direcionados a um contato incerto.

## Escopo

- Entender pedidos como “mande no WhatsApp para Ana dizendo chego em 10 minutos”.
- Usar a interface desktop existente do WhatsApp e a UI Automation do Windows, já usada pelo projeto.
- Pesquisar e selecionar apenas um contato que corresponda sem ambiguidade.
- Abrir a conversa e preparar o texto como rascunho; exibir contato e mensagem exatos no balão de confirmação.
- Só a confirmação explícita no balão aciona o botão de envio, depois de conferir novamente conversa e rascunho.
- Cancelar/expirar a confirmação descarta o envio pendente.

## Fora de escopo

- Ler, sincronizar ou armazenar a agenda do usuário ou mensagens do WhatsApp.
- Enviar para contato ambíguo, adivinhar destinatários, enviar grupos ou anexos.
- Enviar mensagem durante testes ou abrir uma conversa real nos testes.
- Enviar sem uma confirmação explícita referente ao destinatário e texto exatos.

## Abordagens consideradas

1. **UI Automation do WhatsApp Desktop (escolhida):** reutiliza `comtypes` e a infraestrutura UIA local. Permite localizar contato e rascunho sem API paga; só invoca Enviar após a confirmação. Falha fechada caso a árvore acessível, o destinatário ou o texto não coincidam.
2. **Link `wa.me`/`whatsapp://send`:** abre o WhatsApp com texto preparado, mas não pesquisa contato por nome nem pode verificar a conversa. Não atende ao pedido de automatizar a seleção.
3. **API externa:** exige serviço/business API, configuração e potencial custo; desnecessária para mensagens pessoais.

## Regras de segurança e comportamento

- Preparação e envio são fases separadas. Preparar nunca chama `Invoke` no botão Enviar.
- Antes de preparar, não sobrescrever texto já existente no campo de mensagem.
- Exibir confirmação com nome do contato e texto integral; o botão atual Confirmar significa aceitar exatamente esse envio.
- Na confirmação, verificar que a janela ainda é WhatsApp, que o cabeçalho é o contato esperado e que o rascunho coincide com o texto aprovado.
- Contato ausente, múltiplos resultados, estado de UI inesperado, confirmação expirada ou erro de UIA: não enviar; explicar o impedimento.
- Não registrar número, conteúdo da mensagem ou dados da agenda em logs/auditoria além do conteúdo que a interface já exibe ao usuário.

## Deixado ao implementador

- Identificar controles acessíveis por papel/nomes localizados do WhatsApp; não depender de coordenadas.
- Fazer as interações UIA fora da thread gráfica quando necessário e devolver resultados por sinais Qt.
- Isolar descoberta, preparação e envio em uma interface testável sem abrir o WhatsApp nos testes.
