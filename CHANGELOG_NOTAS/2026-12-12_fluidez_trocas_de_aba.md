# Fluidez ao trocar de aba e de vista

## Diagnóstico (medido no WebEngine real)

- Troca de vista custava de 1 a 36 ms de JavaScript; o Hub era o mais pesado.
- Com o Hub aberto, o snapshot de estado (a cada 500 ms) reconstruía a lateral e a página inteira do Hub (~400 nós), mesmo sem nada mudar.
- A entrada de cada vista animava escala e transformação da página inteira por 0,42 s.
- A onda da música rodava `requestAnimationFrame` continuamente, mesmo fora da aba Música.
- Nos logs, o WebEngine registra perda de contexto de GPU de forma repetida. Isso não é corrigido pelo JavaScript e precisa de teste no PC do usuário (ver instruções no resumo da conversa).

## Alterações

- `hub.js`: o Hub só repinta quando o que ele mostra muda (assinatura dos interruptores e atalhos). `mostrar()` reaproveita a página já montada.
- `ilha.css`: a entrada das vistas usa só opacidade e deslocamento de 6 px, em 0,2 s.
- `compacta.js`: o laço da onda roda somente com a aba Música visível e na compacta; ele para sozinho ao sair.

## Verificação

- `tests/test_hub_musica.py`, `tests/test_compacta.py`, `tests/test_web_island.py` e `tests/test_midia_sessao.py`: 111 passaram e 1 falhou (`test_grade_termina_arrasto_quando_o_soltar_se_perde`), um teste de arraste que já falhava por perda de contexto de GPU neste ambiente.
- `node --check` nos três scripts alterados.
- Medição após a correção: primeira abertura do Hub ~36 ms; trocas seguintes ~3–9 ms (antes 5–12 ms).

## Não resolvido aqui

- Perda de contexto de GPU no WebEngine. Se ela aparece no PC do usuário, o gargalo está na composição da janela transparente, e não nos scripts.
