# Card rico de confirmação do WhatsApp no chat (backlog I1+I3)

## O que mudou
- A prévia de envio do WhatsApp deixou de ser texto corrido ("Prévia de envio… Destinatário: …") e virou um **card estruturado** no chat: `whatsapp_confirma: {contato, mensagem}` na mensagem `chat_voz`, em `pestinha/ui/web_bridge.py`.
- O chat **abre sozinho** quando a prévia fica pronta (`mostrar_chat`), como já acontecia com a lista de contatos ambíguos.
- `pestinha/ui/web/ilha.js`: nova `adicionarConfirmacaoWhatsapp` renderiza o card — avatar com a inicial do contato, nome, selo "WhatsApp", a mensagem como balão de conversa (canto estilo mensagem enviada) e botões grandes **"Não"** / **"Sim, manda!"** que chamam `ponte.confirmar_voz(false/true)`.
- Após o clique o card é marcado `.resolvido` e os botões desativam: clicar de novo não dispara nova confirmação nem envio. Uma prévia expirada continua sendo recusada pelo núcleo (`confirmar_voz` valida `_whatsapp_pendente` e a expiração).
- `pestinha/ui/web/ilha.css`: estilos `.whatsapp-previa*` seguindo os tokens do Design System (`--verde`, `--fio`, cantos e alturas no padrão das `.whatsapp-opcao`).
- O balão da ilha continua avisando "Confira o destinatário e a mensagem no chat" com Confirmar/Cancelar — dois caminhos, mesma ponte.

## Segurança
- Envio continua exigindo confirmação explícita; o card não altera nenhuma regra de validação (destinatário e texto são reconferidos no envio).
- Escolher "Não" nunca envia. Card já respondido é inerte.

## Verificação
- Testes novos: `test_previa_vira_card_no_chat_e_abre_a_conversa` (payload estruturado + chat abre) e `test_card_confirmacao_whatsapp_mostra_contato_mensagem_e_botoes_grandes` (DOM do card, clique em Não cancela, card resolvido não reage). Assertion antiga do texto da prévia atualizada.
- `tests/test_whatsapp.py` + os dois testes WebEngine de confirmação: 45 passaram.
- `tests/test_web_island.py`: 73 passaram, 1 ignorado; `test_grade_termina_arrasto_quando_o_soltar_se_perde` falhou com erros de contexto GPU do WebEngine — flake conhecido, não relacionado.
- `node --check ilha.js` e `py_compile web_bridge.py`: ok.
