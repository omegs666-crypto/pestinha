# Botão da ilha compacta

## Causa

No Hub, o interruptor especial `ilha_estilo` calculava o valor novo com a polaridade invertida: quando estava desligado, enviava `classica` de novo. As outras opções booleanas usavam a inversão correta, por isso o defeito ficava isolado no estilo da ilha.

## Alterações

- Corrigida a polaridade: desligado → `compacta`; ligado → `classica`.
- Ao mudar o estilo dentro do Hub, a interface agora abre a vista correspondente: abas da ilha compacta ao ativar ou Início clássico ao desativar.
- Atualizada a versão dos scripts carregados pelo WebEngine para evitar reutilizar JavaScript em cache.

## Validação

- Teste de integração parte do estilo clássico, aciona o interruptor do Hub, confirma a preferência persistida e verifica que a ilha muda para `compacto` com largura inferior a 480 px.
- Suíte do Hub e teste de abertura da ilha compacta: 10 testes passaram; `node --check`, compilação Python e `git diff --check` passaram.
