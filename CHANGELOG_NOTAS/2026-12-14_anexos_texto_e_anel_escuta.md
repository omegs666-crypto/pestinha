# Anexos de texto no chat e anel de escuta do Jorge

- **Arquivos no chat:** o clipe aceita arquivos de texto (código, notas, dados, até 40 mil caracteres por
  arquivo). O conteúdo entra na mensagem como "Arquivo <nome>" com bloco de código. Imagens continuam
  indo ao modelo com visão. PDF e Word ainda não são lidos.
- **Anel de escuta:** um anel em volta do avatar do Jorge na ilha mostra o estado dele:
  - escutando (pulso lento, azul): a escuta contínua está ligada;
  - conversa (pulso rápido, azul forte): ele está esperando sua fala sem "Ok Jorge";
  - pensando (tracejado girando, roxo): o modelo está respondendo;
  - falando (verde pulsando): ele está falando.
- `pestinha/ui/web_bridge.py`: sinal `escuta_estado` emitido só quando o estado muda (`_estado_escuta_jorge`).
- Testes: `tests/test_jorge_voz.py` (estado da escuta, emissão só na mudança, presença do anel e dos anexos).
