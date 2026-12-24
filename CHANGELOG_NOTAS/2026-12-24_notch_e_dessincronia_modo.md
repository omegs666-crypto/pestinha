# Notch do MacBook + dessincronia de modo da ilha

## Visual: encostada no topo vira notch
- `.nucleo.topo { top: 0 }` — a cápsula cola na borda da tela (antes ficava 6 px abaixo).
- `aplicarForma` escreve `border-radius: 0 0 r r` quando topo — arredondado só embaixo,
  como o notch do MacBook; livre/rodapé mantém os 4 cantos. Transição de raio .25s.
- `informarRegiao`: em topo a região clicável encosta em y=0 (antes ficava 4 px de faixa
  morta entre a borda e a cápsula — o notch agora responde até a borda).

## Bug: "fica no meio do monitor, só move para os lados / consta aberto estando fechado"
Causa: modo dessincronizado entre a página e o Python — a página já se acha livre enquanto
`WebIlha.modo` segura topo/rodapé (ou o contrário). O arraste então só tinha um eixo e a
máscara de clique cobria área maior que o visual ("aberta por dentro").

Correções de defesa (web_island.py):
- `mover_por`: a página só manda dy real quando já está livre → dy!=0 com modo
  topo/rodapé = dessincronia; o Python desgruda junto (e reemite o modo).
- `ao_soltar`: reemite `definir_modo(self.modo)` sempre — todo fim de arraste
  ressincroniza a página, mesmo quando nada encaixou.
- `desgrudar` já-livre: reemite "livre" em vez de retornar em silêncio.

## Testes
- test_pilula_comeca_no_topo_e_desgruda_e_encaixa: mover_por(0,300) agora desgruda
  (era "não faz nada" — o dy zerado escondia a dessincronia).
- Novo test_ao_soltar_reemite_modo_e_desgrudar_livre_idempotente.
- 82 testes verdes (test_web_island + test_animacao_escuta). index.html v=2026-12-24-notch.
