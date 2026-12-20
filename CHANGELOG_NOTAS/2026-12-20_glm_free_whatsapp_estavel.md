# GLM Free e estabilidade do WhatsApp

## Alterações

- Adicionado cliente direto para a API Z.ai com allowlist dos modelos listados como gratuitos `glm-4.7-flash` e `glm-4.6v-flash`; o cliente envia `thinking` habilitado, imagem multimodal, trata erros e bloqueia modelos GLM fora da lista.
- O Hub agora permite escolher GLM Free, OpenRouter ou Ollama. O modelo OpenRouter padrão é `openrouter/free`; modelos OpenRouter sem `:free` ou fora da rota gratuita são bloqueados antes da chamada. A chave Z.ai é armazenada apenas nas permissões locais e o frontend recebe somente um indicador booleano de chave salva.
- Chat, voz, planejamento e análise de tela usam o provedor selecionado. Sem chave remota, a aplicação informa e recorre ao Ollama local; não troca para outro serviço pago.
- Durante análise demorada de imagens, uma frase pré-definida é sintetizada pela voz local depois de 450 ms. A fala pendente é cancelada se a análise terminar, falhar rápido ou for interrompida. Nenhuma chamada adicional de LLM é usada para o aviso.
- O parser de WhatsApp reconhece mensagens introduzidas por “que”. A UI Automation aguarda o campo de busca, resultados estáveis, cabeçalho, composer e rascunho; antes do envio confirmado, revalida conversa/texto e espera um único botão Enviar. Diferenças de pontuação não são aceitas como igualdade. Logs do fluxo registram apenas status, sem contato ou texto da mensagem.
- O cache do Hub e da ilha foi atualizado para a nova interface.

## Segurança e limites

- Os testes usam HTTP/UIA simulados: não houve envio de mensagem real nem chamada à API Z.ai/OpenRouter.
- A aplicação não grava chaves no código, no frontend ou nos logs. Uma chave publicada em conversa deve ser revogada e substituída no Hub.
- Os modelos aparecem como gratuitos na tabela atual do Z.ai, mas disponibilidade, elegibilidade, limites e cotas podem mudar; o cliente bloqueia modelos não permitidos e mostra falha de limite sem trocar por modelo pago.

## Verificação

- Testes focados de WhatsApp, provedor, visão, voz e interface: 93 passaram.
- Suíte completa: 865 passaram, 6 ignorados e 3 falharam em verificações não relacionadas a esta mudança: arquitetura (`sense/tela.py` importa `mind`), texto legado “Bryan” e arrasto WebEngine/GPU.
- `node --check`, `compileall` e `git diff --check` passaram.
- Commits locais de implementação/verificação: `922e97f` e `fb6bd80`; Pestinha reiniciado no PID `34200`.
- A branch `whatsapp-confirmado` foi publicada em `origin`, conforme a instrução de versionamento. No push, ela continha 46 commits além de `origin/main`; o `NUL` não rastreado ficou fora.
