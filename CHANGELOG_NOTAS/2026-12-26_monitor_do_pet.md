# Monitor neural: todo o conteúdo, fluido no pico e com botão de fechar

- Lag nos picos (muitos sinais juntos): o quadro ia a 118 ms no processador. Agora o desenho vai para a
  placa de vídeo (OpenGL), as fibras paradas e o fundo ficam guardados, os pontos são carimbados prontos
  e a cauda de cada sinal é um desenho só. No pior caso: cerca de 18 ms por quadro, 30 quadros por segundo.
- Mantidos a rede com todas as animações, as entradas e habituação, os motores, o corpo e o estado.
  A primeira versão desta mudança tinha trocado essas tabelas por um resumo; foi desfeita.
- Novo: botão "Fechar" no próprio painel, rosto do pet ao lado do estado, nomes das entradas inteiros
  e valores de energia, estímulo, carência, protesto e última cutucada visíveis.
- Hub, aba do pet: botões grandes "Mostrar a rede neural do meu pet" e "Sair da ilha".
