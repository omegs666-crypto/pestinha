# 2026-12-28 — Causa raiz da morte do canal Qt↔página: trabalho pesado saiu da thread de interface

## Problema

A ilha morria (`[ilha] canal Qt↔página morto`) em rajadas — o vigia `_vigiar_canal` detectava e
recarregava, mas a **causa raiz** continuava: chamadas pesadas rodavam na thread de interface
(`taskkill` até 10 s, PowerShell de volume/brilho até 8 s, `pc.abrir` ~1,3 s, varreduras UIA até 8 s,
psutil, rede). Enquanto a UI congela, o IPC do Chromium para e o transporte do canal morre.

## O que mudou

### `pestinha/ui/web_bridge.py`

- **`ACOES_SEM_QT`**: conjunto de ferramentas que não tocam Qt — `tela_*`, consultas de rede
  (clima, cotação, notícias, pesquisa, http, tradução), `tarefa_encerrar`, `evento_criar`,
  `notas_*`, `clipboard_ler`, `prateleira_*`, `wallpaper_definir`, `abrir_app`, `fechar_app`,
  `musica` e as ações de janela. Roda direto na thread chamadora.
- **`_executar_cfg_em_thread(cfg)`**: novo executor do plano/piloto — ação sem Qt roda na
  thread; as demais voltam para a interface via `_na_ui`. `_executar_cfg_piloto` agora delega
  para ele (antes tinha uma lista menor).
- **`_acao_rapida_em_thread(cfg)`**: comandos instantâneos (`sistema.*`, `tecla`,
  `focar_janela`, `janela_monitor`, `janela_fechar`, `clique`) agora executam em worker
  `acao-rapida`; a resposta volta pela fila de eventos (`na_ui`) para `_aviso_jorge`.
  `_ultima_resposta_acao` é preenchido lá.
- **`_rodar_plano_em_thread(...)`**: `executar_plano`/`executar_plano_com_pausa` saíram de
  `_plano_recebido`/`_continuar_plano` — planos livres e aprovados rodam em worker `plano` e
  `_dizer_plano` é chamado de volta na UI via `na_ui`. O fluxo de pausa por permissão
  (`_plano_pendente`, balão de confirmação) continua igual.

### `pestinha/app.py` — `_executar_acao_automacao`

As ações pesadas dos Fluxos saíram da thread de interface (fire-and-forget, o resultado
continua sendo falado/registrado como antes):

- `abrir_app`/`fechar_app` → thread `automacao-app` (Popen/taskkill)
- `resumo_dia` → thread `resumo-dia` via novo `_resumo_dia_falado()`; a fala volta à UI
  pelo `na_ui` da ponte quando a ilha existe
- `volume`/`brilho` → threads próprias (PowerShell)

## Testes

- Novos em `tests/test_ilha_canal.py`: comandos de sistema não congelam a interface, plano
  livre roda fora da UI, continuação confirmada também, ferramenta Qt do plano volta à UI.
- `test_sistema_nucleo.py`: `que horas são` espera a resposta assíncrona; novo teste
  `test_voz_comando_instantaneo_nao_trava_a_interface`.
- `test_agente_ferramentas.py`: confirmação do plano espera o aviso assíncrono.
- `test_modo_piloto.py`: `abrir_app` cadastrado também roda em thread (Popen puro, sem Qt).
- `test_varredura_bugs.py`: o teste de thread do piloto foi reescrito — ferramenta sem Qt
  (`hora`) roda no worker; a que toca Qt (`abrir_aba`) volta à interface.
- `test_piloto_vozid.py`: espera a resposta assíncrona.

## Comportamento preservado

- Confirmação de ações sensíveis (`desligar`, `janela_fechar`) continua antes de qualquer
  execução — `confirmar_voz(True)` despacha para a thread.
- Auditoria `_registrar_auditoria` sai de dentro de `_executar_cfg_plano`, como antes.
- Falhas nas threads falam "Não consegui fazer isso." em vez de morrer em silêncio.
