# Legendas locais e fundo imersivo da mídia

## O que mudou

- Adicionada a configuração persistente `Legendas locais`, desligada por padrão e disponível no painel Controles e nas permissões da ilha.
- Quando ativada, a ilha transcreve localmente a saída de áudio enquanto uma sessão de mídia do Windows está tocando. Usa o Parakeet já disponível para a entrada de voz; se o modelo estiver ausente, o cartão oferece o download manual (~670 MB).
- O áudio é processado em memória e não é salvo em arquivo nem enviado para serviços externos. A transcrição pode errar, especialmente em músicas e letras cantadas.
- O cartão de mídia mostra a transcrição recente e informa quando está aguardando reprodução, precisa do modelo ou não consegue capturar o áudio.
- As cores da capa são amostradas localmente para criar um gradiente discreto no fundo do cartão, sem substituir a base grafite nem reduzir o contraste.
- A captura de legendas compartilha o loopback do visualizador; desligar uma função não interrompe a outra.

## Validação

- Testes da ilha, incluindo preferência persistente, estados de disponibilidade e redução de amostras de 48 kHz para 16 kHz.
- Verificação do DOM/CSS do cartão, sintaxe JavaScript e compilação Python.
