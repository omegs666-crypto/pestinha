# Fotos do chat chegam ao Devin

A ponte enviava ao Devin só o texto; a imagem anexada era descartada. Agora até 4 fotos seguem no
`session/prompt` como blocos de imagem (`mind/devin.py` `blocos_prompt`, `ui/web_bridge.py`).

Verificado com o devin.exe real (SWE-2 High): leu o texto e a cor de uma imagem gerada.
