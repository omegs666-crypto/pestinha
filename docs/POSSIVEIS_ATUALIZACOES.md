# Possíveis atualizações e recomendações

Backlog de ideias para o Pestinha. Quando não houver tarefa ativa, pegar daqui —
ordem sugerida na seção "Ordem recomendada". Cada item tem: impacto, esforço e o
que precisa já existir. Riscar/mover para "Feito" conforme for saindo.

---

## A. Aba Cérebro (grafo da memória)

| # | Ideia | Impacto | Esforço | Notas |
|---|-------|---------|---------|-------|
| A1 | **Linha do tempo**: scrubber embaixo mostrando o cérebro como era em outro dia/hora (episódios e pontos têm timestamps) | Alto | Médio | Precisa guardar histórico dos pontos (hoje só o score atual) |
| A2 | **Modo foco com camadas**: clique foca vizinhos de 1º grau; scroll no foco expande para 2º grau | Médio | Baixo | O foco de 1º grau já existe |
| A3 | **Prender nós**: segurar nó 1 s fixa ele ali; layout persistido via `ponte.salvar/carregar` | Médio | Baixo | Infra de persistência da ponte já existe |
| A4 | **Mini-grafo no card da Home**: versão de ~8 nós no card do pet — o cérebro pulsando em miniatura | Alto | Médio | Reusa o mesmo JSON do `grafo()` |
| A5 | **Pulso de atividade neural**: quando `brain.step` dispara pools (CHEER, ALERT…), o nó relacionado pisca | Alto | Médio | Ligar `motor_activity()`/`pool_rates()` a um sinal da ponte |
| A6 | **Sonambulismo do grafo**: durante o sono, conceitos-sonho vagam lentamente e trocam "pensamentos" (arestas fantasmas piscando) | Médio | Baixo | O modo sonho já existe; é só animação |
| A7 | **Palavras do chat**: termos frequentes das conversas viram nós de conceito — o cérebro ganha vocabulário | Médio | Médio | Contar termos do histórico de mensagens |
| A8 | **Região sombria**: `castigo`/`protest` viram um canto escuro do cérebro — rancor como nó vermelho pulsando | Médio | Baixo | Dados já existem em `app.castigo`/`app.protest` |
| A9 | **Som ambiente**: zumbido suave por nó ativo, pitch pela valência (toggle) | Baixo | Médio | Reusa envelope/áudio existente |
| A10 | **Grafo 3D**: WebGL, o cérebro como constelação navegável | Alto wow | Alto | Deixar por último; o 2D já conta a história |

## B. Memória e inteligência

| # | Ideia | Impacto | Esforço | Notas |
|---|-------|---------|---------|-------|
| B1 | **Perguntar ao cérebro**: campo na aba — "por que você fez isso?" → a LLM local responde usando o grafo como contexto (RAG caseiro) | Muito alto | Médio | Já existe cliente Ollama; o grafo vira prompt |
| B2 | **Persistência de episódios [feito]**: `EpisodicMemory` registra resultados das travessuras em `episodes.jsonl` e atualiza preferências | Alto | Concluído | Implementado em `core/episodic.py` e integrado ao controlador de travessuras |
| B3 | **Exportar para o Obsidian**: o grafo vira `[[wikilinks]]` no Segundo Cérebro — `memoria/2026-11-16-bilhete.md` com `[[feliz]]`, `[[work]]` | Alto | Médio | `segundo_cerebro.py` já escreve MD; falta a camada de links |
| B4 | **Nota-índice** (`00-Bryan.md`) regenerada como hub do vault | Médio | Baixo | Depende de B3 |
| B5 | **Importar do vault**: notas do usuário com `#bryan` que ele "lê" e vira memória (opt-in) | Médio | Médio | Cuidado com privacidade: ler só a pasta Pestinha |
| B6 | **Esquecimento real**: memórias nunca reacessadas migram para arquivo frio antes de sair | Médio | Médio | Hoje o poda é só por quantidade |
| B7 | **Dois cérebros**: com dois pets, os dois grafos lado a lado — compara o que cada um aprendeu | Alto | Alto | Precisa do sistema multi-pet funcionando de ponta a ponta |

## C. Persona, braços e expressão

