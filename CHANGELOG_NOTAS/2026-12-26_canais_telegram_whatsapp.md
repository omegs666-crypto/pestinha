# Canais remotos — Telegram (bot) e WhatsApp (Baileys)

O Núcleo agora conversa com você de longe. Mensagens que chegam de fora viram
turnos da mente — a mesma lógica do chat da ilha (ações instantâneas, ferramentas,
confirmações e o modelo) — e a resposta volta para o canal.

## Telegram (`sense/telegram.py`)

- `TelegramCanal`: long polling da Bot API com `requests` (sem dependência nova),
  thread própria, offset persistente em memória e espera entre falhas.
- Texto recebido → turno normal; **voice note OGG/Opus → decodifica para 16 kHz
  (soundfile) → STT local (Parakeet) → resposta sai como áudio** (sendVoice com
  Opus; cai para sendAudio WAV quando a lib não encoda Opus).
- `enviar`: quebra em blocos de 4096 e refaz como texto puro quando o Telegram
  rejeita entities; `enviar_voz` para a resposta falada.
- Allow-list `telegram_chats` (vírgula; vazio = todos). Erros do canal aparecem
  na linha pequena do chat.

## WhatsApp bidirecional (`sense/whatsapp_canal.py` + `sense/baileys_bridge/`)

- Ponte Baileys vendored do OpenUltron (TS → `npm install` + `npm run build` na
  primeira execução, em `memory/whatsapp_canal/`). Precisa de Node.js 22+; sem
  ele o canal fica desligado com aviso, sem quebrar nada.
- Ajuste no bridge: o evento `qr` agora carrega `ascii` — o QR aparece no chat
  como arte escaneável (`.msg-qr`), sem dependência de encoder em Python.
- Subprocesso `node dist/bridge.js --auth-dir` com protocolo JSON por linha;
  reconexão automática do socket fica no bridge.

## Fluxo remoto (`web_bridge`)

- `_canal_mensagem`: espelha a mensagem no chat (`[telegram · Ana] texto`),
  roteia igual à mensagem digitada (`enviar_chat`) e coleta a resposta dos
  sinais `token`/`chat_voz`/`aviso`/`erro` até `chat_fim` (rede de 90 s).
- **"sim"/"não" remotos resolvem confirmações pendentes** — o mesmo balão de
  confirmação (WhatsApp, plano, ação sensível) agora pode ser respondido de
  longe; avisos tardios ("Mensagem enviada") seguem para o canal por 2 min.
- `_sincronizar_canais`: liga/desliga/reinicia conforme perms, no início e a
  cada `hub_definir`; threads do canal entram na UI via sinais dedicados.

## Hub — grupo novo "Canais"

Toggle Telegram, campo token (nunca volta para a tela — padrão das chaves),
chats autorizados e toggle do canal WhatsApp.

## Ferramenta do agente

`telegram_enviar` (sempre pergunta): manda mensagem para o chat configurado ou
para o último que falou — "me avisa no telegram quando…" funciona.

## Testes

`tests/test_canais.py` — 16 testes: parsing/offset/allow-list, voz→texto e
texto/voz, quebra 4096, decode OGG real, eventos/envio do Baileys e o fluxo
remoto e2e com canal falso (ação, modelo e confirmação).
