# WhatsApp: preparação estável — Plano

**Meta:** tornar parsing e UI Automation resilientes a atualizações assíncronas do WhatsApp.

**Arquitetura:** manter o fluxo UIA existente e sua regra de confirmação. Adicionar polling limitado e verificações exatas no adaptador; corrigir o parser no ponto de origem.

**Arquivos:** `pestinha/automacao/pc.py`, `pestinha/sense/whatsapp.py`, `tests/test_pc.py`, `tests/test_whatsapp.py`.

- [x] Teste vermelho para a forma “para Gabriel que vou chegar”.
- [x] Testes vermelhos para campo de busca/resultados, cabeçalho, composer e rascunho atrasados.
- [x] Corrigir parsing e aguardar snapshots estáveis; verificar rascunho com comparação exata e botão Enviar único.
- [x] Rodar as suítes WhatsApp/PC sem enviar mensagem real.
- [x] Registrar resultado no changelog e incluir no commit da tarefa.

**Verificação:** testes focalizados aprovados; a suíte completa terminou com 865 aprovados, 6 ignorados e 3 falhas não relacionadas a este fluxo.
