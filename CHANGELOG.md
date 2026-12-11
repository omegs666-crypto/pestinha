# Histórico de versões

## Em desenvolvimento — 2026-12-04

- Ilha compacta: corrigida a inversão do valor do interruptor no Hub; ativar agora grava `compacta`, muda da página Hub para as abas e redimensiona a ilha imediatamente. Desativar volta ao Início clássico.
- Música: ao tocar no Spotify, a ilha entra no modo música sozinha (cápsula com nota, título e linha da letra); o painel tem capa, tempo, controles, CC (letras LRCLIB) e ⤢ para a letra ao lado.
- Hub da ilha (estilo Coucou): grupos Música, Ilha, Jorge, Abas da compacta e Outras, com descrição e estado de cada função.
- Jorge analisa imagens: anexar, colar ou soltar no chat; envio ao modelo local com visão (opção Analisar imagens no Hub).
- Ilha compacta (opcional, Clássica continua padrão): 460 × 286, faixa de ícones e uma função por aba — Música, Busca, IA, Calendário com lembretes em linguagem natural, Notas, Prateleira de arquivos/fotos, Wallpapers (Unsplash, suas imagens, Wallpaper Engine local), Clipboard, Controles rápidos, Tempo de tela e Tarefas. Funcionalidades inspiradas no PixelPerch (MIT).
- Música: só Spotify; letras com tempo por linha pelo LRCLIB (opcional) e linha atual/próxima calculadas pelo relógio da faixa; reserva pela tela de letras do Spotify relida a cada 2 s.
- Mídia/áudio: parar a captura loopback não bloqueia mais a interface enquanto o WASAPI termina a leitura; níveis enviados à ilha limitados a 15 Hz para evitar sobrecarregar o WebEngine.
- Ilha flutuante: corrigido o modo Música para os personas saltarem e desaparecerem somente enquanto uma mídia toca; ao pausar/parar, reaparecem com animação. Fora da reprodução, ficam visíveis normalmente.
- Mídia Spotify: o relógio do progresso não é mais reiniciado por atualização de letra, volume ou capa; reancora somente quando a faixa, o estado de reprodução ou a posição informada pelo Windows muda.
- Ilha flutuante: pet e Jorge não ocupam mais a cápsula; ela fica dedicada ao Núcleo e às informações. Polling do Spotify isolado, protegido contra leituras lentas e resultados de letras de uma faixa anterior.
- Ilha Música: a cápsula mostra título e linha atual da letra; barras reagem aos níveis do áudio de saída. Pet e Jorge somem apenas enquanto a faixa toca, para liberar espaço.
- Ilha compacta: enquanto houver uma faixa na sessão de mídia, título e artista aparecem no mesmo balão do Núcleo. Comentários continuam prioritários e a faixa volta ao balão quando a fila termina.
- Música: Spotify é priorizado quando disponível, com alternância manual para Chrome quando ambos têm sessão; letras e linha destacada vêm da UI Automation local, sem capturar áudio nem usar Parakeet. Volume clicável por sessão para ambos quando o Windows disponibiliza o controle.
- Música: removida a opção de transcrição local da aba; Parakeet permanece para voz e ditado. Falha ao carregar capa não oculta título, artista nem controles.
- Cartão Foco: −5, +5 e iniciar agora ficam na mesma linha do rodapé, com tamanhos ajustados para o espaço do cartão e sem sobreposição.
- Cartão de mídia: fundo com gradiente sutil extraído da capa e opção persistente de legendas locais; Parakeet transcreve o áudio do sistema somente quando ativado e uma mídia está tocando.
- Cartão de mídia: progresso com tempo atual e duração; marcador arrastável busca na faixa quando o player aceita, e fica informativo/desativado quando não aceita.
- Cartão de mídia: barra de progresso centralizada no espaço entre a faixa e os controles; marcador ampliado e tempos mais legíveis, sem alterar o tempo real reproduzido.
- Cartão de mídia: removida a dependência de complemento do Chrome; restaurada a detecção pela sessão de mídia do Windows, com Parakeet local ainda opcional.
- Spotify: identificador de pacote do Windows agora aparece como “Spotify”; a legenda local informa quando está aguardando reprodução ou transcrevendo Spotify.
- Sessões de mídia: Spotify é priorizado quando está tocando; transporte e busca são enviados à sessão selecionada, em vez de depender da sessão global do Chrome.
- Início: trilho horizontal substituído por uma grade de seções modulares; Pet, Foco e Mídia mantêm as funções, com atalhos para Monitor, Gravador, Fluxos e Memória.
- Desgrude da ilha: removido o overshoot de escala (máximo 1.0), que ultrapassava a máscara nativa e cortava a ponta durante o primeiro movimento; largura de 280 px preservada.
- Cápsula compacta estreitada para 264 px e mantida centralizada: aumenta a margem visível de cada lado em 8 px para a ponta esquerda não parecer cortada em capturas estreitas.
- Mascote compacto: canvas ampliado verticalmente e CSS ajustado para dar margem às mãos e braços, evitando o corte na faixa da ilha.
- Corrigido o arraste contínuo da ilha: desgrudar do rodapé preserva a posição visível mesmo se a região nova chegar primeiro, e o ponteiro permanece capturado enquanto a janela acompanha o cursor.
- Cápsula arredondada e recuada 6 px quando encostada; faixa reduzida de 18 px para 2 px de folga clicável, com ícones ampliados e altura de 40 px.
- No modo ilha solo, o persona permanece em “Dormindo” mesmo após recuperar a energia e acorda quando é puxado para fora.
- A ponte da ilha agora exibe “Dormindo” enquanto o persona reside nela, sem depender do nível de energia.
- A compilação do executável agora inclui os arquivos da ilha WebEngine usados pela interface.
- Ilha em grafite neutro (paleta do Coucou): fundo preto sólido, cartões `#141518`, borda de luz cinza no lugar do gradiente colorido, cards com menos preenchimento e número principal menor.
- Novo cartão de música na ilha (Windows): capa, título, artista e controles de tocar/pausar, anterior e próxima, lidos da sessão de mídia do sistema (Spotify, navegador etc.). Aparece só quando há música tocando.
- Dependências Windows: `winrt-Windows.Media.Control` e `winrt-Windows.Storage.Streams` 3.2.1 (publicadas em 2025-06-06).
- Aparência da ilha: três interruptores (rosto do pet, data e hora, cartão de música), tanto na própria ilha quanto em Configurações → Ilha. Todos começam ligados.
- Nova navegação da ilha, no estilo do Coucou: três abas rápidas (Início, Chat e "+"). O "+" abre o menu **Segundaio**, que reúne Monitor, Gravador, Widgets, Fluxos, Cérebro, Controles e Monitor neural.
- O Início ficou só com os cartões leves e interativos: pet, música e foco. Espectro, gráfico e narrador foram para o Monitor.
- Ilha minimalista: sem uso por 5 min, ela recolhe para uma faixa discreta no rodapé da tela (como a barra de atalhos do Coucou). O botão "Limpar tela" agora fecha o painel aberto antes de recolher. Na faixa do rodapé, o rosto do pet e o Jorge ficaram no centro, e não mais nas pontas. Nova opção "Ocultar a ilha sozinha" (ligada por padrão; desligue para deixar a ilha como está) e botão "Limpar tela" nos controles.
- Chat do Jorge: a entrada não tem mais botão Enviar (Enter envia, Shift+Enter quebra linha). O microfone fica dentro do campo e, ao ouvir, aparece uma faixa de onda no lugar do texto.
- Cabeçalho do chat limpo: modelo, atualizar, ler respostas, analisar, exportar e limpar foram para o menu ⋮. Novo interruptor "Sons do Jorge".
- Jorge: os olhos seguem o cursor de leve, piscam ao acaso e tocam bipes curtos ao ser clicado ou ao enviar uma mensagem.
- Chat reorganizado no estilo da referência: cabeçalho com Jorge, nome e modelo; mensagens em coluna única; sem painel lateral e sem faixa de vibração.
- Voz do Jorge (masculina/feminina) voltou ao menu ⋮, com o aviso de download da voz fixa (Kokoro). Agora é um controle segmentado no estilo da ilha, sem o seletor nativo do sistema.
- Modelo do chat: o padrão continua sendo o lfm3-omni, mas a sua escolha salva passa a valer, e o seletor está ativo para trocar entre os modelos já baixados no Ollama.
- Botão ⋮ alinhado ao padrão de botão circular da ilha, com ícone SVG centralizado.
- Ao trocar de modo (encostada no topo, solta ou no rodapé), a máscara de cliques é liberada até a página informar a região nova, evitando o corte da cápsula ao sair de cima.
- Arrastar a ilha para fora da faixa do rodapé mantém continuidade mesmo quando a página envia a região do modo livre antes do callback Python; o arraste captura o ponteiro para seguir recebendo movimentos após reposicionar a janela.
- Ilha encostada no topo ou no rodapé agora tem os quatro cantos arredondados e fica recuada 6 px da borda, como os painéis do macOS.
- A área clicável da ilha ficou próxima da cápsula (2 px de folga). Antes, uma margem de 18 px ao redor capturava o mouse e formava uma "caixa invisível".
- Ícones da faixa recolhida maiores (rosto, orbe e Jorge), com a faixa em 280 × 40 px.
- Voz das respostas: o áudio do próprio modelo (lfm3) passa a ser usado primeiro; o Kokoro fica como reserva, e a voz do sistema como último recurso.
- Respostas longas são lidas só até 900 caracteres, para não gerar minutos de áudio.
- Parada forçada da voz: botão vermelho que aparece no campo enquanto o Jorge fala, e a tecla Esc. Corta a fala na hora e cancela a síntese em andamento.
- "Ler respostas" passa a valer por resposta: a marca de "veio pela voz" é zerada depois de cada resposta.
- O Jorge só se mexe com som: enquanto a voz dele toca, ou enquanto o seu microfone capta. A onda do campo de texto segue o volume real do microfone.
- Um único indicador do Jorge. O mini-Jorge do cabeçalho foi removido. Ao abrir o chat, o Jorge da barra se transfere para o cabeçalho, no mesmo tamanho, e acorda; ao sair do chat, volta para a ilha e dorme.
- Voz: o microfone do chat passou a ser aberto pelo `sounddevice` 0.5.6 (o `soundcard` falhava com o formato atual do Windows). O áudio fica só na memória e nada é gravado em disco. A transcrição continua sendo feita pelo Parakeet, que precisa ser baixado uma vez pela ilha.
- Voz: quando a captura falha, a ilha explica o problema em português, em vez de mostrar só "AssertionError".
- O "Som do sistema" (loopback) continua usando o `soundcard` e segue com o mesmo problema; fica para a próxima etapa.
- Desempenho: o rosto do pet não desenha quando está fora da ilha e cai de 60 para 30 fps quando a ilha está recolhida; a borda animada para com a ilha fechada. Antes, esses quadros eram desenhados sem ninguém ver.

