# Chat na compacta — reparo do menu ⋮ e visual largo com ficha lateral

## Reparo estrutural (causa do "menu bugado" e da faixa preta)
- `index.html`: a refatoração anterior deixou as vistas `som`, `painel`, `grade`, `fluxos` e `cerebro` **dentro** do `<details class="menu-chat">` (bloco inserido cortou o `bloco-provedor` no meio). Ao abrir o menu ⋮, ele renderizava telas inteiras — era a "lista esticada com canvas bugado". As 5 vistas voltaram a ser irmãs da seção compacta; o `bloco-provedor` fecha com `</section>` corretamente.
- Segundo defeito da mesma refatoração: o `cp-painel[data-aba="chat"]` ficou **fora** da `section.vista[data-vista="compacto"]` (filho direto de `.corpo`, com um `</section>` órfão em seguida). Resultado: o painel media ~305px de conteúdo dentro de uma área de 442px — a faixa preta embaixo. O bloco foi movido para dentro da seção; agora o painel cresce com `flex:1` (404px) e `.mensagens` absorve o resto da altura.

## Visual novo (estilo Devin/Coucou)
- `TAM.chat`: 560×420 → **800×500** — a aba cresce para os lados em vez de só para baixo.
- **Ficha lateral restaurada** (`.chat-ficha` volta a aparecer na compacta como a barra "Painel de Foco" da referência): avatar, nome + status, contexto da sessão, modelo, voz, nº de mensagens, atividade e ações (Exportar/Limpar). Todo o JS da ficha já existia — foi só layout (`compacta.css`, `.chat` vira linha, ficha 230px).
- **Botão de enviar** `#enviar` no composer (seta ↑ com fundo de acento, como a referência); ligado a `enviarPelaCaixa()`. Enter continua enviando.
- **Chip de status**: `#chat-modelo` ganha o ponto verde pulsante ("● sem modelo") em vez de texto solto.
- **Sugestões em linha única**: `.chat-sugestoes` deixa de quebrar em duas linhas — vira uma trilha horizontal com rolagem.
- **Menu ⋮ fechado**: `.menu-chat-itens` limitado a 262×300 com rolagem própria — nunca mais estica o painel.
- Cache-busters `?v=2026-12-25-chat3` (compacta.css, ilha.js).

## Verificação
- CDP ao vivo: 800×500, ficha `flex`/230px, conversa ~532px, menu com 10 itens e zero `.vista` dentro, dropdown 262×300 com rolagem. Capturas do chat e do menu aberto conferidas.

## Testes
- `test_entrada_do_chat_sem_botao_enviar_e_cabecalho_em_menu` → `..._com_botao_enviar_...` (agora espera `#enviar`).
- `test_chat_mora_na_compacta`: largura esperada 560 → 800.
