# Modo Piloto + Voice ID

Os dois itens grandes do backlog do Ultron, adaptados à arquitetura do Pestinha.

## Modo Piloto (`automacao/piloto.py`)

Laço autônomo numa thread: observa a janela ativa (UIA) → o modelo escolhe UM passo
em JSON → executa → repete até o modelo declarar `{"fim"}`/`{"parar"}`, o limite de
14 passos, Esc Esc ou "para o piloto".

- **Entradas**: voz ("piloto, abre o chrome e pesquisa gatos"), ferramenta do agente
  `piloto` (sempre confirma — entra no fluxo normal de planos e canais) e mensagens
  remotas ("piloto: ..." no Telegram/WhatsApp).
- **Segurança no laço**: só saem ferramentas `livre`/`pergunta_uma_vez` + as três de
  toque na tela (`tela_clicar`, `tela_digitar`, `tela_apontar` — sem elas o piloto não
  trabalha). `pc_energia`, `fechar_app`, `tarefa_encerrar`, `telegram_enviar`,
  `http_pedir` etc. são negadas dentro do laço.
- **Feedback**: cada passo vira bolha `piloto › ferramenta → resultado` no chat; o
  resumo final também — canais remotos recebem o que sair na janela de 2 min.
- `parar_agente` (Esc Esc) e o shutdown também encerram o piloto.
- Perm nova `piloto` (desligada por padrão) + toggle no Hub (grupo Outras) +
  `piloto_ativo` no snapshot. `_chamar_llm`: chamada síncrona ao provedor (glm /
  openrouter / ollama, com `format: json` no local).

## Voice ID (`sense/vozid.py`)

Voiceprint por MFCC em numpy puro (26 filtros mel → 13 coeficientes, média+desvio
por quadro), salvo como centroide em `memory/vozid.json`. Cosseno ≥ 0.80 libera.

- **Enrollment por voz**: "aprende minha voz" → as próximas 3 falas quaisquer viram
  amostras; ao fim a perm `vozid` liga sozinha. "Esquece minha voz" apaga e desliga.
- **Gate**: `_vozid_porta()` roda antes de `_voz_para_automacao` e `_ouvir_fala`;
  voz estranha é descartada com aviso rate-limited (1x/min) e log. Fala curta demais
  para medir não bloqueia (fail-open).
- `Ouvinte` e `EscutaContinua` ganharam o sinal `amostras` (emitido antes do texto);
  o caminho ChatVoice (botão físico) não tem amostras e não é barrado.
- Não é biometria — é um filtro de ambiente para o "Ok Núcleo" de estranhos.

## Testes

`tests/test_piloto_vozid.py`: 18 testes — MFCC, parse dos formatos de passo, laço
e2e com dublês, bloqueio de ações "sempre" no piloto, padrões de voz, e ponte real
(perm, thread, gate de voz). `test_jorge_voz.py`: dublê da escuta ganhou `amostras`.