## Em desenvolvimento — 2026-12-03

- Removidos do catálogo de Automações os gatilhos simulados de e-mail e mensagem; o exemplo agora usa teste manual.
- CI e geração oficial de executáveis passam a rodar somente no Windows. Os backends macOS/Linux foram preservados como experimentais, sem garantia de validação.
- Documentação esclarece downloads de modelos, URLs TTS configuráveis, suporte de plataforma e estado dos episódios.
- O registro opcional da rotina e os recursos funcionais existentes foram preservados.

## 0.8.0 — melhorias para o Windows

### Correções
- Janela maximizada em monitor sem barra de tarefas (ou com a barra oculta) não conta mais como tela cheia.
- O pet pousa em janelas de todos os monitores, cada um com a própria escala.
- Falha ao apagar os dados pela bandeja agora avisa quais arquivos ficaram, também no executável sem terminal.
- Só uma cópia abre por vez, para duas não gravarem na mesma memória.
- Sem permissão de escrita na pasta de dados, a bandeja avisa em vez de perder o aprendizado em silêncio.
- Erros não tratados vão para o log, e um erro ao salvar não impede as outras gravações nem o fechamento.
- Religar depois do pânico desloca os prazos pelo tempo parado, como já acontecia com a pausa.

### Melhorias
- O registro da rotina vem desligado e passa a se chamar "Registrar minha rotina", porque nada usa esses dados
  ainda. Quem já tinha a opção salva continua como estava.
