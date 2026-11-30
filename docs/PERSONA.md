# Persona do pet — diagrama de reações

Diagrama que define como o pet reage: falas, gestos dos braços, emoções e o que acontece quando você
reage (ou não). Substitui as antigas "Reações do pet" (lista de regras).

## Como funciona

- **Gatilho**: uma emoção do pet (bravo, triste...), um evento (preso, fuga, notebook, arremesso,
  dispensa) ou a sua interação (**Você cutucou**, **Você fez carinho**).
- **Fala**: o pet fala no balão, ou no balão e em voz.
- **Esperar reação**: fica esperando você reagir (cutucar ou fazer carinho) pelo tempo informado.
  - Se você reagir a tempo, segue a saída **Sim**.
  - Se o tempo acabar, segue **Não**.
- **Condição**: verifica o evento ou a emoção atual.
- **Ação**: falar, expressar emoção, ficar feliz, gesto dos braços.

Se nenhum gatilho do diagrama corresponder ao que aconteceu, o pet usa a fala padrão de sempre.

## Modelos prontos

Use **Modelos** no editor para inserir um exemplo e editá-lo:

- **Bronca por cutucadas**: se você cutucar de novo em 6 s, o pet fica bravo e reclama.
- **Manhoso depois do carinho**: depois do carinho, se você não repetir em 10 s, o pet fica triste e
  reclama.

## Ações permitidas

| Ação | Campos |
|---|---|
| Fala no balão / Fala no balão e em voz | texto (até 160 caracteres) e tom (calmo ou alerta) |
| Expressa emoção | emoção e duração (0,5 a 10 s) |
| Fica feliz | — |
| Gesto dos braços | recuo, abraço, moinho, empurrão, batendo na parede, debandada, sobressalto |

## Falas com IA local

A caixa **Falas com IA local** (no topo do editor) liga ou desliga as falas criadas pelo Ollama.
Ela é salva junto com o diagrama.

## Migração das reações antigas

Na primeira execução com esta versão, as regras de `memory/pets/<pet>/reacoes.json` são convertidas
para `persona_grafo.json`. O arquivo antigo **não é apagado**; fica como cópia de segurança.
Sem arquivo antigo, o diagrama começa com as duas reações padrão do app.

## Arquivos

- Diagrama: `memory/pets/<pet>/persona_grafo.json`
- Código: `pestinha/grafos/persona.py` (catálogo, modelos e migração) e `pestinha/grafos/motor.py`
