# Revisão do Piloto

- Piloto não enxergava a tela: a thread dele não inicializava o COM, a leitura falhava calada e devolvia janela vazia. Com a mudança anterior, clicar e digitar também falhavam.
- O atalho de nomes em inglês aceitava qualquer executável do Windows, inclusive `logoff` (encerra a sessão). Agora é uma lista fechada.
- Sem chave de nuvem configurada o Piloto volta a usar o modelo local (perdido quando passou a preferir o GLM).
- Na cauda do áudio, o que o microfone transcreve não vira ordem do Piloto (o resumo falado podia ser reexecutado). "Para" continua valendo.
