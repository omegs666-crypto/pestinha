# Ilha em grafite neutro (etapa A do novo layout)

Referência: paleta e medidas do Coucou (`windows/src/style.css`), já copiadas em `pestinha/ui/tema.py`.

- `ilha.css`: o núcleo deixou de usar gradientes radiais coloridos e passou a fundo preto sólido (`--vidro`), com borda de luz cinza.
- `ilha.css`: o contorno animado (`.aura`) usa brilho branco translúcido em vez do ciano/violeta.
- `ilha.css`: cards (`--vidro-2`) em `#141518`; `.c-pet` e `.c-foco` perderam o gradiente colorido.
- `ilha.css`: cards com padding 14 px e raio 18 px; número principal de 38 px para 32 px.
- `ilha.css`: o rótulo "origem" do balão ficou neutro.

Mantido de propósito: medidas da janela e da cápsula (`ilha.js`/`web_island.py`), testes de região e a regra de que o núcleo não tem sombra preta externa. Os acentos `--a1`/`--a2` continuam sendo atualizados pelo humor, usados só no orbe e no anel de energia.