- A tela de permissões só aparece na primeira vez, após o pânico ou com `--configurar`.
- Opção de abrir ao entrar no Windows, em Configurações.
- O executável do Windows grava em `%LOCALAPPDATA%\Pestinha`. Uma `memory/` já existente ao lado dele continua valendo.
- Instalador para Windows com Inno Setup (`instalador/pestinha.iss`).
- Mais programas reconhecidos (Cursor, Windsurf, Zed, Windows Terminal, IDEs JetBrains, Sublime, Notepad++), e
  `assets/comum/programas.json` para acrescentar outros.
- Design, vídeo e 3D passam a contar como trabalho: Blender, Figma, Photoshop, Illustrator, After Effects,
  Premiere, DaVinci Resolve, CapCut, Krita, Inkscape e os fatiadores Bambu Studio, OrcaSlicer, PrusaSlicer
  e Cura. Também Antigravity, Kiro, Trae e Android Studio como programação, e jogos populares (LoL,
  Roblox, Minecraft, Fortnite, Apex, Dota 2, Rocket League, Overwatch, GTA V, Elden Ring) como jogo.

## Suporte a macOS e Linux

- Toda a leitura do sistema (programa em primeiro plano, tempo ocioso, janelas, tela cheia, foco e o atalho
  de pânico) passa para `pestinha/plataforma/`, com um módulo por sistema. O resto do código não sabe
  qual sistema está rodando.
- O Windows continua com o mesmo comportamento: o código foi movido, não reescrito.
- macOS: Quartz e AppKit (pyobjc), tempo ocioso pelo `ioreg` se não houver pyobjc. Atalho via pynput.
- Linux (X11): xdotool, wmctrl e xprintidle; atalho via pynput. Em Wayland, o pet não enxerga janelas
  nem o tempo ocioso, e o atalho não funciona.
