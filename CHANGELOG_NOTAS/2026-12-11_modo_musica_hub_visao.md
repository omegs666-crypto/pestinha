# Modo música automático, painel-hub e análise de imagens pelo Jorge

## Pedido

- Ao dar play no Spotify, a ilha entra no modo música sozinha, sem botão.
- Pílula de música: nota, título e a linha atual da letra.
- Painel expandido: capa, tempo, controles, botão CC (letras com tempo) e botão ⤢ que abre a letra ao lado.
- Painel-hub igual ao hub do Coucou: grupos na lateral, cada função com descrição e estado Ativa/Desligada.
- O Jorge analisa imagens com o modelo local (anexar, colar ou soltar no chat).

## Modo música

- `ilha.js`: `sincronizarModoMusica()` roda sempre que o estado de reprodução muda. Com reprodução
  iniciada, a cápsula vira o cartão (400 × 40); se a ilha estiver aberta no início ou na compacta,
  abre o painel de música. Ao abrir a ilha com música tocando, o painel de música é o destino.
- Interruptor "Modo música automático" (`ilha_musica_auto`, padrão ligado). Desligado, a cápsula
  volta ao comportamento anterior.
- Cápsula: `hub.css` mostra `♪`, o título e a linha atual da letra em uma linha; o texto do
  balão do cabeçalho, com o painel aberto, fica limitado a uma linha.
- Painel `vista="musica"` (400 × 184; 640 × 184 com a letra): capa, título, artista, botão CC
  (liga/desliga `letras_online`), botão ⤢ (letra ao lado), barra de tempo (busca quando o player
  aceita), anterior/play/próxima.
- A letra destaca a linha atual pelo relógio interpolado (`indiceLetra`), com rolagem suave.

## Painel-hub

- `pestinha/ui/web/hub.js` (novo) e vista `hub` em `index.html`. Acesso pelo menu "Mais" e pelo
  ícone de hub na faixa da compacta.
- Cinco grupos: Música, Ilha, Jorge, Abas da compacta e Outras.
- Cada função mostra título, descrição, estado e um interruptor (`role="switch"`).
- Ligar/desligar chama `ponte.hub_definir(chave, valor)`. A ponte só aceita chaves de `HUB_CHAVES`
  (`web_bridge.py`) e normaliza a lista de abas para a ordem fixa de `ABAS_COMPACTA`.
- Abas da compacta: `compacta_abas` (texto separado por vírgulas). `compacta.js` esconde as abas
  desligadas e não deixa a aba aberta ficar escondida.

## Jorge analisa imagens

- Permissão `jorge_visao` (padrão ligado). Desligada, o botão de anexo some e as imagens são
  removidas antes de chegar ao Ollama (`enviar_chat`).
- Chat: botão de clipe, colar (Ctrl+V) e soltar arquivos no composer. Cada imagem é reduzida para
  no máximo 1024 px (JPEG 85%) no navegador, até 4 por mensagem.
- `ollama_local.py`: `normalize_messages` mantém `images` (base64) só nas mensagens do usuário, com
  limites `MAX_IMAGENS = 4` e `MAX_IMAGEM_B64 = 8.000.000`.
- Precisa de um modelo com visão no Ollama (ex.: llava, qwen2.5vl, gemma3). Se o modelo não
  tiver visão, o Ollama devolve erro, que aparece no chat.

## Prateleira e arraste

- O filtro de arrastar arquivos para a prateleira (`web_island.py`) só age quando a vista é
  `compacto`, para não capturar arquivos soltos no chat. A página envia a vista com `vista_mudou`.

## Arquivos

- Novos: `pestinha/ui/web/hub.js`, `pestinha/ui/web/hub.css`, `tests/test_hub_musica.py`.
- Alterados: `ilha.js`, `compacta.js`, `index.html`, `config.py` (`ilha_musica_auto`, `jorge_visao`,
  `compacta_abas`), `web_bridge.py`, `web_island.py`, `ollama_local.py`.

## Verificação

- Suíte completa: 656 passaram, 5 ignorados.
- Capturas renderizadas do WebEngine: cápsula 400 × 40, painel 400 × 184, painel com letra 640 × 184,
  hub 1000 × 594.
- Não validado: Spotify tocando de verdade com letras do LRCLIB, e a análise de imagem com um modelo
  com visão instalado.
