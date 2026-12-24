# Notch da ilha — filetes côncavos nos cantos (estilo Coucou/Dynamic Island)

## O que mudou
- Encostada no topo, a pílula ganha dois quartos de disco **côncavos** colados
  fora dos cantos de cima (`.notch-filete` no `.palco`, CSS `radial-gradient`
  ancorado no canto superior). É a junção suave entre a borda da tela e a
  lateral da pílula — o mesmo efeito do notch do MacBook / Coucou.
- Raio do fillet na var `--fr` (18px) do `.palco`; posições `--nx`/`--nr`
  calculadas no `aplicarForma` do `ilha.js`, acompanhando abrir/fechar/arrastar.
- Filetes só aparecem no modo `topo` fora do repouso (`:has(.nucleo.topo:not(.repouso))`);
  `pointer-events: none` — o clique atravessa para o desktop.
- Encostada no topo: `border-radius: 0 0 r r` (cantos de cima retos); solta ou
  no rodapé: 4 cantos arredondados.

## Iteração (o que foi tentado e descartado)
- Fillet côncavo via `mask` dentro da pílula (55fa715): parecia "mordido".
- Raio convexo normal nos cantos de cima (b3971ec): sem a junção com a borda.
- Faixas pretas laterais até a borda da janela (791b2a4): barra gigante, horrível.
- `radial-gradient at bottom` do Coucou (b952418): eixo invertido — virava
  bolhas convexas penduradas; corrigido para `at top` (o arco afunila da borda
  até a lateral).

## Arquivos
- `pestinha/ui/web/index.html` — spans `.notch-filete` + bump `?v=`.
- `pestinha/ui/web/ilha.css` — estilo dos filetes + var `--fr`.
- `pestinha/ui/web/ilha.js` — `--nx`/`--nr` no `aplicarForma` + raio só embaixo no topo.

## Reversão final (pedido do usuário)
Todos os filetes/asas removidos — spans, CSS, vars `--nx`/`--nr`/`--fr`. A pílula
fica simples: colada no topo (`top: 0`) com os 4 cantos arredondados
(`border-radius: r`), acompanhando a silhueta arredondada da tela.
