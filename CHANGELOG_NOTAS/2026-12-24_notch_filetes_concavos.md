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

## Forma final (diagrama do usuário)
Ombros côncavos R26 implementados como `.palco::before/::after` (zero elementos
no HTML — `.nucleo` tem `overflow:hidden` e cortaria pseudo-elementos seus).
Cada ombro = quadrado 26×26 colado fora do canto de cima com quarto de disco
transparente no canto externo inferior (`radial-gradient at bottom`, transparente
DENTRO do círculo) — sobra o fillet côncavo descendo da borda até a lateral.
Vars `--nx`/`--nr` (laterais da pílula) atualizadas no `aplicarForma`; visíveis
só em `topo` fora de repouso. Topo da pílula volta a ter cantos retos
(`0 0 r r`) — a junção é feita pelo ombro.

## Integração final (pedido: "integrada à ilha, não externo")
Ombros viraram `.nucleo::before/::after` ancorados em `left/right: -fillet` do
próprio núcleo — seguem largura/modo/arrasto sem nenhuma var de JS. Para eles
pintarem fora da caixa, o `overflow:hidden` saiu do `.nucleo` e foi para um
wrapper `.recorte` (absolute inset 0, border-radius inherit) que envolve todos
os filhos — o corte interno fica idêntico. Visíveis sempre que `.nucleo.topo`
(inclusive repouso — a silhueta de notch é persistente).

## Ombros persistentes + rodapé
- Causa de "aparece por frames": `definir_regiao` recorta a janela em pílula±2px;
  os ombros (fora da pílula) eram cortados. `informarRegiao` agora soma `--fillet`
  de cada lado em topo/rodapé.
- Rodapé espelhado: `.nucleo.rodape` colada em `bottom:0`, cantos de baixo retos,
  ombros ancorados embaixo (gradiente espelhado), contorno da aura recortado.
