# 2026-12-27 — Pestinha ↔ Devin: provedor "devin" no chat (plano K)

## O que mudou

Nova opção **"Agente · Devin (este PC)"** no seletor de provedor do chat (menu ⋮).
Com ela ativa, a mensagem vai para o agente Devin instalado (CLI `devin acp`,
JSON-RPC por stdio) e a resposta volta streamando no balão, como uma conversa.

## Arquivos

- **`pestinha/mind/devin.py` (novo)** — cliente ACP:
  - localiza `devin.exe` (perms["devin_caminho"] → PATH → instalação do Devin Desktop);
  - subprocesso `devin acp` sob demanda + handshake `initialize` → `session/new` → `session/prompt`;
  - streaming via notifications `session/update` (`agent_message_chunk`); turno fecha no response;
  - `session/request_permission` → callback para a UI (botões no chat); sem UI, nega por segurança;
  - `session/cancel` no botão parar; `session/set_mode` via perms["devin_modo"];
  - fallback `devin -p` (`perguntar_simples`) quando o ACP não sobe.
- **`pestinha/ui/web_bridge.py`** — `enviar_chat` ganha o ramo `provedor == "devin"`
  (a cada turno só o texto da última mensagem — a sessão do Devin guarda o contexto);
  `devin_permitir(token, indice)` slot para responder permissões; `cancelar_chat` também
  cancela o turno Devin; `shutdown` mata o subprocesso.
- **`pestinha/ui/web/ilha.js`** — entrada "devin" em PROVEDORES; botões clicáveis
  `devin_opcoes` na bolha do chat (mesmo padrão do WhatsApp); rótulo "Devin (agente)" na ficha.
- **`index.html`** — bump `?v=2026-12-26-devin`.
- **`tests/test_devin.py` (novo)** — servidor ACP fake por stdio: streaming ponta a ponta,
  permissão com callback e sem callback, routing da ponte, slot `devin_permitir`.
- **`tests/test_web_island.py`** — lista de provedores esperada agora inclui "devin".

## Verificação real (não só fake)

`DevinACP` testado contra o `devin.exe` real (3000.17.27, logado): achou o binário
sozinho, subiu o ACP, completou o handshake e streamou a resposta até `end_turn`.

## Notas / pendências

- O turno Devin herda o modo `accept-edits` (default da sessão): edições de arquivo
  entram direto; ações perigosas caem nos botões de permissão do chat.
- Mensagens curtas que parecem comando local (ex.: "abra o spotify") ainda são
  interceptadas pelo Núcleo antes de chegar ao Devin — comando local continua local.
- `devin -p` implementado como fallback (`perguntar_simples`), ainda sem chamador —
  ligar se o ACP falhar no uso real.
