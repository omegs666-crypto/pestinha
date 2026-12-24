# Jorge vira fantasma (canvas estilo Coucou)

## O que mudou
- Novo `criarFantasma()` em ilha.js: corpo de gota creme (#fcf8f2→#eae0d2) com base
  ondulada elástica, mola física (K=180, C=14), olhos escuros que seguem o cursor,
  piscadas e olhos em X no estado de erro — o protótipo Coucou adaptado ao tamanho
  pequeno (40×44 e 34×34).
- `jorgeIlha`: mesmo slot/canvas e mesma API (desenhar/acordar/visivel/humor); dormir,
  acordar e "Zzz" (agora em creme) preservados. Mapeamento de humor:
  escutando→listening (orelha inclinada + luz de gravação #ff5a6e), pensando→thinking,
  falando/conversa/respondendo→talking, erro→olhos em X + tremor, resto→idle.
- `jorgito` (cabeçalho do chat): mesmo fantasma; pensando→thinking.
- `avatarPapel` (bolhas do chat): o dourado+gravata virou mini-fantasma creme.
- CSS: acentos dourados do Jorge viraram creme (#eae0d2 / rgba(245,239,230,*)):
  #jorge-ilha.acordado, .jorgito-wrap b, jorgito-pulsa, .msg.assistente .msg-meta b,
  .ficha-tag.
- Bug latente corrigido: `acordadoAte` nunca era lido — `acordar()` não mantinha os
  olhos abertos; agora `alvo` considera `performance.now() < acordadoAte`.

## O que NÃO mudou
- O mascote/pet (Bryan): canvas próprio, intacto.

## Testes
- test_animacao_escuta: asserções migraram de braços para marcadores do fantasma
  (tilt -.12, 'listening', #ff5a6e).
- test_web_island 78 passaram (o "um só jorge que viaja" intacto), voz/escuta 61.
- index.html: ilha.js?v=2026-12-24-fantasma.