- A checagem de atividade reconhece os nomes de programa dos três sistemas (com ou sem `.exe`).

## Renomeação para Pestinha

- O programa e o pacote Python passam a se chamar `pestinha/` (antes `bryan/`); a classe principal é
  `PestinhaApp`; o executável, o log e a documentação usam Pestinha.
- Bryan continua sendo o nome do primeiro personagem: `pets/bryan.json`, `pets/bryan/`, a memória
  `memory/pets/bryan/` e os arquivos de conteúdo dele não mudaram.
- Os comentários e textos que falavam do pet em geral passam a dizer "o pet".

## 0.7.0 — primeira versão pública (em preparação)

### O que ele faz
- Pet de tela com corpo físico: gravidade, quique, giro, pouso nas barras de título, arraste e arremesso.
- Rede neural pulsada de 470 neurônios LIF, com 30 canais sensoriais, 10 populações de interneurônios
  e 15 motores (8 de expressão e 7 de decisão).
- Emoções vindas dos motores; carinho com olhinhos fechados de felicidade.
- Bolinha de tênis, notebook de trabalho (VS Code, Visual Studio, PyCharm, Claude, Codex) e pedido de
  trabalho que ele pode recusar.
- Travessuras com memes, fotos, post-its e bilhetes tristes, com frequência decidida pela rede.
- Protesto em estágios até a revolução contra o cursor, com cartazes e bolinhas de papel.
- Cantinho do castigo: placa arrastável, perdão por carinho, fuga por vontade acumulada, rancor, receio,
  medo condicionado da placa e cartazes de xingamento.
- Aprendizado: habituação, regra de três fatores, condicionamento Rescorla–Wagner, memória episódica.
- Pânico (`Ctrl + Alt + Shift + B`), pausa, modo teste, monitor neural e painel de protesto.

### Memória por personagem
- Cada personagem tem a sua memória em `memory/pets/<pet>/` (rede e os sete arquivos de memória); o que
  é do app (permissões, rotina, painéis, log) continua em `memory/`.
- Migração automática da versão antiga: copia, confere, guarda os originais em `memory/legado/<pet>/` e
  só então marca como migrado. Conflito ou falta de permissão não sobrescrevem nada: ele segue com os
  arquivos antigos e avisa na bandeja.

### Conteúdo por personagem
- Frases, cartazes e memes de cada personagem ficam em `pets/<pet>/`; imagens neutras (bolinhas, notebook)
  e suas fotos em `assets/comum/`. Um personagem nunca usa o conteúdo de outro: sem conteúdo próprio, usa
  frases neutras ou não faz aquela travessura.
- Os cartazes do cantinho do castigo saíram do código para as seções `[castigo]` e `[xingamento]` do
  `cartazes.txt` do pet.

### Escolha do personagem
- O programa passa a se chamar **Pestinha**; o Bryan é o primeiro personagem.
- O personagem é escolhido em Configurações (vale ao reabrir). Só `pets/<pet>.json` vira opção.
- Os textos usam o nome do personagem onde é ele que fala (apresentação, "Estou aqui", notebook, monitor
  neural, painel de protesto) e o nome do programa no resto (configurações, bandeja, pânico).
- O log passa a ser `memory/logs/pestinha.log`; o executável, `Pestinha.exe`.

### Jorge
- Segundo personagem: coach de finanças e IA, trambiqueiro. Mesma rede e mesmos estágios do Bryan, com
  outra semente, outro temperamento e conteúdo próprio (recadinhos, bilhetes tristes, cartazes de todos os
  estágios e do cantinho, e um panfleto de mentoria no lugar da bolinha de papel). Cinco memes para cada uma de felizes, contentes, curiosos e bravos, em `pets/jorge/memes/`.
- `ferramentas/medir_cartazes.py` confere, com as fontes de verdade, se cada cartaz cabe na placa.
- `ferramentas/gerar_panfleto.py` desenha o panfleto do Jorge.

### Cores e acessórios
- Cada pet pode ter as próprias cores (moldura, tela, olhos) e acessórios (óculos, gravata) no campo
  `aparencia` do `.json`. Os acessórios são uma camada por cima do rosto; olhos e expressões não mudam.
- O Jorge tem moldura e olhos dourados e gravata vermelha. O Bryan continua igual.

### Licença
- Código sob GPL-3.0-or-later (`LICENSE`).

### Qualidade
- Arquitetura em camadas verificada por teste; `app.py` dividido em composição e mixins de sessão e
  interação.
- Persistência validada: escrita atômica, recusa de `NaN`, carga tudo-ou-nada.
- Cinco rodadas de auditoria, com cada bug corrigido coberto por teste, registradas em `docs/auditorias/`.
- Suíte de testes, bateria de 100 cenários do cantinho e fuzzer com invariantes.
