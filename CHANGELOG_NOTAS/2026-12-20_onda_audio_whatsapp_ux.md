# Onda lateral e escolha de contato no WhatsApp

## Alterações

- A animação de voz da ilha não cobre mais a pílula: o orbe fica centralizado enquanto 11 barras ciano reagem ao microfone numa faixa lateral direita. A captura, o limiar de voz e o filtro da voz do próprio Jorge não mudaram.
- Quando a busca do WhatsApp retorna contatos com o mesmo trecho do nome, o chat abre e mostra os nomes disponíveis em botões acessíveis, no estilo da referência enviada.
- A escolha de um botão ou a fala exata de um nome apenas inicia uma nova busca. A prévia com destinatário e mensagem continua obrigatória, e o envio só ocorre ao clicar em Confirmar.
- Opções expiradas, substituídas ou com nomes idênticos não são escolhidas automaticamente. Os botões usam `textContent`, sem interpretar nomes de contato como HTML.
- Atualizados cache-busters da ilha e adicionados testes para a disposição lateral, ambiguidade, escolha por clique/voz, invalidação de opções antigas e ausência de envio antes de Confirmar.

## Verificação

- Suítes focadas (`test_whatsapp.py`, `test_animacao_escuta.py`, `test_jorge_voz.py`, `test_comando_voz.py`, `test_dormir_interromper.py`): **88 passaram**.
- `node --check pestinha/ui/web/ilha.js` e `git diff --check`: passaram.
- O app foi reiniciado a partir desta árvore de trabalho somente depois das alterações e dos testes.
- Suíte completa: **844 passaram, 6 ignorados, 4 falharam**. Falhas: importação de camada em `test_arquitetura.py`, texto Bryan em `test_escolha_pet.py` e dois testes WebEngine (`test_inicio_organiza_modulos_em_grade_e_atalhos_abrem_vistas`, `test_grade_termina_arrasto_quando_o_soltar_se_perde`). A falha de layout passou quando repetida isoladamente; a execução completa também apresentou erros de contexto GPU do Qt WebEngine.
- Nenhum teste seleciona contatos reais, escreve mensagem real ou envia pelo WhatsApp.
