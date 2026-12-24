# Hub — itens com ícone e seções

## O que mudou
- `hub.js`: cada item de configuração ganhou um chip de ícone colorido com glifo próprio (mapas `ICONE_CHAVE` para chaves genéricas e `ICONE_ABA` para as 13 abas da compacta).
- Itens passaram a ser agrupados por seção (`SECAO_CHAVE`/`SECAO_PADRAO`): Personas mostra "Os dois / Sessão / Travessuras / Interação", Música "No Spotify", Ilha "Aparência e comportamento", Jorge "Chat e escuta", Abas "Funções na faixa de ícones", Outras "No seu PC". Seções usam o componente existente `.hub-secao`.
- Linhas especiais com ícone também: Jorge (fantasma âmbar), Bryan/pet (pata), Personagem (pata lilás) e níveis de permissão do Núcleo (chave inglesa cinza).
- `hub.css`: `.hub-item > .hub-ico` fixo e `.hub-item-texto` flexível para acomodar o chip.
- Cache-busters `?v=2026-12-24-secoes` em `index.html` e `hub.html`.

## Verificação
- `node --check` ok; verificado ao vivo via CDP: Personas (4 seções, 13 itens/ícones), Abas (13/13), Jorge, Outras e Música com seções e chips coloridos.

## Testes
- `test_hub_musica.py`: novos helpers `_esperar_hub`/`_js_hub` (a janela do Hub via `ilha._janelas["hub"]`); os testes que dirigiam o Hub interno agora dirigem a janela — incluindo o de alternância de estilo, que virou espião sobre `_emitir_estado` (o emit do `hub_definir` é o canal que atualiza a ilha).
- `test_web_island.py`: `test_navegacao_tem_hub_direto_e_inicio_leve`, `test_hub_mostra_campos_do_glm_free_sem_vazar_a_chave` (agora aponta para "IAs e modelos") e `test_inicio_organiza_modulos_em_grade_e_atalhos_abrem_vistas` atualizados para o Hub-janela.
