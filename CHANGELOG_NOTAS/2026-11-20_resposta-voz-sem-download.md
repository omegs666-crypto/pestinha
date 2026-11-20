# 2026-11-20 — Resposta falada sem depender de download

## Problema

O Jorge (lfm3-omni) estava embrulhando a resposta da conversa inteira num
bloco ````arquivo:resposta``` ` — o chat mostrava só um cartão de anexo
("Baixar / Salvar como…") e a voz lia o markdown cru. Pedido do usuário:
"já sintetizar o áudio, sem precisar baixar".

## O que mudou

- **Prompt da mente** (`web_bridge.py`): a instrução de arquivo agora diz que
  o bloco `arquivo:` é SÓ para arquivo pedido ou conteúdo de download —
  "NUNCA envolva a resposta da conversa nesse bloco".
- **Histórico saneado** (`web_bridge.py`): respostas antigas do assistente
  embrulhadas em ````arquivo:...``` ` voltam ao contexto como texto puro
  (cap 4 KB) — quebra o ciclo de o modelo copiar o próprio erro.
- **`textoParaVoz`** (`ilha.js`): antes de mandar a resposta para
  `falar_resposta`, cercas de código são removidas; um anexo curto (≤ 600 B)
  de nome não-código (ex.: `resposta`, `.txt`, `.md`) tem o conteúdo lido
  em voz alta — caso o modelo ainda embrulhe a resposta, o usuário **ouve**
  em vez de precisar baixar. Se sobrar só anexo de código, ele avisa:
  "Te mandei um arquivo — dá uma olhada no chat."

## Arquivos

- `pestinha/ui/web_bridge.py`, `pestinha/ui/web/ilha.js`, cache-buster `f`.
