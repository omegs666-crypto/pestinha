# Voz travada, rename Núcleo e paridade de painéis (2026-12-25)

## Bug: modo de voz/azul infinito no chat
- `web_bridge.py`: o freio de eco em `_ouvir_fala` passou a distinguir reprodução real
  (marcada pelo sinal `activity_changed` do `ChatVoice`, com duração real do envelope)
  da janela estimada `_falando_ate`. Durante a reprodução real, falas sem wake-word são
  descartadas; na janela estimada, só se descarta o que repete a fala do Núcleo.
- `web_bridge.py`: watchdog em `_emitir_modo_jorge` limpa `_turno_voz` perdido quando
  o modelo não está mais respondendo (destrava "pensando" infinito).
- `web_bridge.py`: `cancelar_chat` agora emite `chat_fim` — resposta tardia da nuvem
  não deixa mais o JS com `respondendo=true` para sempre.
- `ilha.js`: rede de segurança — se `chat_fim` não chegar em 120s sem tokens, a caixa
  destrava sozinha.
- Testes: 6 regressões em `tests/test_jorge_voz.py` (eco, watchdog, cancelar_chat).

## Rename: assistente Jorge -> Núcleo
- `app.py` (`_carregar_mente`) e textos/comentários em `web_bridge.py`, `comando_voz.py`,
  `documentos.py`, `falar.py`, `intencao.py`, `ilha.js`, `compacta.css`, `hub.html`.
- Mantido de propósito: persona Jorge (cartões `.c-jorge`, `pets/jorge.json`,
  `cartao-jorge-estado`) e chaves internas (`escuta_jorge`, `pet_mente`, `modo_jorge`,
  `jorge_humor`).

## Paridade: painéis da ilha grande viraram abas da compacta
- `index.html`: as vistas `monitor`, `som`, `painel`, `grade`, `fluxos` e `cerebro`
  foram movidas para `.cp-painel[data-aba]` dentro da seção compacta; 6 novos botões
  na faixa `.cp-abas` (total 20 abas).
- `ilha.js`: `mostrarVista('som'|'grade'|...)` roteia para a aba correspondente;
  novo mapa `TAM_ABA` dimensiona a janela por aba; `abaMudou` faz lazy-load dos
  iframes (`data-quadro`) e atualiza o cérebro.
- `compacta.css`: overrides para os painéis que usavam `position:absolute; inset:0`
  dentro de `.cp-painel` + rolagem vertical.
- `web_bridge.py` (`ABAS_COMPACTA`) e `config.py` (`compacta_abas` padrão) incluem
  as 6 novas abas.
- `hub.js`: as 6 abas aparecem como toggles no grupo "Abas da compacta" com
  ícones coloridos próprios.
- Testes: `test_compacta.py` ganhou `test_vistas_antigas_viraram_abas_da_compacta`;
  asserções de contagem de abas atualizadas (14 -> 20).
