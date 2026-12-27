/* Hub da ilha: painel igual ao hub do Coucou (lateral com grupos, página à direita).
   Cada função mostra o que faz e se está ativa ou desligada; ligar/desligar grava na permissão.
   Inspirado na janela de configurações do Coucou (grupos Flow / Notch); código próprio. */
(function () {
  'use strict';

  const $ = (s, r = document) => r.querySelector(s);
  const el = (tag, cls, texto) => {
    const n = document.createElement(tag);
    if (cls) n.className = cls;
    if (texto != null) n.textContent = texto;
    return n;
  };
  const ABAS = [
    ['musica', 'Música', 'Título, letra e controles do Spotify.'],
    ['busca', 'Busca', 'Apps, configurações e arquivos recentes.'],
    ['tradutor', 'Tradutor', 'Tradução rápida de texto entre nove idiomas.'],
    ['ia', 'IA', 'Atalhos para ChatGPT, Claude, Gemini e outros, no navegador.'],
    ['calendario', 'Calendário', 'Mês e lembretes escritos em linguagem natural.'],
    ['notas', 'Notas', 'Um bloco de texto que se salva sozinho.'],
    ['prateleira', 'Prateleira', 'Solte fotos e arquivos na ilha e leve-os depois.'],
    ['wallpapers', 'Wallpapers', 'Fotos livres, suas imagens e o Wallpaper Engine local.'],
    ['clipboard', 'Clipboard', 'Histórico do que você copia (só texto).'],
    ['controles', 'Controles rápidos', 'Volume, mudo, brilho e atalhos para as Configurações.'],
    ['tempo', 'Tempo de tela', 'Quanto tempo cada programa ficou em uso.'],
    ['tarefas', 'Tarefas', 'Processos que mais usam CPU e memória, com opção de encerrar.'],
    ['ferramentas', 'Ferramentas', 'Capturas e conversão local de imagens; áudio/vídeo com FFmpeg.'],
    ['notificacoes', 'Notificações', 'Notificações recebidas pelo Windows; exige identidade MSIX.'],
    ['chat', 'Chat do Núcleo', 'Conversa com o Núcleo dentro da compacta: bolhas, anexos, voz e modelos.'],
    ['monitor', 'Monitor', 'Espectro do som, gráfico de atividade e falas do narrador.'],
    ['som', 'Gravador', 'Captura do som do sistema, cronômetro e momentos marcados.'],
    ['painel', 'Painel do pet', 'Estado do pet, interruptores e aparência da ilha.'],
    ['grade', 'Widgets', 'Grade de cartões e informações rápidas.'],
    ['fluxos', 'Fluxos', 'Persona do pet e automações em diagrama.'],
    ['cerebro', 'Cérebro', 'Mapa visual da memória do pet.'],
  ];
  const PAGINAS = [
    ['monitor', 'Monitor', 'Espectro, gráficos de atividade e narrador.', 'monitor'],
    ['som', 'Gravador', 'Captura do som do sistema, cronômetro e marcas.', 'som'],
    ['grade', 'Widgets', 'Grade de cartões e informações rápidas.', 'grade'],
    ['fluxos', 'Fluxos', 'Ditado, regras e automações.', 'fluxos'],
    ['cerebro', 'Cérebro', 'Memória visual em grafo.', 'cerebro'],
    ['painel', 'Controles', 'Estado do pet, interruptores e aparência.', 'painel'],
    ['neural', 'Monitor neural', 'Janela flutuante com atividade neural.', 'neural'],
    ['chat', 'Chat com Núcleo', 'Conversa local, voz e análise de imagens.', 'chat'],
    ['musica', 'Música', 'Spotify, controles e letras sincronizadas.', 'musica'],
    ['busca', 'Busca', 'Apps, configurações, arquivos e recentes.', 'busca'],
    ['ia', 'Atalhos de IA', 'Acesso rápido aos serviços de IA.', 'ia'],
    ['calendario', 'Calendário', 'Calendário e lembretes em linguagem natural.', 'calendario'],
    ['notas', 'Notas', 'Bloco de notas local com salvamento automático.', 'notas'],
    ['prateleira', 'Prateleira', 'Envie, organize e recupere fotos e arquivos.', 'prateleira'],
    ['wallpapers', 'Wallpapers', 'Escolha de imagens e fundos locais.', 'wallpapers'],
    ['clipboard', 'Clipboard', 'Histórico local de texto copiado.', 'clipboard'],
    ['controles', 'Controles rápidos', 'Volume, brilho e atalhos do sistema.', 'controles'],
    ['tempo', 'Tempo de tela', 'Resumo de uso dos aplicativos.', 'tempo'],
    ['tarefas', 'Tarefas', 'Uso de CPU e memória por processo.', 'tarefas'],
    ['tradutor', 'Tradutor', 'Tradução rápida de textos.', 'tradutor'],
  ];
  const PAGINAS_GRUPO = {
    id: 'paginas', nome: 'Funções', sub: 'Tudo o que o Pestinha faz, com um exemplo de cada. Clique num painel para ver os detalhes.',
    itens: PAGINAS.map(([id, titulo, desc]) => ({
      id, titulo, desc, ligado: e => (e.home_atalhos || []).includes(id),
    })),
  };

  const GRUPOS = [
    {
      id: 'bryan', nome: () => nomePet(), sub: 'O pet que mora na sua tela: quem ele é, o que pode fazer e como brinca.',
      itens: [
        { tipo: 'pessoa', secao: '', chave: 'pet', titulo: () => nomePet(), ligado: () => true,
          desc: 'O pet que vive na sua tela. Cutuque ou faça carinho daqui, sem precisar caçar ele.',
          botoes: [{ rotulo: 'Cutucar', acao: () => { const p = G && G.ponte(); if (p) p.mascote_interacao('cutucada'); } },
                   { rotulo: 'Carinho', acao: () => { const p = G && G.ponte(); if (p) p.mascote_interacao('carinho'); } },
                   { rotulo: 'Emoções e fluxos', acao: () => { if (G) G.mostrarVista('fluxos'); } },
                   { rotulo: 'Memória', acao: () => { if (G) G.mostrarVista('cerebro'); } }] },
        { tipo: 'destaques', secao: '', ligado: () => true },
        { chave: 'pet_na_tela', titulo: 'Bryan na tela', ligado: e => e.pet_na_tela !== false,
          desc: 'Desligado, ele sai da tela e a ilha continua funcionando. Com "Um persona só", ele fica na ilha até você usar "Sair da ilha" ou puxar o rostinho dele para baixo.' },
        { tipo: 'pet', secao: '', chave: 'pet', titulo: 'Personagem', ligado: () => true,
          desc: 'Escolhe o pet. Ele troca na próxima vez que o Pestinha abrir; cada um tem a própria memória.' },
        { chave: 'ativo', titulo: 'Pestinha ligado', ligado: e => e.ativo !== false,
          desc: 'Desligado, o pet para de agir até você ligar de novo. O pânico também desliga por aqui.' },
        { chave: 'pausado', titulo: 'Pausar o pet', ligado: e => !!e.pausado,
          desc: 'Congela ele onde está, até você retomar.' },
        { chave: 'ilha_solo', titulo: 'Um persona só (mora na ilha)', ligado: e => !!e.ilha_solo,
          desc: 'Ele dorme na ilha e recupera energia. Arraste o rostinho para acordá-lo; cansado, ele volta.' },
        { chave: 'travessuras', titulo: 'Travessuras', ligado: e => !!e.travessuras,
          desc: 'Interruptor geral: sem ele, nada de memes, fotos ou bilhetes.' },
        { chave: 'memes', titulo: 'Trazer memes', ligado: e => e.memes !== false, depende: 'travessuras',
          desc: 'Imagens de pets/<pet>/memes/<emoção>/.' },
        { chave: 'fotos', titulo: 'Trazer fotos', ligado: e => !!e.fotos, depende: 'travessuras',
          desc: 'Imagens de assets/comum/fotos/.' },
        { chave: 'bilhetes', titulo: 'Deixar bilhetes', ligado: e => e.bilhetes !== false, depende: 'travessuras',
          desc: 'Post-its com frases de pets/<pet>/recadinhos.txt.' },
        { chave: 'cutucar', titulo: 'Cutucar', ligado: e => e.cutucar !== false,
          desc: 'Clicar nele é uma cutucada, e ele reage.' },
        { chave: 'carinho', titulo: 'Carinho e aprendizado', ligado: e => e.permissao_carinho !== false,
          desc: 'Passar o mouse para lá e para cá em cima dele é carinho. Ele aprende a gostar do que estava acontecendo quando ganhou carinho.' },
        { chave: 'arrastar', titulo: 'Arrastar e arremessar', ligado: e => e.arrastar !== false,
          desc: 'Segurar, girar com a rodinha e jogar longe.' },
        { chave: 'pousar_janelas', titulo: 'Pousar em janelas', ligado: e => e.pousar_janelas !== false,
          desc: 'Solto no ar, ele pode cair em cima da barra de título.' },
        { chave: 'bolinha', titulo: 'Bolinha', ligado: e => e.bolinha !== false,
          desc: 'Uma bolinha para ele brincar. Levar ela para longe pode deixá-lo triste, bravo ou ir atrás.' },
        { chave: 'fogos', titulo: 'Fogos de artifício', ligado: e => e.fogos !== false,
          desc: 'Quando ele fica feliz de verdade, a alegria da rede pode soltar um fogo.' },
        { chave: 'voz', titulo: 'Falar em voz alta', ligado: e => !!e.voz,
          desc: 'Ele comenta o que sente com frases de pets/<pet>/falas. Nada sai para a internet.' },
        { tipo: 'escolha', chave: 'voz_modo', titulo: 'Como ele fala', ligado: () => true,
          desc: 'A voz das frases dele: a do Windows, um servidor TTS local ou uma LLM local.',
          opcoes: [['sistema', 'Voz do Windows'], ['tts', 'TTS local'], ['llm', 'LLM local']],
          valor: e => e.voz_modo || 'sistema' },
        { chave: 'segundo_celebro', titulo: 'Segundo cérebro (Obsidian)', ligado: e => !!e.segundo_celebro,
          desc: 'Escreve o diário do dia e o que ele aprendeu em Markdown no seu vault. Ele só escreve, nunca lê.' },
        { tipo: 'vault', chave: 'segundo_celebro_pasta', titulo: 'Pasta do vault', ligado: () => true },
        { chave: 'modo_teste', titulo: 'Modo teste', ligado: e => !!e.modo_teste,
          desc: 'Tempos curtos: travessuras e emoções acontecem em segundos. Só para desenvolvimento.' },
        { chave: 'mostrar_emocao', titulo: 'Mostrar nome da emoção', ligado: e => !!e.mostrar_emocao, depende: 'modo_teste',
          desc: 'Texto pequeno embaixo dele, só no modo teste.' },
      ],
    },
    {
      id: 'jorge', nome: () => nomeMente(), sub: 'A mente que conversa: escuta, visão, voz e o que ela pode analisar.',
      itens: [
        { tipo: 'pessoa', secao: '', chave: 'jorge', titulo: () => nomeMente(), ligado: () => true,
          desc: 'A mente do Pestinha: conversa por voz e pelo chat. Abre o chat com ela.',
          botoes: [{ rotulo: 'Conversar', acao: () => { if (G) G.mostrarVista('chat'); } }] },
        { tipo: 'pet', secao: '', chave: 'pet_mente', titulo: 'Quem é a mente', ligado: () => true,
          campo: 'pet_mente',
          desc: 'Qual persona fala pela IA no chat e no narrador; cada um tem a própria personalidade.' },
        { chave: 'escuta_jorge', titulo: 'Ouvir "Ok Nucleo" o tempo todo', ligado: e => e.escuta_jorge !== false,
          desc: 'O microfone fica aberto e só age em frases que começam com "Ok Núcleo" (ações no PC) ou "Ok chat" (mensagem para o Devin no chat). Nenhum áudio é gravado em disco.' },
        { chave: 'voz_conversa_continua', titulo: 'Conversa contínua', ligado: e => !!e.voz_conversa_continua,
          desc: 'Depois de responder, ele segue ouvindo por 2 minutos sem "Ok Núcleo". Desligado (padrão), só age quando você o chama ou quando ele acabou de perguntar algo.' },
        { chave: 'jorge_visao', titulo: 'Analisar imagens', ligado: e => e.jorge_visao !== false,
          desc: 'Anexe, cole ou solte uma imagem no chat e o Núcleo analisa com o modelo local. Precisa de um modelo com visão (ex.: llava, qwen2.5vl ou gemma3).' },
        { chave: 'mente_llm', titulo: 'Responde pela IA', ligado: e => e.mente_llm !== false,
          desc: 'Desligado, o chat e o narrador param de consultar o modelo — ele fica quieto.' },
        { chave: 'ia_arquivos', titulo: 'IA pode criar arquivos', ligado: e => e.ia_arquivos !== false,
          desc: 'O chat pode materializar arquivos gerados pela IA em ~/Downloads/Pestinha.' },
        { chave: 'narrador', titulo: 'Narrador comenta', ligado: e => e.narrador !== false,
          desc: 'Ele comenta o que acontece no cartão do narrador, quando você pede.' },
        { chave: 'offline', titulo: 'Modo avião (sem Ollama)', ligado: e => !!e.offline,
          desc: 'Corta toda consulta ao modelo local, até você desligar. Cancela respostas em andamento.' },
        { chave: 'vozid', titulo: 'Só a sua voz (Voice ID)', ligado: e => !!e.vozid,
          desc: 'Ignora outras pessoas falando "Ok Núcleo". Diga "aprende minha voz" e fale 3 frases para ele gravar seu timbre; "esquece minha voz" apaga.' },
        { chave: 'piloto', titulo: 'Modo Piloto', ligado: e => !!e.piloto,
          desc: 'O Núcleo dirige a tela sozinho. "Ok Núcleo, modo piloto" liga o modo: depois é só falar a ordem. "Sair do piloto", Esc duas vezes, mexer o mouse ou 2 minutos parado encerram.' },
      ],
    },
    {
      id: 'musica', nome: 'Música', sub: 'Quando você toca uma música no Spotify, a ilha entra no modo música.',
      itens: [
        { chave: 'ilha_midia', titulo: 'Cartão de música', ligado: e => e.ilha_midia !== false,
          desc: 'Mostra o Spotify na ilha: título, progresso, controles e volume. Desligado, a música some da ilha.' },
        { chave: 'ilha_musica_auto', titulo: 'Modo música automático', ligado: e => e.ilha_musica_auto !== false,
          desc: 'Ao dar play, a cápsula vira o cartão da música (nota, título e a linha atual da letra) sem precisar de botão.' },
        { chave: 'letras_online', titulo: 'Letras com tempo (LRCLIB)', ligado: e => !!e.letras_online,
          desc: 'Busca a letra de cada faixa com o tempo de cada linha. Envia título, artista e duração ao lrclib.net. Desligado, usa a letra que o próprio Spotify mostra.' },
      ],
    },
    {
      id: 'ilha', nome: 'Ilha', sub: 'A forma da cápsula e o que aparece nela.',
      itens: [
        { chave: 'ilha_mascote', titulo: 'Rosto do pet', ligado: e => e.ilha_mascote !== false,
          desc: 'O rosto do pet ao lado do núcleo. Durante a música ele some para dar espaço.' },
        { chave: 'ilha_relogio', titulo: 'Data e hora', ligado: e => e.ilha_relogio !== false,
          desc: 'Data e hora nas pontas da cápsula.' },
        { chave: 'ilha_ocultar_sozinha', titulo: 'Ocultar sozinha', ligado: e => e.ilha_ocultar_sozinha !== false,
          desc: 'Sem uso por 5 minutos, a ilha vira a faixa do rodapé. Passar o mouse nela espia.' },
      ],
    },
    {
      id: 'dock', nome: 'Dock', sub: 'A faixa de apps no rodapé ou na lateral da tela.',
      itens: [],
    },
    {
      id: 'ias', nome: 'IAs e modelos', sub: 'Chaves de API, modelos locais e CLIs de IA instaladas no PC.',
      itens: [],
    },
    {
      id: 'abas', nome: 'Abas da ilha', sub: 'Quais funções aparecem na faixa de ícones da ilha compacta.',
      itens: ABAS.map(([aba, titulo, desc]) => ({
        chave: 'aba:' + aba, titulo, desc, ligado: e => (e.compacta_abas || []).includes(aba),
      })),
    },
    {
      id: 'nucleo', nome: 'Agente', sub: 'O que o agente faz de graça, o que pergunta uma vez e o que sempre pergunta.',
      itens: [],
    },
    {
      id: 'historico', nome: 'Histórico', sub: 'O que o Núcleo fez e os pedidos que ele não soube fazer.',
      itens: [],
    },
    {
      id: 'canais', nome: 'Telegram e WhatsApp', sub: 'Mande mensagens ao Núcleo pelo celular. Siga o passo a passo abaixo.',
      itens: [
        { chave: 'telegram_ativo', titulo: 'Canal Telegram', ligado: e => !!e.telegram_ativo,
          desc: 'Um bot seu recebe e responde mensagens — o Núcleo inteiro responde de longe, até por voz.' },
        { tipo: 'texto', chave: 'telegram_token', titulo: 'Token do bot Telegram', ligado: e => !!e.telegram_token_set,
          desc: 'O que o @BotFather deu. Fica só em memory/permissions.json; nunca volta para a tela.',
          placeholder: '123456:ABC-DEF…', valor: () => '' },
        { tipo: 'texto', chave: 'telegram_chats', titulo: 'Chats autorizados', ligado: e => !!e.telegram_chats,
          desc: 'IDs de chat que podem falar com o Núcleo, separados por vírgula. Vazio = ninguém: mande um oi ao bot e ele responde seu ID.',
          placeholder: 'Ex.: 123456789, 987654321', valor: e => e.telegram_chats || '' },
        { chave: 'whatsapp_canal', titulo: 'Canal WhatsApp', ligado: e => !!e.whatsapp_canal,
          desc: 'Recebe e responde no seu WhatsApp por uma ponte local. Precisa de Node.js; o QR aparece no chat.' },
        { tipo: 'texto', chave: 'whatsapp_chats', titulo: 'Quem pode comandar', ligado: e => !!e.whatsapp_chats,
          desc: 'Vazio = só o chat "Você" (escrever para si mesmo). Liste jids/números para autorizar contatos.',
          placeholder: 'Ex.: 5511999999999, 5511888888888@s.whatsapp.net', valor: e => e.whatsapp_chats || '' },
      ],
    },
    {
      id: 'aparencia', nome: 'Aparência e temas', sub: 'Como o Pestinha se apresenta. Skins e cores chegam na próxima etapa.',
      itens: [
        { chave: 'tela_cheia', titulo: 'Aparecer em tela cheia', ligado: e => !!e.tela_cheia,
          desc: 'Experimental. Desligado, ele some em jogos, vídeos e apresentações.' },
        { tipo: 'breve', secao: 'Em breve', titulo: 'Skins do fantasma', ligado: () => true, desc: 'Roupas, formatos e rostos para o fantasminha.' },
        { tipo: 'breve', secao: 'Em breve', titulo: 'Cores do Hub', ligado: () => true, desc: 'Temas para este painel.' },
        { tipo: 'breve', secao: 'Em breve', titulo: 'Cores da ilha', ligado: () => true, desc: 'Fundo, destaque e barra de abas.' },
      ],
    },
    {
      id: 'bemestar', nome: 'Bem-estar e rotina', sub: 'O seu dia: rotina, tempo de tela, lembretes e clima.',
      itens: [
        { chave: 'lembrete_agua', titulo: 'Lembrar de beber água', ligado: e => !!e.lembrete_agua,
          desc: 'Um aviso a cada 45 minutos de uso. Se você sair da mesa por 5 minutos, a contagem recomeça.' },
        { chave: 'lembrete_pausa', titulo: 'Lembrar de fazer pausa', ligado: e => !!e.lembrete_pausa,
          desc: 'Depois de uma hora seguida no PC, ele sugere levantar e se esticar.' },
        { chave: 'lembrete_olhos', titulo: 'Descanso dos olhos (20-20-20)', ligado: e => !!e.lembrete_olhos,
          desc: 'A cada 20 minutos, olhar para longe por 20 segundos.' },
        { chave: 'rotina', titulo: 'Registrar minha rotina', ligado: e => !!e.rotina,
          desc: 'Grava 1 linha por minuto em timeline.csv: hora, categoria e trocas de programa. Nunca títulos, sites ou conteúdo.' },
        { tipo: 'texto', chave: 'clima_cidade', titulo: 'Cidade do clima', ligado: e => !!e.clima_cidade,
          desc: 'Cidade usada no resumo do dia e quando você pergunta o tempo sem dizer onde.',
          placeholder: 'Ex.: Recife', valor: e => e.clima_cidade || '' },
        { tipo: 'atalho', secao: 'Atalhos', titulo: 'Tempo de tela', destino: 'tempo', ligado: () => true, desc: 'Quanto tempo cada programa ficou em uso hoje.' },
        { tipo: 'atalho', secao: 'Atalhos', titulo: 'Calendário e lembretes', destino: 'calendario', ligado: () => true, desc: 'Lembretes escritos como você fala: água, remédio, pausa.' },
      ],
    },
    {
      id: 'sistema', nome: 'Privacidade e sistema', sub: 'O que abre com o Windows e o que fica guardado no seu PC.',
      itens: [
        { chave: 'inicio_windows', titulo: 'Abrir ao entrar no Windows', ligado: e => !!e.inicio_windows,
          desc: 'O Pestinha abre sozinho quando você entra no Windows.' },
        { chave: 'clipboard_historico', titulo: 'Histórico do clipboard', ligado: e => !!e.clipboard_historico,
          desc: 'Guarda o texto que você copia, até 60 itens, em memory/clipboard.json. Não ligue se copia senhas.' },
      ],
    },
    PAGINAS_GRUPO,
  ];
  // o menu lateral por assunto: [título da categoria, grupos]
  const MENU = [['', ['paginas']], ['Inteligência virtual', ['ias', 'nucleo', 'historico']],
    ['Meu pet', ['bryan', 'jorge']], ['Visual', ['ilha', 'abas', 'dock', 'aparencia']], ['Mídia', ['musica']],
    ['Bem-estar', ['bemestar']], ['Conexões', ['canais']], ['Sistema', ['sistema']]];

  let G = null, grupo = 'paginas', estado = {}, inicioSig = null;
  const pendentes = new Map();

  // o nome das abas de persona segue o personagem escolhido (Bryan/Jorge podem trocar de lugar)
  const nomePet = () => (estado.pets || []).find(p => p.id === estado.pet_escolhido)?.nome || 'Bryan';
  const nomeMente = () => (estado.pets || []).find(p => p.id === estado.pet_mente)?.nome || 'Jorge';
  const nomeGrupo = g => typeof g.nome === 'function' ? g.nome() : g.nome;

  function enviarDefinicao(chave, valor) {
    const ponte = G && G.ponte();
    if (!ponte) {
      pendentes.set(chave, valor);
      return;
    }
    ponte.hub_definir(chave, valor);
  }

  function enviarPendentes() {
    const ponte = G && G.ponte();
    if (!ponte) return;
    for (const [chave, valor] of pendentes) ponte.hub_definir(chave, valor);
    pendentes.clear();
  }

  function valorNovo(item, ligadoAgora) {
    if (item.chave === 'ilha_estilo') return ligadoAgora ? item.valorDesligado : item.valorLigado;
    if (item.chave.startsWith('aba:')) {
      const aba = item.chave.slice(4);
      const atuais = new Set(estado.compacta_abas || []);
      ligadoAgora ? atuais.delete(aba) : atuais.add(aba);
      return ABAS.map(a => a[0]).filter(a => atuais.has(a)).join(',');
    }
    return String(!ligadoAgora);
  }

  function alternar(item) {
    const ligado = item.ligado(estado);
    const valor = valorNovo(item, ligado);
    let chave = item.chave;
    if (chave.startsWith('aba:')) {
      chave = 'compacta_abas';
      estado = { ...estado, compacta_abas: valor.split(',').filter(Boolean) };
    } else if (chave === 'ilha_estilo') {
      estado = { ...estado, ilha_estilo: valor };
      if (G) G.definirEstilo(valor);
    } else {
      estado = { ...estado, [chave]: valor === 'true' };
    }
    pintar();
    enviarDefinicao(chave, valor);
  }

  function alternarInicio(item) {
    const atuais = new Set(estado.home_atalhos || []);
    atuais.has(item.id) ? atuais.delete(item.id) : atuais.add(item.id);
    estado = { ...estado, home_atalhos: PAGINAS.filter(p => atuais.has(p[0])).map(p => p[0]) };
    enviarDefinicao('home_atalhos', estado.home_atalhos.join(','));
    pintar();
  }

  function abrirAba(destino) {
    if (!G) return;
    G.mostrarVista('compacto');
    if (window.nucleoCompacta) window.nucleoCompacta.mostrarAba(destino);
  }

  function abrirPagina(item) {
    if (!G) return;
    const pagina = PAGINAS.find(p => p[0] === item.id);
    if (!pagina) return;
    const destino = pagina[3];
    G.abrir(true);
    if (['busca', 'ia', 'calendario', 'notas', 'prateleira', 'wallpapers', 'clipboard',
      'controles', 'tempo', 'tarefas'].includes(destino)) {
      G.mostrarVista('compacto');
      if (window.nucleoCompacta) window.nucleoCompacta.mostrarAba(destino);
    } else if (destino === 'neural') {
      G.mostrarVista('hub');
      if (G.ponte()) G.ponte().painel('neural');
    } else {
      G.mostrarVista(destino === 'chat' ? 'chat' : destino);
    }
  }

  function pintarPaginas() {
    const lista = $('#hub-lista');
    lista.classList.add('paginas');
    window.hubFuncoes.pintar(lista, {
      estado: () => estado,
      icone: iconeFuncao,
      perguntar: f => explicar(f.nome, f.frase, f.chave, f.chave ? (f.padrao ? estado[f.chave] !== false : !!estado[f.chave]) : undefined),
      alternar: (f, ligado) => alternar({ chave: f.chave, ligado: () => ligado }),
      alternarInicio: id => alternarInicio({ id }),
      abrir: destino => (PAGINAS.some(p => p[0] === destino) ? abrirPagina({ id: destino }) : abrirAba(destino)),
    });
  }

  // Um quadrado colorido por grupo (padrão Coucou: chip arredondado + glifo),
  // cor combinando com a do fantasma do grupo no banner.
  const ICONES = {
    aparencia: ['#ff9ec2', '<path d="M12 3a9 9 0 1 0 0 18c1.5 0 2-1 1.5-2s0-2 1.5-2h2a4 4 0 0 0 4-4c0-5.5-4-10-9-10z"/><circle cx="8" cy="10" r="1"/><circle cx="12" cy="7.5" r="1"/><circle cx="16" cy="10" r="1"/>'],
    bemestar:  ['#5ee9b5', '<path d="M12 20s-7-4.4-7-10a4 4 0 0 1 7-2.6A4 4 0 0 1 19 10c0 5.6-7 10-7 10z"/>'],
    sistema:   ['#cfd6e4', '<path d="M12 3l7 3v6c0 4.5-3 7.5-7 9-4-1.5-7-4.5-7-9V6z"/>'],
    bryan:     ['#7ee0a3', '<path d="M6 20v-9.5a6 6 0 0 1 12 0V20l-2-1.5-2 1.5-2-1.5-2 1.5-2-1.5z"/><circle cx="10" cy="10.5" r="1.1" fill="currentColor" stroke="none"/><circle cx="14" cy="10.5" r="1.1" fill="currentColor" stroke="none"/>'],
    musica:    ['#7ee0a3', '<path d="M9 18V6l10-2v11"/><circle cx="7" cy="18" r="2.2"/><circle cx="17" cy="15" r="2.2"/>'],
    ilha:      ['#8fc2ff', '<rect x="3" y="9" width="18" height="6.5" rx="3.2"/>'],
    dock:      ['#ffb08c', '<rect x="4" y="5" width="4" height="4" rx="1"/><rect x="10" y="5" width="4" height="4" rx="1"/><rect x="16" y="5" width="4" height="4" rx="1"/><path d="M3.5 14.5h17"/>'],
    jorge:     ['#ffe08c', '<path d="M6 20v-9.5a6 6 0 0 1 12 0V20l-2-1.5-2 1.5-2-1.5-2 1.5-2-1.5z"/><circle cx="10" cy="10.5" r="1.1" fill="currentColor" stroke="none"/><circle cx="14" cy="10.5" r="1.1" fill="currentColor" stroke="none"/>'],
    abas:      ['#8ce6e0', '<rect x="3" y="5" width="9" height="7.5" rx="2"/><rect x="12" y="11" width="9" height="7.5" rx="2"/>'],
    nucleo:    ['#ff9ec2', '<circle cx="12" cy="12" r="8"/><circle cx="12" cy="12" r="3"/>'],
    historico: ['#cfd6e4', '<circle cx="12" cy="12" r="8"/><path d="M12 7.5V12l3.5 2"/>'],
    ias:       ['#86a5ff', '<rect x="7" y="7" width="10" height="10" rx="2"/><path d="M12 2.5v2.5M12 19v2.5M2.5 12H5M19 12h2.5M9 2.5v2.5M15 2.5v2.5M9 19v2.5M15 19v2.5M2.5 9H5M2.5 15H5M19 9h2.5M19 15h2.5"/>'],
    outras:    ['#b8f0c4', '<path d="M12 5v14M5 12h14"/>'],
    canais:    ['#8ce6e0', '<path d="M4 5h16v11H9l-5 4z"/><path d="M8 9.5h8M8 12.5h5"/>'],
    paginas:   ['#fcf8f2', '<rect x="4" y="4" width="6.5" height="6.5" rx="1.5"/><rect x="13.5" y="4" width="6.5" height="6.5" rx="1.5"/><rect x="4" y="13.5" width="6.5" height="6.5" rx="1.5"/><rect x="13.5" y="13.5" width="6.5" height="6.5" rx="1.5"/>'],
  };

  // Chip colorido por item de configuração — cada função ganha cara própria
  const ICONE_CHAVE = {
    ativo: ['#5ee9b5', '<path d="M12 3v8"/><path d="M6.4 6.6a8 8 0 1 0 11.2 0"/>'],
    inicio_windows: ['#86a5ff', '<rect x="4" y="4" width="16" height="12" rx="2"/><path d="M9 20h6"/>'],
    travessuras: ['#f7b32b', '<path d="M12 3l1.8 4.7 4.7 1.8-4.7 1.8L12 16l-1.8-4.7-4.7-1.8 4.7-1.8z"/><path d="M18.5 15.5l.8 2.2 2.2.8-2.2.8-.8 2.2-.8-2.2-2.2-.8 2.2-.8z"/>'],
    memes: ['#ffb08c', '<circle cx="12" cy="12" r="8"/><path d="M8.5 14.2c1 1.5 2.2 2.2 3.5 2.2s2.5-.7 3.5-2.2"/><path d="M9 10h.01M15 10h.01"/>'],
    fotos: ['#7ee0a3', '<rect x="4" y="5" width="16" height="14" rx="2"/><circle cx="9" cy="10" r="1.5"/><path d="M4.5 17l4.5-4 3 3 3.5-3.5 4 4"/>'],
    bilhetes: ['#ffe08c', '<rect x="5" y="4" width="14" height="16" rx="2"/><path d="M8.5 9h7M8.5 13h5"/>'],
    cutucar: ['#8fc2ff', '<path d="M6.5 3.5 18 12.5l-5.3.7 3.5 5.8-2.8 1.7-3.4-5.8-3.5 4z"/>'],
    carinho: ['#ff9ec2', '<path d="M12 20.5C7 16 3.4 12.8 3.4 8.9 3.4 6.3 5.4 4.5 7.7 4.5c1.6 0 3.2.9 4.3 2.5 1.1-1.6 2.7-2.5 4.3-2.5 2.3 0 4.3 1.8 4.3 4.4 0 3.9-3.6 7.1-8.6 11.6z"/>'],
    arrastar: ['#cfd6e4', '<path d="M12 3v18M3 12h18"/><path d="M12 3l-2.5 2.5M12 3l2.5 2.5M12 21l-2.5-2.5M12 21l2.5-2.5M3 12l2.5-2.5M3 12l2.5 2.5M21 12l-2.5-2.5M21 12l-2.5 2.5"/>'],
    pousar_janelas: ['#8ce6e0', '<rect x="4" y="5" width="16" height="13" rx="2"/><path d="M4 9.5h16"/><path d="M6.7 7.3h.01M9.5 7.3h.01"/>'],
    ilha_midia: ['#7ee0a3', '<rect x="3" y="6" width="18" height="12" rx="3"/><path d="M10 9.5v5l4.5-2.5z" fill="currentColor" stroke="none"/>'],
    ilha_musica_auto: ['#f7b32b', '<path d="M13 3 5.5 13.5h4.7L9 21l8.5-10.5h-4.7z"/>'],
    letras_online: ['#c9a6ff', '<path d="M5 6.5h14M5 10.5h10M5 14.5h14M5 18.5h7"/>'],
    ilha_estilo: ['#8fc2ff', '<rect x="3" y="4" width="18" height="16" rx="3"/><path d="M3 10h18"/>'],
    ilha_mascote: ['#ffe08c', '<path d="M6 20v-9.5a6 6 0 0 1 12 0V20l-2-1.5-2 1.5-2-1.5-2 1.5-2-1.5z"/><circle cx="10" cy="10.5" r="1.1" fill="currentColor" stroke="none"/><circle cx="14" cy="10.5" r="1.1" fill="currentColor" stroke="none"/>'],
    ilha_relogio: ['#cfd6e4', '<circle cx="12" cy="12" r="8"/><path d="M12 7.5V12l3.5 2"/>'],
    ilha_ocultar_sozinha: ['#cfd6e4', '<path d="M4 4l16 16M6.4 6.9C4.2 8.3 2.7 10.3 2 12c1.2 3.1 5.2 7 10 7 1.6 0 3.1-.4 4.4-1M9.7 5.3A9.4 9.4 0 0 1 12 5c4.8 0 8.8 3.9 10 7-.5 1.4-1.6 3-3.1 4.2"/><path d="M9.5 12a2.5 2.5 0 0 0 4 2"/>'],
    escuta_jorge: ['#ffe08c', '<rect x="9" y="3" width="6" height="10" rx="3"/><path d="M5.5 11a6.5 6.5 0 0 0 13 0M12 17.5V21"/>'],
    jorge_visao: ['#8fc2ff', '<path d="M2.5 12C3.8 8.7 7.6 5.5 12 5.5s8.2 3.2 9.5 6.5c-1.3 3.3-5.1 6.5-9.5 6.5S3.8 15.3 2.5 12z"/><circle cx="12" cy="12" r="3"/>'],
    clipboard_historico: ['#b8f0c4', '<rect x="6" y="4" width="12" height="17" rx="2"/><path d="M9 4a3 3 0 0 1 6 0M9 11h6M9 15h4"/>'],
    clima_cidade: ['#8ce6e0', '<path d="M12 21s-6.5-5.7-6.5-11a6.5 6.5 0 0 1 13 0c0 5.3-6.5 11-6.5 11z"/><circle cx="12" cy="10" r="2.4"/>'],
    pet_na_tela: ['#7ee0a3', '<rect x="3" y="4" width="18" height="13" rx="2"/><path d="M8 21h8M12 17v4"/><circle cx="10" cy="10" r="1"/><circle cx="14" cy="10" r="1"/>'],
    lembrete_agua: ['#8fc2ff', '<path d="M12 3s6 6.5 6 11a6 6 0 0 1-12 0c0-4.5 6-11 6-11z"/>'],
    lembrete_pausa: ['#ffb08c', '<path d="M5 8h11v6a5 5 0 0 1-11 0zM16 9h2a2.5 2.5 0 0 1 0 5h-2M8 2.5v3M12 2.5v3"/>'],
    lembrete_olhos: ['#c9a6ff', '<path d="M2.5 12C3.8 8.7 7.6 5.5 12 5.5s8.2 3.2 9.5 6.5c-1.3 3.3-5.1 6.5-9.5 6.5S3.8 15.3 2.5 12z"/><circle cx="12" cy="12" r="3"/>'],
    pausado: ['#cfd6e4', '<path d="M9 5v14M15 5v14"/>'],
    ilha_solo: ['#8ce6e0', '<circle cx="12" cy="9" r="3.5"/><path d="M5 20c1.5-3.5 4-5 7-5s5.5 1.5 7 5"/><path d="M9 9h.01M15 9h.01"/>'],
    bolinha: ['#ffb08c', '<circle cx="12" cy="12" r="8"/><path d="M12 4c3 2 5 5 5 8s-2 6-5 8M12 4c-3 2-5 5-5 8s2 6 5 8"/>'],
    fogos: ['#f7b32b', '<path d="M12 14v7M12 14c-2-2-5-2-6.5.5M12 14c2-2 5-2 6.5.5M12 14V4"/><circle cx="12" cy="3" r="1"/><path d="M6 7l1.5 1.5M18 7l-1.5 1.5"/>'],
    tela_cheia: ['#86a5ff', '<path d="M4 9V5.5A1.5 1.5 0 0 1 5.5 4H9M15 4h3.5A1.5 1.5 0 0 1 20 5.5V9M20 15v3.5a1.5 1.5 0 0 1-1.5 1.5H15M9 20H5.5A1.5 1.5 0 0 1 4 18.5V15"/>'],
    rotina: ['#cfd6e4', '<circle cx="12" cy="12" r="8"/><path d="M12 7.5V12l3.5 2"/><path d="M4 4h3M4 8h2"/>'],
    voz: ['#8fc2ff', '<rect x="9" y="3" width="6" height="10" rx="3"/><path d="M5.5 11a6.5 6.5 0 0 0 13 0M12 17.5V21"/>'],
    voz_modo: ['#c9a6ff', '<path d="M4 9v6h4l5 4V5L8 9z"/><path d="M16.5 8.5a5 5 0 0 1 0 7"/>'],
    segundo_celebro: ['#c9a6ff', '<circle cx="12" cy="12" r="3"/><circle cx="5" cy="6" r="2"/><circle cx="19" cy="6" r="2"/><circle cx="5" cy="18" r="2"/><circle cx="19" cy="18" r="2"/><path d="M6.5 7.5 10 10M17.5 7.5 14 10M6.5 16.5 10 14M17.5 16.5 14 14"/>'],
    modo_teste: ['#ffb08c', '<path d="M9 3h6M10 3v5.5L4.5 19a2 2 0 0 0 1.8 3h11.4a2 2 0 0 0 1.8-3L14 8.5V3"/><path d="M7 15h10"/>'],
    mostrar_emocao: ['#ffe08c', '<path d="M5 6h14v10H9l-4 4z"/><path d="M9 10h.01M12 10h.01M15 10h.01"/>'],
    pet_mente: ['#ffe08c', '<path d="M6 20v-9.5a6 6 0 0 1 12 0V20l-2-1.5-2 1.5-2-1.5-2 1.5-2-1.5z"/><path d="M10 10h.01M14 10h.01"/>'],
    mente_llm: ['#8fc2ff', '<rect x="7" y="7" width="10" height="10" rx="2"/><path d="M12 2.5v2.5M12 19v2.5M2.5 12H5M19 12h2.5"/>'],
    ia_arquivos: ['#7ee0a3', '<path d="M6 3h8l4 4v14H6z"/><path d="M13 3v5h5M12 11v6M9.5 14.5 12 17l2.5-2.5"/>'],
    offline: ['#ff5a6e', '<path d="M2 2l20 20M10.5 5.4A8.9 8.9 0 0 1 20.9 12M5.6 5.6C3.6 6.9 2.3 8.8 2 12c1.2 3.1 5.2 7 10 7 1.8 0 3.4-.5 4.8-1.3M9.9 9.9a3 3 0 0 0 4.2 4.2"/>'],
    narrador: ['#ffe08c', '<path d="M4 5h16v11H9l-5 4z"/><path d="M8 9h8M8 12.5h5"/>'],
    telegram_ativo: ['#8ce6e0', '<path d="M21 4.5 3.5 11.2l5 2.2 2.2 5.6 3.2-3.8 4.4 3.2z"/><path d="M21 4.5 8.5 13.4"/>'],
    telegram_token: ['#ffe08c', '<circle cx="8" cy="12" r="4"/><path d="M11 12h10M18 12v3M15 12v2"/>'],
    telegram_chats: ['#8fc2ff', '<path d="M4 5h16v10H9l-5 4z"/><path d="M8 9.5h8M8 12.5h5"/>'],
    whatsapp_canal: ['#7ee0a3', '<path d="M12 3.5a8.5 8.5 0 0 0-7.3 12.8L3.5 20.5l4.4-1.1A8.5 8.5 0 1 0 12 3.5z"/><path d="M9 8.5c.5 2.5 3 5.5 6 6l1.5-1.5-2-1.5-1.5 1c-1-.5-2-1.5-2.5-2.5l1-1.5-1-2z"/>'],
    whatsapp_chats: ['#b8f0c4', '<circle cx="9" cy="9" r="3.5"/><path d="M4 20c1.2-3 2.8-4.5 5-4.5s3.8 1.5 5 4.5"/><path d="M15 4.5a3.5 3.5 0 0 1 0 9M18.5 15.7c1.4.8 2.4 2.2 3 4.3"/>'],
    piloto: ['#ffd166', '<circle cx="12" cy="12" r="8"/><path d="M12 4v8l5.7 3.3"/>'],
    vozid: ['#9ec2ff', '<path d="M12 4a3.5 3.5 0 0 1 3.5 3.5v4a3.5 3.5 0 0 1-7 0v-4A3.5 3.5 0 0 1 12 4z"/><path d="M6 11.5a6 6 0 0 0 12 0M12 17.5V21"/>'],
  };
  const ICONE_ABA = {
    musica: ['#7ee0a3', '<path d="M9 18V6l10-2v11"/><circle cx="7" cy="18" r="2.2"/><circle cx="17" cy="15" r="2.2"/>'],
    busca: ['#8fc2ff', '<circle cx="11" cy="11" r="6"/><path d="M20 20l-4.5-4.5"/>'],
    tradutor: ['#c9a6ff', '<path d="M3.5 6h10M8.5 3.5V6M11.5 6c-1 4.5-4 7.5-8 9M5.5 9.5c1.3 2.5 3.5 4.3 6 5.3M13 20.5l4-10 4 10M14.5 17h5"/>'],
    ia: ['#c9a6ff', '<path d="M12 3l1.8 4.7 4.7 1.8-4.7 1.8L12 16l-1.8-4.7-4.7-1.8 4.7-1.8z"/>'],
    calendario: ['#ffb08c', '<rect x="4" y="5" width="16" height="15" rx="2"/><path d="M4 10h16M8 3v4M16 3v4"/>'],
    notas: ['#ffe08c', '<rect x="5" y="4" width="14" height="16" rx="2"/><path d="M8.5 9h7M8.5 13h5"/>'],
    prateleira: ['#e07950', '<path d="M4 13l2.5-8h11L20 13"/><path d="M4 13h16v6H4z"/><path d="M9 16h6"/>'],
    wallpapers: ['#b8f0c4', '<rect x="4" y="5" width="16" height="14" rx="2"/><circle cx="9" cy="10" r="1.5"/><path d="M4.5 17l4.5-4 3 3 3.5-3.5 4 4"/>'],
    clipboard: ['#b8f0c4', '<rect x="6" y="4" width="12" height="17" rx="2"/><path d="M9 4a3 3 0 0 1 6 0M9 11h6M9 15h4"/>'],
    controles: ['#8ce6e0', '<path d="M4 8h10M18 8h2M4 16h4M12 16h8"/><circle cx="16" cy="8" r="2"/><circle cx="10" cy="16" r="2"/>'],
    tempo: ['#cfd6e4', '<circle cx="12" cy="12" r="8"/><path d="M12 7.5V12l3.5 2"/>'],
    tarefas: ['#ff9ec2', '<path d="M8 6h13M8 12h13M8 18h13"/><path d="M3.5 6h.01M3.5 12h.01M3.5 18h.01"/>'],
    ferramentas: ['#f7b32b', '<path d="M14.5 4a4.5 4.5 0 0 0-5.9 5.9L4 14.5V20h5.5l4.6-4.6A4.5 4.5 0 0 0 20 9.5l-3 3-3-3z"/>'],
    notificacoes: ['#ff5a6e', '<path d="M12 4a6 6 0 0 1 6 6c0 4 1.5 5.5 1.5 5.5h-15S6 14 6 10a6 6 0 0 1 6-6z"/><path d="M10 19a2 2 0 0 0 4 0"/>'],
    chat: ['#ffe08c', '<path d="M4 5h16v11H9l-5 4z"/>'],
    monitor: ['#8fc2ff', '<rect x="3" y="4" width="18" height="13" rx="2"/><path d="M8 21h8M12 17v4"/>'],
    som: ['#ff5a6e', '<path d="M4 10v4M8 7v10M12 4v16M16 7v10M20 10v4"/>'],
    painel: ['#8ce6e0', '<circle cx="12" cy="13" r="8"/><path d="M12 13l4.5-4.5"/><path d="M9 3h6"/>'],
    grade: ['#c9a6ff', '<rect x="4" y="4" width="7" height="7" rx="1.5"/><rect x="13" y="4" width="7" height="7" rx="1.5"/><rect x="4" y="13" width="7" height="7" rx="1.5"/><rect x="13" y="13" width="7" height="7" rx="1.5"/>'],
    fluxos: ['#7ee0a3', '<circle cx="6" cy="6" r="2.5"/><circle cx="18" cy="18" r="2.5"/><path d="M8.5 8.5 15 15M18 6v4a3 3 0 0 1-3 3h-4"/>'],
    cerebro: ['#ffe08c', '<circle cx="12" cy="12" r="3"/><circle cx="5" cy="6" r="2"/><circle cx="19" cy="6" r="2"/><circle cx="5" cy="18" r="2"/><circle cx="19" cy="18" r="2"/><path d="M6.5 7.5 10 10M17.5 7.5 14 10M6.5 16.5 10 14M17.5 16.5 14 14"/>'],
  };
  // seções internas de cada aba — os itens deixam de ser uma lista só
  const SECAO_CHAVE = {
    ativo: 'Sessão', inicio_windows: 'Sessão', pausado: 'Sessão', ilha_solo: 'Sessão', offline: 'Sessão',
    travessuras: 'Travessuras', memes: 'Travessuras', fotos: 'Travessuras', bilhetes: 'Travessuras',
    cutucar: 'Interação', carinho: 'Interação', arrastar: 'Interação', pousar_janelas: 'Interação',
    bolinha: 'Brincadeira', fogos: 'Brincadeira',
    tela_cheia: 'Na tela', pet_na_tela: 'Sessão', rotina: 'Rotina',
    lembrete_agua: 'Saúde', lembrete_pausa: 'Saúde', lembrete_olhos: 'Saúde',
    piloto: 'Autonomia', clipboard_historico: 'No seu PC',
    voz: 'Voz', voz_modo: 'Voz', narrador: 'Voz',
    segundo_celebro: 'Segundo cérebro',
    modo_teste: 'Teste', mostrar_emocao: 'Teste',
    mente_llm: 'Respostas', ia_arquivos: 'Respostas',
  };
  const SECAO_PADRAO = {
    musica: 'No Spotify', ilha: 'Aparência e comportamento', jorge: 'Chat e escuta',
    abas: 'Funções na faixa de ícones', bemestar: 'Rotina', sistema: 'No seu PC', canais: 'Fora do PC',
  };
  const GLIFO_PATA = '<circle cx="7" cy="9" r="1.8"/><circle cx="12" cy="7.5" r="1.8"/><circle cx="17" cy="9" r="1.8"/><path d="M12 11.5c-2.8 0-5 2.2-5 4.3 0 1.6 1.3 2.7 3 2.7.9 0 1.6-.4 2-.4s1.1.4 2 .4c1.7 0 3-1.1 3-2.7 0-2.1-2.2-4.3-5-4.3z"/>';
  const GLIFO_CHAVEIRO = '<path d="M14.5 4a4.5 4.5 0 0 0-5.9 5.9L4 14.5V20h5.5l4.6-4.6A4.5 4.5 0 0 0 20 9.5l-3 3-3-3z"/>';
  // o tom pastel de cada item vira um par vivo, como nos ícones de app
  function vivo(cor) {
    const [r, g, b] = [1, 3, 5].map(i => parseInt(cor.slice(i, i + 2), 16) / 255);
    const max = Math.max(r, g, b), d = max - Math.min(r, g, b);
    if (d < .2) return 'linear-gradient(160deg, #8e9bb3, #465068)';
    const h = 60 * (max === r ? ((g - b) / d + 6) % 6 : max === g ? (b - r) / d + 2 : (r - g) / d + 4);
    return `linear-gradient(160deg, hsl(${h} 95% 62%), hsl(${h + 16} 88% 43%))`;
  }
  function iconeChip(cor, glifo) {
    const ico = el('span', 'hub-ico');
    ico.style.backgroundImage = vivo(cor);
    ico.innerHTML = `<svg viewBox="0 0 24 24" fill="rgba(255,255,255,.3)" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">${glifo}</svg>`;
    return ico;
  }
  const ICONE_FUNCAO = {
    provedores: () => ICONES.ias, 'atalhos-ia': () => ICONE_ABA.ia, comandos: () => ICONE_ABA.controles,
    resumo: () => ICONE_ABA.calendario, tela: () => ICONE_ABA.monitor, 'whatsapp-envio': () => ICONE_CHAVE.whatsapp_canal,
    pet: () => ICONES.bryan, voz: () => ICONE_CHAVE.escuta_jorge,
  };
  function iconeFuncao(f) {
    const [, glifo] = ICONE_FUNCAO[f.id]?.() || ICONE_CHAVE[f.chave] || ICONE_ABA[f.aba || f.inicio] || ICONES.paginas;
    return iconeChip(f.cor, glifo);
  }

  /* "Pergunte ao Núcleo": resposta pronta, montada do que o Hub já sabe (sem gastar modelo) */
  const itemDoCatalogo = (nome, chave) => window.HUB_FUNCOES.find(f => chave
    ? f.chave === chave || 'aba:' + f.aba === chave : f.nome === nome);
  function explicar(nome, desc, chave, ligado) {
    const f = itemDoCatalogo(nome, chave);
    const lista = itens => itens.map(t => '• ' + t).join('\n');
    const partes = [`${nome}: ${desc}`];
    if (f) partes.push('O que dá para fazer\n' + lista(f.fazer), 'Como pedir\n' + lista(f.pedir),
      ...(f.precisa ? ['O que precisa: ' + f.precisa] : []), ...(f.cuidado ? ['Cuidados: ' + f.cuidado] : []));
    else partes.push('O que dá para fazer\n' + lista([ligado === undefined
      ? 'Ajustar aqui no Hub, nesta mesma linha' : 'Ligar e desligar aqui no Hub, nesta mesma linha']));
    if (ligado !== undefined) partes.push(`Agora está ${ligado ? 'ligada' : 'desligada'}.`);
    perguntar(`O que é "${nome}"?`, partes.join('\n\n'));
  }
  function perguntar(pergunta, resposta) {
    const ponte = G && G.ponte();
    if (ponte) ponte.explicar_no_chat(pergunta, resposta);
  }
  function perguntarAba() {
    const g = GRUPOS.find(x => x.id === grupo) || GRUPOS[0];
    const itens = g.id === 'paginas'
      ? window.HUB_CATEGORIAS.map(([id, nome]) => `${nome}: ${window.HUB_FUNCOES.filter(f => f.cat === id).map(f => f.nome).join(', ')}`)
      : [...document.querySelectorAll('#hub-lista .hub-item-titulo')].map(t => (t.querySelector('b') || t).textContent);
    perguntar(`O que tem na aba ${nomeGrupo(g)} do Hub?`,
      `${nomeGrupo(g)}: ${g.sub}` + (itens.length ? '\n\nNesta aba:\n' + itens.map(t => '• ' + t).join('\n') : ''));
  }
  function botoesDePergunta() {
    document.querySelectorAll('#hub-lista .hub-item').forEach(linha => {
      const titulo = linha.querySelector('.hub-item-titulo');
      if (!titulo || linha.querySelector('.hub-perguntar')) return;
      const nome = (titulo.querySelector('b') || titulo).textContent;
      const b = el('button', 'hub-perguntar', '✦ Pergunte ao Núcleo');
      b.type = 'button';
      b.addEventListener('click', () => explicar(nome, linha.querySelector('small')?.textContent || titulo.parentElement.textContent,
        linha.dataset.chave, linha.querySelector('[role="switch"]')?.getAttribute('aria-checked')?.startsWith('t')));
      titulo.parentElement.append(b);
    });
  }
  function iconePara(item, g) {
    const base = item.chave && item.chave.startsWith('aba:')
      ? ICONE_ABA[item.chave.slice(4)]
      : ICONE_CHAVE[item.chave];
    const [cor, glifo] = base || ICONES[g.id] || ICONES.paginas;
    return iconeChip(cor, glifo);
  }

  function pintarLateral() {
    const lateral = $('#hub-lateral');
    const botao = g => {
      const interruptores = g.itens.filter(i => !i.tipo && !['nucleo', 'historico', 'paginas'].includes(g.id));
      const ativas = interruptores.filter(i => i.ligado(estado)).length;
      const b = el('button', grupo === g.id ? 'ativo' : '');
      b.type = 'button';
      const ico = iconeChip(...(ICONES[g.id] || ICONES.paginas));
      const marcador = (g.id === 'nucleo' || g.id === 'historico') ? 'agente' : g.id === 'ias' ? 'chaves'
        : g.id === 'paginas' ? String(window.HUB_FUNCOES.length) : interruptores.length ? `${ativas}/${interruptores.length} ativas` : '';
      b.append(ico, el('b', '', nomeGrupo(g)), el('small', '', marcador));
      b.addEventListener('click', () => { grupo = g.id; if (window.hubFantasma) window.hubFantasma.escolher(g.id); pintar(); });
      return b;
    };
    lateral.replaceChildren(...MENU.flatMap(([titulo, ids]) =>
      (titulo ? [el('b', 'hub-cat', titulo)] : []).concat(ids.map(id => botao(GRUPOS.find(g => g.id === id))))));
  }

  function pintarPagina() {
    const g = GRUPOS.find(x => x.id === grupo) || GRUPOS[0];
    $('#hub-titulo').textContent = nomeGrupo(g);
    $('#hub-sub').textContent = g.sub;
    const ht = $('#hub-hero-titulo'), hs = $('#hub-hero-sub');   // o banner conta o que é a aba
    if (ht) ht.textContent = nomeGrupo(g);
    if (hs) hs.textContent = g.sub;
    const lista = $('#hub-lista');
    lista.classList.remove('paginas');
    if (g.id === 'nucleo') {
      pintarNucleo(lista);
      pintarInicio();
      return;
    }
    if (g.id === 'ias') {
      pintarIas(lista);
      pintarInicio();
      return;
    }
    if (g.id === 'historico') {
      pintarHistorico(lista);
      pintarInicio();
      return;
    }
    if (g.id === 'dock') {
      pintarDock(lista);
      pintarInicio();
      return;
    }
    if (g.id === 'paginas') {
      pintarPaginas();
      pintarInicio();
      return;
    }
    // itens agrupados por seção + chip de ícone: cada função mostra o que é
    const secoes = new Map();
    for (const item of g.itens) {
      const s = item.secao ?? (item.tipo ? 'Os dois' : (SECAO_CHAVE[item.chave] || SECAO_PADRAO[g.id] || ''));
      if (!secoes.has(s)) secoes.set(s, []);
      secoes.get(s).push(item);
    }
    const linhas = [];
    for (const [secao, itensSecao] of secoes) {
      if (secao) linhas.push(el('b', 'hub-secao', secao));
      for (const item of itensSecao) {
        if (item.tipo === 'atalho' || item.tipo === 'breve') { linhas.push(linhaExtra(item, g)); continue; }
        if (item.tipo === 'pet') { linhas.push(linhaPersonagem(item)); continue; }
        if (item.tipo === 'pessoa') { linhas.push(linhaPessoa(item)); continue; }
        if (item.tipo === 'escolha') { linhas.push(linhaOpcao(item, g)); continue; }
        if (item.tipo === 'texto') { linhas.push(linhaTexto(item, g)); continue; }
        if (item.tipo === 'vault') { linhas.push(linhaVault(item, g)); continue; }
        if (item.tipo === 'destaques') { linhas.push(destaquesPet()); continue; }
        const ligado = item.ligado(estado);
        const bloqueada = !!item.depende && !estado[item.depende];
        const linha = el('div', 'hub-item' + (ligado ? ' ligado' : '') + (bloqueada ? ' bloqueado' : ''));
        const texto = el('div', 'hub-item-texto');
        const titulo = el('div', 'hub-item-titulo');
        titulo.append(el('b', '', item.titulo), el('span', 'hub-estado' + (ligado ? ' on' : ''), ligado ? 'Ativa' : 'Desligada'));
        texto.append(titulo, el('small', '', item.desc));
        const chave = el('button', 'hub-chave');
        chave.type = 'button';
        chave.setAttribute('role', 'switch');
        chave.setAttribute('aria-checked', String(ligado));
        chave.setAttribute('aria-label', item.titulo);
        chave.disabled = bloqueada;
        chave.addEventListener('click', () => alternar(item));
        linha.append(iconePara(item, g), texto, chave);
        linha.dataset.chave = item.chave;
        linhas.push(linha);
      }
    }
    if (g.id === 'canais') linhas.unshift(...guiaCanais());
    lista.replaceChildren(...linhas);
    pintarInicio();
  }

  function guiaCanais() {
    const info = estado.canais_info || {}, online = estado.canais_online || [];
    const card = (titulo, situacao, passos) => {
      const c = el('div', 'hub-card');
      const lista = el('ol', 'hub-passos');
      passos.forEach(p => lista.append(el('li', '', p)));
      c.append(el('b', 'hub-card-titulo', titulo), el('small', 'hub-card-sub', situacao), lista);
      return c;
    };
    const telegram = card('Telegram · mais simples',
      !estado.telegram_ativo ? 'Desligado.'
        : !estado.telegram_token_set ? 'Falta colar o token do bot.'
        : !estado.telegram_chats ? 'Bot no ar. Falta autorizar o seu chat (passo 4).' : 'Pronto: mande uma mensagem ao seu bot.',
      ['No Telegram, abra a conversa com @BotFather, envie /newbot e siga as perguntas.',
       'Copie o token que ele devolve e cole em "Token do bot Telegram", abaixo (Enter para salvar).',
       'Ligue "Canal Telegram".',
       'Mande "oi" para o seu bot. Ele responde com o ID do chat: cole em "Chats autorizados".']);
    const whatsapp = card('WhatsApp',
      !estado.node_instalado ? 'Precisa do Node.js 22 ou mais novo, que não foi encontrado neste PC.'
        : !estado.whatsapp_canal ? 'Desligado.'
        : info.whatsapp_status === 'connected' ? 'Conectado.'
        : info.qr ? 'Escaneie o QR abaixo com o celular.'
        : online.includes('whatsapp') ? 'Preparando a ponte (a primeira vez leva alguns minutos)…' : 'Iniciando…',
      ['Ligue "Canal WhatsApp", abaixo.',
       'Espere o QR aparecer aqui.',
       'No celular: WhatsApp → Aparelhos conectados → Conectar aparelho, e escaneie.',
       'Escreva para você mesmo (chat "Você"). Para liberar outras pessoas, use "Quem pode comandar".']);
    if (info.qr && estado.whatsapp_canal) whatsapp.append(el('pre', 'msg-qr', info.qr));
    if (info.erro) whatsapp.append(el('small', 'hub-aviso', 'Último erro dos canais: ' + info.erro));
    return [telegram, whatsapp];
  }

  let ferramentasCache = null;
  let listaAberta = null;
  document.addEventListener('click', e => {
    if (listaAberta && !listaAberta.closest('.escolha').contains(e.target)) {
      listaAberta.hidden = true;
      listaAberta = null;
    }
  });
  // Padrão de lista do app: botão + lista própria (mesmo do seletor de modelo do chat).
  // <select> nativo abre um menu do Windows que não aceita o nosso tema — não usar.
  function escolhaMenu({ itens, valor, aoEscolher, rotulo }) {
    const caixa = el('div', 'escolha');
    const botao = el('button', 'escolha-botao hub-nivel');
    botao.type = 'button';
    if (rotulo) botao.setAttribute('aria-label', rotulo);
    const atual = itens.find(i => i.valor === valor) || itens[0];
    botao.textContent = atual ? atual.rotulo : '—';
    const lista = el('ul', 'escolha-lista');
    lista.hidden = true;
    itens.forEach(i => {
      const li = el('li', i.valor === valor ? 'atual' : '', i.rotulo);
      li.addEventListener('click', e => {
        e.stopPropagation();
        lista.hidden = true;
        listaAberta = null;
        aoEscolher(i.valor);
      });
      lista.append(li);
    });
    botao.addEventListener('click', e => {
      e.stopPropagation();
      const abre = lista.hidden;
      if (listaAberta) listaAberta.hidden = true;
      lista.hidden = !abre;
      listaAberta = abre ? lista : null;
      botao.setAttribute('aria-expanded', String(abre));
    });
    caixa.append(botao, lista);
    return caixa;
  }
  // linhas sem interruptor: atalho para uma aba da ilha, ou algo que ainda vem
  function linhaExtra(item, g) {
    const breve = item.tipo === 'breve';
    const linha = el('div', 'hub-item' + (breve ? ' hub-breve' : ''));
    const texto = el('div', 'hub-item-texto');
    const titulo = el('div', 'hub-item-titulo');
    titulo.append(el('b', '', item.titulo));
    if (breve) titulo.append(el('span', 'hub-estado', 'Em breve'));
    texto.append(titulo, el('small', '', item.desc));
    linha.append(iconePara(item, g), texto);
    if (!breve) {
      const abrir = el('button', 'hub-acao', 'Abrir');
      abrir.type = 'button';
      abrir.addEventListener('click', () => abrirPagina({ id: item.destino }));
      linha.append(abrir);
    }
    return linha;
  }
  // as duas ações que ele mais procura, em botões grandes
  function destaquesPet() {
    const caixa = el('div', 'hub-destaques'), nome = nomePet();
    const cartao = (id, cor, glifo, titulo, desc, aoClicar) => {
      const b = el('button', 'hub-destaque');
      b.type = 'button';
      b.dataset.destaque = id;
      const texto = el('span', 'hub-destaque-txt');
      texto.append(el('b', '', titulo), el('small', '', desc));
      b.append(iconeChip(cor, glifo), texto, el('span', 'hub-destaque-seta', '→'));
      b.addEventListener('click', () => { const p = G && G.ponte(); if (p) aoClicar(p); });
      return b;
    };
    caixa.append(
      cartao('rede', '#c9a6ff', ICONE_CHAVE.segundo_celebro[1], 'Mostrar a rede neural do meu pet',
        `Veja o que ${nome} está sentindo. Feche no botão do próprio painel.`, p => p.painel('neural')),
      estado.solo_livre
        ? cartao('voltar', '#8fc2ff', ICONE_CHAVE.ilha_solo[1], 'Voltar a dormir na ilha',
          `${nome} está solto na tela; ele volta voando para descansar.`, p => p.mascote_recolher())
        : cartao('sair', '#7ee0a3', ICONE_CHAVE.pet_na_tela[1], 'Sair da ilha',
          estado.ilha_solo ? `Solta ${nome} na tela para andar e brincar.` : `${nome} já vive solto na tela; isto o traz de volta se você o tirou.`,
          p => { if (estado.pet_na_tela === false) enviarDefinicao('pet_na_tela', 'true'); p.mascote_liberar(); }));
    return caixa;
  }
  function linhaVault(item, g) {
    const pasta = estado.segundo_celebro_pasta;
    const linha = el('div', 'hub-item' + (pasta ? ' ligado' : ''));
    const texto = el('div', 'hub-item-texto');
    texto.append(el('div', 'hub-item-titulo', item.titulo),
      el('small', '', pasta || 'Nenhuma pasta escolhida: sem ela o segundo cérebro não grava nada.'));
    const botao = el('button', 'hub-acao principal', 'Escolher pasta…');
    botao.type = 'button';
    botao.addEventListener('click', () => { const p = G && G.ponte(); if (p) p.escolher_vault(); });
    linha.append(iconeChip('#c9a6ff', ICONE_CHAVE.segundo_celebro[1]), texto, botao);
    return linha;
  }
  function linhaTexto(item, g) {
    const linha = el('div', 'hub-item ligado');
    const texto = el('div', 'hub-item-texto');
    texto.append(el('div', 'hub-item-titulo', item.titulo), el('small', '', item.desc));
    const caixa = el('input', 'hub-nivel');
    caixa.type = 'text';
    caixa.maxLength = 300;
    caixa.value = item.valor(estado);
    caixa.placeholder = item.placeholder || '';
    caixa.setAttribute('aria-label', item.titulo);
    caixa.addEventListener('change', () => {
      estado = { ...estado, [item.chave]: caixa.value.trim() };
      enviarDefinicao(item.chave, caixa.value.trim());
    });
    linha.append(iconePara(item, g), texto, caixa);
    return linha;
  }
  function niveisSalvos() {
    try { return JSON.parse(estado.agente_niveis || '{}') || {}; } catch { return {}; }
  }
  function linhaDockToggle(titulo, desc, chave, ligado, aviso) {
    const linha = el('div', 'hub-item' + (ligado ? ' ligado' : ''));
    const texto = el('div', 'hub-item-texto');
    const t = el('div', 'hub-item-titulo');
    t.append(el('b', '', titulo), el('span', 'hub-estado' + (ligado ? ' on' : ''), ligado ? 'Ativa' : 'Desligada'));
    texto.append(t, el('small', '', desc));
    if (aviso) texto.append(el('small', 'hub-aviso', aviso));
    const botao = el('button', 'hub-chave');
    botao.type = 'button';
    botao.setAttribute('role', 'switch');
    botao.setAttribute('aria-checked', String(ligado));
    botao.setAttribute('aria-label', titulo);
    botao.addEventListener('click', () => {
      estado = { ...estado, [chave]: !ligado };
      pintar();
      enviarDefinicao(chave, String(!ligado));
    });
    linha.append(texto, botao);
    return linha;
  }
  function pintarDock(lista) {
    const ativo = !!estado.dock_ativo;
    const linhas = [
      linhaDockToggle('Dock de aplicativos',
        'Uma faixa com seus apps fixados e as janelas abertas — estilo macOS/Linux. A ilha continua no topo; as duas funcionam juntas.',
        'dock_ativo', ativo)];
    if (!ativo) {
      lista.replaceChildren(...linhas);
      return;
    }
    const linhaPos = el('div', 'hub-item ligado');
    const textoPos = el('div', 'hub-item-texto');
    textoPos.append(el('div', 'hub-item-titulo', 'Posição'),
                    el('small', '', 'Rodapé centralizado, barra inteira ou lateral direita.'));
    linhaPos.append(textoPos, escolhaMenu({
      itens: [{ valor: 'rodape', rotulo: 'Rodapé centralizado' },
              { valor: 'rodape-cheio', rotulo: 'Rodapé largura inteira' },
              { valor: 'lateral', rotulo: 'Lateral direita' }],
      valor: estado.dock_posicao || 'rodape',
      rotulo: 'Posição do dock',
      aoEscolher: v => {
        estado = { ...estado, dock_posicao: v };
        enviarDefinicao('dock_posicao', v);
        pintar();
      },
    }));
    linhas.push(linhaPos,
      linhaDockToggle('Zoom ao passar o mouse',
        'Os ícones crescem sob o cursor, como no macOS.',
        'dock_zoom', estado.dock_zoom !== false),
      linhaDockToggle('Widgets',
        'Hora, data e o que está tocando, na ponta da faixa.',
        'dock_widgets', estado.dock_widgets !== false),
      linhaDockToggle('Esconder a barra de tarefas do Windows',
        'Com o dock ligado, a barra do Windows fica escondida. Desligando o dock ou esta opção, ela volta — sempre.',
        'dock_esconder_taskbar', !!estado.dock_esconder_taskbar,
        'Se o Pestinha fechar de repente, a barra pode ficar escondida até reabrir o app ou o Explorer.'));
    const fixados = estado.dock_fixados || [];
    if (fixados.length) {
      linhas.push(el('b', 'hub-secao', 'Apps fixados'));
      linhas.push(...fixados.map(f => {
        const linha = el('div', 'hub-item ligado');
        const texto = el('div', 'hub-item-texto');
        texto.append(el('div', 'hub-item-titulo', f.nome || f.caminho),
                     el('small', '', f.caminho));
        const botao = el('button', 'hub-nivel', 'Remover');
        botao.addEventListener('click', () => {
          const novos = fixados.filter(x => x.caminho !== f.caminho);
          estado = { ...estado, dock_fixados: novos };
          enviarDefinicao('dock_fixados', JSON.stringify(novos));
          pintar();
        });
        linha.append(texto, botao);
        return linha;
      }));
    }
    lista.replaceChildren(...linhas);
  }
  function pintarNucleo(lista) {
    const ponte = G && G.ponte();
    if (!ferramentasCache && ponte) {
      ponte.agente_ferramentas(j => { ferramentasCache = JSON.parse(j); pintar(); });
    }
    // as chaves/provedores moram na aba "IAs e modelos"; aqui ficam as permissões
    lista.replaceChildren(...(ferramentasCache || []).map(linhaNivel));
  }

  /* ===== IAs e modelos — cards no modelo das telas do Coucou ===== */
  let clisCache = null, modelosLocais = [], pullStatus = null;
  function pintarIas(lista) {
    const ponte = G && G.ponte();
    if (ponte && ponte.clis_ia) ponte.clis_ia(j => { const novo = JSON.parse(j);
      if (JSON.stringify(novo) !== JSON.stringify(clisCache)) { clisCache = novo; pintar(); } });
    if (ponte && ponte.listar_modelos) ponte.listar_modelos();
    if (ponte && !pintarIas._ligado) {
      pintarIas._ligado = true;
      if (ponte.modelos) ponte.modelos.connect(s => { try { modelosLocais = JSON.parse(s); } catch (e) {} });
      if (ponte.modelo_pull) ponte.modelo_pull.connect(s => { try { pullStatus = JSON.parse(s); } catch (e) {} pintar(); });
    }
    lista.replaceChildren(cardApis(), cardLocais(ponte), cardAssinaturas(ponte));
  }
  function linhaApi({ cor, nome, placeholder, chave, setFlag, sub }) {
    const linha = el('div', 'prov');
    const dot = el('i', 'prov-dot'); dot.style.background = cor;
    const caixa = el('input', 'prov-campo');
    caixa.type = 'password';
    caixa.placeholder = estado[setFlag] ? 'Chave salva neste PC' : placeholder;
    const botao = el('button', 'prov-acao', 'Salvar');
    botao.addEventListener('click', () => {
      const v = caixa.value.trim();
      if (!v) return;
      enviarDefinicao(chave, v);            // grava em memory/permissions.json, nunca no código
      estado = { ...estado, [setFlag]: true };
      caixa.value = '';
      pintar();
    });
    const status = el('i', 'prov-status');
    status.style.background = estado[setFlag] ? '#34d399' : '#ff5a6e';
    status.title = estado[setFlag] ? 'Chave salva' : 'Sem chave';
    linha.append(dot, el('b', 'prov-nome', nome), caixa, botao, status);
    const bloco = el('div');
    bloco.append(linha, el('small', 'prov-sub', sub));
    return bloco;
  }
  function cardApis() {
    const card = el('div', 'hub-card');
    card.append(el('b', 'hub-card-titulo', 'Chaves de API'),
      el('small', 'hub-card-sub', 'O cérebro do Núcleo. A chave fica só neste PC, no arquivo local de permissões.'));
    card.append(linhaApi({ cor: '#5b8def', nome: 'Z.ai (GLM)', placeholder: 'Chave Z.ai',
      chave: 'glm_api_key', setFlag: 'glm_api_key_set', sub: 'Chave em z.ai — os dois modelos da lista são gratuitos.' }));
    card.append(linhaApi({ cor: '#a78bfa', nome: 'OpenRouter', placeholder: 'sk-or-…',
      chave: 'openrouter_key', setFlag: 'openrouter_key_set', sub: 'Chave em openrouter.ai/keys — limitado a modelos :free.' }));
    card.append(linhaApi({ cor: '#76b900', nome: 'NVIDIA NIM', placeholder: 'nvapi-…',
      chave: 'nvidia_key', setFlag: 'nvidia_key_set', sub: 'Chave em build.nvidia.com — catálogo gratuito com limite de requisições.' }));
    card.append(linhaProvedor());
    if (estado.provedor_llm === 'glm') card.append(linhaModeloGlm(), linhaVisaoGlm());
    else if (estado.provedor_llm === 'openrouter') card.append(linhaModeloNuvem(), linhaVisaoNuvem());
    else if (estado.provedor_llm === 'nvidia') card.append(linhaModeloNvidia());
    return card;
  }
  function cardLocais(ponte) {
    const card = el('div', 'hub-card');
    card.append(el('b', 'hub-card-titulo', 'Modelos locais'),
      el('small', 'hub-card-sub', 'Converse com um modelo que você mesmo executa. Nada sai do seu PC.'));
    const linha = el('div', 'prov');
    const dot = el('i', 'prov-dot'); dot.style.background = '#f7b32b';
    linha.append(dot, el('b', 'prov-nome', 'Ollama'), el('span', 'prov-url', 'http://127.0.0.1:11434'));
    const emUso = estado.provedor_llm === 'ollama';
    if (emUso) {
      linha.append(el('span', 'prov-chip', 'Em uso'));
      const off = el('button', 'prov-acao', 'Desconectar');
      off.addEventListener('click', () => { estado = { ...estado, provedor_llm: 'glm' }; enviarDefinicao('provedor_llm', 'glm'); pintar(); });
      linha.append(off);
    } else {
      const on = el('button', 'prov-acao', 'Conectar');
      on.addEventListener('click', () => { estado = { ...estado, provedor_llm: 'ollama' }; enviarDefinicao('provedor_llm', 'ollama'); pintar(); });
      linha.append(on);
    }
    card.append(linha, el('small', 'prov-sub', 'Nada sai do seu PC: o servidor roda neste computador.'));
    // baixar modelo pelo /api/pull
    const bx = el('div', 'prov');
    bx.append(el('i', 'prov-dot'), el('b', 'prov-nome', 'Baixar modelo'));
    const campo = el('input', 'prov-campo');
    campo.type = 'text'; campo.placeholder = 'lfm3-omni, qwen3:4b…';
    const baixar = el('button', 'prov-acao', 'Baixar');
    baixar.addEventListener('click', () => {
      const v = campo.value.trim();
      if (v && ponte && ponte.baixar_modelo) ponte.baixar_modelo(v);
    });
    bx.append(campo, baixar);
    card.append(bx);
    if (pullStatus && pullStatus.status !== 'pronto') {
      card.append(el('small', 'prov-sub', `Baixando ${pullStatus.modelo || 'modelo'}… ${Math.round(pullStatus.pct || 0)}%`));
    }
    if (modelosLocais.length) {
      const chips = el('div', 'prov-modelos');
      modelosLocais.forEach(m => chips.append(el('i', '', m)));
      card.append(chips);
    }
    // LM Studio e OpenAI-compatível: ainda não suportados pelo backend
    for (const [nome, url] of [['LM Studio', 'http://127.0.0.1:1234'], ['Compatível com OpenAI', 'https://llm.example.com']]) {
      const l = el('div', 'prov');
      const d = el('i', 'prov-dot'); d.style.background = '#34d399';
      const c = el('input', 'prov-campo'); c.type = 'text'; c.value = url; c.disabled = true;
      const b = el('button', 'prov-acao', 'Conectar'); b.disabled = true;
      l.append(d, el('b', 'prov-nome', nome), c, b);
      card.append(l, el('small', 'prov-sub', 'Em breve — o backend do Pestinha fala só com Ollama por enquanto.'));
    }
    return card;
  }
  function cardAssinaturas(ponte) {
    const card = el('div', 'hub-card');
    card.append(el('b', 'hub-card-titulo', 'Suas assinaturas de IA'),
      el('small', 'hub-card-sub', 'Converse usando o plano que você já paga. O Pestinha usa a ferramenta oficial de terminal da IA conectada à sua conta; por enquanto só o Devin conversa no chat (com modo, modelo, pasta e permissões).'));
    const CLIS = [
      ['claude', 'Claude Code', '#e07950'], ['gemini', 'Google Gemini', '#3b9eff'],
      ['codex', 'ChatGPT (Codex)', '#34d399'], ['cursor', 'Cursor', '#8e939c'],
      ['copilot', 'GitHub Copilot', '#a78bfa'], ['devin', 'Devin', '#5b8cff']];
    for (const [id, nome, cor] of CLIS) {
      const linha = el('div', 'prov');
      const dot = el('i', 'prov-dot'); dot.style.background = cor;
      const achou = clisCache && clisCache[id];
      linha.append(dot, el('b', 'prov-nome', nome),
        el('small', 'prov-url', clisCache ? (achou ? 'Encontrado no PC' : 'Não encontrado') : 'Verificando…'));
      if (id === 'devin' && achou) {
        if (estado.provedor_llm === 'devin') linha.append(el('span', 'prov-chip', 'Em uso'));
        const usar = el('button', 'prov-acao', 'Usar no chat');
        usar.addEventListener('click', () => {
          estado = { ...estado, provedor_llm: 'devin' };
          enviarDefinicao('provedor_llm', 'devin');
          if (G) G.mostrarVista('chat');
          pintar();
        });
        linha.append(usar);
      }
      const status = el('i', 'prov-status');
      status.style.background = achou ? '#34d399' : '#ff5a6e';
      linha.append(status);
      card.append(linha);
    }
    const deNovo = el('button', 'prov-acao', 'Verificar de novo');
    deNovo.style.marginTop = '8px';
    deNovo.addEventListener('click', () => {
      clisCache = null;
      if (ponte && ponte.clis_ia) ponte.clis_ia(j => { clisCache = JSON.parse(j); pintar(); });
      pintar();
    });
    card.append(deNovo);
    return card;
  }
  function linhaProvedor() {
    const linha = el('div', 'hub-item ligado');
    const texto = el('div', 'hub-item-texto');
    texto.append(el('div', 'hub-item-titulo', 'Cérebro do Núcleo'),
                 el('small', '', 'GLM Free usa Z.ai; OpenRouter e NVIDIA são opcionais e gratuitos; Ollama é local.'));
    const menu = escolhaMenu({
      itens: [{ valor: 'glm', rotulo: 'GLM Free (Z.ai)' },
              { valor: 'openrouter', rotulo: 'OpenRouter (grátis)' },
              { valor: 'nvidia', rotulo: 'NVIDIA NIM (grátis)' },
              { valor: 'ollama', rotulo: 'Ollama (local)' },
              { valor: 'devin', rotulo: 'Devin (agente neste PC)' }],
      valor: estado.provedor_llm,
      rotulo: 'Cérebro do Núcleo',
      aoEscolher: v => {
        estado = { ...estado, provedor_llm: v };
        enviarDefinicao('provedor_llm', v);
        pintar();
      },
    });
    linha.append(texto, menu);
    return linha;
  }
  function linhaModeloGlm() {
    const linha = el('div', 'hub-item ligado');
    const texto = el('div', 'hub-item-texto');
    texto.append(el('div', 'hub-item-titulo', 'Modelo de texto e raciocínio'),
                 el('small', '', 'Os dois modelos desta lista são gratuitos segundo a tabela oficial Z.ai.'));
    const menu = escolhaMenu({
      itens: [{ valor: 'glm-4.7-flash', rotulo: 'GLM-4.7-Flash · raciocínio' },
              { valor: 'glm-4.6v-flash', rotulo: 'GLM-4.6V-Flash · visão e raciocínio' }],
      valor: estado.glm_modelo || 'glm-4.7-flash',
      rotulo: 'Modelo GLM',
      aoEscolher: v => {
        estado = { ...estado, glm_modelo: v };
        enviarDefinicao('glm_modelo', v);
        pintar();
      },
    });
    linha.append(texto, menu);
    return linha;
  }
  function linhaVisaoGlm() {
    const linha = el('div', 'hub-item ligado');
    linha.append(el('div', 'hub-item-texto',
      'Visão: GLM-4.6V-Flash · gratuito. Prints e fotos são enviados à Z.ai somente com GLM selecionado.'));
    return linha;
  }
  function linhaModeloNuvem() {
    const linha = el('div', 'hub-item ligado');
    const texto = el('div', 'hub-item-texto');
    texto.append(el('div', 'hub-item-titulo', 'Modelo da nuvem'),
                 el('small', '', 'Somente openrouter/free ou ID terminado em :free; modelos pagos são bloqueados.'));
    const caixa = el('input', 'hub-nivel');
    caixa.type = 'text';
    caixa.value = estado.openrouter_modelo || '';
    caixa.placeholder = 'openrouter/free';
    caixa.addEventListener('change', () => {
      estado = { ...estado, openrouter_modelo: caixa.value.trim() };
      enviarDefinicao('openrouter_modelo', caixa.value.trim());
    });
    linha.append(texto, caixa);
    return linha;
  }
  function linhaModeloNvidia() {
    const linha = el('div', 'hub-item ligado');
    const texto = el('div', 'hub-item-texto');
    texto.append(el('div', 'hub-item-titulo', 'Modelo NVIDIA NIM'),
                 el('small', '', 'Qualquer ID do catálogo build.nvidia.com — o nemotron padrão é o que o Ultron usa de cérebro.'));
    const caixa = el('input', 'hub-nivel');
    caixa.type = 'text';
    caixa.value = estado.nvidia_modelo || '';
    caixa.placeholder = 'nvidia/nemotron-3.5-lightning-30b-a3b';
    caixa.addEventListener('change', () => {
      estado = { ...estado, nvidia_modelo: caixa.value.trim() };
      enviarDefinicao('nvidia_modelo', caixa.value.trim());
    });
    linha.append(texto, caixa);
    return linha;
  }
  function linhaVisaoNuvem() {
    const linha = el('div', 'hub-item ligado');
    const texto = el('div', 'hub-item-texto');
    texto.append(el('div', 'hub-item-titulo', 'Modelo de visão'),
                 el('small', '', 'Modelo da nuvem que enxerga imagens. Vazio = usa o qwen3-vl do seu PC.'));
    const caixa = el('input', 'hub-nivel');
    caixa.type = 'text';
    caixa.value = estado.openrouter_visao || '';
    caixa.placeholder = 'qwen/qwen3-vl-8b-instruct';
    caixa.addEventListener('change', () => {
      estado = { ...estado, openrouter_visao: caixa.value.trim() };
      enviarDefinicao('openrouter_visao', caixa.value.trim());
    });
    linha.append(texto, caixa);
    return linha;
  }
  function linhaNivel(f) {
    const linha = el('div', 'hub-item ligado');
    const texto = el('div', 'hub-item-texto');
    const salvo = niveisSalvos()[f.nome] || f.nivel;
    texto.append(el('div', 'hub-item-titulo', f.nome), el('small', '', f.descricao));
    const menu = escolhaMenu({
      itens: [{ valor: 'livre', rotulo: 'Sem perguntar' }, { valor: 'pergunta_uma_vez', rotulo: 'Pergunta uma vez' },
              { valor: 'sempre', rotulo: 'Sempre pergunta' }],
      valor: salvo,
      rotulo: `Permissão de ${f.nome}`,
      aoEscolher: v => {
        const mapa = { ...niveisSalvos(), [f.nome]: v };
        estado = { ...estado, agente_niveis: JSON.stringify(mapa) };
        enviarDefinicao('agente_niveis', estado.agente_niveis);
        pintar();
      },
    });
    linha.append(iconeChip('#8e939c', GLIFO_CHAVEIRO), texto, menu);
    return linha;
  }

  function pintarHistorico(lista) {
    const ponte = G && G.ponte();
    if (!ponte) { lista.replaceChildren(el('small', '', 'O Núcleo ainda não está pronto.')); return; }
    lista.replaceChildren(el('small', '', 'Carregando o histórico…'));
    ponte.agente_historico(j => {
      const dados = JSON.parse(j);
      const linhas = [el('b', 'hub-secao', 'Feito')];
      (dados.feito || []).slice().reverse().forEach(acao => {
        const linha = el('div', 'hub-item');
        const texto = el('div', 'hub-item-texto');
        texto.append(el('div', 'hub-item-titulo', `${acao.acao || ''}`),
                     el('small', '', `${acao.quando || ''} — ${acao.resultado || ''}`));
        linha.append(texto);
        linhas.push(linha);
      });
      if (!(dados.feito || []).length) linhas.push(el('small', '', 'O Núcleo ainda não fez nada.'));
      linhas.push(el('b', 'hub-secao', 'Não soube fazer'));
      (dados.pedidos || []).forEach(pedido => {
        const linha = el('div', 'hub-item');
        const texto = el('div', 'hub-item-texto');
        texto.append(el('div', 'hub-item-titulo', pedido.pedido));
        const botao = el('button', 'hub-acao', 'Descartar');
        botao.type = 'button';
        botao.addEventListener('click', () => { ponte.agente_descartar_pedido(pedido.indice); pintar(); });
        linha.append(texto, botao);
        linhas.push(linha);
      });
      if (!(dados.pedidos || []).length) linhas.push(el('small', '', 'Nenhum pedido ficou sem resposta.'));
      lista.replaceChildren(...linhas);
    });
  }

  function linhaPessoa(item) {
    const linha = el('div', 'hub-item hub-pessoa');
    const texto = el('div', 'hub-item-texto');
    const titulo = typeof item.titulo === 'function' ? item.titulo() : item.titulo;
    texto.append(el('div', 'hub-item-titulo', titulo), el('small', '', item.desc));
    const botoes = el('div', 'hub-pessoa-botoes');
    item.botoes.forEach(b => {
      const bt = el('button', 'hub-acao principal', b.rotulo);
      bt.type = 'button';
      bt.addEventListener('click', () => b.acao());
      botoes.append(bt);
    });
    const glifo = item.chave === 'jorge' ? ICONES.jorge[1] : GLIFO_PATA;
    linha.append(iconeChip(item.chave === 'jorge' ? '#ffe08c' : '#fcf8f2', glifo), texto, botoes);
    return linha;
  }

  function linhaPersonagem(item) {
    const campo = item.campo || 'pet_escolhido';          // 'pet' (corpo) ou 'pet_mente' (mente)
    const linha = el('div', 'hub-item hub-pet');
    const texto = el('div', 'hub-item-texto');
    texto.append(el('div', 'hub-item-titulo', item.titulo), el('small', '', item.desc));
    const menu = escolhaMenu({
      itens: (estado.pets || []).map(p => ({ valor: p.id, rotulo: p.nome })),
      valor: estado[campo],
      rotulo: 'Personagem',
      aoEscolher: v => {
        estado = { ...estado, [campo]: v };
        enviarDefinicao(item.chave || 'pet', v);
        pintar();
      },
    });
    linha.append(iconeChip('#c9a6ff', GLIFO_PATA), texto, menu);
    return linha;
  }

  // lista .escolha genérica para chaves com opções (ex.: voz_modo) — mesmo componente dos seletores do Hub
  function linhaOpcao(item, g) {
    const linha = el('div', 'hub-item');
    const texto = el('div', 'hub-item-texto');
    texto.append(el('div', 'hub-item-titulo', item.titulo), el('small', '', item.desc));
    const menu = escolhaMenu({
      itens: item.opcoes.map(([valor, rotulo]) => ({ valor, rotulo })),
      valor: item.valor ? item.valor(estado) : estado[item.chave],
      rotulo: item.titulo,
      aoEscolher: v => {
        estado = { ...estado, [item.chave]: v };
        enviarDefinicao(item.chave, v);
        pintar();
      },
    });
    linha.append(iconePara(item, g), texto, menu);
    return linha;
  }

  function pintarInicio() {
    const caixa = $('#home-atalhos');
    if (!caixa) return;
    const incluidos = PAGINAS.filter(p => (estado.home_atalhos || []).includes(p[0]));
    const assinatura = incluidos.map(p => p[0]).join(',');
    if (assinatura === inicioSig) return;
    inicioSig = assinatura;
    caixa.hidden = !incluidos.length;
    caixa.closest('.vista')?.classList.toggle('com-atalhos', incluidos.length > 0);
    caixa.replaceChildren();
    if (!incluidos.length) return;
    const cab = el('div', 'home-atalhos-cab');
    cab.append(el('b', '', 'Seus atalhos'), el('small', '', 'gerencie no Hub'));
    const lista = el('div', 'home-atalhos-lista');
    incluidos.forEach(([id, titulo, desc]) => {
      const item = el('button', 'home-atalho');
      item.type = 'button';
      item.append(el('span', 'home-atalho-ponto', '›'), el('span', 'home-atalho-txt'));
      item.querySelector('.home-atalho-txt').append(el('b', '', titulo), el('small', '', desc));
      item.addEventListener('click', () => abrirPagina({ id }));
      lista.append(item);
    });
    caixa.append(cab, lista);
  }

  // o que o Hub desenha depende só destes valores; se nada mudou, não recria os nós
  let assinaturaHub = '';
  function assinatura() {
    return GRUPOS.flatMap(g => g.itens.map(i => (i.ligado(estado) ? 1 : 0))).join('')
      + '|' + [estado.provedor_llm, estado.glm_api_key_set, estado.openrouter_key_set, estado.glm_modelo].join(',')
      + '|' + (estado.home_atalhos || []).join(',') + '|' + (estado.pet_escolhido || '') + '|' + (estado.pets || []).length
      + '|' + !!estado.solo_livre + '|' + (estado.segundo_celebro_pasta || '') + '|' + (estado.pet_mente || '') + '|' + (estado.voz_modo || '') + '|' + window.hubFuncoes.assinatura(estado)
      + '|' + JSON.stringify(estado.canais_info || {}) + (estado.canais_online || []).join(',') + !!estado.telegram_token_set;
  }

  function pintar() {
    assinaturaHub = assinatura();
    pintarLateral();
    pintarPagina();
    botoesDePergunta();
    const pet = grupo === 'bryan' ? estado.pet_escolhido || 'bryan' : grupo === 'jorge' ? estado.pet_mente || 'jorge' : null;
    window.hubFantasma?.trocarElenco?.(pet);
    const cta = $('#hub-cta');
    if (cta) cta.textContent = `Pergunte ao Núcleo sobre ${nomeGrupo(GRUPOS.find(x => x.id === grupo) || GRUPOS[0])} →`;
  }

  window.nucleoHub = {
    iniciar(ganchos) { G = ganchos; },
    perguntarAba,
    conectou: enviarPendentes,
    abrirGrupo(id) { grupo = id; pintar(); },
    mostrar() { if (assinatura() !== assinaturaHub || !$('#hub-lateral').childElementCount) pintar(); },
    atualizar(novo) {
      estado = { ...estado, ...(novo || {}) };
      pintarInicio();
      if (G && G.vista() === 'hub' && assinatura() !== assinaturaHub) pintar();
    },
  };
})();
