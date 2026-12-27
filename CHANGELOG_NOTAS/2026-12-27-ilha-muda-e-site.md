# Ilha muda depois de comando de voz, e "site" abrindo o site do Node.js

- A ligação entre o app e a ilha morreu (chat, modelo e modo do Devin sumiam) e recarregar não recuperava.
  Se a primeira recarga falhar, a ilha agora cria página e ligação novas (`ui/web_island.py`).
  A causa de a ligação morrer continua sem explicação.
- Abrir programa só casa a partir do começo de uma palavra: "site" não abre mais "Node.js website".
