# Plano: skins do fantasma e cores (próxima etapa)

Ainda não implementado. No Hub já aparece como "Em breve" em Visual → Aparência e temas.

## Como está hoje
- O fantasma é desenhado em `pestinha/ui/web/fantasma.js` e recebe a cor por parâmetro (`cor`).
- As cores da ilha e do Hub vêm de variáveis CSS (`--vidro`, `--a1`, `--texto`...) e de valores fixos no `hub.css`.

## Etapas
1. **Temas de cor**: juntar os valores fixos em variáveis; criar 4 ou 5 temas; perms `tema_hub` e `tema_ilha`,
   escolhidos em cartões com prévia.
2. **Cores do fantasma**: perm `fantasma_cor`, passada ao `desenhar()` no Hub, na ilha e no chat.
3. **Skins**: acessórios (chapéu, óculos, fone) como camadas desenhadas depois do corpo; perm `fantasma_skin`.
4. **Galeria**: painel em Aparência com o fantasma animado experimentando antes de aplicar.

## A decidir antes de começar
- As skins valem também para o pet da tela (sprites em `pets/`) ou só para o fantasma da interface?
- Cores livres (seletor) ou apenas temas prontos?
