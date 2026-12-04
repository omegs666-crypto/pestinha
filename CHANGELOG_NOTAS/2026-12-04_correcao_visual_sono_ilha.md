# Correção visual do sono na ilha

- A ponte da ilha deixava de enviar “Dormindo” quando a energia passava do limite de recuperação, mesmo no modo ilha solo.
- A ilha agora trata a residência do persona como a fonte de verdade para o rótulo e a expressão “Dormindo”; ao sair, volta a mostrar a emoção normal.
- O teste da ponte cobre energia cheia, persona dentro da ilha e saída da ilha.
- O workflow oficial agora inclui os arquivos HTML/CSS/JS da ilha; antes, o pacote PyInstaller podia conter a ponte Python mas não a interface WebEngine carregada por caminho.
- O executável legado não foi substituído; ele antecede essa correção e precisa de uma compilação atual para incluí-la.
