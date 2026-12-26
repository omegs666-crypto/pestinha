# Comandos instantâneos de sistema, ferramentas de PC e resumo do dia

Pacote inspirado no OpenUltron: comandos de PC que respondem na hora (sem modelo,
sem nó no Fluxos), ferramentas de sistema para o agente e um "resumo do dia" falado.

## Novo módulo

- `pestinha/automacao/sistema.py`: `hora_agora`, `volume` (subir/descer/definir/mudo/
  desmudo/ver, reusa `compacta.controles`), `brilho`, `bloquear` (LockWorkStation),
  `energia` (shutdown /s|/r /t 30 + /a para cancelar), `status_pc` (psutil: CPU,
  memória, disco, bateria) e `resumo_dia` (saudação + hora + lembretes de hoje +
  tempo de tela + clima opcional + manchetes G1). Dependências injetáveis (`_ler`,
  `_ajustar`, `_rodar`, `_clima`, `_noticias`) para testes sem efeito colateral.

## Comandos de voz instantâneos (`sense/comando_voz.py`)

- `acao_para()` reconhece: "que horas são"/"que dia é hoje" → `hora`;
  "resumo do dia" → `resumo_dia`; "status do pc"/"como tá o pc" → `status_pc`;
  "aumenta o volume"/"volume 42"/"tira o som"/"desmuta" → `volume`;
  "brilho 80"/"aumenta o brilho" → `brilho`; "trava o pc" → `bloquear`;
  "desliga/reinicia o pc" → `energia` (sensível, pede confirmação);
  "cancela o desligamento" → `energia cancelar`.
- `pergunta_acao()`: pergunta de confirmação por ação (energia/bloquear/app).
- `PERGUNTA_ACOES` = hora/resumo_dia/status_pc: ações que respondem perguntas.

## Fluxo de voz (`ui/web_bridge.py`)

- `_executar_comando_voz`: `acao_para` avaliado cedo; `PERGUNTA_ACOES` furam a fila
  antes de `eh_pergunta` (antes iam ao modelo). Perguntas normais ("que música é
  essa?") continuam indo ao modelo — preservado por teste.
- `_agir_voz`: ações de `sistema.ACOES` vão direto ao executor — não criam nó no
  Fluxos e funcionam mesmo com o diagrama desligado.
- `_sistema_agente`: despacha para `sistema.*`; `resumo_dia` usa `clima_cidade`
  (perm opcional) como cidade do clima.

## Agente e catálogo

- `MAPA_ACOES` (+7): `hora_agora`, `resumo_dia`, `pc_status`, `volume_ajustar`,
  `brilho_ajustar` (livres), `pc_bloquear` (pergunta_uma_vez), `pc_energia` (sempre).
- `intencao.py`: novas ações em `ACOES_PERMITIDAS`, validação em
  `interpretar_resposta` e no prompt do modelo; `funcoes.py` descreve cada uma.
- `catalogo.py`: `resumo_dia`, `volume`, `brilho` e `bloquear` viram ações de
  Fluxos — dá para agendar "08:00 → resumo do dia" pelo gatilho de horário.
- `app.py`: `_executar_acao_automacao` executa as novas ações do diagrama
  (resumo do dia fala no balão, com voz se "Falar em voz alta" estiver ligado).

## Segurança

- `energia` valida o comando e sempre confirma por voz; shutdown tem 30s de
  margem com `shutdown /a` de cancelamento; `pc_energia` é nível "sempre" no agente.
- `bloquear` trava na hora pela voz; no agente pede uma vez.

## Testes

- `tests/test_sistema_nucleo.py` (20 testes): padrões de voz, validação do modelo,
  funções puras com dublês, executor e e2e de voz.
- `test_jorge_voz.py`: asserção atualizada para o filtro novo de interruptores do Hub.
