# Canal WhatsApp — modo "só você" (anti auto-resposta)

Correção de segurança no canal WhatsApp recém-chegado: sem allow-list, qualquer
pessoa que escrevesse para o seu número recebia resposta do Núcleo — comportamento
de bot de auto-resposta, que a Meta puniria com ban e ainda deixaria estranhos
comandarem o agente.

## O que mudou

- **`whatsapp_chats`** (nova perm + campo no Hub, aba Canais): quem pode comandar.
  **Vazio = só o chat "Você"** — mensagens que você manda para si mesmo; nenhum
  contato dispara resposta. Liste jids/números para autorizar pessoas.
- **Bridge Baileys**: o chat "Você" chega com `fromMe=true` (antes era descartado).
  Agora mensagens do self-chat passam marcadas com `self:true`, e o evento `me`
  informa o JID próprio ao conectar.
- `_permitido()`: self-chat sempre entra; outros jids só se estiverem na lista.
  Remetente do self-chat aparece como "Você" no chat da ilha.
- Mudar a lista reinicia o canal (assinatura de cfg do `_sincronizar_canais`).

## Comportamento resultante

Você escreve no seu próprio chat ("Você") → o Núcleo responde ali. Contatos que
te mandarem mensagem são ignorados em silêncio — zero auto-resposta para fora.

## Testes

`test_canais.py` +3: eventos com allow-list, self-chat sem lista, estranho
bloqueado. 18 testes do arquivo verdes.
