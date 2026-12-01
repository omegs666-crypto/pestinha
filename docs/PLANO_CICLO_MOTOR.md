# Plano: ciclo motor → sensores (retorno real no cérebro)

Status: **planejado, não implementado.** Hoje o retorno dos motores existe só como visual (Modo A).

## Objetivo
Fazer o cérebro do pet receber de volta o efeito dos próprios movimentos: quando um motor dispara
(pular, olhar o cursor, fugir), parte do sinal volta aos canais sensoriais como "eu fiz isso".

## Por que é um passo separado
Mudar a rede muda o comportamento do pet. Um retorno forte pode criar loops (pular → sentir → pular
de novo) ou alterar a emoção de forma que você não aprovou. Por isso começa pequeno e com medição.

## Etapas
1. **Medir o estado atual.** Registrar, por algumas horas de uso, a frequência de cada motor e a
   emoção resultante. Serve de linha de base para comparar.
2. **Conexões de retorno com peso pequeno.** Motor → canal sensorial correspondente (ex.: WANDER →
   MOTION), peso inicial de 5% do peso típico de uma conexão sensorial, sem nenhuma conexão de retorno
   inibitória.
3. **Ganho controlado.** Um teto no total de retorno por segundo, para impedir realimentação
   descontrolada (saturação).
4. **Testes automatizados:**
   - sem motores disparando, o cérebro se comporta igual ao atual (regressão);
   - com retorno ligado, nenhuma população fica em disparo contínuo acima do teto;
   - a emoção continua variando (não trava em uma só).
5. **Validação por uso.** Rodar o app por um período, comparar com a linha de base e decidir se o
   ganho fica, diminui ou sai.
6. **Opção de desligar.** Uma chave em `permissions`/configurações para voltar ao comportamento anterior
   sem reinstalar.

## Critérios para aprovar
- sem loops de disparo contínuo;
- o pet continua reagindo a cutucadas e carinhos como antes;
- a mudança é visível no monitor, e você consegue desligá-la.

## Riscos
- Realimentação: mitigada pelo teto e pelo peso pequeno.
- Comportamento difícil de prever: mitigado pela medição e pela chave de desligar.
