# Jorge por voz: perguntas na ilha e comandos que criam nós no fluxo

## O que mudou
- Frase que começa com **"Ok Jorge"** é tratada assim:
  - **Pergunta** ("o que é...?", "quanto é...", "como...") vai ao modelo local do Jorge e a resposta
    aparece no balão da ilha (origem Jorge).
  - **Comando de música** ("pausa a música", "próxima música", "volta a faixa") vira uma ação `musica`.
  - **Abrir app** ("abre o calendário") vira uma ação `abrir_app`.
  - **Fechar app** ("fecha o bloco de notas") é **sensível**: o Jorge pede confirmação e só executa com
    "Ok Jorge, confirma".
  - Sem nó no fluxo para o comando, o Pestinha **cria** o gatilho "comando" (com o texto) e a ação, e
    liga o diagrama. Se o nó já existe, só executa.
  - Se o diagrama estiver desligado com o nó já existente, o Jorge avisa para ligar no Fluxos.

## Detalhes técnicos
- `pestinha/sense/comando_voz.py`: `eh_pergunta`, `eh_confirmacao`, `acao_para` e nomes de app sem artigo.
- `pestinha/ui/web_bridge.py`: `_executar_comando_voz`, `_agir_voz`, `_garantir_no_voz` (cria o nó
  pelo `Motor.definir`), `_perguntar_jorge` (cliente Ollama próprio, como o narrador), avisos à ilha.
- Testes: `tests/test_comando_voz.py` e `tests/test_jorge_voz.py`.

## Fala
- Toda resposta e aviso do Jorge nesse caminho também é falada, pelo mesmo caminho do chat
  (`falar_resposta`: voz do modelo, depois Kokoro, depois voz do sistema).

## Limites conhecidos
- Confirmação só por voz (sem botões na ilha).
