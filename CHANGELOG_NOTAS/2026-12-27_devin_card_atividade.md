# 2026-12-27 — Card de atividade do Devin no chat + anotações de bugs

## Card de atividade (foto enviada pelo usuário)

Quando o agente Devin usa ferramentas, o chat agora mostra um card `.devin-atv`
acima da resposta, no estilo do painel do Devin/Claude Code:

- **Checklist** de ações com nome amigável por `kind` (Read/Edit/Run/Search/…)
  e ícone por `status` (◔ em andamento, ✓ concluído, ✗ falhou);
- **Plan** (`session_update=plan`) renderizado como linhas de plano;
- **Diffs** (`content type=diff`) com nome do arquivo e linhas `-`/`+` coloridas;
- **Saídas** (`content type=content text`) em bloco `pre` rolável;
- **Rodapé** ao fim do turno: "Pronto — N arquivo(s) alterado(s)" ou aviso de falha.

O card é irmão da bolha de texto (`.msg-copo`), então o streaming de markdown não
o apaga; um card novo é criado a cada mensagem enviada.

## Arquivos

- **`mind/devin.py`** — `_update` repassa `tool_call`, `tool_call_update` e `plan`
  para o novo callback `ao_ferramenta`.
- **`web_bridge.py`** — sinal `devin_ferramenta` (JSON) ligado ao `ao_ferramenta`.
- **`ilha.js`** — `aoDevinFerramenta`, `cardDevin`, `adicionarDiff`,
  `adicionarSaida`, `devinResumoFim`; reset por mensagem; connect no canal.
- **`ilha.css`** — estilos `.devin-atv*`.
- **`index.html`** — bump `?v=2026-12-27-devin3`.
- **`tests/test_devin.py`** — fake emite plan/tool_call/tool_call_update;
  `write_text` com `encoding="utf-8"` (o cp1252 do Windows quebrava o fake com acento).

## Verificação real

Contra o `devin.exe` real: pedido de listar arquivos gerou
`tool_call search "Find files matching docs/**/*.md"` + `tool_call_update`
in_progress → completed. `FIM end_turn`.

## Anotações de bugs (registradas em docs/PENDENCIAS.md, sem correção agora)

- Troca de modelo/modo do Devin com comportamento bugado na UI (relato do usuário).
- Núcleo fala sozinho; respostas fora de contexto; chat/histórico some —
  investigar `historico.slice`, troca de vista e recarrego pelo vigia do canal.
