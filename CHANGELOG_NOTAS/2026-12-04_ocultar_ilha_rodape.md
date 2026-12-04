# Ocultar a ilha para o rodapé (estilo Coucou)

Referência: no Coucou, a ilha se recolhe e fica só uma barra pequena na borda inferior da tela; passar o mouse gera uma animação.

- `pestinha/config.py`: nova permissão `ilha_ocultar_sozinha` (padrão ligado), listada em Configurações → Ilha.
- `pestinha/ui/ilha` (página): contagem de inatividade (movimento, clique, tecla, roda). Após 5 min sem uso, e sem balão, resposta ou painel fixado, pede o recolhimento. Passar o mouse na faixa do rodapé não tem efeito extra (a animação de espiar foi removida por não ficar boa).
- `pestinha/ui/web_bridge.py`: ação `limpar_tela` (sinal `ocultar`); o campo `ilha_ocultar_sozinha` no snapshot.
- `pestinha/ui/web_island.py`: `recolher_para_rodape()` aplica o encaixe no rodapé (o mesmo modo que já existia para a faixa).
- Controles: chip "Ocultar sozinha após 5 min" e botão "Limpar tela".

Decisões e limites:
- A faixa do rodapé mantém o rosto, o orbe e o Jorge, agora centralizados. Não foi reduzida ao ícone puro do Coucou; esse ajuste depende da sua opinião.
- O tempo é fixo em 5 min. Para escolher outro valor, seria preciso uma opção numérica nas configurações.
- A inatividade é a da própria ilha, não a do computador: usar outros programas não mantém a ilha aberta.
