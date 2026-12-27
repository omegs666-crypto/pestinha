# Piloto: sem travar a interface, sem silêncio e com nomes em inglês

- Leitura e clique de tela do Piloto rodavam na thread da interface; um FindAll travou a UI por 8 s e matou a ligação com a ilha. Agora tela_* e a busca de programas no PC rodam na thread do piloto.
- Passo inválido do modelo aparece no chat ("o modelo não devolveu um passo válido") e o fim do Piloto é falado, em vez de terminar em silêncio.
- "notepad"/"calc" e cia.: quando o catálogo pt-BR não acha, o abrir cai no executável do Windows (PATH, pastas do sistema) antes de desistir.
