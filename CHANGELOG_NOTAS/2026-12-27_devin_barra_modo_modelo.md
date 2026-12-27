# 2026-12-27 — Barra Devin no chat: modo/modelo ao vivo + "Continuar no Devin"

## O que mudou

Com o provedor **"Agente · Devin (este PC)"** ativo no chat, aparece uma barra
`#devin-bar` acima do campo de texto com os mesmos controles do painel Devin:

- **Modo** — Code / Smart / Ask / Plan / Bypass Permissions (`session/set_mode`);
- **Modelo** — lista real que a sessão ACP anuncia (`session/set_config_option`:
  SWE-2 High, SWE-2.1, Claude Opus/Fable, GPT-6…, com flag de suporte a imagem);
- **Continuar no Devin** — menu com duas opções:
  - *Terminal*: abre janela nova rodando `devin -r <sessão>` na pasta da sessão —
    a mesma conversa continua lá com o histórico inteiro;
  - *Devin Desktop*: abre o app — a sessão aparece na lista (verificado: `devin ls`
    lista as sessões ACP por diretório).

A sessão nasce com `cwd` = pasta do projeto (configurável em `perms["devin_cwd"]`),
então fica "amarrada" ao diretório certo desde o início.

## Arquivos

- **`pestinha/mind/devin.py`** — guarda `configOptions` da sessão (session/new +
  `config_option_update` + result do `set_config_option`); `definir_opcao()`
  (modo via `session/set_mode`, demais via `session/set_config_option`);
  `abrir_no_devin()` (console novo `devin -r`) e `abrir_ide()` (Devin.exe);
  `sessao_id`; callback `ao_config` com snapshot; guarda `_inicializado`.
- **`pestinha/ui/web_bridge.py`** — sinal `devin_cfg` (JSON ao JS);
  slots `devin_config(chave, valor)`, `devin_estado()` e `devin_transferir(alvo)`;
  cwd da sessão = `devin_cwd` das perms ou cwd do app.
- **`pestinha/ui/web/index.html`** — `#devin-bar` com três `.escolha`
  (modo, modelo, transferir); bump `?v=2026-12-27-devin2`.
- **`pestinha/ui/web/ilha.css`** — `.devin-bar` (lista abre para cima).
- **`pestinha/ui/web/ilha.js`** — `pintarDevin()` + `ligarDevinEscolha()`;
  barra só aparece com provedor devin; `devin_cfg` repinta; `devin_estado()`
  ao trocar de provedor.
- **`tests/test_devin.py`** — fake ACP anuncia configOptions e responde
  `set_mode`/`set_config_option`; testes de troca ao vivo e dos slots da ponte.

## Verificação real

Contra o `devin.exe` real: prompt streamou "TROCA OK" → `definir_opcao` trocou
modo para `plan` e modelo para `gpt-6-astra-medium` ao vivo na mesma sessão
(`midnight-panama`), confirmado por `config_option_update`/`current_mode_update`.
`devin ls` lista as sessões ACP por diretório.

## Notas

- Erro de fechamento suprimido: trocar config enquanto o app morre não mostra
  "processo do Devin morreu" espúrio.
