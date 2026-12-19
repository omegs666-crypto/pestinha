# Agente: servidor MCP do registro e parada de emergência

- `pestinha/automacao/servidor_mcp.py`: `criar_servidor(registro)` expõe cada ferramenta do registro
  como ferramenta MCP (SDK oficial `mcp`, já instalado: 1.27.2), com o nível de permissão na descrição.
- `pestinha/automacao/ferramentas_agente.py`: `parar_agente()` / `liberar_agente()` com um Event;
  enquanto parado, o laço não executa passos (todos voltam como "parado").
- Testes: `tests/test_servidor_mcp.py` (2), `tests/test_agente_ferramentas.py` (incluindo parada).
- Ainda não ligado: a parada ao Esc duas vezes na tela, e o servidor MCP não sobe como processo junto do app.
- Esc duas vezes (em menos de 800 ms) na ilha chama `ponte.parar_agente()`: para o plano em andamento,
  descarta a confirmação pendente e avisa "Parei tudo.". Cache do `ilha.js` atualizado para `2026-12-16-esc`.
- Teste: `test_parar_no_chat_para_o_plano_e_avisa`. Ainda não testado com a tecla no app em execução.
- Prévia do plano: o Núcleo diz "Vou fazer: ..." com todos os passos e só executa depois de Confirmar.
  Cancelar descarta tudo. Permissões dos passos sensíveis continuam valendo no fluxo de confirmação.
  Testes: `test_plano_mostra_a_previa_e_nada_roda_antes_da_confirmacao`. Testes de voz, comando,
  intenção, agente e MCP passaram (74).
- Níveis de permissão do agente gravados no Hub (chave `agente_niveis`, JSON). Só ferramentas existentes
  e níveis válidos são aceitos; o resto é descartado. Teste: `test_niveis_do_agente_sao_editaveis_pelo_hub`.
  Ainda sem os controles visuais no painel Hub.
- Canal Python→página (primeiro uso): ferramenta `abrir_aba` (livre). O Núcleo emite `abrir_aba` na ponte,
  e a ilha chama `nucleoCompacta.mostrarAba` para abrir a aba (busca, IA, calendário, notas, prateleira,
  wallpapers, clipboard, controles, tempo, tarefas, notificações, música, ferramentas).
  Só funciona com a ilha no modo compacto. Cache de `ilha.js`: `2026-12-16-aba`.
  Testes: `test_ferramenta_abrir_aba_chega_a_pagina`; ilha e voz: 105 passam, 1 falha pré-existente do WebEngine.
- Notas pelo agente: `notas_ler` (livre) lê `notas.md` da memória; `notas_anotar` (pergunta uma vez) acrescenta
  uma linha. Testes: `test_agente_anota_e_le_as_notas`.
- Calendário pelo agente: `evento_criar` (pergunta uma vez) grava um lembrete em `lembretes.json` com a data
  e hora do texto, usando o mesmo módulo da aba Calendário. Teste: `test_agente_cria_evento_no_calendario`.
- Testes de voz, comando, intenção, agente e MCP: 78 passam.
- Área de transferência: `clipboard_ler` (livre) mostra os últimos itens copiados.
- Tarefas: `tarefa_encerrar` (sempre pergunta) encerra programas pelo nome via psutil; nomes protegidos do
  sistema e o próprio app são recusados.
- Testes: `test_agente_le_a_area_de_transferencia`, `test_agente_encerra_tarefa_com_protecao` (23 no total).
- Painel do Hub "Núcleo": grupo novo na lateral com uma linha por ferramenta do agente e um select de
  permissão (Sem perguntar / Pergunta uma vez / Sempre pergunta). A lista vem do slot `agente_ferramentas`;
  mudar grava `agente_niveis` via `hub_definir`. Snapshot ganhou a chave `agente_niveis`.
  Estilo do select reaproveita o do personagem. Cache: `hub.js?v=2026-12-17-nucleo`.
  Testes: `test_hub_recebe_a_lista_de_ferramentas...`, `test_hub_tem_grupo_nucleo...` (81 no conjunto).
- Leitura de tela (etapa 1 do controle de tela): `pestinha/sense/tela.py` lê a janela ativa por UIA —
  botões, campos, links e textos com nome e posição — sem captura de imagem e sem clicar.
  Campos de senha nunca são lidos. Ferramenta `tela_ler` (livre). Reaproveita comtypes/pywin32,
  sem dependência nova. Testes: `tests/test_tela.py`, incluindo leitura real da janela ativa.
  Clique e digitação não implementados (etapa seguinte, com confirmação).
