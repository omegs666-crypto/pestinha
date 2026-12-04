# Sono persistente na ilha

- O controlador de sono agora aceita manter o mascote dormindo mesmo quando a energia está cheia.
- O ciclo da aplicação ativa esse sono enquanto o modo ilha solo está ligado e o mascote permanece na ilha.
- Ao puxar o mascote para fora, ele acorda sem susto. A assinatura de `wake` também ganhou `startled=False` por padrão.
- Foi adicionado um teste de integração cobrindo a permanência dormindo e o despertar ao sair da ilha.
