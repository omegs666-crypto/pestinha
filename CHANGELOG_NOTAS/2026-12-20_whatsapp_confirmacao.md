# Envio WhatsApp com contato e confirmação explícita

- `pestinha/sense/whatsapp.py` (novo): UI Automation do WhatsApp Desktop. Pesquisa o contato pelo nome,
  exige correspondência única, recusa rascunho preexistente, prepara texto e confere destinatário/rascunho
  novamente antes de invocar o botão Enviar.
- `Ponte`:
  - Os pedidos por voz e chat ("mande no WhatsApp para Ana dizendo ...") abrem a conversa e preparam o
    rascunho em background.
  - Mostra no chat a prévia integral do destinatário e da mensagem; o balão Confirmar só chama o envio
    depois de clique. Dizer "sim" por voz não envia.
  - Cancelar, pedir outra coisa, Esc ou expiração em 2 minutos descarta o pendente. O rascunho pode
    permanecer visível no WhatsApp, mas nunca é enviado por essas rotas.
  - Falhas, zero/múltiplos contatos, UI inesperada ou alteração de destinatário/texto falham fechadas.
  - Não grava mensagem nem contato em log/auditoria.
- `ilha.js`: o botão de confirmação se oculta quando qualquer aviso não é confirmável, evitando botão
  antigo visível após expiração/cancelamento. Cache `2026-12-20-whatsapp-confirmar`.
- Testes `tests/test_whatsapp.py`: 18 testes de seleção, rascunho, confirmação, recusa de envio por voz,
  cancelamento, expiração, concorrência e invalidação; todos os testes simulam UIA e nunca enviam mensagem.
- Validação local read-only após o usuário abrir o WhatsApp: a UIA entregava sete cópias do mesmo campo
  de busca, com Runtime ID idêntico. A exigência anterior de um único nó recusava a tela. O adaptador agora
  deduplica somente pelo Runtime ID; o campo de busca foi localizado. O campo de mensagem ainda não existe
  antes de uma conversa ser escolhida, como esperado. Não pesquisei contato, não escrevi rascunho e não enviei.
