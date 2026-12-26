# Ilha presa em "ouvindo" — canal Qt↔página morto (27/12)

Bug em produção: depois de "Ok Núcleo, abra o Spotify para mim" a ilha ficou eternamente
no modo escuta. Diagnóstico na instância viva: o Python seguia emitindo os sinais, mas o
transporte WebChannel do QtWebEngine parou de entregar — `onmessage` nunca disparava, nem
re-registrar o canal resolvia; só `view.reload()` recuperava (testado ao vivo). O suspeito
do gatilho: o comando `abrir_app` rodava `Get-StartApps` (PowerShell) na thread de
interface, congelando-a ~1,3 s.

## Correções

- **Ação de PC fora da thread de interface** (`web_bridge.py`): `abrir_app`/`fechar_app`
  não cadastrados agora rodam numa thread (`_pc_acao_em_thread` + sinal `_pc_acao_pronta`).
  A resposta, a auditoria e o fallback para os Fluxos chegam pelo slot `_pc_acao_concluida`.
- **Lock no catálogo** (`pc.py`): duas buscas ao mesmo tempo não disparam dois Get-StartApps.
- **Vigia do canal** (`web_island.py`): a janela emite `ponte.ping_web` a cada 5 s; a página
  marca `window.__hb_vivo` a cada ping recebido. Se a marca ficar velha/inexistente por dois
  ciclos, ou se nem JavaScript responder por 45 s, a ilha recarrega (máx. 3 recargas
  seguidas; o contador zera quando o canal volta saudável).
- **Teto do modo escuta** (`ilha.js`): o humor "escutando" dura segundos; se nenhum sinal
  chegar em 60 s, a faixa "ouvindo" some sozinha — último nível de defesa visual.

## Testes

- `tests/test_ilha_canal.py`: ping→`__hb_vivo` na página real, recarga quando a página fica
  surda, abrir/fechar fora da thread de interface, fallback vazio→Fluxos, lock do catálogo.
- 4 testes existentes ajustados para esperar a resposta assíncrona (`esperar_ate`).
