# Licenças e créditos da interface web da ilha

- **Núcleo** (`index.html`, `ilha.css`, `ilha.js`): identidade visual e código escritos para o
  Pestinha (orbe neural, molas, trilho de cards, estúdio de som, narrador). A ideia de uma ilha
  no topo da tela é só uma referência de ergonomia; nenhum código, layout, nome, personagem,
  ícone ou som de outros projetos (como o Coucou) é usado.
- **Moxen** (`moxen/parrilla`, `moxen/eslabon`): recursos gratuitos da Moxen
  (moxen.cl/recursos), com licença de uso que permite usar, alterar e incluir em aplicativos.
  Não podem ser redistribuídos como recurso ou modelo. O texto original de cada licença está em
  `moxen/<nome>/LICENCIA.txt`. Os textos da interface foram traduzidos para português.
- O Moxen *Grabadora* serviu só de referência de layout para a aba Som (cronômetro, onda, medidor de
  LEDs, botão central e lista de marcas). O código do gravador foi escrito do zero; nada foi copiado.
- O Moxen *Centro* (controles) foi removido: a aba Controles agora é nativa do Núcleo.
- **Ilha compacta** (`compacta.js`, `compacta.css`, `pestinha/compacta/`): funcionalidades inspiradas no
  **PixelPerch** (https://github.com/Rover1218/PixelPerch, licença MIT, © 2026 Rover1218). O código é
  próprio, em Python/JS; a lógica de letras LRC (`pestinha/sense/letras_lrclib.py`) foi adaptada de
  `src/music/lyrics.rs` do PixelPerch, com atribuição. A licença MIT completa do PixelPerch está em
  `LICENSE-PixelPerch.txt` (nesta pasta, distribuído com o app).
- **Logos de IA** (`marcas/*.svg`): Lobe Icons (MIT, © 2023 LobeHub), copiados do PixelPerch com a licença
  em `marcas/LICENSE.txt`. As marcas pertencem aos seus donos (OpenAI, Anthropic, Google etc.) e são usadas só
  para indicar o serviço que o botão abre.
- **Wallpapers:** nenhuma imagem é distribuída com o app. As fotos vêm do Picsum (Unsplash License); Wallhaven,
  Bing e seções de anime/Ghibli do PixelPerch **não** foram usados por causa de direitos de terceiros.
