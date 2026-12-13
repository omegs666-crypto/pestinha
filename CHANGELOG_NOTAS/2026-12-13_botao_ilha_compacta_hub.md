# Hub: ativar "Ilha compacta" troca a vista na hora

## Problema
- Com o Hub aberto, ligar "Ilha compacta" salvava a preferência, mas a ilha continuava no Hub.
- O Hub mudava o estilo só no estado dele. A ilha só trocava de vista quando o Python devolvia
  um estado com o estilo diferente; como o Hub já tinha gravado o valor novo, a comparação não
  detectava nada e a troca nunca acontecia.

## Mudanças
- `pestinha/ui/web/ilha.js`: o gancho do Hub ganha `definirEstilo(valor)`, que atualiza o estilo da
  ilha, reaplica a aparência e troca a vista na hora (compacta, ou Início na Clássica).
- `pestinha/ui/web/hub.js`: ao alternar "Ilha compacta", chama `definirEstilo` além de salvar a
  preferência no Python.
- `pestinha/ui/web/index.html`: nova versão de `hub.js` e `ilha.js` para evitar cache.
- `tests/test_hub_musica.py`: teste que alterna compacta e volta para Clássica sem eco do Python.
