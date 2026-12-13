# Hub: aba Personas com as opções do pet da tela antiga

## O que mudou
- Nova aba **Personas** no topo do Hub, com: Personagem (seletor), Pestinha ligado, Abrir ao entrar
  no Windows, Travessuras (com memes, fotos e bilhetes, que só funcionam com Travessuras ligado),
  e Interação (cutucar, carinho e aprendizado, arrastar e arremessar, pousar em janelas).
- A tela antiga (SettingsDialog) continua existindo; ela sai em uma etapa separada.

## Detalhes técnicos
- `pestinha/ui/web_bridge.py`: as chaves novas entram em `HUB_CHAVES`. `pet` só aceita um id que
  exista em `config.list_pets`; `inicio_windows` chama `plataforma.definir_inicio_com_sistema` e não
  grava permissão. O snapshot passa `ativo`, `inicio_windows`, `pet_escolhido`, `pets`, as permissões
  de interação e `permissao_carinho` (o nome `carinho` já é o estado de carinho do pet).
- `pestinha/ui/web/hub.js`: grupo `personas`, linha com `<select>` para o personagem e itens
  dependentes de Travessuras (ficam bloqueados quando ele está desligado).
- `pestinha/ui/web/hub.css`: estilo do seletor e do item bloqueado.
- `tests/test_hub_musica.py`: dois testes novos (gravação no Hub e presença das opções no painel).
