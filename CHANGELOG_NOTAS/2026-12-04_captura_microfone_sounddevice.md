# Captura do microfone do chat com sounddevice

Problema: o `soundcard` 0.4.6 faz um `assert` no formato de áudio do Windows (`wFormatTag == 0xFFFE`). Todos os microfones testados falharam, e a ilha mostrava só "AssertionError".

Solução
- `pestinha/sense/ouvir.py`: `Ouvinte.run` abre o microfone com `sounddevice.InputStream` a 16 kHz, mono, blocos de 0,1 s. A decisão de fala (`Recorte`) e a transcrição (Parakeet via sherpa-onnx) não mudaram.
- `gravar(blocos, interrompido, recorte)`: consome os blocos da memória até o fim da fala ou o pedido de parada.
- `_blocos(fluxo)`: entrega cada bloco lido do microfone.
- `mensagem_de_erro`: `AssertionError` vira uma explicação em português.
- `requirements.txt`: `sounddevice==0.5.6`, publicado em 2026-08-17 (mais de 7 dias antes da adoção). O `soundcard` continua porque o loopback do "Som do sistema" ainda o usa.

Privacidade
- Nenhum arquivo é aberto para escrita durante a captura (teste `test_gravar_fica_so_na_memoria_e_para_no_fim_da_fala`).
- Medição real no microfone do PC: 30 blocos (3 s) capturados; a contagem de arquivos no projeto e na pasta temporária não mudou.

Limites
- A transcrição depende do modelo Parakeet (~670 MB), que precisa ser baixado pela ilha. Sem o modelo, a fala é capturada mas não vira texto; o app avisa.
- A transcrição com fala real não foi testada nesta etapa, porque o modelo não está instalado aqui.
- O loopback do "Som do sistema" não foi validado com o sounddevice: a abertura do WASAPI loopback falhou com "Invalid number of channels".
