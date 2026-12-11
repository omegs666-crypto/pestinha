# Notificações recebidas do Windows

O instalador atual, `pestinha.iss`, instala um executável Win32 sem identidade de pacote. A API de leitura do Windows (`UserNotificationListener`) exige:

- identidade MSIX válida para o executável;
- declaração da capacidade restrita `userNotificationListener` no manifesto;
- autorização do usuário pelo próprio Windows;
- assinatura cujo publisher corresponda ao manifesto.

Isso é diferente de enviar um toast: a funcionalidade pendente é ler as notificações que outros aplicativos enviaram e apresentá-las na ilha.

O listener e a aba já estão ligados à ilha, com estado explícito `requer_msix`; no executável distribuído pelo Inno Setup eles não podem receber notificações sem identidade. A leitura e as ações de dispensar só avançam quando o processo está empacotado e autorizado. Para produzir uma distribuição funcional, é necessário escolher uma destas vias:

1. pacote MSIX publicado pela Microsoft Store, com a identidade do publisher da conta de publicação; ou
2. pacote MSIX de sideload, com certificado confiável instalado nos PCs de destino.

Não há certificado de assinatura incluído no repositório. Não foi criada uma chave local nem alterada a cadeia de confiança do Windows. Depois de definida a identidade e o fluxo de assinatura, o pacote pode declarar as capacidades necessárias e o listener pode ser ligado à ilha com estados de permissão/indisponibilidade explícitos.
