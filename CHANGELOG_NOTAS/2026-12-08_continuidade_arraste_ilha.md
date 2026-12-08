# Continuidade do arraste da ilha

- Corrigido o salto ao desgrudar a ilha do rodapé. O JavaScript pode enviar a região clicável do modo livre antes do callback Python de desgrudar; a compensação de posição agora usa a geometria estável da faixa do rodapé, em vez da região mutável.
- Capturado o ponteiro no início do arraste para continuar recebendo movimento e soltura enquanto a janela acompanha o cursor.
- Mantidos alinhados o recuo de 6 px, o arredondamento, a região clicável de 2 px e a faixa compacta de 280 × 40 px, agora compartilhados entre CSS, JavaScript e Python.
- Adicionado teste de regressão simulando a atualização antecipada da região e verificando que a cápsula mantém a mesma posição visível.
