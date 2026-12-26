# NVIDIA NIM como provedor do cérebro

O Núcleo ganhou um terceiro caminho de nuvem: **NVIDIA NIM** (build.nvidia.com),
o catálogo gratuito de modelos hospedados que o OpenUltron usa como cérebro.
Padrão: `nvidia/nemotron-3.5-lightning-30b-a3b`.

## O que foi feito

### `pestinha/mind/nvidia.py` (novo)
- Cliente OpenAI-compatível via `urllib` puro — mesma forma do `nuvem.py`
  (`chat`, `chave`, `modelo`), endpoint `https://integrate.api.nvidia.com/v1/chat/completions`.
- `chave()`: `nvidia_key` das permissões, com fallback à variável `NVIDIA_API_KEY`.
- `modelo()`: `nvidia_modelo` das permissões, padrão nemotron-3.5-lightning-30b-a3b.
- Todo texto sai do PC só depois do `limpar_mensagens` (scrub de segredos).
- `reasoning_content` de modelos "thinking" é descartado — só a resposta volta.

### Despacho (`web_bridge.py`)
- `nvidia` adicionado a todos os pontos de escolha de provedor: chat da ilha,
  `_perguntar_jorge` (voz), `_consultar_modelo` (comandos), `_enviar_chat_remoto`
  (Telegram/WhatsApp) e `_chamar_llm` (modo Piloto).
- Sem chave → aviso + fallback para Ollama local (mesmo comportamento de GLM/OpenRouter).
- Chat com imagem anexada → erro explicando que ainda não há visão NIM configurada
  (sugere GLM Free ou Ollama); a ferramenta de visão da tela continua usando
  GLM → OpenRouter → local.

### Hub + chat
- `HUB_CHAVES` ganhou `nvidia_key` e `nvidia_modelo`; `hub_definir` aceita
  `provedor_llm=nvidia`, grava a chave no campo de segredos e o modelo em campo texto.
- `hub.js`: linha de API "NVIDIA NIM" (verde `#76b900`), opção "NVIDIA NIM (grátis)"
  no seletor de cérebro e campo de modelo quando o provedor está ativo.
- `ilha.js`: `PROVEDORES` do menu do chat ganhou "Nuvem · NVIDIA NIM"; a ficha do
  chat mostra `nvidia_modelo`; envio remoto reconhece o provedor.
- Snapshot expõe `nvidia_key_set` e `nvidia_modelo`.

### `pestinha/config.py` + `segredos.py`
- Permissões novas: `nvidia_key` (vazia) e `nvidia_modelo` (nemotron padrão).
- Padrão `nvapi-…` adicionado ao scrub de segredos — a chave nunca sai do PC
  nem em texto colado para outro provedor.

## Testes
- `test_sistema_nucleo.py`: scrub de `nvapi-`, formato da requisição NIM
  (endpoint + Bearer + corpo limpo), defaults de chave/modelo, `hub_definir`
  aceitando provedor/chave/modelo e snapshot expondo os campos.
- `test_web_island.py`: lista do menu de provedores agora inclui `nvidia`.
- Verificado ao vivo: chamada real ao endpoint respondeu corretamente.

## Como usar
Hub → Cérebro → cole a chave `nvapi-…` em "NVIDIA NIM" → escolha
"NVIDIA NIM (grátis)" no seletor. A chave mora só em `memory/permissions.json`.
