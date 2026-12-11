# Restaurar mídia sem extensão

## O que mudou

- Removidos o complemento Chrome/YouTube e o servidor HTTP local que eu havia acrescentado.
- Restaurado o fluxo anterior: a mídia é lida pela sessão do Windows (GSMTC), sem extensão de navegador.
- Mantida a transcrição local Parakeet somente quando **Legendas locais** está ligada e há mídia tocando.
- Mantidos os dados, controles e barra de progresso já existentes no cartão.

## Validação

- Testes do cartão de mídia e da normalização da sessão/timeline.
- Sintaxe JavaScript, compilação Python, Pyflakes e `git diff --check`.
