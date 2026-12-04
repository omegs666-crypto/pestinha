# Navegação em abas e menu Segundaio (com ajuste de desempenho)

Referência: protótipo do Coucou (`design/prototype/notch-buddy.html`), com abas rápidas no topo e configurações separadas.

Layout
- Barra inferior com três abas: Início, Chat local e "+" (Segundaio). Antes eram oito botões.
- Início: só o pet, a música e o foco (cartões leves e interativos).
- Monitor: espectro do sistema, gráfico de energia e narrador, fora do início.
- Segundaio: menu em cartões com Monitor, Gravador, Widgets, Fluxos, Cérebro, Controles e Monitor neural. A aba "+" fica acesa enquanto qualquer uma dessas telas estiver aberta.

Desempenho (causas encontradas lendo o código)
- O laço de desenho do rosto rodava a 60 fps mesmo com a ilha recolhida e com o pet fora da ilha. Agora: fora da ilha não desenha; recolhida e ociosa, 30 fps.
- O gráfico e o espectro eram redesenhados no início a cada 33 ms. Agora só redesenham quando o Monitor está aberto.
- A borda animada (`.aura`) continuava animada com a ilha fechada; agora fica parada.
- Medido: a leitura da música custa cerca de 28 ms, feita em thread separada a cada 3 s.

Limite
- A medição de quadros por segundo não foi feita nesta sessão: as correções são baseadas na análise do código. A validação é a sensação de fluidez ao abrir o app.
- O restante da janela transparente (1040 × 620, sempre por cima) continua sendo um custo estrutural que não foi alterado.
