# Mídia no balão da ilha compacta

## Alterações

- O cartão de mídia continua no painel Início e agora também apresenta título e artista no balão já usado pelos comentários do Núcleo.
- Removi o interruptor legado de transcrição local que ainda restava no HTML das configurações; o reconhecimento de voz/ditado permanece separado.
- A apresentação persiste enquanto a sessão de mídia tem metadados, inclusive quando o player está pausado; isto evita ocultar a faixa caso o Windows reporte status inconsistente.
- Comentários do Núcleo, pet e Jorge mantêm prioridade temporária. Ao terminar a fila, o balão retoma a faixa mais recente; sem sessão, recolhe e volta à largura compacta.
- A cápsula usa a animação e o redimensionamento que já existem para os comentários, sem substituir o orbe, o pet ou o Jorge.
- A chave de cache da página foi atualizada para aplicar o novo CSS e JavaScript ao reiniciar.

## Arquivos

- `pestinha/ui/web/ilha.js`: atualiza o conteúdo persistente do balão com os metadados recebidos da sessão de mídia e restaura a faixa depois dos comentários.
- `pestinha/ui/web/ilha.css`: aplica um destaque discreto ao rótulo da mídia.
- `pestinha/ui/web/index.html`: atualiza as chaves de cache dos estilos e script.
- `tests/test_web_island.py`: cobre a integração da faixa com o balão e a prioridade dos comentários.
- `CHANGELOG.md`: registra a alteração em desenvolvimento.