| # | Ideia | Impacto | Esforço | Notas |
|---|-------|---------|---------|-------|
| C1 | **Envelope de áudio nos braços**: os picos de gesto seguem o volume real da fala, não impulsos aleatórios | Alto | Médio | O `vibra` já tem envelope da resposta |
| C2 | **Braços reagem ao cursor**: mãozinha aponta/segue o mouse quando ele passa perto | Alto | Baixo | O gesto "curioso" já levanta um braço |
| C3 | **Gestos compostos**: sequências — coçar a cabeça, bocejar, aplaudir — como reações raras e longas | Médio | Médio | A camada de reação transitória já existe |
| C4 | **Jorge com braços**: dar os braços ao outro persona, com física própria (mais calmo? mais elástico?) | Médio | Baixo | É só `"aparencia": {"bracos": true}` no JSON |
| C5 | **Aparência no grafo**: o nó pet no cérebro usa o rosto real do pet (mini-canvas) em vez de bolinha | Médio | Médio | Reusa `desenho_rosto` no canvas |

## D. Ilha e modo um-persona-só

| # | Ideia | Impacto | Esforço | Notas |
|---|-------|---------|---------|-------|
| D1 | **Cama na ilha**: quando ele volta cansado, o mascote dorme numa caminha visível na pílula | Médio | Baixo | Só desenho; o estado já existe |
| D2 | **Resistência à arrancada**: se ele está dormindo/descansando, o mascote resiste fisicamente ao arrasto (mola no cursor) antes de ceder | Alto | Baixo | Reforça a narrativa "ele não quer sair" |
| D3 | **Ele volta sozinho de saudade**: fora da ilha por muito tempo sem interação, ele sente saudade e volta por conta própria (sem estar cansado) | Alto | Baixo | Reusa o voo de retorno |
| D4 | **Passeio autônomo**: livre na tela, ele explora sozinho (ir para o canto, olhar janelas) em vez de ficar parado | Muito alto | Alto | Tem `behavior.mission` — expandir roteiro de exploração |
| D5 | **Animação de saída melhorada**: ao ser puxado, transição elástica com squash na borda da ilha | Médio | Baixo | Polimento do gesto já existente |

## E. Qualidade de vida do projeto

| # | Ideia | Impacto | Esforço | Notas |
|---|-------|---------|---------|-------|
| E1 | **Painel de debug dos drives**: gráfico temporal de energia/estímulo/carinho já existe — adicionar emoção como cor de fundo | Médio | Baixo | O `grafico` já desenha 3 séries |
| E2 | **Snapshot da memória**: botão "fotografar cérebro" que salva PNG do grafo em `memory/` | Baixo | Baixo | `canvas.toDataURL` + `ponte.salvar` |
| E3 | **Teste E2E do gesto de tirar da ilha**: automação PySide6 que arrasta o mascote e confere `_solo_livre` | Médio | Médio | O harness de captura já prova o caminho |
| E4 | **Limpeza de `.corrompido`**: rotina que arquiva/apaga os backups de JSON corrompido antigos | Baixo | Baixo | Vários arquivos `.corrompido` acumulados |
| E5 | **Fix `AttributeError 'bool' object has no attribute 'strip'`**: erro recorrente nos logs, origem não localizada | Médio | Baixo | Investigar próximo debug de log |

## F. Diagrama livre (Eslabón) — evolução para grafo visual

| # | Ideia | Impacto | Esforço | Notas |
|---|-------|---------|---------|-------|
| F1 | **Diagramas em grafo**: Persona do pet (`docs/PERSONA.md`) e Automações (`docs/AUTOMACOES.md`), com nós, conexões Sim/Não e ações locais | Alto | Alto | Implementado em 2026-11-29. O Eslabón linear foi removido da interface. Próximos passos listados em `docs/AUTOMACOES.md`. |

---

## Feito

- Grafo da memória estilo Obsidian (aba Cérebro): nós, arestas com valência, física.
- Filtros por tipo, modo foco, heat de recência.
- Nó "você" + contagens da convivência + pontos como lembranças.
- Sonhos: consolidação de episódios em conceitos durante o sono.
- Cutucar o cérebro (duplo clique → ele comenta o nó).
- Deriva constante + pulso da emoção atual.
- Cache-buster nos assets da ilha.

## Ordem recomendada

Prioridade recente (pedidos de 2026-12-20):

1. **I1+I3** (card de confirmação com preview e botões grandes) — melhora direta do fluxo do WhatsApp que já existe.
2. **J2** (largura máxima da pílula) — correção barata da queixa da ilha esticada.
3. **H1** (dock de apps) — o projeto maior e mais visível; depende de decisão de escopo.
4. **C1** (envelope de áudio nos braços) — barato, muito visível.
5. **D2/D3** (resistência + saudade) — aprofunda a narrativa do modo solo.
6. **B1** (perguntar ao cérebro) — o "uau" técnico: grafo + LLM local.
7. **A4** (mini-grafo na Home) — o cérebro visível o tempo todo.
8. **B3** (exportar pro Obsidian) — conecta com o mundo real.

