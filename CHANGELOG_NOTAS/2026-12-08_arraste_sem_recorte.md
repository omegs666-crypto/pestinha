# Cápsula inteira ao iniciar o arraste

- A animação de desgrude agora usa escala máxima de 1.0 e easing sem overshoot.
- O pico anterior de 1.03 expandia a cápsula cerca de 4 px além da região clicável, cuja folga é de 2 px, recortando a ponta esquerda durante a transição inicial.
- A largura compacta permanece em 280 px; o limite de movimento e os tamanhos dos ícones não foram alterados.
- Adicionado teste WebEngine que verifica escalas e easing dos keyframes de desgrude.
