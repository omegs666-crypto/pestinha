# Cartão de música da ilha (etapa B do novo layout)

Referência: o Coucou lê a sessão de mídia do Windows (GSMTC) em `windows/src-tauri/src/spotify.rs`. Aqui a mesma API é acessada pelo pywinrt.

- `pestinha/sense/midia_sessao.py` (novo): `ler_midia()` lê título, artista, álbum, status, app de origem e a capa (limitada a 2 MB, em data URL). `montar()` e `capa_data_url()` são funções puras, testadas sem Windows. `LeitorMidia` roda a leitura em `QThread`.
- `pestinha/ui/web_bridge.py`: consulta a cada 3 s; só emite o sinal `midia` quando o conteúdo muda; o slot `midia_comando` aceita apenas as teclas de `automacao/midia.py`.
- `pestinha/ui/web/index.html` e `ilha.js`: cartão `#midia` no trilho, escondido sem sessão. Os controles reaproveitam as teclas de mídia já existentes.
- `pestinha/ui/web/ilha.css`: cartão grafite com capa 56 px e controles circulares.
- `requirements.txt`: pacotes WinRT pinados em 3.2.1, somente `sys_platform == "win32"`.

Limites conhecidos:
- Fora do Windows, ou sem o pywinrt, o cartão fica oculto.
- A leitura acontece a cada 3 s enquanto a ponte estiver ativa (o custo é pequeno, mas não é zero).
- Não há visualização renderizada da ilha nesta sessão: a validação visual ficou pendente.
