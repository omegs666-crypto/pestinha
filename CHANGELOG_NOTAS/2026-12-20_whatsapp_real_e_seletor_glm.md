# WhatsApp real (UIA) e seletor de provedor no chat

## Causas encontradas no WhatsApp Desktop (inspecionado ao vivo, sem enviar nada)

- A lista de conversas não é `ListItem`/`Button`: as linhas são `DataItem` (tipo UIA 50029) e o nome acessível mistura contato, hora e prévia da mensagem. O adaptador antigo nunca achava contato algum. Agora o nome vem do título da linha (hora/dia removidos) e só ele é comparado, então "Gabriel" não casa com uma prévia que contenha "Gabriel".
- `ValuePattern.SetValue` não funciona no campo de busca nem no campo de mensagem (WebView). A digitação agora é feita com `SendInput` (Unicode, nunca Enter) depois de provar que o WhatsApp está em primeiro plano e que o controle tem o foco UIA; se o foco DOM não pegar, tenta âncora e, por último, clique no centro do controle. Cada digitação é conferida lendo o valor de volta.
- Com texto digitado, o campo de busca perde o nome acessível; ele agora é reconhecido como o único campo que não é o de mensagem.
- Linhas da lista aceitam seleção por `LegacyIAccessible.DoDefaultAction`; `_invocar` ganhou esse fallback (também usado no botão Enviar).
- O rascunho vazio é lido como `"\n"`; a leitura remove a quebra final.
- Mensagens com quebra de linha/controle são recusadas (um Enter enviaria a mensagem).
- Consultas UIA levam 2–3 s no WebView: campo de mensagem e linhas da busca são reutilizados por poucos segundos e a primeira leitura com resultado é aceita; o preparo caiu de ~21 s para ~12 s.

## Fala natural

`pedido_whatsapp` agora entende "manda mensagem para o Gabriel dizendo que cheguei", "avisa o Gabriel que cheguei", "manda um oi pro Gabriel", "…pelo whatsapp a mensagem …" sem exigir a palavra WhatsApp/zap, exigindo contato, texto e uma pista de mensagem. Não sequestra "manda isso pro lixo" nem e-mails.

## Seletor de provedor no menu do chat

- Menu ⋮ do chat: novo bloco "Cérebro do Jorge" (lista `.escolha`, sem `<select>`) com GLM Free (Z.ai), OpenRouter (só `:free`) e Ollama local. O seletor de modelo do Ollama e "Atualizar modelos" só aparecem no modo local; o cabeçalho do chat mostra o modelo do provedor ativo.
- A escolha usa `hub_definir('provedor_llm')` e o Hub repinta quando o provedor muda.

## GLM

- 429/5xx temporários (ex.: Z.ai 1305 "serviço sobrecarregado") são repetidos até 3 vezes; 1112/1113 (sem direito/saldo) não são repetidos e a mensagem explica. Nenhuma chave aparece em mensagens.
- Se o GLM/OpenRouter falhar, voz, planos e chat digitado (texto) caem no Ollama local gratuito, com aviso. Imagens continuam usando o fallback de visão local já existente.

## Testes

- WhatsApp: parsing, linhas por título, foco comprovado antes de digitar, estratégias de foco, esperas de campo/cabeçalho/rascunho/botão.
- GLM: repetição 1305, 1113 sem repetição, 429, imagem, fallbacks para Ollama.
- Interface (WebEngine): troca de provedor no menu do chat e campos do GLM no Hub sem vazar a chave nem usar `<select>` nativo.
- Verificação ao vivo: preparar mensagem para um contato real chegou a `pronto` (contato, cabeçalho, rascunho lido de volta e botão Enviar presentes); o rascunho foi limpo em seguida. O clique em Enviar não foi exercitado de propósito.


## Balão de confirmação não some mais sozinho
- `ilha.js`: todo balão da fila era descartado após 3,8–8 s — incluindo o de confirmação do WhatsApp, que sumia antes do usuário clicar. Agora balões com `confirmar` ficam ~110 s (a prévia expira no núcleo em 120 s e o aviso de expiração assume o balão), e os botões Confirmar/Cancelar são exibidos/escondidos junto com o balão que os possui (um aviso comum na fila não podia escondê-los). Clicar em Confirmar/Cancelar chama `confirmar_voz` e já avança a fila; o timer do balão é limpo para não pular o próximo item.
- Novo teste WebEngine `test_balao_de_confirmacao_fica_ate_o_usuario_clicar`: emite a prévia, espera 4,5 s (o balão antigo teria sumido), emite aviso comum, clica em Cancelar e confere o "Envio cancelado" do núcleo. 101 testes passam; única falha segue sendo o arrasto WebEngine/GPU conhecido.


## WhatsApp devolve a tela depois de mexer nela
- `whatsapp.py`: `preparar`/`enviar` capturam a janela em primeiro plano antes de começar e a restauram no `finally` (mesmo em falha), com o mesmo truque de AttachThreadInput do `_trazer_para_frente`. Se o WhatsApp já estava minimizado (`IsIconic` gravado em `abrir`), volta a ser minimizado — o rascunho continua salvo na conversa. Digitar no WebView2 exige janela visível/focada, então o passo a passo não pode ser 100% invisível; agora é um flash em vez de a janela ficar aberta por cima.
- Testes novos confirmam a restauração do foco em sucesso e em falha. 38 testes do WhatsApp passam.
