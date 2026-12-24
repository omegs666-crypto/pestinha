# Chat do Jorge — painel contextual e atalhos mascote

## Alterações
- A ficha "Sessão" foi substituída por uma coluna de cartões no estilo da referência: relógio local, área de transferência e prévia de notas rápidas.
- O cartão da área de transferência lê o histórico existente; quando o histórico está desligado, informa isso sem mostrar os itens guardados. Itens iguais são agrupados, e clicar num item copia novamente.
- O cartão de notas lê as notas locais existentes e mostra até três linhas. Os botões de clipboard/notas abrem as respectivas abas compactas.
- O fundo da conversa agora combina grafite, brilho azul suave e luz âmbar, mantendo as cores/acento do Pestinha.
- Quatro atalhos de prompt agora exibem fantasmas animados coloridos. Os mascotes usam o renderer existente, seguem o cursor e pausam ao sair do chat ou ocultar a janela.
- Relógio analógico/digital acompanha a hora local. Exportar/limpar continuam no menu da conversa; status, contagem de mensagens e última atividade foram movidos para pontos mais discretos.
- Atualizados os cache-busters dos assets da compacta e do chat.

## Verificação
- Teste de UI novo cobre os três cartões, os quatro atalhos mascote e a navegação para Notas.
- Testes relevantes executados: `tests/test_web_island.py`, `tests/test_compacta.py`, `tests/test_hub_musica.py`.
