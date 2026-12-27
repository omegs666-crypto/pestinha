# Sem janela de cmd ao iniciar a sessão do Devin

O app roda sem console (pythonw), então o `devin.exe` e os programas dele abriam uma janela `cmd.exe`.
Agora sobem com `CREATE_NO_WINDOW` (`mind/devin.py`). "Continuar no Devin > Terminal" segue abrindo janela.

Verificado com o devin.exe real via pythonw: antes, 1 janela nova; depois, nenhuma, inclusive ao rodar um comando.
