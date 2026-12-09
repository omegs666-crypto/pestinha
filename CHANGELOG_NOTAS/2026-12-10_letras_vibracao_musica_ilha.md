# Letras e vibração no modo Música da ilha

## Alterações

- O balão compacto mostra o título/artista e a linha atual que o Spotify disponibiliza pela UI Automation.
- Se o Spotify não fornecer uma linha disponível, o balão indica que as letras estão indisponíveis ou aguardando; não usa Parakeet nem transcreve áudio.
- Durante a reprodução, a ponte liga a captura loopback de níveis para a animação visual. Só níveis são emitidos para a UI; o áudio não é salvo ou transcrito. A captura compartilha o monitor já existente e para quando a mídia pausa, exceto se o Monitor continuar usando-a.
- Barras curtas junto à letra seguem as bandas/RMS do áudio, como o visualizador da fala do modelo.
- O pet e Jorge ficam ocultos na ilha enquanto a mídia toca e reaparecem ao pausar. Jorge continua disponível no cabeçalho do chat.
- Aumentada a área do balão durante reprodução para acomodar título e letra; orbe e comportamento de comentários permanecem.
- Atualizadas as chaves de cache da interface.

## Arquivos

- `pestinha/ui/web/index.html`: inclui o espaço para a linha da letra e as barras do visualizador.
- `pestinha/ui/web/ilha.js`: atualiza a letra do Spotify e dirige a animação pelos níveis recebidos.
- `pestinha/ui/web/ilha.css`: acomoda a faixa no balão, oculta os mascotes somente durante reprodução e anima as barras.
- `pestinha/ui/web_bridge.py`: mantém loopback de níveis enquanto houver mídia tocando, sem transcrição.
- `tests/test_web_island.py`: cobre o conteúdo do balão, visibilidade dos mascotes e ciclo de vida da captura.
- `CHANGELOG.md`: registra a melhoria.
