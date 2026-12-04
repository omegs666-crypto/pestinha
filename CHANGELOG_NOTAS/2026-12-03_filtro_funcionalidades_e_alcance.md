# Filtro de funcionalidades e escopo de plataforma

## Alterações

- Removidos do catálogo de Automações os gatilhos simulados de e-mail e mensagem, que não tinham fontes de eventos reais.
- O exemplo padrão de Automações agora usa o gatilho manual; os gatilhos locais funcionais (horário, intervalo, arquivo e voz) e as ações existentes foram mantidos.
- O teste de automação foi atualizado para validar o fluxo manual e garantir que gatilhos simulados não voltem ao catálogo.
- Os workflows de CI e geração de executáveis foram reduzidos ao Windows para diminuir a rotina de manutenção.
- Os backends de Linux e macOS e suas dependências foram preservados no código; ficam fora da garantia de CI e da distribuição oficial.
- O registro opcional da rotina foi preservado. A documentação continua avisando que o aplicativo grava o CSV, mas ainda não consome esse histórico.
- Privacidade foi esclarecida: downloads de modelos são feitos quando solicitados e uma URL TTS manual pode ser remota.
- O backlog foi corrigido para refletir que a memória de episódios já é persistida.
- A documentação de executáveis identifica o binário Windows versionado como legado; nenhuma cópia foi apagada.

## Preservado

- Mascote, personagens, aprendizado, memória, ilha, automações locais, chat/voz local, Obsidian e registro opcional da rotina.
- Arquivos de memória existentes; nenhuma memória, executável ou arquivo local foi apagado.
