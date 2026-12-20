# Onda de áudio lateral na ilha

## Goal
Deixar o Núcleo/orbe visível no centro da pílula enquanto a fala do microfone aparece como uma faixa fina de barras numa lateral, inspirada nas imagens enviadas.

## Design
- Preservar o orbe no eixo central e o indicador de voz acionado pelo RMS já existente.
- Remover o overlay opaco que cobre toda a pílula.
- Renderizar as barras ciano em uma faixa compacta à direita, alinhada ao centro vertical, dentro dos limites da ilha.
- Manter a reação proporcional ao nível real do microfone e reduzir a barra ao silêncio.

## Constraints
- Não adicionar dependências nem tocar no fluxo de captura.
- A onda não pode cobrir o orbe, capturar cliques ou sair da ilha.
- Continuar ignorando a saída de áudio do próprio Jorge.
