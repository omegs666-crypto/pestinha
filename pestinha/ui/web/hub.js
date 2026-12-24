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
  ];
  const PAGINAS = [
    ['monitor', 'Monitor', 'Espectro, gráficos de atividade e narrador.', 'monitor'],
    ['som', 'Gravador', 'Captura do som do sistema, cronômetro e marcas.', 'som'],
    ['grade', 'Widgets', 'Grade de cartões e informações rápidas.', 'grade'],
    ['fluxos', 'Fluxos', 'Ditado, regras e automações.', 'fluxos'],
    ['cerebro', 'Cérebro', 'Memória visual em grafo.', 'cerebro'],
    ['painel', 'Controles', 'Estado do pet, interruptores e aparência.', 'painel'],
    ['neural', 'Monitor neural', 'Janela flutuante com atividade neural.', 'neural'],
    ['chat', 'Chat com Jorge', 'Conversa local, voz e análise de imagens.', 'chat'],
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
  ];
  const PAGINAS_GRUPO = {
    id: 'paginas', nome: 'Páginas', sub: 'Pré-visualize cada função e escolha quais ficam acessíveis no Início clássico.',
    itens: PAGINAS.map(([id, titulo, desc]) => ({
      id, titulo, desc, ligado: e => (e.home_atalhos || []).includes(id),
    })),
  };

  const GRUPOS = [
    {
      id: 'personas', nome: 'Personas', sub: 'Quem é o pet, se ele está ligado e o que pode fazer nesta sessão.',
      itens: [
        { tipo: 'pessoa', chave: 'jorge', titulo: 'Jorge', ligado: () => true,
          desc: 'A mente do Pestinha: conversa por voz e pelo chat. Abre o chat com ele.',
          botoes: [{ rotulo: 'Conversar', acao: () => { if (G) G.mostrarVista('chat'); } }] },
        { tipo: 'pessoa', chave: 'pet', titulo: () => estado.pet || 'Pestinha', ligado: () => true,
          desc: 'O pet que vivia na ilha. Cutuque ou faça carinho daqui, sem precisar da ilha.',
          botoes: [{ rotulo: 'Cutucar', acao: () => { const p = G && G.ponte(); if (p) p.mascote_interacao('cutucada'); } },
                   { rotulo: 'Carinho', acao: () => { const p = G && G.ponte(); if (p) p.mascote_interacao('carinho'); } }] },
        { tipo: 'pet', chave: 'pet', titulo: 'Personagem', ligado: () => true,
          desc: 'Escolhe o pet. Ele troca na próxima vez que o Pestinha abrir; cada um tem a própria memória.' },
        { chave: 'ativo', titulo: 'Pestinha ligado', ligado: e => e.ativo !== false,
          desc: 'Desligado, o pet para de agir até você ligar de novo. O pânico também desliga por aqui.' },
        { chave: 'inicio_windows', titulo: 'Abrir ao entrar no Windows', ligado: e => !!e.inicio_windows,
          desc: 'O Pestinha abre sozinho quando você entra no Windows.' },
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
        { chave: 'ilha_estilo', titulo: 'Ilha compacta', ligado: e => e.ilha_estilo === 'compacta',
          valorLigado: 'compacta', valorDesligado: 'classica',
          desc: 'Faixa de ícones com uma função por aba (460 × 286). Desligada: o painel clássico, com Início e cards.' },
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
      id: 'jorge', nome: 'Jorge', sub: 'O chat com o modelo local e o que ele consegue analisar.',
      itens: [
        { chave: 'escuta_jorge', titulo: 'Ouvir "Ok Nucleo" o tempo todo', ligado: e => e.escuta_jorge !== false,
          desc: 'O microfone fica aberto e só age em frases que começam com "Ok Nucleo". Nenhum áudio é gravado em disco.' },
        { chave: 'jorge_visao', titulo: 'Analisar imagens', ligado: e => e.jorge_visao !== false,
          desc: 'Anexe, cole ou solte uma imagem no chat e o Jorge analisa com o modelo local. Precisa de um modelo com visão (ex.: llava, qwen2.5vl ou gemma3).' },
      ],
    },
    {
      id: 'ias', nome: 'IAs e modelos', sub: 'Chaves de API, modelos locais e CLIs de IA instaladas no PC.',
      itens: [],
    },
    {
      id: 'abas', nome: 'Abas da compacta', sub: 'Quais funções aparecem na faixa de ícones da ilha compacta.',
      itens: ABAS.map(([aba, titulo, desc]) => ({
        chave: 'aba:' + aba, titulo, desc, ligado: e => (e.compacta_abas || []).includes(aba),
      })),
    },
    {
      id: 'nucleo', nome: 'Núcleo', sub: 'O que o agente faz de graça, o que pergunta uma vez e o que sempre pergunta.',
      itens: [],
    },
    {
      id: 'historico', nome: 'Histórico', sub: 'O que o Núcleo fez e os pedidos que ele não soube fazer.',
      itens: [],
    },
    {
      id: 'outras', nome: 'Outras', sub: 'Funções que guardam algo no seu PC.',
      itens: [
        { chave: 'clipboard_historico', titulo: 'Histórico do clipboard', ligado: e => !!e.clipboard_historico,
          desc: 'Guarda o texto que você copia, até 60 itens, em memory/clipboard.json. Não ligue se copia senhas.' },
      ],
    },
    PAGINAS_GRUPO,
  ];

  let G = null, grupo = 'paginas', estado = {}, inicioSig = null;
  const pendentes = new Map();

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

  function montarPrevia(item) {
    const mini = el('div', `hub-prev hub-prev-${item.id}`);
    mini.setAttribute('aria-label', `Prévia visual de ${item.titulo}`);
    const topo = el('div', 'hub-prev-top');
    topo.append(el('i'), el('b', '', item.titulo), el('span', '', 'PRÉVIA'));
    const corpo = el('div', 'hub-prev-corpo');
    for (let i = 0; i < 5; i++) corpo.append(el('i', `linha linha-${i + 1}`));
    mini.append(topo, corpo);
    return mini;
  }

  function pintarPaginas(g) {
    const lista = $('#hub-lista');
    lista.classList.add('paginas');
    lista.replaceChildren(...PAGINAS.map(([id, titulo, desc]) => {
      const item = g.itens.find(x => x.id === id);
      const incluida = item.ligado(estado);
      const card = el('article', 'hub-page-card' + (incluida ? ' incluida' : ''));
      const previa = montarPrevia(item);
      const info = el('div', 'hub-page-info');
      const heading = el('div', 'hub-item-titulo');
      heading.append(el('b', '', titulo), el('span', `hub-estado${incluida ? ' on' : ''}`, incluida ? 'No Início' : 'Disponível'));
      info.append(heading, el('small', '', desc));
      const acoes = el('div', 'hub-page-acoes');
      const abrir = el('button', 'hub-acao', 'Abrir');
      abrir.type = 'button';
      abrir.addEventListener('click', () => abrirPagina(item));
      const adicionar = el('button', 'hub-acao principal', incluida ? 'Remover do Início' : 'Adicionar ao Início');
      adicionar.type = 'button';
      adicionar.setAttribute('aria-pressed', String(incluida));
      adicionar.setAttribute('aria-label', `${incluida ? 'Remover' : 'Adicionar'} ${titulo} ${incluida ? 'do' : 'ao'} Início`);
      adicionar.addEventListener('click', () => alternarInicio(item));
      acoes.append(abrir, adicionar);
      card.append(previa, info, acoes);
      return card;
    }));
  }

  // Um quadrado colorido por grupo (padrão Coucou: chip arredondado + glifo),
  // cor combinando com a do fantasma do grupo no banner.
  const ICONES = {
    personas:  ['#c9a6ff', '<circle cx="9" cy="8" r="3"/><path d="M3.5 19c0-3.5 2.5-5.5 5.5-5.5s5.5 2 5.5 5.5"/><circle cx="16.5" cy="9" r="2"/><path d="M15.8 13.8c2.7.5 4.7 2.4 4.7 5"/>'],
    musica:    ['#7ee0a3', '<path d="M9 18V6l10-2v11"/><circle cx="7" cy="18" r="2.2"/><circle cx="17" cy="15" r="2.2"/>'],
    ilha:      ['#8fc2ff', '<rect x="3" y="9" width="18" height="6.5" rx="3.2"/>'],
    dock:      ['#ffb08c', '<rect x="4" y="5" width="4" height="4" rx="1"/><rect x="10" y="5" width="4" height="4" rx="1"/><rect x="16" y="5" width="4" height="4" rx="1"/><path d="M3.5 14.5h17"/>'],
    jorge:     ['#ffe08c', '<path d="M6 20v-9.5a6 6 0 0 1 12 0V20l-2-1.5-2 1.5-2-1.5-2 1.5-2-1.5z"/><circle cx="10" cy="10.5" r="1.1" fill="currentColor" stroke="none"/><circle cx="14" cy="10.5" r="1.1" fill="currentColor" stroke="none"/>'],
    abas:      ['#8ce6e0', '<rect x="3" y="5" width="9" height="7.5" rx="2"/><rect x="12" y="11" width="9" height="7.5" rx="2"/>'],
    nucleo:    ['#ff9ec2', '<circle cx="12" cy="12" r="8"/><circle cx="12" cy="12" r="3"/>'],
    historico: ['#cfd6e4', '<circle cx="12" cy="12" r="8"/><path d="M12 7.5V12l3.5 2"/>'],
    ias:       ['#86a5ff', '<rect x="7" y="7" width="10" height="10" rx="2"/><path d="M12 2.5v2.5M12 19v2.5M2.5 12H5M19 12h2.5M9 2.5v2.5M15 2.5v2.5M9 19v2.5M15 19v2.5M2.5 9H5M2.5 15H5M19 9h2.5M19 15h2.5"/>'],
    outras:    ['#b8f0c4', '<path d="M12 5v14M5 12h14"/>'],
    paginas:   ['#fcf8f2', '<rect x="4" y="4" width="6.5" height="6.5" rx="1.5"/><rect x="13.5" y="4" width="6.5" height="6.5" rx="1.5"/><rect x="4" y="13.5" width="6.5" height="6.5" rx="1.5"/><rect x="13.5" y="13.5" width="6.5" height="6.5" rx="1.5"/>'],
  };

  function pintarLateral() {
    const lateral = $('#hub-lateral');
    lateral.replaceChildren(...GRUPOS.map(g => {
      const interruptores = g.itens.filter(i => i.tipo !== 'pet' && i.tipo !== 'pessoa' && g.id !== 'nucleo' && g.id !== 'historico');
      const ativas = interruptores.filter(i => i.ligado(estado)).length;
      const b = el('button', grupo === g.id ? 'ativo' : '');
      b.type = 'button';
      const [cor, glifo] = ICONES[g.id] || ICONES.paginas;
      const ico = el('span', 'hub-ico');
      ico.style.background = cor + '26';
      ico.style.color = cor;
      ico.innerHTML = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">${glifo}</svg>`;
      const marcador = (g.id === 'nucleo' || g.id === 'historico') ? 'agente' : g.id === 'ias' ? 'chaves' : `${ativas}/${interruptores.length} ativas`;
      b.append(ico, el('b', '', g.nome), el('small', '', marcador));
      b.addEventListener('click', () => { grupo = g.id; if (window.hubFantasma) window.hubFantasma.escolher(g.id); pintar(); });
      return b;
    }));
  }

  function pintarPagina() {
    const g = GRUPOS.find(x => x.id === grupo) || GRUPOS[0];
    $('#hub-titulo').textContent = g.nome;
    $('#hub-sub').textContent = g.sub;
    const ht = $('#hub-hero-titulo'), hs = $('#hub-hero-sub');   // o banner conta o que é a aba
    if (ht) ht.textContent = g.nome;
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
      pintarPaginas(g);
      pintarInicio();
      return;
    }
    lista.replaceChildren(...g.itens.map(item => {
      if (item.tipo === 'pet') return linhaPersonagem(item);
      if (item.tipo === 'pessoa') return linhaPessoa(item);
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
      linha.append(texto, chave);
      return linha;
    }));
    pintarInicio();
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
    card.append(linhaProvedor());
    if (estado.provedor_llm === 'glm') card.append(linhaModeloGlm(), linhaVisaoGlm());
    else if (estado.provedor_llm === 'openrouter') card.append(linhaModeloNuvem(), linhaVisaoNuvem());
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
      el('small', 'hub-card-sub', 'Converse usando o plano que você já paga. O Pestinha usa a ferramenta oficial de terminal da IA conectada à sua conta; a confirmação de ações vem junto com a integração do Devin.'));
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
      if (id === 'devin' && achou) linha.append(el('span', 'prov-chip breve', 'Integração em breve'));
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
                 el('small', '', 'GLM Free usa Z.ai; OpenRouter é opcional e limitado a modelos grátis; Ollama é local.'));
    const menu = escolhaMenu({
      itens: [{ valor: 'glm', rotulo: 'GLM Free (Z.ai)' },
              { valor: 'openrouter', rotulo: 'OpenRouter (grátis)' },
              { valor: 'ollama', rotulo: 'Ollama (local)' }],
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
    linha.append(texto, menu);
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
    linha.append(texto, botoes);
    return linha;
  }

  function linhaPersonagem(item) {
    const linha = el('div', 'hub-item hub-pet');
    const texto = el('div', 'hub-item-texto');
    texto.append(el('div', 'hub-item-titulo', item.titulo), el('small', '', item.desc));
    const menu = escolhaMenu({
      itens: (estado.pets || []).map(p => ({ valor: p.id, rotulo: p.nome })),
      valor: estado.pet_escolhido,
      rotulo: 'Personagem',
      aoEscolher: v => {
        estado = { ...estado, pet_escolhido: v };
        enviarDefinicao('pet', v);
        pintar();
      },
    });
    linha.append(texto, menu);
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
      + '|' + (estado.home_atalhos || []).join(',') + '|' + (estado.pet_escolhido || '') + '|' + (estado.pets || []).length;
  }

  function pintar() {
    assinaturaHub = assinatura();
    pintarLateral();
    pintarPagina();
  }

  window.nucleoHub = {
    iniciar(ganchos) { G = ganchos; },
    conectou: enviarPendentes,
    mostrar() { if (assinatura() !== assinaturaHub || !$('#hub-lateral').childElementCount) pintar(); },
    atualizar(novo) {
      estado = { ...estado, ...(novo || {}) };
      pintarInicio();
      if (G && G.vista() === 'hub' && assinatura() !== assinaturaHub) pintar();
    },
  };
})();
