# Ilha grande aposentada + chat vira aba da compacta

## O que mudou
- **Ilha grande removida de cena**: `ilha_estilo` agora é sempre `"compacta"` — o snapshot (`web_bridge.py`) e o `hub_definir` normalizam o valor, e o item "Ilha compacta" saiu do Hub. `mostrarVista('home')` e `mostrarVista('chat')` roteiam para a compacta (`ilha.js`).
- **Chat dentro da compacta**: o bloco `.chat` virou o painel `cp-painel[data-aba="chat"]` dentro da seção compacto (`index.html`); a antiga `section.vista[data-vista="chat"]` foi removida. A faixa de ícones ganhou a aba Chat (14 abas no total; `ABAS` do `hub.js` inclui `chat`).
- `ilha.js`: novo helper `chatAberto()` (`vista === 'compacto' && nucleoCompacta.aba() === 'chat'`) substitui todos os `vista === 'chat'` — Jorge viaja para o slot do chat só quando a aba chat está aberta e volta ao sair dela (`abaMudou`); a vibração/onda só desenha com a aba chat ativa; `TAM.chat` define o tamanho. `ponte.vista_mudou('chat')` continua informando ao Python quando a aba chat está à frente.
- `compacta.js`: `mostrarAba` aceita `'chat'` (lista modelos + redimensiona ao abrir).
- CSS (`compacta.css`): `.chat` dentro do painel — ficha lateral escondida, grade ajustada para a largura da compacta.
- Cache-busters `?v=2026-12-25-chat` em `index.html` e `hub.html`.

## Verificação
- Ao vivo via CDP: `abrir` → `dataset.vista === 'compacto'`; aba Chat presente na faixa e painel com `#mensagens`, composer (`#entrada`), seletor de modelo e sugestões; ficha `display:none`; largura 560. Captura confirmou o layout.

## Testes
- `test_compacta.py`: contagem de abas 13 → 14.
- `test_web_island.py`: `test_um_so_jorge_que_viaja_da_ilha_para_o_chat` agora sai da aba (`mostrarAba('musica')`) em vez de `mostrarVista('home')`; `test_inicio_organiza_modulos_em_grade_e_atalhos_abrem_vistas` virou `test_inicio_abre_na_compacta_e_a_grade_antiga_ficou_aposentada` (home nunca fica ativa; abas da compacta trocam o painel).
- `test_animacao_escuta.py`: cache-buster esperado atualizado.
- Suíte: 3 falhas restantes foram corrigidas; arquivos de Hub/compacta/chat verdes.
