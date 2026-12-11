# Ilha compacta (funções do PixelPerch) e Música só com Spotify

## Por quê

- O painel aberto da ilha tinha 1000 × 480–594 px e 9 vistas espalhadas entre dock e menu "+".
- O usuário pediu uma opção de ilha menor, com as funcionalidades do PixelPerch, sem copiar o layout.
- Música: remover o Google/Chrome, deixar só o Spotify e acertar o alinhamento da letra com a música.

## Direitos

- PixelPerch: licença MIT (© 2026 Rover1218). As funções foram reimplementadas em Python/JS; a lógica de
  LRC (`letras_lrclib.py`) foi adaptada de `src/music/lyrics.rs`, com atribuição. Licença completa em
  `pestinha/ui/web/LICENSE-PixelPerch.txt`.
- Logos de IA: Lobe Icons (MIT), com `marcas/LICENSE.txt`; as marcas pertencem aos donos.
- Wallpapers: o PixelPerch baixa de Wallhaven, Bing e Picsum. Só o Picsum (Unsplash License) foi usado;
  Wallhaven/anime/Ghibli têm direitos de terceiros. Wallpaper Engine: só a biblioteca local do usuário,
  aberta pelo próprio programa (nada é copiado nem redistribuído).

## Estilo de ilha

- Nova permissão `ilha_estilo` ("classica" por padrão, ou "compacta"); interruptor em Controles →
  Aparência da ilha → "Ilha compacta (abas de ícones)".
- Compacta: 460 × 286 px, sem o dock lateral, faixa de ícones e uma função por aba. Chat e "Mais"
  (monitor, gravador, fluxos, cérebro, controles) continuam abrindo as vistas clássicas.
- Nada foi removido: a Clássica segue igual.

## Abas da Compacta

- **Música:** capa, título, artista, controles, volume do Spotify, barra em onda clicável (busca),
  tempo decorrido/restante, linha atual e próxima da letra.
- **Busca:** apps do Menu Iniciar, páginas de Configurações e arquivos recentes; sem texto, os 10 últimos
  abertos por ela. Enter abre, Ctrl+Enter mostra na pasta, setas navegam. Só abre itens que ela listou.
- **IA:** 14 atalhos (ChatGPT, Claude, Gemini, Perplexity, Copilot, Grok, DeepSeek, Meta AI, Mistral,
  Qwen, Kimi, NotebookLM, Poe, HuggingChat) abertos no navegador.
- **Calendário:** mês com pontos nos dias com lembrete, dia/semana/hora; lembretes digitados em linguagem
  natural (pt e en): "ligar pra mãe 18h", "dentista amanhã 9:30", "relatório sexta 10h", "chá em 5 min",
  "call mum 6pm". A prévia mostra o que foi entendido; na hora, a ilha avisa no balão com um bipe. Avisos
  perdidos com o PC desligado aparecem na próxima abertura.
- **Notas:** salva sozinha em `memory/notas.md`.
- **Prateleira:** solte fotos/arquivos sobre a ilha (abre a aba sozinha); arraste para fora copiando ou
  movendo; abrir, mostrar na pasta, remover, "Adicionar…".
- **Wallpapers:** Fotos (Picsum/Unsplash, paginadas), Foto do dia, Suas imagens (Imagens + pasta
  escolhida), Wallpaper Engine (biblioteca local), "Diário" troca uma vez por dia.
- **Clipboard:** desligado por padrão; histórico de texto com busca, fixar, apagar e limpar.
- **Controles:** volume geral e mudo, brilho (quando o Windows controla), atalhos para Wi-Fi, Bluetooth,
  Luz noturna, Foco, Tela, Som, Energia, Projetar e bloquear a tela.
- **Tempo de tela:** total de hoje, programas mais usados e os últimos 7 dias.
- **Tarefas:** CPU/memória, processos que mais usam, discos e "Encerrar?" com confirmação (processos do
  sistema e o próprio app são protegidos).
- Notificações do Windows não foram trazidas: exigem pacote com identidade (MSIX) no Windows.

## Música (Spotify)

- `selecionar_sessao` passa a retornar só a sessão do Spotify; o seletor Spotify/Chrome e o volume do
  Chrome foram removidos.
- Causa da letra incoerente: a leitura pela acessibilidade só existe quando a tela de letras do Spotify
  está aberta, era lida a cada 5 s e o destaque exigia exatamente uma linha clara.
- **Letras online (LRCLIB, opcional):** busca uma vez por faixa a letra com o tempo de cada linha; a ilha
  calcula a linha atual pelo relógio interpolado (a cada 120 ms), igual ao PixelPerch. Botão "Online" no
  cartão e interruptor em Controles. Envia título/artista/álbum/duração ao lrclib.net.
- Sem letra online, a reserva segue pela tela de letras do Spotify, agora relida a cada 2 s, com
  detecção do destaque por luminância (última linha do bloco claro).
- Cartão e balão mostram a linha atual e a próxima.

## Correções

- `tempo_tela.json` não é recriado depois de "apagar todos os dados".

## Arquivos

- Novos: `pestinha/compacta/` (lembretes, busca, prateleira, notas, clipboard, wallpapers, controles,
  tempo_tela, tarefas), `pestinha/ui/compacta_bridge.py`, `pestinha/sense/letras_lrclib.py`,
  `pestinha/ui/web/compacta.js`, `compacta.css`, `marcas/`, `LICENSE-PixelPerch.txt`, `tests/test_compacta.py`.
- Alterados: `config.py`, `midia_sessao.py`, `spotify_letras.py`, `web_bridge.py`, `web_island.py`,
  `ilha.js`, `ilha.css`, `index.html`, `LICENCAS.md`, `PRIVACIDADE.md`, testes de mídia e da ilha.
