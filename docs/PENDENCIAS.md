# Pendências para correção

## Bugs do chat / Núcleo (relatados 27/12 — NÃO corrigir agora, o Claude corrige vendo a tela)

- **Corrigidos em 27/12, confirmar no uso** (ver CHANGELOG_NOTAS): troca de modelo/modo do Devin, Núcleo
  falando sozinho, respostas fora de contexto e chat apagando.
- **Voz não parava**: não reproduzido; verificar `parar_audio` quando mensagens chegam em sequência.
- **Fala espontânea do pet**: com `voz_modo = llm` ele ainda comenta emoções com frases geradas (é a opção
  "Falar em voz alta" do pet, não o Núcleo).

- **Fluxo do Monitor neural** (pedido em 26/12): ficou bom, mas o fluxo ainda não condiz com os conduítes
  antigos do Pestinha. Comparar com o desenho anterior antes de mexer e pedir uma referência (foto ou versão).
- **Ilha vazia no rodapé**: corrigida por precaução (opções do Chromium e clique em qualquer ponto). Confirmar no uso.
- **Canal Qt↔página da ilha morre** (bug de 27/12, ilha presa em "ouvindo"): confirmado em produção que o
  transporte WebChannel para de entregar sinais à página (onmessage nunca dispara; nem re-registrar o
  canal resolve; só `view.reload()` recupera). Causa interna do Qt não identificada — o suspeito é um
  freeze longo da thread de UI interagindo com o IPC do Chromium (`abrir_app` rodava `Get-StartApps`
  síncrono, ~1,3 s). Mitigado: ação em thread + vigia que recarrega a ilha + teto do modo escuta no JS.
  Restam caminhos síncronos com subprocess na thread de UI (`apps.py` taskkill/Popen via executor dos
  Fluxos, `_tarefa_agente` no plano) — se o bug voltar, investigar esses.
- **Teardown do pytest quebra** (`0xc0000374` ao fechar `sounddevice` na `EscutaContinua`,
  `sense/ouvir.py:213`): pré-existente, aparece depois do resultado da suíte.
