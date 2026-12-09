# Integração de mídia com Spotify

## Análise e comportamento

- O Windows expõe Spotify como `SpotifyAB.SpotifyMusic_...!Spotify`. O cartão agora normaliza esse ID para `Spotify`.
- O gerenciador pode manter uma sessão de Chrome como atual mesmo com Spotify aberto. A seleção passa a preferir Spotify se ele estiver tocando; se nenhum player estiver tocando, prefere a sessão Spotify disponível. Uma sessão não Spotify que esteja tocando continua tendo prioridade sobre Spotify pausado.
- Play/pausa, próxima faixa e faixa anterior usam comandos GSMTC direcionados à sessão selecionada, evitando depender do player global do Windows. Se a sessão não oferecer o comando, o código mantém fallback pelas teclas globais; volume continua global e busca usa a sessão selecionada.
- A sessão atual observada durante a análise era Spotify (`勇者`, YOASOBI), mas pausada; Chrome também estava pausado. Nesse estado, não há áudio para transcrever. Ao tocar Spotify, **Legendas locais** inicia o Parakeet se estiver ativada.
- Spotify não fornece letras pela sessão GSMTC. Parakeet oferece transcrição aproximada do áudio de saída geral do Windows; sons simultâneos podem se misturar. Nenhuma API ou extensão do Spotify foi adicionada.

## Validação

- Testes da seleção de sessões, normalização do rótulo Spotify e ativação local somente durante reprodução.
- Sintaxe JavaScript/Python, Pyflakes e `git diff --check`.
