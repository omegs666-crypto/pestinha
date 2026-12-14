# Jorge lê arquivos de texto pelo nome, por voz

- "Ok Jorge, lê o arquivo <nome>" procura um arquivo de texto nas pastas Downloads, Documentos,
  Área de Trabalho (inclusive OneDrive) e responde com base nele.
- Só arquivos de texto (código, notas, dados) até 40 mil caracteres. Imagens e binários são recusados.
- No chat aparece "Li o arquivo <nome>." e o conteúdo vai ao modelo, não ao histórico visível.
- Módulo novo: `pestinha/sense/arquivos_jorge.py`. Testes: `tests/test_leitura_arquivos_jorge.py`.
