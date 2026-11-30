# 2026-11-30 — Laboratório MLP: estímulos prontos, coreografia do sinal e explicações

## Mudanças

- **Estímulos prontos (Ponto 1, 2 e 3)**: antes não havia nenhum conjunto salvo. Agora os botões carregam
  entradas e alvo de uma vez:
  - Ponto 1 · classe A: entradas x1–x3 altas; a rede deve responder y1 alto.
  - Ponto 2 · classe B: entradas x4–x6 altas; a rede deve responder y2 alto.
  - Ponto 3 · incerto: entradas no meio; as duas saídas devem ficar perto de 0,5.
  Cada um mostra uma explicação do que esperar.
- **Treinar com os 3 estímulos juntos**: opção que treina com os três pontos ao mesmo tempo. Enquanto o treino
  roda, a opção fica desligada.
- **Coreografia do sinal** (`RedeWidget`), seguindo o roteiro do prompt, com a paleta do projeto:
  - a entrada pulsa (+15% e volta) em 0,3 s;
  - feixes de luz percorrem as conexões; as mais fortes são mais rápidas;
  - cada neurônio acende e emite um anel de choque ao receber a onda;
  - a saída de maior valor fica pulsando e recebe o rótulo "◂ decisão".
  - Cores por camada: entrada ciano, oculta 1 índigo, oculta 2 verde, saída âmbar; o anel rosa é o alvo.
  - Uma entrada nova dispara a onda uma vez. Mudar só o alvo não dispara. Durante o treino, a onda repete em ciclos.
  - Nada anima com o painel fechado: o timer para ao esconder o painel e ao terminar o ciclo.
- **Explicações**: dicas nos sliders, nos botões e no gráfico; rótulo da legenda com o fluxo do sinal; e a
  linha **limites** no fim do painel (entradas e alvos de 0 a 1, 500 épocas por clique, até 5000 épocas
  guardadas, curva mostra as últimas 600).
- Painel com tamanho padrão maior (480×760) para caber os novos controles.

## Testes

- `tests/test_lab_mlp.py`: 18 casos, incluindo estímulos dentro dos limites, sliders com faixa 0–100,
  aplicação de estímulo, disparo e término da onda, treino contínuo, pintura da coreografia e treino com os três pontos.

## Revisão visual (segunda rodada)

- O desenho anterior (cartão de fundo, cabos verde/vermelho, nós chapados) foi refeito no estilo de rede
  neural animada: fundo preto, fibras curvas coloridas pela camada de origem com brilho proporcional ao peso,
  pontos brancos percorrendo as fibras fortes e neurônios como discos luminosos.
- A topologia continua sendo a real 6→4→4→2; a referência tem mais camadas e conexões, então o layout não é cópia exata.
- Testes: `tests/test_lab_mlp.py` continua com 18 aprovados.

## Entradas e saídas com significado (terceira rodada)

- Entradas (medidas do pet): energia (x1), estimulação (x2), contato (x3), atividade (x4),
  insatisfação (x5) e hora do dia (x6). Cada uma tem escala e descrição no passe do mouse.
- Saídas: ficar contente (y1) e pedir atenção (y2), com descrição e a saída vencedora marcada com ★.
- Estímulos reescritos com esses nomes: Ponto 1 (contente), Ponto 2 (carente), Ponto 3 (indeciso).
- Layout: nomes das entradas alinhados à esquerda, saídas em duas linhas (nome e valor/alvo).
- Testes: `tests/test_lab_mlp.py` com 18 aprovados.
