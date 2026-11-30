# 2026-11-29 — Encerramento seguro dos workers de voz

## O que mudou

- `Ponte.shutdown()` agora pede interrupção, chama `cancel()` quando o worker
  oferece esse método e aguarda a finalização do `QThread`, em vez de destruir
  o objeto após um timeout fixo de 1,5 s.
- A parada do loopback também aguarda o worker de captura encerrar.
- Os downloaders Kokoro e Parakeet guardam a resposta HTTP ativa e a fecham
  quando cancelados; tempos de leitura limitados reduzem a espera ao fechar.
- Downloads interrompidos/fracassados limpam arquivos `.part` próprios.
- O Kokoro agora limita o tar a 450 MB compactados, 1 GB extraídos e 5.000
  entradas; rejeita caminhos/tipos de arquivo inválidos e mantém o filtro
  `data` do `tarfile`.
- O modelo Kokoro é validado por tamanho e SHA-256 nos arquivos críticos
  (`model.onnx`, `voices.bin`, `tokens.txt`) antes de concluir o download.
  `pronto()` faz checagens leves de tipo/tamanho para não recalcular hashes
  durante o uso normal.
- O Parakeet rejeita respostas maiores que os tamanhos fixados e confirma
  tamanho + SHA-256 antes de promover arquivos parciais.
- Testes novos cobrem validação de hash/estrutura do Kokoro, rejeição de
  traversal/expansão excessiva, cancelamento da resposta e espera de worker
  ativo no shutdown.

## Validação local

- SHA-256 do modelo Kokoro instalado conferido com o manifesto fixado.
- Suíte completa e verificações de sintaxe executadas após a alteração.
