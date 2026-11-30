# 2026-11-30 — Sincronização entre a ilha e a tela cheia

## Problema

A tela cheia (janela própria do editor) e a aba da ilha carregavam o diagrama uma vez e não
recebiam as alterações uma da outra. Uma edição feita em tela cheia não aparecia na ilha, e a próxima
gravação da ilha podia sobrescrever essa edição.

## Mudanças

- `web_bridge.py`: novo sinal `grafo_mudou(nome, origem, dados)` e novo slot `salvar_grafo(nome, origem, dados)`.
  Cada gravação de diagrama (ou da lista de apps) valida, salva e avisa todas as telas conectadas, informando
  quem salvou. `salvar` delega para `salvar_grafo` quando o nome é de diagrama. `testar_grafo` também
  passa por `salvar_grafo`, com origem `teste`.
- `ilha.js`: as gravações dos diagramas usam `salvar_grafo`. Ao receber `grafo_mudou`, repassa a
  alteração ao iframe do diagrama correspondente (`tipo: 'remoto'`).
- `moxen/grafo/grafo.js`: cada página tem uma identificação de origem própria. Ao receber uma alteração
  de outra tela, aplica o diagrama e cancela o salvamento pendente local, para não gravar dados antigos por cima.
  Mostra o aviso "Atualizado pela outra tela".
- Caches atualizados (`ilha.js?v=…i`, `grafo.js?v=…e`).

## Testes

- `tests/test_web_island.py::test_salvar_grafo_avisa_as_outras_telas_com_a_origem`: sinal emitido com
  nome e origem corretos; JSON inválido não emite; `salvar` delega corretamente.
- Suíte de `grafos`, `web_island`, `migracao` e `convivencia`: aprovada.

## Validação manual

- Tela cheia → desligar "Falas com IA local" → a ilha reflete o controle desligado e mostra o aviso.
- Caminho inverso (ilha → tela cheia): ainda não verificado na tela; usa o mesmo sinal.
