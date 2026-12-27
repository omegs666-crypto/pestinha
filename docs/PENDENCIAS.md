# Pendências para correção

## Bugs do chat / Núcleo (relatados 27/12 — NÃO corrigir agora, o Claude corrige vendo a tela)

- **Troca de modelo do Devin bugada**: usuário relatou que os seletores da barra Devin
  (modo/modelo) estão com comportamento bugado. Reproduzir no uso real e detalhar o sintoma
  antes de corrigir (funcionou nas sondas CLI; o bug é provavelmente na UI/estado).
- **Núcleo fala sozinho**: ele inicia fala sem o usuário ter pedido nada.
- **Respostas fora de contexto**: usuário pede algo e ele começa a conversar sobre assuntos
  diversos/não relacionados.
- **Chat some / histórico apagado**: a conversa em andamento desaparece da aba — o usuário
  não quer apagamento de chat em nenhuma hipótese. Suspeitos a investigar: `historico.slice(-MAX_HISTORICO)`
  no ilha.js, limpar por troca de aba/vista, recarrego da ilha pelo vigia de canal (que zera o DOM),
  `chat-limpar` ou `aplicarEstado` re-renderizando mensagens.
- **Voz não parava**: usuário precisou pedir reinício para parar a fala — verificar se `parar_audio`/
  cooldown está sendo respeitado quando mensagens chegam em sequência.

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
