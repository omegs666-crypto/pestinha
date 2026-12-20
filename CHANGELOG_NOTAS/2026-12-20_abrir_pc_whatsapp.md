# Núcleo abre programas, jogos, pastas e arquivos; mensagem pronta no WhatsApp

- `pestinha/automacao/pc.py` (novo):
  - `catalogo()`: atalhos da Área de Trabalho + tudo do Menu Iniciar (`Get-StartApps`, inclui apps da
    Loja como WhatsApp e Spotify); cache de 5 minutos.
  - `achar(nome)`: melhor programa/jogo para o nome falado (ignora artigos e "jogo", "programa"...).
  - `achar_arquivo(nome)`: arquivo ou pasta em Área de Trabalho, Documentos, Downloads, Imagens e
    Vídeos (até 3 níveis).
  - `abrir(nome)`: pasta conhecida (downloads, documentos, imagens...) -> programa/jogo -> arquivo.
  - `pedido_whatsapp` / `whatsapp`: abre o WhatsApp com o texto já escrito (`whatsapp://send?text=`).
    Não envia sozinho: você escolhe a conversa e aperta Enter.
- `web_bridge._agir_voz`: "abre X" de app que não está cadastrado nos Fluxos agora procura no PC
  (antes só dizia que abriu e nada acontecia). `_executar_comando_voz` e o chat digitado reconhecem
  o pedido de WhatsApp.
- `comando_voz.acao_para`: verbos novos de abrir: abra, inicia, inicie, joga, jogar, executa.
- `conftest.py`: fixture que impede os testes de abrir programas ou varrer o Menu Iniciar.
- `tests/test_pc.py` (7 testes).
