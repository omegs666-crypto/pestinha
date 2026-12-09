# Margem de segurança no arraste horizontal

- A largura compacta foi restaurada de 264 px para 280 px; o tamanho dos ícones e da cápsula não é reduzido.
- Durante o arraste, a posição da janela conserva 8 px entre a região visível e as bordas horizontais da tela, evitando o recorte da ponta esquerda.
- A margem adicional é aplicada somente ao movimento, sem alterar o posicionamento inicial nem o encaixe.
- Adicionados testes para o limite horizontal e para a chamada do arraste.
