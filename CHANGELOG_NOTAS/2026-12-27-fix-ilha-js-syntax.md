# Correção: ilha travada no meio da tela (ilha.js quebrado)

## Sintoma
Após reiniciar, a ilha abria bugada no meio da tela e não respondia.

## Causa
Erro de sintaxe em `pestinha/ui/web/ilha.js` — a inserção dos connects
`devin_cfg`/`devin_ferramenta` ficou no meio do callback de `ponte.mensagem`,
deixando as linhas `historico.push(...)`/`historico.slice(...)` órfãs e um
`});` a mais. O script inteiro morria no parse → página sem nenhum handler.

## Correção
- `ilha.js`: `historico.push/slice` devolvidos para dentro do callback de
  `ponte.mensagem`; connects do Devin movidos para depois do fechamento.
- `index.html`: `?v=` bump para `devin4` (força recarga).

## Verificação
- `node --check ilha.js` → OK.