## G. Automações — integrações futuras (só análise, nada implementado)

Registrado em 2026-11-29. Objetivo: o diagrama de Automações ler e agir sobre e-mail, mensagens e agenda,
sempre com autorização sua e com o processamento local. Antes de escolher, comparar riscos e custo.

### G1. WhatsApp (mensagens com resposta por voz)

Não existe API local oficial para o WhatsApp pessoal. Opções:

| Opção | Como funciona | Prós | Contras e riscos |
|---|---|---|---|
| **WhatsApp Business Platform (Cloud API)** | conta comercial da Meta, webhook recebe as mensagens e a API envia respostas | oficial, estável, permitido | exige conta de negócio e número dedicado; precisa de endpoint HTTPS público (webhook); custo por mensagem; não lê o WhatsApp pessoal |
| **Automação do WhatsApp Web** (navegador, Selenium ou similar) | o app controla a página do WhatsApp Web | funciona com a conta pessoal | viola os termos de uso e pode bloquear a conta; quebra a cada atualização da página |
| **Captura de notificações do Windows** | lê o texto das notificações que chegam na central de notificações (acesso do usuário) | sem conta, local, sem rede | só vê o que aparece na notificação (texto pode ser cortado); depende das permissões do Windows; não responde pela mesma API |

Recomendação para análise posterior: começar pela **captura de notificações** (local, sem risco de conta)
e, se precisar de resposta automática confiável, avaliar a **Cloud API** com um número dedicado.
Evitar automação do WhatsApp Web pelo risco de bloqueio.

Fluxo desejado (ainda não implementado): mensagem chega → gatilho "Mensagem chegou" com `texto` →
condição (ex.: remetente ou palavra) → falar no balão e em voz → opcionalmente responder por voz
(reconhecimento local do Parakeet) → envio pela fonte escolhida.

### G2. E-mail

- **Gmail**: API do Gmail com OAuth (você autoriza uma vez; o token fica local). Permite ler
  cabeçalhos e assunto de mensagens novas.
- **Outlook / Microsoft 365**: Microsoft Graph, mesmo modelo (OAuth).
- **IMAP genérico**: funciona com qualquer provedor, mas exige senha ou senha de app; menos seguro.

Ponto de atenção: e-mail contém dados sensíveis. Guardar só o necessário (remetente e assunto) e
nunca enviar o corpo para a nuvem.

### G3. Agenda

- **Google Calendar** (API com OAuth) ou **Outlook** (Graph).
- **Arquivo .ics local** exportado da agenda: sem conta, funciona offline, mas não atualiza sozinho.

### G4. Outras ideias da mesma família

- Tocar uma playlist específica (Spotify pela API, em vez de teclas de mídia).
- Abrir um site ou uma pasta de projeto pelo comando de voz.
- Enviar um aviso para o celular (ex.: serviço de notificação push), com autorização explícita.

---

## H. Barra de tarefas / dock do Windows (referência visual de 2026-12-20)

Pedido do usuário: uma barra estilo dock do macOS / barras do Linux para o Windows, inspirada em
apps de personalização (fotos: dock de vidro com presets "Vidro claro", "Apple", "Apple Escuro",
"Só ícones", "Barra inteira", "Mini", "Ilha", "Vidro Líquido" e abas Apps/Painel/Cantos/Geral).
Opt-in: a barra do Windows fica intocada por padrão.

| # | Ideia | Impacto | Esforço | Notas |
|---|-------|---------|---------|-------|
| H1 | **Dock de apps**: pílula de vidro com ícones fixados + janelas abertas; clique abre ou traz a janela | Alto | Alto | `senses.list_windows` já existe; ícones via `SHGetFileInfo`/UIA; abrir app reusa `pc.abrir` |
| H2 | **Presets de estilo**: "Vidro claro", "Apple", "Apple Escuro", "Só ícones", "Barra inteira", "Mini", "Ilha" escolhidos no Hub | Médio | Médio | Reusar o mecanismo `ilha_estilo` + componente `.escolha` (nunca `<select>` nativo) |
| H3 | **Posições à la Linux/macOS**: rodapé, topo ou laterais; zoom do ícone ao passar o mouse (efeito dock) | Alto wow | Alto | A ilha já conhece modos topo/livre; o zoom é animação CSS na WebView |
| H4 | **Esconder a taskbar nativa**: opt-in que oculta a barra do Windows enquanto o dock está ativo | Médio | Médio | `SHAppBarMessage`; sempre restaurar ao sair — risco de deixar sem barra se o app morrer |
| H5 | **Widgets no dock**: relógio/data, mídia tocando, clima, bateria — mini-cards que abrem a página da ilha | Alto | Médio | Mídia, clima e relógio já existem na ponte |
| H6 | **Cantos ativos**: ação ao encostar no canto da tela (mostrar desktop, abrir hub) estilo GNOME/macOS | Baixo | Médio | Hook da posição do cursor; desativar automaticamente em jogo/tela cheia |
| H7 | **Abrir com o Windows**: iniciar o Pestinha e o dock no login | Baixo | Baixo | `plataforma.inicia_com_sistema()` já existe |

