# Regras para o Devin neste projeto

## Estrutura — onde cada coisa mora
- Ao mexer numa funcionalidade, trabalhe SÓ no diretório dela. Não crie arquivos soltos
  na raiz de `pestinha/` nem novos pacotes sem necessidade — cada domínio já tem sua casa.
- Antes de criar um módulo novo, verifique se ele não pertence a um diretório existente.

| Diretório | O que mora aqui |
|---|---|
| `pestinha/app.py`, `config.py`, `paths.py`, `store.py` | Núcleo do app, permissões (`perms`), ciclo de vida |
| `pestinha/ui/` | Pontes Qt↔web (`web_bridge`, `compacta_bridge`, `web_island`, `dock`), janela e monitor |
| `pestinha/ui/web/` | Front-end da ilha/Hub/chat/dock (`index.html`, `ilha.js`, `hub.js`, `compacta.css`) |
| `pestinha/sense/` | Sentidos: voz (`ouvir`, `falar`, `comando_voz`, `intencao`), tela, WhatsApp, Spotify |
| `pestinha/mind/` | Modelos: `glm` (Z.ai), `nuvem` (OpenRouter), `ollama_local`, narrador, voz |
| `pestinha/automacao/` | Ações do Núcleo: `sistema` (PC), `pc`, `apps`, `catalogo`, `ferramentas_agente`, APIs |
| `pestinha/compacta/` | Dados das abas: `controles`, `lembretes`, `tempo_tela`, `notas`, `tarefas`, `clipboard` |
| `pestinha/grafos/` | Motor dos Fluxos (gatilho→condição→ação) e persona |
| `pestinha/core/` | Cérebro do pet: `nervous_system`, `emotion`, `homeostasis`, física |
| `pestinha/body/` | Corpo e comportamento do pet: `pet`, `behavior`, `brincadeira`, `bolinha` |
| `pestinha/world/` | Mundo: objetos arrastáveis, cartazes, fogos, travessuras |
| `pestinha/plataforma/` | Abstrações Windows/Linux/macOS |
| `pestinha/controle/` | Interação e sessão |
| `pets/` | Personagens (`bryan`, `jorge`): sprites e `pets/*.json` |
| `tests/` | `test_*.py` — rodar com `py -3 -m pytest tests/ -q` |
| `CHANGELOG_NOTAS/` | Um `.md` por mudança (obrigatório, regra do usuário) |
| `docs/` | Documentos e auditorias |
| `ferramentas/`, `instalador/`, `executáveis/` | Empacotamento — quase nunca se mexe aqui |

## Git
- Nunca faça `git push` (para `main` ou qualquer outra branch) sem o usuário pedir explicitamente naquela mensagem.
- Commits locais podem ser feitos normalmente. Ao terminar um trabalho, diga que o commit está local e pergunte se deve subir.
- Não inclua o arquivo não rastreado `NUL` em commits.

## Design System — listas e seletores
- Listas/seletores na UI web (Hub, ilha, chat) usam o componente `.escolha`: botão `.escolha-botao` +
  `<ul class="escolha-lista">` com itens `<li>`. Em hub.js há o helper `escolhaMenu({itens, valor,
  aoEscolher, rotulo})` — use-o para qualquer lista nova.
- Nunca usar `<select>` nativo: o menu que ele abre é do Windows e não aceita o tema do app.

## Reiniciar o app
- Encerre `python.exe` **e** `pythonw.exe` cujo comando contenha `main.py`. O app tem trava de instância única:
  se a antiga ficar viva, a nova não assume e a versão velha continua na tela.
- Depois de subir, confirme que o PID em `%TEMP%\pestinha-*.lock` é o do processo novo.
