# PDF e Word nos anexos do chat

- O clipe aceita PDF e Word. O arquivo é lido pelo Python (`Ponte.extrair_documento`) e o texto volta como
  anexo, igual aos de texto. Limite de 15 MB; corrompido ou protegido é recusado com aviso.
- `pestinha/sense/documentos.py`: extração com pypdf e python-docx, sem gravar nada em disco.
- Dependências novas (versões anteriores às mais recentes): `pypdf==6.21.4`, `python-docx==1.1.2`.
- Testes: `tests/test_documentos_jorge.py`.