- Prateleira, wallpaper e notificações no agente: `prateleira_ler` (livre) lista os itens;
  `prateleira_adicionar` (pergunta uma vez) guarda arquivo ou pasta; `notificacoes_ler` (livre) lê as
  notificações do Windows; `wallpaper_definir` (pergunta uma vez) troca o papel de parede por uma imagem
  local (jpg, png, bmp, webp). Teste do wallpaper usa função simulada e nunca toca no papel de parede real.
  Testes: `test_agente_le_e_adiciona_na_prateleira`, `test_agente_le_notificacoes_e_define_wallpaper` (33).
- Histórico do Núcleo no Hub: grupo novo "Histórico" com duas seções — "Feito" (auditoria: ação, hora e
  resultado, últimas 40, mais recente em cima) e "Não soube fazer" (pedidos anotados, com botão Descartar).
  Slots novos na ponte: `agente_historico` e `agente_descartar_pedido`. Estilo `.hub-secao`.
  Testes: `test_historico_do_nucleo_lista_feito_e_pedidos`, `test_hub_tem_grupo_historico_do_nucleo` (85).
- Clique e digitação na tela (etapa 2): `tela_clicar` invoca botões, abas e itens da janela ativa pelo nome,
  e `tela_digitar` escreve em campos de texto — tudo pelos padrões UIA (Invoke e Value), sem mover o mouse.
  As duas são "sempre pergunta": cada clique passa pelo balão de confirmação. Campos de senha e campos
  somente leitura são recusados. Testes: `tests/test_tela.py` (94 no conjunto de voz, comando, agente e tela).
  Ainda não testado clicando em um app real; o primeiro teste deve ser com algo sem importância.
- Correção "não vejo tela": perguntas sobre tela, notas, notificações, clipboard, prateleira, wallpaper,
  tarefas, histórico e funções agora passam pelas ferramentas (`eh_consulta_ferramenta`), e não pelo modelo
  de conversa. Só vale quando não é uma ação conhecida — "fecha o bloco de notas" continua sendo fechar app.
  Se nenhuma ferramenta servir, a pergunta cai na conversa normal (não vira pedido anotado).
- Plano só com passos livres executa direto, sem prévia nem confirmação. Prévia continua quando há passo
  que pede permissão.
- No chat digitado, consulta mostra "Consultando…" e a resposta chega no próprio chat além do balão.
  Testes: consulta, fallback para o chat, plano livre direto (97 no conjunto).
- Resposta longa do Núcleo vai para o chat: se o texto passa de 160 caracteres (`LIMITE_BALAO`), a
  resposta completa vai como mensagem no chat e o balão mostra só "Respondi no chat.". Respostas curtas
  continuam no balão. Testes: `tests/test_resposta_longa.py` (99 no conjunto).
- Animação de escuta do Jorge amarelo (`ilha.js`, estado `escutando`): antes só os olhos cresciam 15%.
  Agora: as mãos sobem até as orelhas com tremor leve; um anel dourado pulsa em volta da casca; os olhos
  pulsam; e uma luz de gravação vermelha pisca no canto da tela. Cache: `ilha.js?v=2026-12-19-escuta`.
  Testes: `tests/test_animacao_escuta.py` (marcadores no JS; animação em si não é testada automaticamente).
- Modo escuta do Núcleo: só entra quando você fala "Ok Núcleo" (ou logo depois, por 8 s). A escuta contínua
  sozinha não anima mais o Jorge. No orbe, o estado `escuta` usa a cor ciano e o movimento mais rápido
  (como o estado "pensando"), e barras ciano aparecem abaixo do núcleo, como na foto de referência.
  `ouvindoNucleo` em `ilha.js` liga a classe `.nucleo.ouvindo`. Cache: `ilha.js?v=2026-12-19-ouvir`.
- Frases diretas (`ferramenta_direta`): "veja minha tela", "olha minha tela", "o que você vê", "o que eu
  estou vendo", "lê minhas notas", "quais notificações", "o que eu copiei", "o que tem na prateleira",
  "clica em X" e "descreve a tela" viram ferramentas sem perguntar ao modelo. Antes, "veja minha tela"
  caía na conversa e o modelo respondia que não via a tela.
- Visão da tela (`tela_ver`, livre): tira o print da tela principal e manda ao modelo com visão (prefere
  qwen3-vl). A descrição chega no chat. Sem modelo com visão, avisa qual instalar. Ollama precisa estar ligado.
- Leitura de texto na janela: `tela.py` agora lê o valor dos campos e o texto de documentos (ValuePattern e
  TextPattern), para o conteúdo do bloco de notas aparecer, não só o nome da janela.
- Testes: `tests/test_escuta_visao_frases.py` (14 no total com animação); ajuste em `test_jorge_voz` porque a
  escuta contínua não vale mais como "escutando". Só falha o teste de arrasto da grade (WebEngine).
