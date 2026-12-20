# Melhorias gerais (UI e funções)

- Chat vazio: faixa "Experimente pedir" com seis sugestões clicáveis (ver a tela, clima, notícias,
  cotação do dólar, clipboard, notas). Some quando há mensagens (`.mensagens:not(:empty) + .chat-sugestoes`).
- `sense/comando_voz.py`: `CONSULTAS_FERRAMENTA` ganhou clima, chover, chuva, temperatura, previsão,
  cotação, dólar, euro, notícia(s) e manchetes. Antes, no chat digitado, essas perguntas iam para o
  modelo de conversa em vez das ferramentas `clima`/`cotacao`/`noticias`.
- Aba Música da compacta, sem nada tocando: botão "Abrir Spotify" (`Ponte.abrir_spotify`: abre o app
  instalado; sem ele, o player da web).
- Início: os atalhos viram grade (colunas de 230 px) em vez de lista com rolagem; subtítulo encurtado.
- Cartão do pet: barra fina sob Energia, Estímulo e Insatisfação (esta em laranja).
- Cache: ilha.css/js, compacta.css/js e hub.js em `2026-12-20-geral`.
- Testes: sugestões do chat passam pelas ferramentas; `abrir_spotify` tenta app e depois web.
