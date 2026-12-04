# Executáveis

O pacote oficial disponível é para Windows 10/11. Ele precisa das pastas `assets/` e `pets/` ao lado
do executável; a pasta `memory/` é criada na primeira execução.

| Pasta | Sistema | Como abrir |
|---|---|---|
| `windows/` | Windows 10 ou 11 | duplo clique em `Pestinha.exe` |

Os backends de macOS e Linux/X11 permanecem no código, mas não há pacotes oficiais para esses sistemas
nem CI para validá-los.

O `windows/Pestinha.exe` mantido no repositório é um binário legado e pode estar desatualizado. Para obter
uma compilação atual, use o workflow `executáveis` na aba Actions; ele gera o artefato `pestinha-windows`.

O executável não é assinado; o Windows pode avisar na primeira execução.
