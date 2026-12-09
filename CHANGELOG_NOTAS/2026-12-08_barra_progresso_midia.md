# Barra de progresso do player de mídia

## O que mudou

- A sessão de mídia do Windows agora informa posição, duração e se o player declara suporte à busca.
- O cartão mostra o tempo decorrido e total com uma barra que avança suavemente entre as leituras do backend.
- O marcador da barra é arrastável; ao soltar, a busca é enviada em segundo plano para não bloquear a interface.
- Se não houver duração, a barra fica oculta. Se o player não oferecer ou rejeitar a busca, a posição continua visível e o controle fica desativado com indicação de estado.
- O movimento é limitado aos intervalos de busca reportados pela sessão e rejeita valores inválidos.

## Validação

- Testes de cálculo da duração/posição, conversão para ticks do WinRT e limites de busca.
- Testes da ilha e verificações de sintaxe JavaScript, compilação Python e Pyflakes.
- A busca real depende do suporte do player e deve ser confirmada com uma sessão de mídia no Windows.
