# WhatsApp: preparação estável

## Objetivo

Consertar pedidos falados/digitados que não chegam à prévia do WhatsApp Desktop, sem enviar mensagens durante diagnóstico ou testes.

## Requisitos

- Interpretar construções naturais como “mande no WhatsApp para Gabriel que vou chegar” e “mande para Gabriel dizendo que cheguei”.
- Esperar resultados de busca, troca de conversa e gravação do rascunho até um limite curto; verificar nomes/texto exatos antes de avançar.
- Continuar falhando fechado em ambiguidade, controles ausentes, rascunhos existentes, conversa alterada, timeout ou cancelamento.
- O único envio continua sendo o clique explícito em Confirmar, seguido de nova verificação da conversa e do rascunho.
- Diagnóstico/logs não podem registrar contato, mensagem ou conteúdo de conversa.