## I. Confirmações ricas (referência visual de 2026-12-20)

Pedido do usuário: confirmação no estilo do WhatsApp — foto do contato, nome grande, a mensagem
como balão de conversa e botões claros "Não" / "Sim, manda!" — em vez do texto corrido atual.

| # | Ideia | Impacto | Esforço | Notas |
|---|-------|---------|---------|-------|
| I1 | **Card de prévia estruturado**: payload `{contato, mensagem}` renderizado como card (foto/avatar + nome + balão da mensagem) em vez de texto puro | Alto | Médio | O resultado `preparar()` já devolve contato e texto; mudar só a renderização no chat/balão |
| I2 | **Foto do contato**: ler o avatar da linha da conversa via UIA (ou screenshot da região do elemento) | Médio | Médio | Fallback: iniciais coloridas; UIA pode não expor a imagem — verificar |
| I3 | **Botões grandes na prévia**: "Não" e "Sim, manda!" direto no card do chat (além do balão da ilha) | Alto | Baixo | Reusa `ponte.confirmar_voz(true/false)` já existente |
| I4 | **Prévia antes de ambiguidade**: na lista de contatos ambíguos, mostrar foto/linha da conversa de cada opção | Médio | Médio | Estende I2 para a lista de opções |
| I5 | **Confirmar por voz (opt-in)**: dizer "sim, manda" confirma a prévia — hoje só o clique envia | Alto | Baixo | Reduz a segurança: manter opt-in separado e o clique como padrão |

## J. Ilha que não estica (referência visual de 2026-12-20)

Queixa do usuário: quando aparece balão/confirmação, a pílula inteira fica "toda esticada" na tela.
A ilha deve crescer para cima/em card, não em largura.

| # | Ideia | Impacto | Esforço | Notas |
|---|-------|---------|---------|-------|
| J1 | **Balão acima da pílula**: confirmações e avisos viram um card que desce acima da ilha, sem aumentar a largura dela | Alto | Médio | Hoje o balão ocupa a própria pílula |
| J2 | **Largura máxima**: limite fixo para a pílula; texto longo cresce em altura ou recebe rolagem | Alto | Baixo | `max-width` no modo balão da WebView |
| J3 | **Orbe mínimo em repouso**: fechada, a ilha vira só o orbe redondo (como na foto do usuário), expandindo sob demanda | Médio | Médio | O estado compacta já existe; falta a transição para "só orbe" |
| J4 | **Ilha vertical**: opção de dock lateral estreito em vez de pílula horizontal | Médio | Alto | Relacionado a H3 |

## K. Pestinha ↔ Devin (pedido do usuário, 2026-12-24 — CONFIRMADO, ele quer)

Pedido: mandar prompt pelo chat do Pestinha e receber a resposta do Devin lá,
em streaming, como uma conversa. Obs.: não dá para injetar mensagem numa sessão
do Devin já aberta — será uma sessão nova (mesma conta/modelos/workspace).

| # | Ideia | Impacto | Esforço | Notas |
|---|-------|---------|---------|-------|
| K1 | **Cliente ACP**: subprocesso `devin acp` (JSON-RPC stdio) — `initialize` → `session/new` → `session/prompt`; respostas chegam em `session/update` (streaming) | Alto | Médio | Protocolo aberto (agentclientprotocol.com), mesmo usado por Zed/JetBrains. Flags: `--permission-mode`, `--model` |
| K2 | **Atalho simples**: `devin -p "prompt"` por mensagem, com `-r <sessão>` para continuidade entre chamadas | Médio | Baixo | Prova de conceito rápida; sem streaming, cold start por mensagem, `--respect-workspace-trust false` se reclamar |
| K3 | **"Perguntar ao Devin" no chat do Jorge**: botão/comando que roteia a mensagem para a sessão Devin e renderiza a resposta no balão | Alto | Médio | UI depende do HUD redesenhado pelo usuário |
