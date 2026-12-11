# Voz do modelo primeiro e parada forçada

Causas encontradas
- `falar_resposta` tentava o Kokoro antes do modelo: por isso a voz do lfm3 nunca era usada quando o Kokoro estava instalado.
- O áudio do modelo é gerado uma frase por vez e só toca quando todas as frases estão prontas. Uma resposta longa levava minutos.
- A marca de "veio pela voz" não era zerada entre respostas, então as respostas seguintes podiam ser lidas sem você pedir.

Mudanças
- `pestinha/ui/web_bridge.py`: ordem de voz: modelo → Kokoro (reserva) → voz do sistema. `VOZ_MAX_CHARS = 900` limita o texto lido. `parar_audio()` cancela a síntese do modelo, a reprodução e a síntese do Kokoro.
- `pestinha/mind/ollama_local.py`: `cancel_speech()` cancela só as tarefas de voz.
- `pestinha/ui/web/index.html` e `ilha.js`: botão "parar voz" no campo, visível enquanto o Jorge fala (classe `falando`); tecla Esc também para a fala.
- `ilha.js`: `aoFim` decide a leitura por resposta.

Testes
- Ordem modelo → Kokoro e limite de caracteres.
- `parar_audio` cancela modelo e sistema.

Limites
- O limite de 900 caracteres corta respostas longas: o trecho lido é o começo. Ler a resposta inteira em streaming (tocar cada frase assim que fica pronta) é o próximo passo, se você quiser.
- Não houve validação de áudio real nesta sessão.
