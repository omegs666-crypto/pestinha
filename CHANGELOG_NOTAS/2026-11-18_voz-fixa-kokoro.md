# 2026-11-18 — Voz fixa do Jorge (Kokoro, local)

## O que mudou

- **Novo módulo `pestinha/sense/falar.py`**: síntese de voz fixa via **Kokoro multi-lang v1.0** no `sherpa-onnx` (ONNX, 100% local, sem API/conta/rede depois do download).
  - Voz escolhida: **pm_alex (sid 43)** — masculina pt-BR, combina com a persona do Jorge.
  - `Sintetizador` (QThread) sintetiza em segundo plano; `Baixador` baixa o pacote (~333 MB) do release oficial com progresso.
  - Modelo fica em `%LOCALAPPDATA%\Pestinha\Models\kokoro-multi-lang-v1_0` (fora do repo/OneDrive).
- **Cadeia de voz nova** em `Ponte.falar_resposta`:
  1. Kokoro (se o modelo estiver baixado) → mesma trilha de `speech_ready` → envelope + `play_wav` (vibração do chat preservada);
  2. fallback: voz da lfm3-omni via Ollama;
  3. fallback final: voz do Windows (SAPI).
- **Ficha do chat**: nova linha **"Voz fixa"** com status e chip **"Baixar voz"** + % de progresso (mesmo padrão do Parakeet). Sumia automaticamente quando o modelo já está baixado.
- **`chat_voice.py`**: `MAX_WAV_BYTES` 6 → 12 MB (o Kokoro gera 24 kHz mono 16-bit, um pouco maior por segundo).

## Latência medida

Primeira fala carrega o modelo (~4 s); as seguintes saem em **~0,5–1 s** — mais rápido que o caminho anterior via lfm3-omni.

## Testes

- `tests/test_web_island.py::test_voz_do_llm_sem_modelo_usa_voz_do_sistema` agora simula máquina sem Kokoro (`falar_mod.pronto` → False) para ficar independente do ambiente.
- Síntese real verificada: WAV 24 kHz válido, pico 0.45 / RMS 0.06 (áudio real, não silêncio).
