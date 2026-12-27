/* Núcleo — motor da interface do Pestinha.
   · Molas físicas (não curvas fixas) para abrir, recolher e alargar o balão.
   · Orbe neural em canvas com humores: calmo, processando, pensando, alerta, som e pausado.
   · Narrador: balões curtos vindos das regras locais e do Ollama (pela ponte).
   · Cards no estilo widgets: arrastáveis com inércia, inclinação 3D e brilho que segue o cursor.
   Tudo o que é pesado (Ollama, áudio, persistência) roda em threads do lado Python. */
(function () {
  'use strict';

  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => Array.from(r.querySelectorAll(s));
  const lim = (v, a, b) => Math.max(a, Math.min(b, v));
  const DPR = () => window.devicePixelRatio || 1;
  // o bitmap acompanha largura E altura do elemento; senão o desenho estica (orbes viram elipses)
  const ajustarCanvas = (c, w, h) => {
    const bw = Math.round(w * DPR()), bh = Math.round(h * DPR());
    if (c.width !== bw || c.height !== bh) { c.width = bw; c.height = bh; }
  };
  const nucleo = $('#nucleo');

  const TAM = {
    abertura: { w: 440, h: 170, r: 30 },
    compacta: { w: 280, h: 40, r: 20 },      // fechada: a mesma mini-faixa do rodapé, em cima ou solta
    repouso: { w: 64, h: 40, r: 20 },        // parada e fechada: só o orbe (personas e ondas somem)
    rodape: { w: 280, h: 40, r: 20 },        // modo escondido: mini-faixa no rodapé (como o Coucou)
    home: { w: 1000, h: 480, r: 30 },
    grande: { w: 1000, h: 594, r: 30 },
    mini: { w: 680, h: 460, r: 26 },          // ilha compacta: altura fixa; as abas só mudam a largura
    chat: { w: 800, h: 460, r: 26 },
    mini_musica: { w: 400, h: 40, r: 20 },    // tocando: a cápsula vira o cartão da música (nota, título, letra)
    musica: { w: 680, h: 460, r: 26 },        // painel da música: capa, tempo, controles
    musicaLetra: { w: 900, h: 460, r: 26 },   // o mesmo painel com a letra ao lado (botão ⤢)
  };
  const VISTAS_GRANDES = new Set(['som', 'painel', 'grade', 'fluxos', 'chat', 'cerebro', 'hub']);
  const TAM_ABA = {                       // só a largura varia; a altura é sempre a do chat
    tradutor: { w: 720, h: 460, r: 26 },
    calendario: { w: 760, h: 460, r: 26 },
    wallpapers: { w: 800, h: 460, r: 26 },
    monitor: { w: 860, h: 460, r: 26 },
    som: { w: 840, h: 460, r: 26 },
    painel: { w: 920, h: 460, r: 26 },
    grade: { w: 980, h: 460, r: 26 },
    fluxos: { w: 980, h: 460, r: 26 },
    cerebro: { w: 980, h: 460, r: 26 },
  };
  const HUMORES = {
    calmo: ['#45e6ff', '#7c6bff'],
    escuta: ['#45e6ff', '#2ad8ff'],
    processando: ['#4dffb0', '#45a3ff'],
    pensando: ['#b07bff', '#ff6bd6'],
    alerta: ['#ffb547', '#ff5a6e'],
    pausado: ['#8a90a6', '#4b5066'],
  };
  const PROMPT_ANALISE = 'Você é o assistente técnico deste dashboard. Analise os seguintes dados do sistema e dê um diagnóstico rápido: ';
  const MAX_HISTORICO = 20;

  let ponte = null;
  let ouvindoNucleo = false;   // "Ok Núcleo" ouvido: o orbe vira o modo escuta
  let limiteOuvindo = 0;       // teto do modo escuta: se os sinais morrem, a faixa não fica presa
  const DIAGRAMAS = ['persona', 'automacao', 'automacao_apps'];
  let modoTopo = true;                    // encostada no topo da tela (false: livre, arrastável)
  let modoRodape = false;                 // encostada no rodapé: mini-faixa, desgruda puxando para cima
  const DESGRUDAR_PX = 14;                // puxar este tanto para baixo a solta do topo
  let estado = {};
  let provedorUiPronta = false;
  let whatsappUiPronta = false;
  let aberta = false, fixada = false, vista = 'home';
  let repousoTimer = 0, emRepouso = false;
  let timerFechar = null;
  let audioAtivo = false, bandas = new Array(24).fill(0), rms = 0, pico = 0;
  let pensandoNarrador = false, alertaAte = 0;
  let historico = [], modelos = [], respondendo = false, bolhaAtual = null, textoAtual = '';
  let tocandoAntes = false, musicaLetraAberta = false, musicaTocandoFlag = false, anexos = [];

  /* ======================= forma do corpo ======================= */
  const mola = { w: TAM.compacta.w, h: TAM.compacta.h, r: TAM.compacta.r, alvo: { ...TAM.compacta } };

  function aplicarForma() {
    nucleo.style.width = mola.w.toFixed(1) + 'px';
    nucleo.style.height = mola.h.toFixed(1) + 'px';
    const rr = mola.r.toFixed(1) + 'px';
    // topo/rodapé: o canto que encosta na borda da tela fica reto — o ombro côncavo faz a junção
    nucleo.style.borderRadius = modoTopo ? `0 0 ${rr} ${rr}` : modoRodape ? `${rr} ${rr} 0 0` : rr;
    posicionarBalao();              // o card acompanha a cápsula durante a mola e o arrasto
  }

  function aplicarModo(m) {
    modoTopo = m === 'topo';
    modoRodape = m === 'rodape';
    nucleo.classList.toggle('topo', modoTopo);
    nucleo.classList.toggle('livre', m === 'livre');
    nucleo.classList.toggle('rodape', modoRodape);
    aplicarForma();
    informarRegiao(mola.w, mola.h);
    moverPara(tamanhoAtual());        // rodapé tem tamanho próprio (mini-faixa)
    agendarRepouso();                 // troca de modo conta como atividade
  }

  function posicionarBalao() {
    // o card flutua colado na barra: embaixo no topo/livre, em cima no rodapé ou quando não cabe abaixo
    const balao = $('#balao');
    if (!balao || !balao.classList.contains('ativo')) return;
    // com a barra de abas à vista, o aviso sai depois dela em vez de cobrir o painel
    const abas = $('#cp-abas');
    const ancora = (abas.classList.contains('ativa') ? abas : $('#barra') || nucleo).getBoundingClientRect();
    const vw = document.documentElement.clientWidth, vh = document.documentElement.clientHeight;
    const b = balao.getBoundingClientRect();
    balao.style.left = lim(ancora.left + ancora.width / 2 - b.width / 2, 8, Math.max(8, vw - b.width - 8)) + 'px';
    balao.style.right = 'auto';
    if (modoRodape || ancora.bottom + 8 + b.height > vh - 4) {
      balao.style.top = 'auto';
      balao.style.bottom = Math.max(8, vh - ancora.top + 8) + 'px';
    } else {
      balao.style.bottom = 'auto';
      balao.style.top = (ancora.bottom + 8) + 'px';
    }
  }

  // barra de abas fora da ilha: segue o tamanho final da cápsula (que fica sempre centralizada)
  const barraAbas = $('#cp-abas');
  function posicionarAbas(alvo) {
    const visivel = aberta && (vista === 'compacto' || vista === 'musica');
    barraAbas.classList.toggle('ativa', visivel);
    if (!visivel) return;
    const fora = (modoTopo || modoRodape ? 0 : 6) + alvo.h + 8 + 'px';
    barraAbas.style.top = modoRodape ? 'auto' : fora;
    barraAbas.style.bottom = modoRodape ? fora : 'auto';
  }

  function informarRegiao(w, h) {
    if (!ponte) return;
    // região clicável só um pouco maior que a cápsula (sem a "caixa invisível" que capturava o mouse ao redor)
    const folga = 2, recuo = 6, largura = document.documentElement.clientWidth;
    // notch: encostada no topo/rodapé, a cápsula encosta na borda mesma; livre fica recuada 6 px.
    // Os ombros côncavos (--fillet) ficam fora da pílula: entram na região, senão a janela os corta.
    const ombro = (modoTopo || modoRodape) ? parseFloat(getComputedStyle(nucleo).getPropertyValue('--fillet')) || 0 : 0;
    let x = (largura - w) / 2 - folga - ombro;
    let y = modoRodape ? document.documentElement.clientHeight - h - folga
         : modoTopo ? -folga : recuo - folga;
    let direita = x + w + folga * 2 + ombro * 2, base = y + h + folga * 2;
    if (barraAbas.classList.contains('ativa')) {
      const a = barraAbas.getBoundingClientRect();
      x = Math.min(x, a.left - folga); y = Math.min(y, a.top - folga);
      direita = Math.max(direita, a.right + folga); base = Math.max(base, a.bottom + folga);
    }
    const balao = $('#balao');
    if (balao && balao.classList.contains('ativo') && getComputedStyle(balao).visibility !== 'hidden') {
      posicionarBalao();                                  // mede o card já no lugar certo
      const b = balao.getBoundingClientRect();
      x = Math.min(x, b.left - folga); y = Math.min(y, b.top - folga);
      direita = Math.max(direita, b.right + folga); base = Math.max(base, b.bottom + folga);
    }
    ponte.definir_regiao(Math.round(x), Math.round(y), Math.round(direita - x), Math.round(base - y));
  }

  // Abrir/fechar animam SÓ transform:scale (compositor). A mola antiga escrevia
  // width/height/border-radius a cada quadro: layout + repaint da página inteira ~60x/s,
  // que era o "abrir a 3 fps". Agora o corpo vai ao tamanho final num único layout.
  let animaForma = null;

  function moverPara(alvo) {
    const de = { w: mola.w, h: mola.h, r: mola.r };
    const mudou = Math.abs(de.w - alvo.w) > .5 || Math.abs(de.h - alvo.h) > .5;
    mola.alvo = { ...alvo };
    posicionarAbas(alvo);
    const encolhendo = mudou && alvo.h < de.h && alvo.w < de.w;
    if (animaForma) { animaForma.cancel(); animaForma = null; }
    if (!mudou) { Object.assign(mola, alvo); aplicarForma(); informarRegiao(alvo.w, alvo.h); return; }
    // Abrir/fechar RECORTAM (clip-path) em vez de escalar: o conteúdo nunca é esticado/achatado.
    // O corpo fica no maior dos dois tamanhos durante o movimento; só o recorte vai de um formato ao outro.
    const S = { w: Math.max(de.w, alvo.w), h: Math.max(de.h, alvo.h) };
    Object.assign(mola, { w: S.w, h: S.h, r: alvo.r });
    aplicarForma();
    informarRegiao(S.w, S.h);                                  // cobre a forma durante o movimento
    const fil = parseFloat(getComputedStyle(nucleo).getPropertyValue('--fillet')) || 0;
    const recorte = (v, r) => {
      if (!(modoTopo || modoRodape)) {
        const lado = ((S.w - v.w) / 2).toFixed(1), resto = (S.h - v.h).toFixed(1), rr = (r || 0).toFixed(1);
        return `inset(0px ${lado}px ${resto}px ${lado}px round ${rr}px)`;
      }
      // topo/rodapé: o recorte é a silhueta inteira (pílula + ombros côncavos). Os ombros caem dentro
      // da caixa do corpo (que é maior durante o movimento) e acompanham a pílula ao encolher/crescer.
      const cx = S.w / 2, x0 = cx - v.w / 2, x1 = cx + v.w / 2, f = fil;
      const rb = Math.max(0, Math.min(r || 0, v.h - f)), n = (a) => a.toFixed(1);
      if (modoTopo) {
        return `path('M ${n(x0 - f)} 0 L ${n(x1 + f)} 0 A ${f} ${f} 0 0 0 ${n(x1)} ${f} L ${n(x1)} ${n(v.h - rb)} ` +
          `A ${n(rb)} ${n(rb)} 0 0 1 ${n(x1 - rb)} ${n(v.h)} L ${n(x0 + rb)} ${n(v.h)} ` +
          `A ${n(rb)} ${n(rb)} 0 0 1 ${n(x0)} ${n(v.h - rb)} L ${n(x0)} ${f} A ${f} ${f} 0 0 0 ${n(x0 - f)} 0 Z')`;
      }
      const yt = S.h - v.h, yb = S.h;
      return `path('M ${n(x0 - f)} ${n(yb)} L ${n(x1 + f)} ${n(yb)} A ${f} ${f} 0 0 1 ${n(x1)} ${n(yb - f)} L ${n(x1)} ${n(yt + rb)} ` +
        `A ${n(rb)} ${n(rb)} 0 0 0 ${n(x1 - rb)} ${n(yt)} L ${n(x0 + rb)} ${n(yt)} ` +
        `A ${n(rb)} ${n(rb)} 0 0 0 ${n(x0)} ${n(yt + rb)} L ${n(x0)} ${n(yb - f)} A ${f} ${f} 0 0 1 ${n(x0 - f)} ${n(yb)} Z')`;
    };
    const raioDe = Math.min(de.r || alvo.r, alvo.r * 1.5);
    const opc = { duration: encolhendo ? 320 : 380, fill: 'forwards', easing: encolhendo ? 'cubic-bezier(.45, 0, .2, 1)' : 'cubic-bezier(.25, 1.15, .35, 1)' };
    const anim = nucleo.animate([
      { clipPath: recorte(de, raioDe), offset: 0 },
      { clipPath: recorte(alvo, alvo.r), offset: 1 },
    ], opc);
    const extras = [];
    if (modoTopo || modoRodape) {          // os ombros (::before/::after) acompanham as laterais da pílula
      const d0 = (S.w - de.w) / 2, d1 = (S.w - alvo.w) / 2;
      [['::before', 1], ['::after', -1]].forEach(([pe, sinal]) => extras.push(nucleo.animate([
        { transform: `translateX(${(sinal * d0).toFixed(1)}px)`, offset: 0 },
        { transform: `translateX(${(sinal * d1).toFixed(1)}px)`, offset: 1 },
      ], { ...opc, pseudoElement: pe })));
    }
    let soltarConteudo = () => {};
    if (aberta) {
      const barra = $('#barra'), corpo = $('.corpo'), dx = (S.w - alvo.w) / 2, dy = S.h - alvo.h;
      const de0 = getComputedStyle(corpo);
      const esq = parseFloat(de0.left) || 0, dir = parseFloat(de0.right) || 0, baixo = parseFloat(de0.bottom) || 0;
      barra.style.marginInline = dx + 'px';
      Object.assign(corpo.style, { left: esq + dx + 'px', right: dir + dx + 'px', bottom: baixo + (modoRodape ? 0 : dy) + 'px' });
      soltarConteudo = () => { barra.style.marginInline = ''; corpo.style.left = corpo.style.right = corpo.style.bottom = ''; };
      [barra, corpo].forEach(n => extras.push(n.animate(
        [{ opacity: 0, offset: 0 }, { opacity: 0, offset: .3 }, { opacity: 1, offset: 1 }], { duration: opc.duration, easing: 'ease-out' })));
    }
    const todas = [anim, ...extras];
    animaForma = { cancel: () => { soltarConteudo(); todas.forEach((a) => a.cancel()); } };
    const handle = animaForma;
    anim.onfinish = () => {
      if (animaForma !== handle) return;
      animaForma = null;
      Object.assign(mola, alvo); aplicarForma();               // tamanho real e solta recorte + ombros no mesmo instante
      handle.cancel();
      informarRegiao(alvo.w, alvo.h);
    };
  }

  let abrindo = false;
  function abertura() {
    if (abrindo || aberta) return;
    abrindo = true;
    const caixa = $('#abertura'), tela = caixa.querySelector('canvas'), c = tela.getContext('2d');
    const elenco = [window.criarPet('bryan'), window.criarFantasma(), window.criarPet('jorge')];
    const inicio = performance.now();
    caixa.hidden = false;
    nucleo.classList.add('abrindo');
    sairRepouso();
    moverPara(tamanhoAtual());
    nucleo.animate([{ translate: '0 -110%' }, { translate: '0 8%', offset: .65 }, { translate: '0 0' }],
      { duration: 620, easing: 'cubic-bezier(.3, .7, .3, 1)' });
    const quadro = agora => {
      const t = (agora - inicio) / 1000;
      c.clearRect(0, 0, tela.width, tela.height);
      elenco.forEach((ator, i) => {
        const entrada = lim((t - .35 - i * .18) / .45, 0, 1);
        const volta = entrada - 1, salto = 1 + 2.7 * volta ** 3 + 1.7 * volta ** 2;
        const tam = i === 1 ? 130 : 150;
        c.save();
        c.translate(120 + i * 180 - tam / 2, 180 - tam * .82 + (1 - salto) * 190 - Math.abs(Math.sin((t - i * .2) * 6)) * 10 * entrada);
        ator.desenhar(c, agora, { w: tam, h: tam, estado: t > 1.5 ? 'brincando' : 'idle', sono: 0,
          lookX: (1 - i) * .6, lookY: 0, cor: '#fcf8f2' });
        c.restore();
      });
      if (t < 2.8) { requestAnimationFrame(quadro); return; }
      abrindo = false;
      caixa.hidden = true;
      nucleo.classList.remove('abrindo');
      moverPara(tamanhoAtual());
      agendarRepouso();
    };
    requestAnimationFrame(quadro);
  }

  function tamanhoAtual() {
    if (abrindo && !aberta) return TAM.abertura;
    if (!aberta && musicaTocandoFlag && estado.ilha_musica_auto !== false) return TAM.mini_musica;
    if (aberta && vista === 'musica') return musicaLetraAberta ? TAM.musicaLetra : TAM.musica;
    if (aberta && vista === 'compacto') {
      const a = window.nucleoCompacta ? window.nucleoCompacta.aba() : '';
      return a === 'chat' ? TAM.chat : (TAM_ABA[a] || TAM.mini);
    }
    if (aberta) return VISTAS_GRANDES.has(vista) ? TAM.grande : TAM.home;
    if (emRepouso && !modoRodape) return TAM.repouso;         // em repouso a pílula vira só o orbe
    return modoRodape ? TAM.rodape : TAM.compacta;   // o balão é card flutuante: a pílula nunca estica
  }

  function sairRepouso() {
    clearTimeout(repousoTimer);
    if (!emRepouso) return;
    emRepouso = false;
    nucleo.classList.remove('repouso');
    moverPara(tamanhoAtual());
  }

  function entrarRepouso() {
    if (estado.ilha_repouso === false) return;
    if (abrindo || aberta || modoRodape || balaoOcupado || musicaTocandoFlag || ouvindoNucleo
        || $('#balao').classList.contains('ativo')) return;
    emRepouso = true;
    nucleo.classList.add('repouso');
    moverPara(tamanhoAtual());
  }

  function agendarRepouso() {
    sairRepouso();
    repousoTimer = setTimeout(entrarRepouso, Number(estado.ilha_repouso_ms) || 8000);
  }

  function abrir(valor) {
    if (valor === aberta) return;
    if (valor && musicaTocandoFlag && estado.ilha_musica_auto !== false && (vista === 'home' || vista === 'compacto')) mostrarVista('musica');
    aberta = valor;
    agendarRepouso();
    nucleo.classList.toggle('aberto', valor);
    pintarFaixaMusica();
    if (!valor) cancelarContagem();
    if (valor) ajustarVistaAoEstilo();
    moverPara(tamanhoAtual());
    if (valor) setTimeout(redimensionarCanvases, 60);
    levarJorge(valor && chatAberto());
  }

  // Um único indicador do Núcleo: o da barra. Com o chat aberto ele se transfere para o cabeçalho (sem crescer),
  // acorda e conversa; ao sair do chat, volta para a ilha e dorme de novo.
  function levarJorge(aoChat) {
    const cv = $('#jorge-ilha'), destino = $(aoChat ? '#chat-jorge-slot' : '#jorge-slot-ilha');
    if (!cv || !destino || cv.parentElement === destino) return;
    const antes = cv.getBoundingClientRect();
    destino.appendChild(cv);
    const depois = cv.getBoundingClientRect();
    if (antes.width && depois.width) {
      cv.animate([{ transform: `translate(${antes.left - depois.left}px, ${antes.top - depois.top}px)` },
        { transform: 'none' }], { duration: 520, easing: 'cubic-bezier(.2, .8, .2, 1)' });
    }
  }

  // Recolher após sair: a barra fina encolhe mostrando o tempo que falta (guia: primeiro commit).
  // Entrar de novo cancela; Fixar mantém aberta; o tempo é ajustado em Controles.
  let recolherS = Number(localStorage.getItem('nucleo.recolherS')) || 3;
  const contagem = $('#contagem');
  let recolherEm = 0, contagemFrame = 0;
  function podeRecolher() {
    return aberta && !fixada && !respondendo && document.activeElement !== $('#entrada')
      && $('#modelo-lista').hidden;
  }
  function agendarRecolher() {
    if (!podeRecolher()) return;
    clearTimeout(timerFechar);
    recolherEm = performance.now() + recolherS * 1000;
    contagem.hidden = vista !== 'hub';
    timerFechar = setTimeout(() => abrir(false), recolherS * 1000);
    desenharContagem();
  }
  function desenharContagem() {
    if (!recolherEm) return;
    const falta = lim((recolherEm - performance.now()) / (recolherS * 1000), 0, 1);
    contagem.style.transform = `scaleX(${falta.toFixed(3)})`;
    contagemFrame = requestAnimationFrame(desenharContagem);
  }
  function cancelarContagem() {
    clearTimeout(timerFechar);
    cancelAnimationFrame(contagemFrame);
    recolherEm = 0;
    contagem.hidden = true;
  }

  // abrir é SÓ no clique (orbe/balão). Voltar com o mouse só segura o painel aberto:
  // cancela a contagem de recolher; sair dela recomeça a contagem.
  // durante o arraste a janela anda sob o cursor: esses eventos de entrada/saída não contam
  let arrastando = false, fimArrasteT = 0;
  nucleo.addEventListener('mouseenter', () => {
    if (arrastando) return;
    cancelarContagem();
  });
  nucleo.addEventListener('mouseleave', () => {
    if (!arrastando) agendarRecolher();
  });
  // a barra de abas é parte da ilha: o mouse nela não conta como saída
  barraAbas.addEventListener('mouseenter', () => cancelarContagem());
  barraAbas.addEventListener('mouseleave', () => agendarRecolher());
  barraAbas.addEventListener('click', e => {
    const botao = e.target.closest('button[data-aba]');
    if (botao && vista !== 'compacto') { mostrarVista('compacto'); window.nucleoCompacta.mostrarAba(botao.dataset.aba); }
  });
  // Arrastar: segurar a barra, a alça da tira ou qualquer área vazia do painel move a ilha.
  // Encostada no topo ela desliza na horizontal; uma puxada clara para baixo a solta ("desgrudar").
  // Passou de 4 px vira arraste; o clique que vem logo depois é ignorado.
  let arraste = null, arrastou = false;
  const SEM_ARRASTE = 'button, input, select, textarea, label, a, summary, details, canvas, iframe, [contenteditable], ' +
    '.trilho, .mensagens, .composer, .falas, .escolha-lista, .reacoes-lista, .regra, .gv-lista';
  nucleo.addEventListener('pointerdown', e => {
    if (e.button !== 0 || arraste || e.target.closest(SEM_ARRASTE)) return;
    // Mantém os eventos enquanto a janela acompanha o cursor e sai da posição inicial.
    try { nucleo.setPointerCapture(e.pointerId); } catch (_) { /* captura indisponível no WebEngine */ }
    arraste = { x: e.screenX, y: e.screenY, sx: e.screenX, sy: e.screenY };
    arrastou = false;
  });
  document.addEventListener('pointermove', e => {
    if (!arraste) return;
    const dx = e.screenX - arraste.x, dy = e.screenY - arraste.y;
    if (!arrastou && Math.hypot(e.screenX - arraste.sx, e.screenY - arraste.sy) < 4) return;
    if (!arrastou) { arrastando = true; cancelarContagem(); }
    arrastou = true;
    arraste.x = e.screenX; arraste.y = e.screenY;
    if (modoTopo || modoRodape) {
      // encostada numa borda: desliza na horizontal; desgruda só com puxada clara
      // para fora da borda — topo pede para baixo, rodapé pede para cima (diagonal conta)
      const tx = e.screenX - arraste.sx, ty = e.screenY - arraste.sy;
      const puxada = modoTopo ? ty : -ty;
      if (puxada < DESGRUDAR_PX || puxada < Math.abs(tx) * .6) {
        if (dx && ponte) ponte.arrastar(Math.round(dx), 0);
        return;
      }
      aplicarModo('livre');
      if (ponte) ponte.desgrudar();
      nucleo.classList.add('soltando');
      setTimeout(() => nucleo.classList.remove('soltando'), 480);
    }
    if (dx || dy) { if (ponte) ponte.arrastar(Math.round(dx), Math.round(dy)); }
  });
  const soltar = () => {
    if (!arraste) return;
    if (arrastou && ponte) ponte.soltar();
    arraste = null;
    if (arrastou) { clearTimeout(fimArrasteT); fimArrasteT = setTimeout(() => { arrastando = false; }, 450); }
    setTimeout(() => { arrastou = false; }, 0);   // o clique que vem depois do arraste não conta
  };
  document.addEventListener('pointerup', soltar);
  document.addEventListener('pointercancel', soltar);
  $('#orbe').addEventListener('click', () => { if (arrastou) return; orbe.explodir(); abrir(!aberta); });
  // fechada, qualquer ponto vazio da cápsula abre: não depende de acertar o orbe
  nucleo.addEventListener('click', e => {
    if (!aberta && !arrastou && !e.target.closest(SEM_ARRASTE + ', #orbe')) abrir(true);
  });
  // encostar no orbe em repouso já devolve a mini-faixa; o repouso volta a ser armado
  nucleo.addEventListener('pointerenter', () => { clearTimeout(repousoTimer); sairRepouso(); });   // mouse em cima: mini-faixa fica
  nucleo.addEventListener('pointerleave', () => agendarRepouso());
  agendarRepouso();
  // o balão de música abre o painel com capa, tempo e controles, mesmo com a faixa pausada
  $('#balao').addEventListener('click', () => {
    if (arrastou) return;
    const musica = $('#balao').classList.contains('midia') && !!musicaNoBalao && estado.ilha_midia !== false;
    abrir(true);
    if (musica) mostrarVista('musica');
  });
  function fixarAberta(valor) {
    fixada = valor;
    $('#fixar').classList.toggle('ligado', fixada);
    $('#ctl-fixar').classList.toggle('ligada', fixada);
    if (fixada) cancelarContagem();
    else if (aberta && !nucleo.matches(':hover')) agendarRecolher();
  }
  $('#fixar').addEventListener('click', () => fixarAberta(!fixada));
  $('#ctl-fixar').addEventListener('click', () => fixarAberta(!fixada));
  $('#recolher').addEventListener('click', () => { fixada = false; $('#fixar').classList.remove('ligado'); abrir(false); });
  const recolherSlider = $('#ctl-recolher');
  recolherSlider.value = recolherS;
  $('#ctl-recolher-v').textContent = recolherS + ' s';
  recolherSlider.addEventListener('input', () => {
    recolherS = Number(recolherSlider.value);
    localStorage.setItem('nucleo.recolherS', String(recolherS));
    $('#ctl-recolher-v').textContent = recolherS + ' s';
  });

  /* ======================= relógio ======================= */
  function relogio() {
    const d = new Date();
    const hora = d.toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' });
    const data = d.toLocaleDateString('pt-BR', { weekday: 'short', day: '2-digit', month: 'short' })
      .replace(/\./g, '').toUpperCase();
    $('#hora').textContent = hora;
    $('#data').textContent = data;
    if ($('#chat-hora')) $('#chat-hora').textContent = hora;
    if ($('#chat-data')) $('#chat-data').textContent = data;
    const hourHand = $('#chat-clock-hour'), minuteHand = $('#chat-clock-minute');
    if (hourHand && minuteHand) {
      const minute = d.getMinutes();
      hourHand.style.transform = `rotate(${(d.getHours() % 12) * 30 + minute * .5}deg)`;
      minuteHand.style.transform = `rotate(${minute * 6}deg)`;
    }
  }
  setInterval(relogio, 1000);
  relogio();

  /* ======================= cores vivas ======================= */
  const hex = h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16));
  const cor = { a1: hex(HUMORES.calmo[0]), a2: hex(HUMORES.calmo[1]) };

  function hslParaRgb(h, s, l) {
    s /= 100; l /= 100;
    const k = n => (n + h / 30) % 12, a = s * Math.min(l, 1 - l);
    const f = n => l - a * Math.max(-1, Math.min(k(n) - 3, Math.min(9 - k(n), 1)));
    return [255 * f(0), 255 * f(8), 255 * f(4)];
  }

  function humorAtual() {
    if (performance.now() < alertaAte) return 'alerta';
    if (ouvindoNucleo) return 'escuta';
    if (respondendo || pensandoNarrador) return 'pensando';
    if (estado.processando) return 'processando';
    if (audioAtivo && rms > .004) return 'som';
    if (estado.pausado) return 'pausado';
    return 'calmo';
  }

  function alvoDeCor(humor) {
    if (humor !== 'som') return HUMORES[humor].map(hex);
    // a cor do som: graves puxam para violeta/âmbar, agudos para ciano
    let soma = 0, peso = 0;
    bandas.forEach((v, i) => { soma += v * i; peso += v; });
    const centro = peso ? soma / peso / (bandas.length - 1) : .5;
    const h = 300 - centro * 130;
    return [hslParaRgb(h, 95, 62), hslParaRgb((h + 55) % 360, 90, 60)];
  }

  const ultimoCss = { a1: '', a2: '' };
  let ultimaEscritaCss = 0;
  function atualizarCores() {
    const humor = humorAtual();
    if (nucleo.dataset.humor !== humor) nucleo.dataset.humor = humor;
    const [b1, b2] = alvoDeCor(humor);
    for (let i = 0; i < 3; i++) {
      cor.a1[i] += (b1[i] - cor.a1[i]) * .06;
      cor.a2[i] += (b2[i] - cor.a2[i]) * .06;
    }
    const css = c => `rgb(${c.map(Math.round).join(',')})`;
    // var no :root invalida o estilo da ilha inteira — só escreve quando o valor muda
    const s1 = css(cor.a1), s2 = css(cor.a2);
    const st = document.documentElement.style;
    // com música a cor segue o espectro e muda todo quadro: cada escrita aqui invalida o estilo da
    // página inteira (Hub incluso) e reinicia as transições de dezenas de botões. 10 Hz bastam.
    const agora = performance.now();
    if ((s1 !== ultimoCss.a1 || s2 !== ultimoCss.a2) && (humor !== 'som' || agora - ultimaEscritaCss >= 100)) {
      st.setProperty('--a1', s1); st.setProperty('--a2', s2);
      ultimoCss.a1 = s1; ultimoCss.a2 = s2; ultimaEscritaCss = agora;
    }
    return humor;
  }

  /* ======================= mascote: o rosto do pet, como body/desenho_rosto.py ======================= */
  // Mesmo desenho do pet (moldura, tela, olhos por emoção, piscada, olhar, boca, gravata e óculos).
  // As formas dos olhos e as cores vêm do Python (ponte.aparencia_pet), sem duplicar a tabela.
  const mascote = (() => {
    const c = $('#mascote'), ctx = c.getContext('2d');
    const W = 64, H = 50, K = .28;                 // margem inferior extra para não cortar mãos e braços no modo compacto
    const FORMA0 = { w: 30, h: 40, inner: .14, outer: 0, smile: 0, dy: 0 };
    let olhos = {}, cores = { moldura: '#63e56f', casca: '#101512', tela: '#171e19', olho: '#3ee877', brilho: '#c8ffd8' };
    let acess = {}, forma = { ...FORMA0 }, emocao = 'observando', boca = 0, t = 0, bracos = null;
    // ============================================================================
    // BRAÇOS - física massa-mola (mesma do body/bracos.py; AJUSTE OS PESOS AQUI)
    //   rigidez: força do retorno ao alvo (alta = braço pesado/duro)
    //   amortecimento: atrito por frame (perto de 1 = seco; baixo = quica, inércia)
    // ============================================================================
    const BRACO_CFG = {
      rigPos: .20, amoPos: .66,      // posição: 90% em ~67 ms, quica de ~15% (fluido, não gelatinoso)
      rigRot: .18, amoRot: .66,      // rotação: pêndulo colado no gesto
      rigSq: .26, amoSq: .66,        // squash: deforma e volta num flash
      ganhoRot: .55, ganhoSq: .05, sqMax: .30,
      idleAmp: 4, idleFreq: 3, idleFase: 1.3, idleSway: 1.8,
      falaAmp: 14, falaFreqE: 16, falaFreqD: 14, ganhoBoca: .3,
      exag: 1.6,                            // exagero do mascote: na escala .28 o movimento some sem ele
      impulsoP: .08, impulsoX: 3, impulsoY: 4, impulsoAlcance: 12,
      // gestos por emoção (espelha EMOCAO_* de bracos.py) - energia amplifica a fala
      energia: { feliz: 1.3, bravo: 1.5, assustado: 1.2, dramatico: 1.4, curioso: 1, observando: .8, contente: .9, triste: .4, dormindo: .1 },
      felizFreq: 1.6, felizJab: 9, felizJanela: .30, felizAbre: 3,
      bravoFreq: 32, bravoAmp: 2.6, bravoFecha: 6, bravoSobe: 5,
      tristeCaem: 9, tristeFreq: 1.2, dormindoCaem: 11,
      sustoSobe: 10, sustoAbre: 8, sustoTremor: 22,
      curioSobe: 9, curioTroca: .35,
      dramaAmp: 14, dramaFreq: 4,
    };
    const molaB = (rig, amo) => ({ v: 0, t: 0, vel: 0, rig, amo });
    const passoBra = m => { m.vel += (m.t - m.v) * m.rig; m.vel *= m.amo; m.v += m.vel; };
    const bracoB = lado => ({
      lado,
      x: molaB(BRACO_CFG.rigPos, BRACO_CFG.amoPos), y: molaB(BRACO_CFG.rigPos, BRACO_CFG.amoPos),
      rot: molaB(BRACO_CFG.rigRot, BRACO_CFG.amoRot), sq: molaB(BRACO_CFG.rigSq, BRACO_CFG.amoSq),
      fisica() {
        passoBra(this.x); passoBra(this.y); passoBra(this.rot); passoBra(this.sq);
        this.rot.t = -this.lado * this.x.vel * BRACO_CFG.ganhoRot;              // pêndulo: inclina com o movimento
        this.sq.t = 1 + Math.min(BRACO_CFG.sqMax, (Math.abs(this.x.vel) + Math.abs(this.y.vel)) * BRACO_CFG.ganhoSq);
      },
    });
    const bra = { esq: bracoB(-1), dir: bracoB(1) };
    const pulo = molaB(.20, .66);               // o mascote pula quando o pet é cutucado/arremessado
    let piscada = 0, proxPiscada = 2, gx = 0, gy = 0, pontX = -1e4, pontY = -1e4;
    let felizFechado = false, carinhoAte = 0;   // carinho: olhinhos ^^ + corações (estado ou gesto)
    let esfrega = [], ultimoCarinho = 0;        // esfregar o mouse no mascote = carinho (como no pet)
    let fora = false;                           // modo um-persona-só: ele está fora, o mascote se esconde
    let puxar = null;                           // arrastar o mascote para baixo = tirar ele da ilha
    // gestos transitórios por reação (espelha REACAO_DUR de bracos.py) - prioridade sobre o repouso
    const REACAO_DUR = { cutucada: .7, carinho: 1.4, arremesso: 1.3, dispensa: .8, preso: 1, fuga: 1, assustado: .7 };
    let braReacao = null;                       // {acao, t0} em segundos
    c.width = W * DPR(); c.height = H * DPR();
    document.addEventListener('pointermove', e => { pontX = e.clientX; pontY = e.clientY; });

    function rr(x, y, w, h, r) {
      ctx.beginPath(); ctx.moveTo(x + r, y); ctx.arcTo(x + w, y, x + w, y + h, r); ctx.arcTo(x + w, y + h, x, y + h, r);
      ctx.arcTo(x, y + h, x, y, r); ctx.arcTo(x, y, x + w, y, r); ctx.closePath();
    }

    function desenhar(dt) {
      if (fora) { ctx.clearRect(0, 0, c.width, c.height); return; }   // ele saiu: o mascote não desenha
      t += dt;
      const destino = olhos[emocao] || olhos.observando || FORMA0, k = Math.min(1, dt * 9);
      for (const p of ['w', 'h', 'inner', 'outer', 'smile', 'dy']) forma[p] += (destino[p] - forma[p]) * k;
      proxPiscada -= dt;
      if (proxPiscada <= 0) { piscada = .14; proxPiscada = 2.5 + Math.random() * 3; }
      piscada = Math.max(0, piscada - dt);
      const pisco = piscada > 0 ? .05 : 1;
      const r = c.getBoundingClientRect();
      gx += (lim((pontX - (r.left + r.width / 2)) / 160, -1, 1) - gx) * Math.min(1, dt * 6);
      gy += (lim((pontY - (r.top + r.height / 2)) / 120, -1, 1) - gy) * Math.min(1, dt * 6);
      boca += ((respondendo ? 3 + 9 * Math.abs(Math.sin(t * 9)) : 0) - boca) * Math.min(1, dt * 14);

      ctx.setTransform(DPR(), 0, 0, DPR(), 0, 0);
      ctx.clearRect(0, 0, W, H);
      passoBra(pulo);                                     // a mola do pulo anda todo frame
      ctx.translate(W / 2, H / 2 + pulo.v * K); ctx.scale(K, K);
      ctx.lineJoin = 'round';
      if (bracos) {
        // estados: gesticula na fala (ondas + impulsos de velocidade); em repouso, gesto da emoção
        bra.esq.fisica(); bra.dir.fisica();
        const tm = performance.now() / 1000, C = BRACO_CFG;
        if (braReacao && tm - braReacao.t0 <= (REACAO_DUR[braReacao.acao] || 0)) {
          // reflexo transitório: os mesmos alvos de _gesto em bracos.py
          const a = braReacao.acao;
          if (a === 'cutucada') {
            bra.esq.y.t = bra.dir.y.t = -14; bra.esq.x.t = -14; bra.dir.x.t = 14;
          } else if (a === 'carinho') {
            bra.esq.y.t = -16 + Math.sin(tm * 14) * 3; bra.dir.y.t = -16 + Math.sin(tm * 14 + 1.1) * 3;
            bra.esq.x.t = 12; bra.dir.x.t = -12;
          } else if (a === 'arremesso' || a === 'fuga') {
            const f = tm * 18;
            bra.esq.x.t = bra.dir.x.t = Math.sin(f) * 14;
            bra.esq.y.t = bra.dir.y.t = Math.cos(f) * 12 - 4;
          } else if (a === 'dispensa') {
            bra.dir.x.t = 20; bra.dir.y.t = -6; bra.esq.x.t = -6; bra.esq.y.t = 4;
          } else if (a === 'preso') {
            bra.esq.y.t = Math.sin(tm * 16) * 10; bra.dir.y.t = -Math.sin(tm * 16) * 10;
            bra.esq.x.t = 8; bra.dir.x.t = -8;
          } else if (a === 'assustado') {
            bra.esq.y.t = -16 + Math.sin(tm * 25) * 2; bra.dir.y.t = -16 + Math.sin(tm * 25 + .7) * 2;
            bra.esq.x.t = -12; bra.dir.x.t = 12;
          }
        } else if (respondendo) {
          const en = C.energia[emocao] ?? .8, amp = C.falaAmp * en;
          bra.esq.y.t = Math.sin(tm * C.falaFreqE) * amp - boca * C.ganhoBoca;
          bra.dir.y.t = Math.cos(tm * C.falaFreqD) * amp - boca * C.ganhoBoca;
          if (Math.random() < C.impulsoP * en) {               // pico de gesto: impulso na velocidade (inércia)
            bra.esq.x.vel -= Math.random() * C.impulsoX * en; bra.dir.x.vel += Math.random() * C.impulsoX * en;
            bra.esq.y.vel -= Math.random() * C.impulsoY * en; bra.dir.y.vel -= Math.random() * C.impulsoY * en;
            bra.esq.x.t = -Math.random() * C.impulsoAlcance; bra.dir.x.t = Math.random() * C.impulsoAlcance;
          }
        } else {
          braReacao = null;                     // gesto acabou (ou não havia): volta ao repouso
          // repouso: cada emoção tem seu gesto (espelha _repouso de bracos.py)
          const resp = emocao === 'contente' ? 3 : C.idleAmp;
          // deriva lateral lenta: mesmo parado, o braço nunca congela
          bra.esq.x.t = Math.sin(tm * 1.7) * C.idleSway;
          bra.dir.x.t = Math.sin(tm * 1.7 + 2) * C.idleSway;
          if (emocao === 'feliz') {                            // "cut cut": cutucada alternada para o ar
            const fase = (tm * C.felizFreq) % 2;
            bra.esq.y.t = fase < C.felizJanela ? -C.felizJab : Math.sin(tm * C.idleFreq) * resp;
            bra.dir.y.t = (fase >= 1 && fase < 1 + C.felizJanela) ? -C.felizJab : Math.sin(tm * C.idleFreq + C.idleFase) * resp;
            bra.esq.x.t = fase < C.felizJanela ? -C.felizAbre : 0;
            bra.dir.x.t = (fase >= 1 && fase < 1 + C.felizJanela) ? C.felizAbre : 0;
          } else if (emocao === 'bravo') {                     // punhos fechados tremendo
            bra.esq.y.t = Math.sin(tm * C.bravoFreq) * C.bravoAmp - C.bravoSobe;
            bra.dir.y.t = Math.sin(tm * C.bravoFreq + .9) * C.bravoAmp - C.bravoSobe;
            bra.esq.x.t = C.bravoFecha + Math.sin(tm * C.bravoFreq * .7) * 1.2;
            bra.dir.x.t = -C.bravoFecha - Math.sin(tm * C.bravoFreq * .7) * 1.2;
          } else if (emocao === 'triste') {                    // caídos, respiração lenta
            bra.esq.y.t = C.tristeCaem + Math.sin(tm * C.tristeFreq) * resp;
            bra.dir.y.t = C.tristeCaem + Math.sin(tm * C.tristeFreq + C.idleFase) * resp;
          } else if (emocao === 'dormindo') {                  // largados no corpo
            bra.esq.y.t = bra.dir.y.t = C.dormindoCaem;
          } else if (emocao === 'assustado') {                 // para cima e abertos, tremendo
            bra.esq.y.t = -C.sustoSobe + Math.sin(tm * C.sustoTremor) * 1.1;
            bra.dir.y.t = -C.sustoSobe + Math.sin(tm * C.sustoTremor + .7) * 1.1;
            bra.esq.x.t = -C.sustoAbre; bra.dir.x.t = C.sustoAbre;
          } else if (emocao === 'curioso') {                   // um braço aponta e troca de lado
            const sobe = Math.sin(tm * C.curioTroca * 2 * Math.PI) > 0 ? -1 : 1;
            bra.esq.y.t = sobe < 0 ? -C.curioSobe : Math.sin(tm * C.idleFreq) * resp;
            bra.dir.y.t = sobe > 0 ? -C.curioSobe : Math.sin(tm * C.idleFreq + C.idleFase) * resp;
          } else if (emocao === 'dramatico') {                 // varreduras de teatro em oposição
            bra.esq.y.t = Math.sin(tm * C.dramaFreq) * C.dramaAmp;
            bra.dir.y.t = -Math.sin(tm * C.dramaFreq) * C.dramaAmp;
          } else {                                             // observando/contente: respiração
            bra.esq.y.t = Math.sin(tm * C.idleFreq) * resp;
            bra.dir.y.t = Math.sin(tm * C.idleFreq + C.idleFase) * resp;
          }
        }
        // renderização: ombro fixo sob a casca -> cotovelo curvo; a MÃO desenha depois do rosto
        ctx.lineCap = 'round';
        for (const b of [bra.esq, bra.dir]) {
          const mx = b.lado * 64 + b.x.v * C.exag, my = 55 + b.y.v * C.exag;   // a mão: exagero p/ ler na escala .28
          const ox = b.lado * 52, oy = 34, ex = (ox + mx) / 2 + b.lado * 6, ey = (oy + my) / 2 - 7;
          ctx.strokeStyle = bracos; ctx.lineWidth = 13;                       // membro: contorno neon largo
          ctx.beginPath(); ctx.moveTo(ox, oy); ctx.quadraticCurveTo(ex, ey, mx, my); ctx.stroke();
          ctx.strokeStyle = '#1e222b'; ctx.lineWidth = 7;                     // metal por dentro
          ctx.beginPath(); ctx.moveTo(ox, oy); ctx.quadraticCurveTo(ex, ey, mx, my); ctx.stroke();
        }
      }
      ctx.fillStyle = cores.casca; ctx.strokeStyle = cores.moldura; ctx.lineWidth = 5;
      rr(-60, -45, 120, 90, 20); ctx.fill(); ctx.stroke();
      ctx.fillStyle = cores.tela; rr(-49, -34, 98, 68, 12); ctx.fill();

      const carinhoOn = felizFechado || performance.now() < carinhoAte;
      if (carinhoOn) {                                    // carinho: olhinhos fechados de felicidade (^ ^)
        ctx.strokeStyle = cores.olho; ctx.lineWidth = 5; ctx.lineCap = 'round';
        for (const lado of [-1, 1]) {
          ctx.beginPath(); ctx.arc(lado * 24, forma.dy + 4, 14, Math.PI, 0); ctx.stroke();
        }
        ctx.fillStyle = '#ff6b8a';                        // corações subindo, como no pet Qt
        ctx.font = '11px "Segoe UI Emoji"'; ctx.textAlign = 'center';
        for (let i = 0; i < 6; i++) {
          const ciclo = (t * .45 + i * .173) % 1;
          ctx.globalAlpha = Math.min(1, ciclo * 6) * (1 - ciclo);
          ctx.fillText('♥', -45 + (i * 37) % 90 + 4 * Math.sin(t * 2 + i), 30 - ciclo * 85);
        }
        ctx.globalAlpha = 1;
      } else for (const lado of [-1, 1]) {
        const w = forma.w;
        let h = forma.h * pisco;
        if (emocao === 'curioso' && lado === 1) h *= 1.15;
        h = Math.max(h, 3);
        const cx = lado * 24 + gx * 4, cy = forma.dy + gy * 3, topo = cy - h / 2;
        ctx.fillStyle = cores.olho; rr(cx - w / 2, topo, w, h, Math.min(w, h) * .38); ctx.fill();
        if (pisco > .5) {                                   // pálpebras e sorriso cortam o olho com a cor da tela
          const fora = cx + lado * w / 2, dentro = cx - lado * w / 2;
          ctx.fillStyle = cores.tela;
          ctx.beginPath(); ctx.moveTo(fora + lado * 4, topo - 40); ctx.lineTo(dentro - lado * 4, topo - 40);
          ctx.lineTo(dentro - lado * 4, topo + forma.inner * h); ctx.lineTo(fora + lado * 4, topo + forma.outer * h);
          ctx.closePath(); ctx.fill();
          if (forma.smile > .02) {
            const ch = h * forma.smile * 1.6;
            ctx.beginPath(); ctx.ellipse(cx, topo + h + ch * .05, w * .75, ch / 2, 0, 0, Math.PI * 2); ctx.fill();
          }
          if (h >= 8) {                                     // brilho, só com o olho aberto
            ctx.save(); rr(cx - w / 2, topo, w, h, Math.min(w, h) * .38); ctx.clip();
            ctx.fillStyle = cores.brilho;
            ctx.beginPath(); ctx.arc(cx - w * .18 + gx * 3, topo + h * (.24 + Math.max(forma.inner, forma.outer) * .6) + gy * 2, 3.6, 0, Math.PI * 2);
            ctx.fill(); ctx.restore();
          }
        }
      }

      ctx.strokeStyle = cores.olho; ctx.lineWidth = 2.5; ctx.lineCap = 'round';
      ctx.beginPath(); ctx.moveTo(-13, 22); ctx.quadraticCurveTo(0, 22 + boca, 13, 22);
      if (boca > 8) { ctx.closePath(); ctx.fillStyle = '#000'; ctx.fill(); }
      ctx.stroke();

      if (acess.oculos) {
        ctx.strokeStyle = acess.oculos; ctx.lineWidth = 2;
        for (const lado of [-1, 1]) { rr(lado * 24 - 21, -25, 42, 52, 10); ctx.stroke(); }
        ctx.lineWidth = 3; ctx.beginPath(); ctx.moveTo(-3, -18); ctx.lineTo(3, -18); ctx.stroke();
      }
      if (acess.gravata) {
        ctx.fillStyle = acess.gravata; ctx.strokeStyle = acess.gravata; ctx.lineWidth = 1;
        ctx.fillRect(-4, 21, 8, 6);
        ctx.beginPath(); ctx.moveTo(-3, 26); ctx.lineTo(3, 26); ctx.lineTo(5.5, 38); ctx.lineTo(0, 42); ctx.lineTo(-5.5, 38);
        ctx.closePath(); ctx.fill();
      }

      if (bracos) {                                        // as mãos vêm por cima do rosto (carinho, aceno)
        for (const b of [bra.esq, bra.dir]) {
          const mx = b.lado * 64 + b.x.v * BRACO_CFG.exag, my = 55 + b.y.v * BRACO_CFG.exag;
          ctx.save();
          ctx.translate(mx, my);
          ctx.rotate(b.rot.v * Math.PI / 180);
          ctx.scale(1 / b.sq.v, b.sq.v);
          ctx.fillStyle = '#1e222b'; ctx.strokeStyle = bracos; ctx.lineWidth = 5;
          rr(b.lado * 4 - 16, -11, 32, 22, 11); ctx.fill(); ctx.stroke();
          ctx.restore();
        }
      }
    }

    let ultimo = 0, ultimoDesenho = 0;
    // fora da ilha ele não desenha; recolhida e sem balão ou resposta, desenha a 30 fps (não a 60)
    function quadro(agora) {
      requestAnimationFrame(quadro);
      if (fora) { ultimo = agora; return; }
      const ocioso = !aberta && !balaoOcupado && !respondendo;
      const fpsOcioso = emRepouso ? 8 : 30;            // em repouso o mascote nem aparece
      if (ocioso && agora - ultimoDesenho < 1000 / fpsOcioso) return;
      desenhar(Math.min(.05, (agora - (ultimo || agora)) / 1000));
      ultimo = ultimoDesenho = agora;
    }
    requestAnimationFrame(quadro);
    // o mascote é o próprio pet: clique cutuca, esfregar faz carinho, duplo clique carinho instantâneo
    c.addEventListener('click', () => { if (arrastou) return; if (ponte) ponte.mascote_interacao('cutucada'); });
    c.addEventListener('dblclick', () => {
      if (ponte) ponte.mascote_interacao('carinho_forte');
      carinhoAte = performance.now() + 1500;              // corações na hora, sem esperar o estado
    });
    c.addEventListener('pointermove', e => {              // carinho = vai-e-vem do mouse, igual ao pet
      const agora = performance.now() / 1000;
      esfrega.push([agora, e.clientX]);
      esfrega = esfrega.filter(r => agora - r[0] < .7);
      let reversos = 0, viagem = 0, dir = 0;
      for (let i = 1; i < esfrega.length; i++) {
        const passo = esfrega[i][1] - esfrega[i - 1][1];
        if (Math.abs(passo) < 2) continue;
        const d = passo > 0 ? 1 : -1;
        if (dir && d !== dir) reversos++;
        dir = d; viagem += Math.abs(passo);
      }
      if (reversos >= 3 && viagem >= 60 && agora * 1000 - ultimoCarinho > 400) {
        ultimoCarinho = agora * 1000;
        carinhoAte = agora * 1000 + 900;
        if (ponte) ponte.mascote_interacao('carinho');
      }
    });

    // modo um-persona-só: puxar o mascote para baixo tira ele da ilha (ele sai preso no cursor)
    c.addEventListener('pointerdown', e => {
      if (estado.solo && !estado.solo_livre) {
        puxar = e.clientY;
        c.setPointerCapture(e.pointerId);
        e.stopPropagation();                        // sem isso, puxar o mascote também arrasta a ilha
        if (ponte) ponte.jslog('puxar armado y=' + Math.round(e.clientY));
      }
    });
    c.addEventListener('pointermove', e => {
      // limiar BEM curto: a janela da ilha é recortada na pílula, fora dela os eventos não chegam
      if (puxar != null && e.clientY - puxar > 10) {
        puxar = null;
        if (ponte) { ponte.jslog('puxar disparou, liberando'); ponte.mascote_liberar(); }
      }
    });
    const soltaPuxar = () => { puxar = null; };
    c.addEventListener('pointerup', soltaPuxar);
    c.addEventListener('pointercancel', soltaPuxar);

    return {
      configurar(d) {
        olhos = d.olhos || olhos;
        cores = { ...cores, ...(d.cores || {}) };
        acess = d.acessorios || {};
        bracos = d.bracos || null;
      },
      definirEmocao(nome) { emocao = nome || 'observando'; },
      definirCarinho(v) { felizFechado = !!v; },
      definirFora(v) {                           // modo um-persona-só: ele está fora, o mascote some
        fora = !!v;
        c.style.opacity = fora ? '0' : '1';
        c.style.pointerEvents = fora ? 'none' : '';
      },
      aoGesto(a) {                                        // gesto no pet Qt: o mascote reage junto
        if (a in REACAO_DUR) braReacao = { acao: a, t0: performance.now() / 1000 };
        if (a === 'cutucada') { pulo.vel -= 55; bra.esq.y.vel -= 8; bra.dir.y.vel -= 8; bra.esq.x.vel -= 4; bra.dir.x.vel += 4; }
        else if (a === 'arremesso') { pulo.vel -= 90; bra.esq.y.vel -= 6; bra.dir.y.vel -= 6; }
        else if (a === 'carinho') carinhoAte = performance.now() + 1500;
        else if (a === 'assustado') { bra.esq.y.vel -= 10; bra.dir.y.vel -= 10; }
        else if (a === 'dispensa') bra.dir.x.vel += 8;
        else if (a === 'voltou') { pulo.vel -= 70; bra.esq.y.vel -= 8; bra.dir.y.vel -= 8; }   // chegou cansado na ilha
        else if (a === 'cansado') { pulo.vel -= 15; }   // pulinho fraco: "ainda não dá, tô descansando"
      },
    };
  })();

  /* ======================= vibração do chat: onda da resposta (como a aba Som) ======================= */
  // Barras que rolam da direita para a esquerda. Cada token da resposta dá um pulso; a fala do modelo
  // (envelope do WAV, enviado pelo Python logo antes de tocar) desenha o volume real no tempo.
  const vibra = (() => {
    const c = $('#vibra-cv'), ctx = c.getContext('2d');
    const N = 56, POR_S = 24, leds = $('#vibra-leds');
    for (let i = 0; i < 12; i++) leds.appendChild(document.createElement('i'));
    const barras = new Float32Array(N);
    let env = null, t0 = 0, dur = 0, origem = '', pulso = 0, falando = false, ultimosLeds = -1, ultimoEstado = '';
    const fmt = s => `${String(Math.floor(s / 60)).padStart(2, '0')}:${String(Math.floor(s % 60)).padStart(2, '0')}.${Math.floor(s * 10) % 10}`;

    function falar(dados, nomeOrigem) {
      env = Array.isArray(dados.valores) && dados.valores.length ? dados.valores : null;
      dur = Number(dados.duracao) || 0;
      t0 = performance.now(); origem = nomeOrigem; falando = !!env;
    }
    function pulsar(v) { pulso = Math.min(1, pulso + v); }

    function desenhar(dt) {
      const agora = performance.now(), w = c.clientWidth, h = c.clientHeight;
      if (!w || !h) return;
      ajustarCanvas(c, w, h);
      ctx.setTransform(DPR(), 0, 0, DPR(), 0, 0);
      ctx.clearRect(0, 0, w, h);
      pulso *= Math.exp(-dt * 4);
      if (falando && agora - t0 > dur * 1000 + 250) falando = false;
      const gap = 2, bw = (w - gap * (N - 1)) / N;
      const c1 = `rgb(${cor.a1.map(Math.round)})`, c2 = `rgb(${cor.a2.map(Math.round)})`;
      const g = ctx.createLinearGradient(0, 0, w, 0);
      g.addColorStop(0, c2); g.addColorStop(1, c1);
      ctx.fillStyle = g;
      let soma = 0;
      for (let i = 0; i < N; i++) {
        let a = .05 + .03 * Math.sin(i * .5 + agora / 260);                            // ondulação parada
        a = Math.max(a, pulso * (.25 + .45 * Math.abs(Math.sin(i * .9 + agora / 140))));  // pulso dos tokens
        if (falando) {
          const p = (agora - t0) / 1000 * POR_S - (N - 1 - i) * .5;                     // a onda rola para a esquerda
          if (p >= 0 && p < env.length) a = Math.max(a, env[Math.floor(p)]);
        }
        barras[i] += (lim(a, 0, 1) - barras[i]) * Math.min(1, dt * 18);
        soma += barras[i];
        const bh = Math.max(2, barras[i] * (h - 22));
        ctx.fillRect(i * (bw + gap), (h - 20 - bh) / 2 + 4, bw, bh);
      }
      const nivel = Math.round(soma / N * 12);
      if (nivel !== ultimosLeds) {
        ultimosLeds = nivel;
        $$('i', leds).forEach((l, i) => { l.className = i < nivel ? ('on' + (i >= 9 ? ' quente' : '')) : ''; });
      }
      const estado = falando ? (origem === 'modelo' ? 'Falando · voz do modelo' : 'Falando · voz do sistema')
        : respondendo ? 'Escrevendo a resposta…' : 'Pronta';
      if (estado !== ultimoEstado) { ultimoEstado = estado; $('#vibra-estado').textContent = estado; }
      $('#vibra-tempo').textContent = fmt(falando ? Math.max(0, (agora - t0) / 1000) : 0);
    }
    return { desenhar, falar, pulsar };
  })();

  /* ======================= som de clique ======================= */
  // Um "blip" curto sintetizado aqui: os sons do Coucou têm licença própria e não são copiados para o projeto.
  let somCtx = null;
  function tocarClique() {
    try {
      somCtx = somCtx || new (window.AudioContext || window.webkitAudioContext)();
      if (somCtx.state === 'suspended') somCtx.resume();
      const t = somCtx.currentTime, osc = somCtx.createOscillator(), g = somCtx.createGain();
      osc.type = 'sine';
      osc.frequency.setValueAtTime(880, t);
      osc.frequency.exponentialRampToValueAtTime(1320, t + .06);
      g.gain.setValueAtTime(.0001, t);
      g.gain.exponentialRampToValueAtTime(.12, t + .008);
      g.gain.exponentialRampToValueAtTime(.0001, t + .09);
      osc.connect(g).connect(somCtx.destination);
      osc.start(t); osc.stop(t + .1);
    } catch (_) { /* sem áudio, o clique funciona do mesmo jeito */ }
  }
  document.addEventListener('click', e => {
    if (e.target.closest('button, input, select, .card, #orbe, #mascote, #balao, .escolha-lista li')) tocarClique();
  }, true);

  /* ======================= orbe neural ======================= */
  const orbe = (() => {
    const c = $('#orbe'), ctx = c.getContext('2d');
    const S = 40;
    let ondas = [], fase = 0, ponteiro = null, energia = 0;
    const particulas = Array.from({ length: 14 }, (_, i) => ({ a: i / 14 * Math.PI * 2, r: 13 + (i % 3) * 2.5, v: .6 + (i % 4) * .2 }));
    c.width = S * DPR(); c.height = S * DPR();
    c.addEventListener('mousemove', e => { const b = c.getBoundingClientRect(); ponteiro = { x: e.clientX - b.left - S / 2, y: e.clientY - b.top - S / 2 }; });
    c.addEventListener('mouseleave', () => { ponteiro = null; });

    const PARAM = {
      calmo: { vel: .7, amp: .06, part: 6, onda: 0 },
      escuta: { vel: 3.2, amp: .14, part: 12, onda: 1.4 },
      processando: { vel: 2.6, amp: .10, part: 14, onda: .9 },
      pensando: { vel: 1.7, amp: .16, part: 10, onda: .35 },
      alerta: { vel: 3.4, amp: .12, part: 8, onda: 1.8 },
      som: { vel: 1.4, amp: .05, part: 12, onda: 0 },
      pausado: { vel: .25, amp: .03, part: 3, onda: 0 },
    };

    function explodir() { for (let i = 0; i < 3; i++) ondas.push({ r: 10 + i * 3, a: .9 }); }

    function desenhar(humor, dt) {
      const p = PARAM[humor] || PARAM.calmo;
      fase += dt * p.vel;
      energia += ((humor === 'som' ? rms * 18 : 0) - energia) * .2;
      if (p.onda && Math.random() < p.onda * dt) ondas.push({ r: 11, a: .8 });
      if (humor === 'som' && pico > .35 && Math.random() < .3) ondas.push({ r: 11, a: .6 });
      ctx.setTransform(DPR(), 0, 0, DPR(), 0, 0);
      ctx.clearRect(0, 0, S, S);
      ctx.translate(S / 2, S / 2);
      const c1 = `rgb(${cor.a1.map(Math.round)})`, c2 = `rgb(${cor.a2.map(Math.round)})`;

      // halo
      const halo = ctx.createRadialGradient(0, 0, 4, 0, 0, 20);
      halo.addColorStop(0, c1.replace('rgb', 'rgba').replace(')', ',.35)'));
      halo.addColorStop(1, 'rgba(0,0,0,0)');
      ctx.fillStyle = halo; ctx.beginPath(); ctx.arc(0, 0, 20, 0, Math.PI * 2); ctx.fill();

      // ondas de energia
      ondas = ondas.filter(o => o.a > .02 && o.r < 18.5);   // nunca passa da borda do canvas
      ondas.forEach(o => {
        o.r += dt * 22; o.a *= Math.pow(.12, dt);
        const alfa = o.a * Math.max(0, 1 - o.r / 18.5);
        ctx.strokeStyle = c1.replace('rgb', 'rgba').replace(')', `,${alfa.toFixed(3)})`);
        ctx.lineWidth = 1.2; ctx.beginPath(); ctx.arc(0, 0, o.r, 0, Math.PI * 2); ctx.stroke();
      });

      // corpo: uma bolha que respira e se inclina para o cursor
      const respira = 1 + Math.sin(fase * 1.3) * (humor === 'calmo' || humor === 'pausado' ? .06 : .03) + energia * .12;
      const R = 9.5 * respira;
      ctx.beginPath();
      for (let i = 0; i <= 48; i++) {
        const t = i / 48 * Math.PI * 2;
        let r = R * (1 + p.amp * Math.sin(3 * t + fase * 2.1) + p.amp * .7 * Math.sin(5 * t - fase * 1.7)
          + (humor === 'som' ? (bandas[Math.floor(i / 48 * bandas.length) % bandas.length] || 0) * .28 : 0));
        if (ponteiro) {
          const ang = Math.atan2(ponteiro.y, ponteiro.x);
          r += Math.max(0, Math.cos(t - ang)) * 2.4;
        }
        const x = Math.cos(t) * r, y = Math.sin(t) * r;
        i ? ctx.lineTo(x, y) : ctx.moveTo(x, y);
      }
      const g = ctx.createRadialGradient(-3, -4, 1, 0, 0, R * 1.4);
      g.addColorStop(0, '#ffffff'); g.addColorStop(.25, c1); g.addColorStop(1, c2);
      ctx.fillStyle = g; ctx.shadowColor = c1; ctx.shadowBlur = 10; ctx.fill(); ctx.shadowBlur = 0;

      // pensando: um anel tracejado girando como raciocínio
      if (humor === 'pensando') {
        ctx.save(); ctx.rotate(fase * 2); ctx.setLineDash([3, 4]);
        ctx.strokeStyle = c2; ctx.lineWidth = 1.4; ctx.beginPath(); ctx.arc(0, 0, R + 5, 0, Math.PI * 1.4); ctx.stroke();
        ctx.restore();
      }
      // partículas orbitando
      particulas.slice(0, p.part).forEach(q => {
        q.a += dt * q.v * p.vel;
        const rr = q.r + Math.sin(fase + q.a * 3) * 1.2;
        ctx.fillStyle = c1;
        ctx.globalAlpha = .55; ctx.beginPath(); ctx.arc(Math.cos(q.a) * rr, Math.sin(q.a) * rr * .8, .9, 0, Math.PI * 2); ctx.fill();
      });
      ctx.globalAlpha = 1;
    }
    return { desenhar, explodir };
  })();

  /* ======================= balões do narrador ======================= */
  const filaBalao = [];
  let balaoOcupado = false;
  let musicaNoBalao = null;
  let temporizadorPersonasIlha = 0;

  function sincronizarPersonasMusica(tocando) {
    const ativa = !!tocando;
    const jaAtiva = nucleo.classList.contains('midia-ativa');
    if (ativa === jaAtiva) return;
    clearTimeout(temporizadorPersonasIlha);
    if (ativa) {
      nucleo.classList.remove('personas-ocultas', 'personas-retornando');
      nucleo.classList.add('midia-ativa');
      temporizadorPersonasIlha = setTimeout(() => {
        if (nucleo.classList.contains('midia-ativa')) nucleo.classList.add('personas-ocultas');
        temporizadorPersonasIlha = 0;
      }, 440);
    } else {
      nucleo.classList.remove('midia-ativa', 'personas-ocultas');
      nucleo.classList.add('personas-retornando');
      temporizadorPersonasIlha = setTimeout(() => {
        nucleo.classList.remove('personas-retornando');
        temporizadorPersonasIlha = 0;
      }, 380);
    }
  }

  // Modo música preferencial: ao começar a tocar, a cápsula vira o cartão da música sozinha.
  function sincronizarModoMusica() {
    if (musicaTocandoFlag === tocandoAntes) return;
    tocandoAntes = musicaTocandoFlag;
    agendarRepouso();
    if (musicaTocandoFlag && aberta && estado.ilha_musica_auto !== false && (vista === 'home' || vista === 'compacto')) mostrarVista('musica');
    else if (!aberta) moverPara(tamanhoAtual());
  }

  function atualizarBalaoMidia(m) {
    const titulo = String(m && m.titulo || '').trim();
    const artista = String(m && (m.artista || m.album) || '').trim();
    const spotify = !!m && /spotify/i.test(String(m.app || ''));
    const indice = indiceLetra(m);
    let letra = m && Array.isArray(m.letras) && indice >= 0 ? String(m.letras[indice] || '') : '';
    if (spotify && !letra) letra = textoSemLetra(m);
    // pausada, a ilha volta ao normal; a música continua no cartão e no painel
    musicaNoBalao = titulo && m.tocando ? {
      origem: spotify ? 'SPOTIFY' : 'MÍDIA',
      texto: [titulo, artista].filter(Boolean).join(' · ').slice(0, 150),
      letra,
      tocando: !!m.tocando,
    } : null;
    sincronizarPersonasMusica(!!(musicaNoBalao && musicaNoBalao.tocando));
    musicaTocandoFlag = !!(musicaNoBalao && musicaNoBalao.tocando) && estado.ilha_midia !== false;
    sincronizarModoMusica();
    pintarFaixaMusica();
    if (!balaoOcupado) mostrarMidiaNoBalao();
  }

  // fechada e tocando, a própria cápsula mostra título e letra (sem card solto ao lado de uma cápsula vazia)
  function pintarFaixaMusica() {
    const ativa = !aberta && musicaTocandoFlag && estado.ilha_musica_auto !== false;
    nucleo.classList.toggle('faixa-ativa', ativa);
    if (!musicaNoBalao) return;
    $('#faixa-musica b').textContent = musicaNoBalao.texto;
    $('#faixa-musica em').textContent = musicaNoBalao.letra;
  }

  function mostrarMidiaNoBalao() {
    const balao = $('#balao');
    if (!musicaNoBalao) {
      $('#balao-letra').hidden = true;
      $('#balao-vibra').hidden = true;
      balao.classList.remove('ativo', 'midia');
      if (!aberta) moverPara(tamanhoAtual());
      return;
    }
    $('#balao-origem').textContent = musicaNoBalao.origem;
    $('#balao-txt').textContent = musicaNoBalao.texto;
    $('#balao-letra').textContent = musicaNoBalao.letra;
    $('#balao-letra').hidden = !musicaNoBalao.letra;
    $('#balao-vibra').hidden = !musicaNoBalao.tocando;
    balao.classList.add('ativo', 'midia');
    posicionarBalao();
    sairRepouso();              // um card aparecendo na ilha acaba com o repouso
    if (!aberta) requestAnimationFrame(() => moverPara(tamanhoAtual()));
  }

  function falar(texto, origem, tom, confirmar = false) {
    if (!texto) return;
    agendarRepouso();
    filaBalao.push({ texto, origem, tom, confirmar });
    adicionarFala(texto, origem);
    if (tom === 'alerta') alertaAte = performance.now() + 3500;
    if (!balaoOcupado) proximoBalao();
  }

  /* legenda: o que a IA está dizendo passa no card enquanto a ilha está fechada */
  function legenda(texto, ms) {
    const balao = $('#balao'), caixa = $('#balao-txt');
    if (!texto || aberta || !$('#balao-confirma').hidden) return;   // não cobre um pedido de confirmação
    filaBalao.length = 0;
    filaBalao.push({ texto, origem: 'jorge' });
    proximoBalao();
    clearTimeout(balao._tBalao);
    balao.classList.add('legenda');
    posicionarBalao();
    const inicio = performance.now();
    balao._tRolar = setInterval(() => {
      const andado = lim((performance.now() - inicio) / ms, 0, 1);
      caixa.scrollTop = (caixa.scrollHeight - caixa.clientHeight) * lim((andado - .15) / .75, 0, 1);
    }, 100);
    balao._tBalao = setTimeout(proximoBalao, ms + 1500);
  }

  function proximoBalao() {
    const item = filaBalao.shift();
    const balao = $('#balao');
    clearTimeout(balao._tBalao);
    clearInterval(balao._tRolar);
    balao.classList.remove('legenda');
    $('#balao-txt').scrollTop = 0;
    $('#balao-confirma').hidden = true;   // nunca deixa botão de confirmação antiga no balão seguinte
    if (!item) { balaoOcupado = false; mostrarMidiaNoBalao(); agendarRepouso(); return; }
    balaoOcupado = true;
    balao.classList.remove('midia');
    $('#balao-letra').hidden = true;
    $('#balao-vibra').hidden = true;
    $('#balao-origem').textContent = item.origem === 'jorge' ? (estado.mente || 'Núcleo').toUpperCase()
      : item.origem === 'ollama' ? 'IA' : item.origem === 'voce' ? 'VOCÊ'
      : item.origem === 'pet' ? (estado.pet || 'Pestinha').toUpperCase() : 'NÚCLEO';
    $('#balao-txt').textContent = item.texto;
    balao.classList.add('ativo');
    posicionarBalao();
    if (!aberta) requestAnimationFrame(() => moverPara(tamanhoAtual()));
    orbe.explodir();
    $('#balao-confirma').hidden = !item.confirmar;
    // confirmação espera o clique; o limite ~110 s acompanha a expiração da prévia no núcleo (120 s)
    balao._tBalao = setTimeout(proximoBalao, item.confirmar ? 110000 : lim(item.texto.length * 70, 3800, 8000));
  }

  function adicionarFala(texto, origem) {
    const lista = $('#falas');
    const li = document.createElement('li');
    li.textContent = texto;
    const s = document.createElement('small');
    s.textContent = (origem === 'ollama' ? 'IA local · ' : '') + new Date().toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' });
    li.appendChild(s);
    lista.prepend(li);
    while (lista.children.length > 4) lista.lastChild.remove();
  }

  $('#narrar').addEventListener('click', () => { if (ponte) ponte.pedir_insight(); });
  $('#narrador-liga').addEventListener('click', e => {
    const ligado = !e.currentTarget.classList.contains('ligada');
    e.currentTarget.classList.toggle('ligada', ligado);
    e.currentTarget.textContent = ligado ? 'Narrador ligado' : 'Narrador mudo';
    if (ponte) ponte.ligar_narrador(ligado);
  });

  /* ======================= vistas e dock ======================= */
  function carregarQuadro(quadro) {
    if (!quadro || quadro.getAttribute('src')) return;
    quadro.addEventListener('load', () => enviarInicio(quadro), { once: true });
    quadro.src = quadro.dataset.src;
  }

  // As páginas grandes do menu antigo agora são abas da compacta (o Hub continua uma janela à parte).
  const ABAS_VISTA = new Set(['monitor', 'som', 'grade', 'fluxos', 'cerebro', 'painel', 'tradutor']);
  const estiloCompacta = () => estado.ilha_estilo === 'compacta';
  // Clássica abre no Início; Compacta abre nas abas de ícones (o resto das vistas continua igual)
  function ajustarVistaAoEstilo(forcarSaidaDoHub = false) {
    const hubAberto = forcarSaidaDoHub && vista === 'hub';
    if (estiloCompacta() && (vista === 'home' || vista === 'compacto' || hubAberto)) mostrarVista('compacto');
    else if (!estiloCompacta() && (vista === 'compacto' || hubAberto)) mostrarVista('home');
  }
  // o chat mora na ilha compacta (aba "chat") — chatAberto() reflete isso
  const chatAberto = () => vista === 'compacto' && window.nucleoCompacta && window.nucleoCompacta.aba() === 'chat';
  function mostrarVista(nome) {
    if (nome === 'segundaio') nome = 'hub';
    // o Hub é uma janela própria (separada da ilha); sem a ponte ainda, cai na vista interna
    if (nome === 'hub' && ponte) { ponte.abrir_hub(); return; }
    const querChat = nome === 'chat';
    const querAba = ABAS_VISTA.has(nome);        // as páginas grandes agora são abas da compacta
    const abaAlvo = querChat ? 'chat' : querAba ? nome : null;
    if (nome === 'home' || querChat || querAba) nome = 'compacto';   // a ilha grande foi aposentada
    vista = nome;
    nucleo.dataset.vista = nome;
    if (ponte && ponte.vista_mudou) ponte.vista_mudou(querChat ? 'chat' : nome);
    if (abaAlvo && window.nucleoCompacta) window.nucleoCompacta.mostrarAba(abaAlvo);
    if (nome === 'hub' && window.nucleoHub) window.nucleoHub.mostrar();
    levarJorge(aberta && chatAberto());
    $$('.dock [data-vista]').forEach(b => b.classList.toggle('ativo', b.dataset.vista === nome));
    $$('.vista').forEach(s => s.classList.toggle('ativa', s.dataset.vista === nome));
    if (nome === 'musica') $$('#cp-abas button[data-aba]').forEach(b => b.classList.toggle('ativo', b.dataset.aba === 'musica'));
    const quadro = $(`.vista[data-vista="${nome}"] iframe`);
    if (quadro && !quadro.hidden) carregarQuadro(quadro);
    if (querChat && !modelos.length && ponte) ponte.listar_modelos();
    if (aberta) moverPara(tamanhoAtual());
    setTimeout(redimensionarCanvases, 60);
  }

  const dock = $('#dock');
  // avatar do topo da tira era uma cópia viva do mascote — virou a casinha fixa do dock
  $$('button[data-vista]').forEach(b => b.addEventListener('click', () => mostrarVista(b.dataset.vista)));
  $$('[data-painel]').forEach(b => b.addEventListener('click', () => { if (ponte) ponte.painel(b.dataset.painel); }));

  /* ======================= controles (aba Controles) ======================= */
  let narradorLigado = true;
  $$('.chave[data-acao]').forEach(b => b.addEventListener('click', () => {
    const nome = b.dataset.acao;
    if (nome === 'narrador') {
      narradorLigado = !narradorLigado;
      $('#narrador-liga').classList.toggle('ligada', narradorLigado);
      $('#narrador-liga').textContent = narradorLigado ? 'Narrador ligado' : 'Narrador mudo';
      if (ponte) ponte.ligar_narrador(narradorLigado);
      atualizarControles();
    } else if (ponte) {
      ponte.acao(nome, !(b.getAttribute('aria-pressed') === 'true'));
    }
  }));
  const BARRAS_PET = [['energia', 'ctl-energia', 'ctl-energia-b'], ['estimulacao', 'ctl-estimulo', 'ctl-estimulo-b'],
    ['insatisfacao', 'ctl-insatisfacao', 'ctl-insatisfacao-b']];
  function pintarBarrasPet() {
    BARRAS_PET.forEach(([chave, valor, barra]) => {
      const pct = estado[chave] ?? 0;
      $('#' + valor).textContent = pct + '%';
      $('#' + barra).style.transform = `scaleX(${lim(pct / 100, 0, 1).toFixed(3)})`;
    });
  }
  function atualizarControles() {
    $('#ctl-emocao').textContent = (estado.emocao || '—').toLowerCase();
    pintarBarrasPet();
    const marcado = { pausa: !!estado.pausado, voz: !!estado.voz, travessuras: !!estado.travessuras,
      avion: !!estado.offline, narrador: narradorLigado, solo: !!estado.solo,
      ilha_mascote: estado.ilha_mascote !== false, ilha_relogio: estado.ilha_relogio !== false,
      ilha_midia: estado.ilha_midia !== false,
      ilha_ocultar_sozinha: estado.ilha_ocultar_sozinha !== false,
      ilha_compacta: estiloCompacta(), letras_online: !!estado.letras_online,
      mente: !!estado.mente_llm, arquivos: estado.ia_arquivos !== false };
    jorgito.visivel(!!estado.mente);
    jorgeIlha.visivel(!!estado.mente);
    $$('.chave[data-acao]').forEach(b => b.setAttribute('aria-pressed', String(!!marcado[b.dataset.acao])));
  }
  // efeito lupa: os ícones crescem conforme o cursor se aproxima (a tira é vertical)
  dock.addEventListener('mousemove', e => {
    $$('button', dock).forEach(b => {
      const r = b.getBoundingClientRect();
      const d = Math.abs(e.clientY - (r.top + r.height / 2));
      b.style.transform = `scale(${(1 + Math.max(0, 1 - d / 90) * .38).toFixed(3)})`;
    });
  });
  dock.addEventListener('mouseleave', () => $$('button', dock).forEach(b => { b.style.transform = ''; }));

  /* ======================= cards interativos ======================= */
  $$('.card').forEach(card => {
    card.addEventListener('pointermove', e => {
      const r = card.getBoundingClientRect();
      const x = (e.clientX - r.left) / r.width, y = (e.clientY - r.top) / r.height;
      card.style.setProperty('--mx', (x * 100).toFixed(1) + '%');
      card.style.setProperty('--my', (y * 100).toFixed(1) + '%');
      if (!trilho.classList.contains('arrastando')) {
        card.style.transform = `perspective(700px) rotateX(${((.5 - y) * 7).toFixed(2)}deg) rotateY(${((x - .5) * 9).toFixed(2)}deg) translateY(-2px)`;
      }
    });
    card.addEventListener('pointerleave', () => { card.style.transform = ''; });
  });

  // trilho: arrastar para os lados com inércia (como widgets de celular)
  const trilho = $('#trilho');
  let arrasto = null;
  trilho.addEventListener('pointerdown', e => {
    if (trilho.classList.contains('inicio-grid') || e.target.closest('button')) return;
    arrasto = { x: e.clientX, s: trilho.scrollLeft, v: 0, t: performance.now(), ultimoX: e.clientX, moveu: false };
  });
  window.addEventListener('pointermove', e => {
    if (!arrasto) return;
    const dx = e.clientX - arrasto.x;
    if (Math.abs(dx) > 4) { arrasto.moveu = true; trilho.classList.add('arrastando'); }
    const agora = performance.now();
    arrasto.v = (arrasto.ultimoX - e.clientX) / Math.max(1, agora - arrasto.t);
    arrasto.t = agora; arrasto.ultimoX = e.clientX;
    trilho.scrollLeft = arrasto.s - dx;
  });
  window.addEventListener('pointerup', () => {
    if (!arrasto) return;
    let v = arrasto.v * 16;
    arrasto = null;
    const inercia = () => {
      if (Math.abs(v) < .4) { trilho.classList.remove('arrastando'); return; }
      trilho.scrollLeft += v; v *= .93;
      requestAnimationFrame(inercia);
    };
    inercia();
  });
  trilho.addEventListener('wheel', e => { trilho.scrollLeft += e.deltaY + e.deltaX; e.preventDefault(); }, { passive: false });

  /* ======================= card do pet ======================= */
  $('#bt-pausa').addEventListener('click', () => { if (ponte) ponte.acao('pausa', true); });
  $('#bt-voz').addEventListener('click', () => { if (ponte) ponte.acao('voz', true); });

  // ocultar sozinha: sem uso da ilha por 5 min, ela vira a faixa do rodapé (passar o mouse nela espia)
  const OCULTAR_MS = 5 * 60 * 1000;
  let ultimoToque = Date.now();
  ['pointerdown', 'pointermove', 'keydown', 'wheel'].forEach(ev =>
    document.addEventListener(ev, () => { ultimoToque = Date.now(); }, { capture: true, passive: true }));
  setInterval(() => {
    if (estado.ilha_ocultar_sozinha === false || modoRodape || aberta || fixada || respondendo || balaoOcupado || pensandoNarrador) return;
    if (Date.now() - ultimoToque < OCULTAR_MS) return;
    ultimoToque = Date.now();
    if (ponte) ponte.acao('limpar_tela', true);
  }, 15000);
  // limpar tela: fecha o painel (e tira a fixação) na página, depois pede à janela que vá para o rodapé
  $('#limpar-tela').addEventListener('click', () => {
    if (fixada) fixarAberta(false);
    abrir(false);
    if (ponte) ponte.acao('limpar_tela', true);
  });

  // interruptores de aparência (Python é quem guarda): rosto do pet, data/hora e cartão de música
  let midiaPintadaCom = null;
  function aplicarAparencia() {
    $('#mascote').hidden = estado.ilha_mascote === false;
    $('#data').hidden = estado.ilha_relogio === false;
    $('#hora').hidden = estado.ilha_relogio === false;
    nucleo.classList.toggle('estilo-compacta', estiloCompacta());
    if (aberta) ajustarVistaAoEstilo();
    if (midiaPintadaCom !== estado.ilha_midia) { midiaPintadaCom = estado.ilha_midia; pintarMidia(); }
  }

  // O estado chega a cada 500 ms e quase nunca muda: reaplicar tudo (ficha, mídia, letras com
  // scrollIntoView, controles) era o maior custo de CPU parado. Sem mudança, só o gráfico anda.
  // As quatro métricas (energia, estímulo, insatisfação, atividade) oscilam quase a cada tick;
  // por isso ficam fora da assinatura: mudar só elas repinta apenas os medidores.
  const METRICAS = ['energia', 'estimulacao', 'insatisfacao', 'atividade'];
  let sigEstado = '';
  function pintarMetricas() {
    $('#st-energia').textContent = (estado.energia ?? 0) + '%';
    $('#st-estimulo').textContent = (estado.estimulacao ?? 0) + '%';
    $('#st-insatisfacao').textContent = (estado.insatisfacao ?? 0) + '%';
    [['#st-energia', estado.energia], ['#st-estimulo', estado.estimulacao], ['#st-insatisfacao', estado.insatisfacao]]
      .forEach(([id, v]) => $(id).parentElement.style.setProperty('--p', Math.max(0, Math.min(100, v ?? 0)) + '%'));
    $('#anel-energia').style.strokeDashoffset = (163.4 * (1 - (estado.energia ?? 0) / 100)).toFixed(1);
    pintarBarrasPet();
  }
  function aplicarEstado(e) {
    const antes = estado;
    const { logs: logsNovos, ...resto } = e || {};
    const estrutura = { ...resto };
    for (const k of METRICAS) delete estrutura[k];
    const sig = JSON.stringify(estrutura);
    estado = { ...antes, ...(e || {}) };
    if (!e || e.logs == null) estado.logs = antes.logs || [];   // logs vêm a cada 2 s: mantém os últimos
    if (sig === sigEstado) {
      const mudou = METRICAS.some(k => antes[k] !== estado[k]);
      if (mudou) pintarMetricas();
      grafico.empurrar(estado);
      if (mudou || logsNovos != null) enviarMetricas();
      return;
    }
    sigEstado = sig;
    $('#pet-nome').textContent = estado.pet || 'Pestinha';
    $('#pet-emocao').textContent = (estado.emocao || '—').toLowerCase();
    $('#cartao-bryan-estado').textContent = estado.emocao_chave === 'dormindo' ? 'dormindo' : (estado.emocao || '—').toLowerCase();
    mascote.definirEmocao(estado.emocao_chave);
    if (antes.provedor_llm !== estado.provedor_llm && provedorUiPronta) renderizarProvedor();
    if ((antes.whatsapp_transporte !== estado.whatsapp_transporte
         || antes.whatsapp_voz_confirma !== estado.whatsapp_voz_confirma) && whatsappUiPronta) renderizarWhatsapp();
    atualizarFicha();   // voz/modelo/humor da ficha acompanham o estado
    mascote.definirCarinho(estado.carinho);
    mascote.definirFora(estado.solo && estado.solo_livre);   // um-persona-só: fora da ilha, o mascote some
    aplicarAparencia();
    if (aberta && antes.ilha_estilo != null && antes.ilha_estilo !== estado.ilha_estilo && vista === 'hub') {
      ajustarVistaAoEstilo(true);
    }
    pintarVoz();
    pintarMetricas();
    $('#bt-pausa').textContent = estado.pausado ? 'Retomar' : 'Pausar';
    $('#bt-voz').classList.toggle('ligada', !!estado.voz);
    grafico.empurrar(estado);
    enviarMetricas();
    if (window.nucleoHub) window.nucleoHub.atualizar(estado);
    if (window.nucleoCompacta) window.nucleoCompacta.abas(estado.compacta_abas || []);
    if (antes.offline !== estado.offline && estado.offline) falar('Modo avião: o chat local ficou desligado.', 'sistema', 'calmo');
    atualizarControles();
  }

  /* ======================= gráfico em tempo real ======================= */
  const grafico = (() => {
    const c = $('#grafico'), ctx = c.getContext('2d');
    const series = { energia: [], estimulacao: [], atividade: [] };
    const CORES = { energia: '#45e6ff', estimulacao: '#b07bff', atividade: '#4dffb0' };
    function empurrar(e) {
      for (const k in series) { series[k].push(Number(e[k]) || 0); if (series[k].length > 120) series[k].shift(); }
    }
    function desenhar() {
      const w = c.clientWidth, h = c.clientHeight;
      if (!w || !h) return;
      ajustarCanvas(c, w, h);
      ctx.setTransform(DPR(), 0, 0, DPR(), 0, 0);
      ctx.clearRect(0, 0, w, h);
      ctx.strokeStyle = 'rgba(255,255,255,.06)'; ctx.lineWidth = 1;
      for (let i = 1; i < 4; i++) { ctx.beginPath(); ctx.moveTo(0, h * i / 4); ctx.lineTo(w, h * i / 4); ctx.stroke(); }
      for (const k in series) {
        const s = series[k];
        if (s.length < 2) continue;
        ctx.beginPath();
        // a amostra mais nova fica sempre na borda direita; o histórico corre para a esquerda
        s.forEach((v, i) => { const x = w - (s.length - 1 - i) / 119 * w, y = h - 4 - v / 100 * (h - 8); i ? ctx.lineTo(x, y) : ctx.moveTo(x, y); });
        ctx.strokeStyle = CORES[k]; ctx.lineWidth = 2; ctx.shadowColor = CORES[k]; ctx.shadowBlur = 8; ctx.stroke(); ctx.shadowBlur = 0;
      }
    }
    return { empurrar, desenhar };
  })();

  /* ======================= cérebro: a memória dele como grafo ======================= */
  // Física force-directed (estilo grafo do Obsidian): nós se repelem, arestas puxam
  // como molas até o comprimento de repouso e uma gravidade fraca segura tudo no centro.
  // Os dados chegam do Python a cada 2 s (ponte.grafo()); nós já vistos mantêm posição,
  // memórias novas nascem perto do pet com um pulso. Pet fica fixo no centro (a âncora).
  const cerebro = (() => {
    const alvo = $('#cerebro-cv'), caixa = $('#cb-info'), moldura = $('.cerebro');
    if (!alvo) return { desenhar() {}, pedir() {}, carregar() {} };
    const ctx = alvo.getContext('2d');
    const CORES = { pet: '#45e6ff', emocao: '#b07bff', acao: '#4dffb0', contexto: '#45a3ff',
                    episodio: '#8a90a6', drive: '#ffb547', pista: '#ff6bd6',
                    voce: '#ff9de2', conta: '#9aa4ff', conceito: '#c9d1e3' };
    const RAIO = { pet: 20, emocao: 9, acao: 8, contexto: 8, episodio: 3.5, drive: 7, pista: 6,
                   voce: 12, conta: 6, conceito: 11 };
    const ENVELHECE_H = 72;     // memória esmaece ao longo de 3 dias — o "esquecimento" visível
    // ---- física: ajuste aqui ----
    const REPULSAO = 2600;      // carga entre os nós (maior = mais espalhado)
    const MOLA_K = .06;         // rigidez das arestas (maior = teia mais dura)
    const MOLA_L = 74;          // comprimento de repouso da aresta
    const GRAVIDADE = .012;     // puxão ao centro
    const AMORT = .82;          // atrito (menor = balança mais antes de assentar)
    const POLL_MS = 2000;       // consulta o Python a cada 2 s com a aba aberta

    let nos = new Map(), arestas = [], zoom = 1, camX = 0, camY = 0;
    let arrastando = null, panIni = null, sobre = null, downPos = null;
    let filtro = new Set(), foco = null, vizinhos = new Set();

    // chips de filtro: nós de outros tipos esmaecem em vez de sumir (a teia não pula de lugar)
    $$('#cb-filtros [data-f]').forEach(b => b.addEventListener('click', e => {
      e.stopPropagation();
      const t = b.dataset.f;
      if (!t) { filtro.clear(); }
      else { filtro.has(t) ? filtro.delete(t) : filtro.add(t); }
      $$('#cb-filtros [data-f]').forEach(x => x.classList.toggle('ligada',
        x.dataset.f ? filtro.has(x.dataset.f) : !filtro.size));
    }));

    function visivel(n) { return !filtro.size || filtro.has(n.tipo); }
    function idadeEp(n) {          // horas desde a memória; episódio velho esmaece
      const t = Date.parse((n.quando || '').replace(' ', 'T'));
      return isNaN(t) ? 0 : Math.max(0, (Date.now() - t) / 3.6e6);
    }
    function emFoco(n) {
      if (!foco) return true;
      return n === foco || vizinhos.has(n.id);
    }

    function carregar(dados) {
      // mescla: nós existentes ficam onde estão; novos nascem perto do centro e pulsam
      const vistos = new Set();
      for (const d of dados.nos || []) {
        vistos.add(d.id);
        let n = nos.get(d.id);
        if (!n) {
          const a = Math.random() * Math.PI * 2, r = 24 + Math.random() * 46;
          n = { id: d.id, x: Math.cos(a) * r, y: Math.sin(a) * r, vx: 0, vy: 0, nasceu: performance.now() };
          nos.set(d.id, n);
        }
        Object.assign(n, d);
        n.r = (RAIO[n.tipo] || 7) + Math.min(6, n.peso || 0);
        n.fixo = n.tipo === 'pet';        // ele é a âncora do próprio cérebro
        if (n.fixo) { n.x = 0; n.y = 0; }
      }
      for (const id of [...nos.keys()]) if (!vistos.has(id)) nos.delete(id);   // memória podada some do mapa
      arestas = (dados.arestas || []).filter(a => nos.has(a.de) && nos.has(a.para));
    }

    function pedir() { if (ponte) ponte.grafo(s => carregar(JSON.parse(s))); }
    setInterval(() => { if (vista === 'cerebro' && aberta) pedir(); }, POLL_MS);

    function fisica(dt) {
      const k = lim(dt * 60, .3, 2), lista = [...nos.values()];
      // repulsão entre todos os pares — o grafo tem poucas dezenas de nós, o par-a-par é barato
      for (let i = 0; i < lista.length; i++) for (let j = i + 1; j < lista.length; j++) {
        const a = lista[i], b = lista[j];
        let dx = b.x - a.x, dy = b.y - a.y, d2 = dx * dx + dy * dy;
        if (d2 < 1) { dx = Math.random() - .5; dy = Math.random() - .5; d2 = 1; }
        const f = Math.min(REPULSAO / d2, 30) * k, d = Math.sqrt(d2);
        a.vx -= dx / d * f; a.vy -= dy / d * f; b.vx += dx / d * f; b.vy += dy / d * f;
      }
      // molas das arestas: arestas fortes (peso) puxam mais
      for (const a of arestas) {
        const n1 = nos.get(a.de), n2 = nos.get(a.para);
        const dx = n2.x - n1.x, dy = n2.y - n1.y, d = Math.max(1, Math.hypot(dx, dy));
        const f = (d - MOLA_L) * MOLA_K * (.4 + Math.min(1.6, a.peso || 0)) * k;
        n1.vx += dx / d * f; n1.vy += dy / d * f; n2.vx -= dx / d * f; n2.vy -= dy / d * f;
      }
      const agora = performance.now();
      for (let i = 0; i < lista.length; i++) {
        const n = lista[i];
        if (n.fixo) { n.vx = n.vy = 0; continue; }
        if (n === arrastando) { n.vx = n.vy = 0; continue; }
        n.vx += -n.x * GRAVIDADE * k; n.vy += -n.y * GRAVIDADE * k;   // gravidade ao centro
        // deriva orgânica: cada nó respira numa fase diferente — a teia nunca congela
        n.vx += Math.sin(agora * .0006 + i * 2.13) * .006 * k;
        n.vy += Math.cos(agora * .0005 + i * 1.7) * .006 * k;
        n.x += n.vx * k; n.y += n.vy * k;
        const fr = Math.pow(AMORT, k); n.vx *= fr; n.vy *= fr;
      }
    }

    // tela -> mundo do grafo (desfaz translação de câmera + zoom)
    function mundo(e) {
      const r = alvo.getBoundingClientRect();
      return { x: (e.clientX - r.left - r.width / 2 - camX) / zoom, y: (e.clientY - r.top - r.height / 2 - camY) / zoom };
    }
    function noEm(e) {
      const p = mundo(e);
      for (const n of [...nos.values()].reverse()) {
        if (Math.hypot(n.x - p.x, n.y - p.y) <= Math.max(9, n.r + 3)) return n;
      }
      return null;
    }

    const ROTULO_TIPO = { pet: 'ele', emocao: 'emoção', acao: 'ação', contexto: 'quando você',
                          episodio: 'memória', drive: 'drive', pista: 'pista aprendida',
                          voce: 'você, para ele', conta: 'convivência', conceito: 'sonho' };
    function descrever(n) {
      if (n.tipo === 'pet') return `<b>${n.rotulo}</b> · ${n.extra || ''}<small>o centro de tudo</small>`;
      if (n.tipo === 'voce') return `<b>você</b><small>quem ele mais observa — ${n.peso || 0} vínculos</small>`;
      if (n.tipo === 'conta') return `<b>${n.rotulo}</b><small>quantas vezes vocês já viveram isso</small>`;
      if (n.tipo === 'conceito') return `<b>${n.rotulo}</b><small>ele está dormindo — as memórias se juntaram</small>`;
      if (n.tipo === 'episodio') {
        const sinal = n.valencia > 0 ? '+' : '';
        return `<b>${n.rotulo}</b> → ${n.resultado || '?'}<small>${n.quando || ''} · valência ${sinal}${(+n.valencia || 0).toFixed(2)}</small>`;
      }
      if (n.tipo === 'drive') return `<b>${n.rotulo}</b> · ${Math.round((n.valor || 0) * 100)}%<small>como ele está por dentro</small>`;
      if (n.tipo === 'pista') return `<b>${n.rotulo}</b> · força ${Math.abs(n.forca || 0).toFixed(2)}<small>o que ele aprendeu a esperar de você</small>`;
      const m = n.peso ? `${n.peso} memória${n.peso > 1 ? 's' : ''}` : 'sem memória ligada ainda';
      return `<b>${n.rotulo}</b> · ${m}<small>${ROTULO_TIPO[n.tipo] || n.tipo}</small>`;
    }

    alvo.addEventListener('pointerdown', e => {
      e.stopPropagation();                       // senão a ilha inteira arrasta junto
      downPos = { x: e.clientX, y: e.clientY };
      const n = noEm(e);
      if (n && !n.fixo) arrastando = n;
      else panIni = { x: e.clientX, y: e.clientY, camX, camY };
      alvo.setPointerCapture(e.pointerId);
      moldura.classList.add('arrastando');
    });
    alvo.addEventListener('pointermove', e => {
      e.stopPropagation();
      if (arrastando) { const p = mundo(e); arrastando.x = p.x; arrastando.y = p.y; return; }
      if (panIni) { camX = panIni.camX + e.clientX - panIni.x; camY = panIni.camY + e.clientY - panIni.y; return; }
      const n = noEm(e);
      if (n !== sobre) {
        sobre = n;
        if (n) { caixa.innerHTML = descrever(n); caixa.hidden = false; }
        else caixa.hidden = true;
      }
      moldura.style.cursor = n ? 'pointer' : 'grab';
    });
    alvo.addEventListener('pointerup', e => {
      e.stopPropagation();
      // clique quase sem mover = foco no nó: ele e os vizinhos acendem, o resto apaga
      const mexeu = downPos && Math.hypot(e.clientX - downPos.x, e.clientY - downPos.y) > 5;
      if (!mexeu) {
        const n = arrastando || noEm(e);
        if (n) {
          foco = foco === n ? null : n;
          vizinhos = new Set();
          if (foco) for (const a of arestas) {
            if (a.de === foco.id) vizinhos.add(a.para);
            if (a.para === foco.id) vizinhos.add(a.de);
          }
        } else { foco = null; vizinhos = new Set(); }
      }
      arrastando = null; panIni = null; downPos = null; moldura.classList.remove('arrastando');
    });
    alvo.addEventListener('dblclick', e => {     // cutucar o cérebro: ele comenta o nó
      e.stopPropagation();
      const n = noEm(e);
      if (n && ponte) ponte.cutucar_no(n.id);
    });
    alvo.addEventListener('wheel', e => {
      e.preventDefault();
      zoom = lim(zoom * Math.exp(-e.deltaY * .0012), .4, 2.6);
    }, { passive: false });

    function desenhar(dt) {
      const w = alvo.clientWidth, h = alvo.clientHeight;
      if (!w || !h) return;
      ajustarCanvas(alvo, w, h);
      fisica(dt || .016);
      ctx.setTransform(DPR(), 0, 0, DPR(), 0, 0);
      ctx.clearRect(0, 0, w, h);
      if (!nos.size) {
        ctx.fillStyle = '#6b7186'; ctx.font = '500 12px "Segoe UI", system-ui, sans-serif'; ctx.textAlign = 'center';
        ctx.fillText('o cérebro dele ainda está vazio — converse e interaja com ele', w / 2, h / 2);
        return;
      }
      ctx.save();
      ctx.translate(w / 2 + camX, h / 2 + camY);
      ctx.scale(zoom, zoom);
      ctx.lineCap = 'round';
      // arestas: verde = lembrança boa, vermelho = ruim, cinza = só vínculo
      for (const a of arestas) {
        const n1 = nos.get(a.de), n2 = nos.get(a.para);
        const v = a.valencia;
        let alfa = .16 + Math.min(.5, Math.abs(v || a.peso || 0) * .45);
        if (!visivel(n1) || !visivel(n2)) alfa *= .15;                    // filtro
        else if (foco && !(n1 === foco || n2 === foco)) alfa *= .12;      // foco apaga o resto
        ctx.beginPath(); ctx.moveTo(n1.x, n1.y); ctx.lineTo(n2.x, n2.y);
        ctx.strokeStyle = v == null ? `rgba(255,255,255,${alfa})`
          : v >= 0 ? `rgba(77,255,176,${alfa})` : `rgba(255,90,110,${alfa})`;
        ctx.lineWidth = .7 + Math.min(2.6, (a.peso || 0) * 2.2);
        ctx.stroke();
      }
      // nós: anel de nascimento + corpo + rótulo (episódios só mostram rótulo no hover)
      const agora = performance.now();
      for (const n of nos.values()) {
        const cor = CORES[n.tipo] || '#8a90a6';
        const idade = (agora - n.nasceu) / 900;
        if (idade < 1) {
          ctx.beginPath(); ctx.arc(n.x, n.y, n.r + idade * 26, 0, 7);
          ctx.strokeStyle = cor + Math.round((1 - idade) * 150).toString(16).padStart(2, '0');
          ctx.lineWidth = 1.5; ctx.stroke();
        }
        if (n.tipo === 'pet') {               // ele respira no centro
          const resp = 1 + Math.sin(agora / 900) * .08;
          ctx.beginPath(); ctx.arc(n.x, n.y, n.r * resp + 5, 0, 7);
          ctx.strokeStyle = 'rgba(69,230,255,.35)'; ctx.lineWidth = 1.4; ctx.stroke();
        }
        if (n.tipo === 'conceito') {          // sonho: anel tracejado flutuando devagar
          const f = 1 + Math.sin(agora / 1400) * .12;
          ctx.beginPath(); ctx.setLineDash([4, 5]); ctx.arc(n.x, n.y, n.r * f + 7, 0, 7);
          ctx.strokeStyle = 'rgba(201,209,227,.5)'; ctx.lineWidth = 1.2; ctx.stroke(); ctx.setLineDash([]);
        }
        if (n.agora) {                        // a emoção de agora pulsa no ritmo dele
          const f = 1 + Math.sin(agora / 500) * .25;
          ctx.beginPath(); ctx.arc(n.x, n.y, n.r * f + 4, 0, 7);
          ctx.strokeStyle = cor + '88'; ctx.lineWidth = 1.4; ctx.stroke();
        }
        ctx.beginPath(); ctx.arc(n.x, n.y, n.r, 0, 7);
        ctx.fillStyle = cor;
        let alfaNo = n.tipo === 'episodio' ? .55 : .92;
        if (n.tipo === 'episodio') alfaNo *= lim(1 - idadeEp(n) / ENVELHECE_H, .3, 1);   // heat de recência
        if (!visivel(n)) alfaNo *= .1;
        else if (!emFoco(n)) alfaNo *= .14;
        ctx.globalAlpha = alfaNo;
        ctx.shadowColor = cor; ctx.shadowBlur = n.tipo === 'pet' ? 18 : 9;
        ctx.fill(); ctx.shadowBlur = 0; ctx.globalAlpha = 1;
        if ((n.tipo !== 'episodio' || n === sobre || n === arrastando || n === foco) && visivel(n) && emFoco(n)) {
          ctx.font = `${n.tipo === 'pet' ? 700 : 500} 10px "Segoe UI", system-ui, sans-serif`;
          ctx.textAlign = 'center';
          ctx.fillStyle = n === sobre || n === foco ? '#eef1f8' : 'rgba(238,241,248,.78)';
          ctx.fillText(n.rotulo, n.x, n.y + n.r + 12);
        }
      }
      ctx.restore();
    }
    return { desenhar, pedir, carregar };
  })();

  /* ======================= som: card mini e estúdio ======================= */
  const ICONE_PLAY = '<svg viewBox="0 0 24 24"><path d="M8 5.5v13a1 1 0 0 0 1.5.86l10.2-6.5a1 1 0 0 0 0-1.72L9.5 4.64A1 1 0 0 0 8 5.5z" fill="currentColor"/></svg>';
  const ICONE_PAUSA = '<svg viewBox="0 0 24 24"><rect x="6.5" y="5" width="4" height="14" rx="1.4" fill="currentColor"/><rect x="13.5" y="5" width="4" height="14" rx="1.4" fill="currentColor"/></svg>';
  const leds = $('#leds');
  for (let i = 0; i < 16; i++) leds.appendChild(document.createElement('i'));
  const historicoOnda = new Array(220).fill(0);
  let marcas = [];

  function alternarAudio() { if (ponte) ponte.audio(!audioAtivo); }
  $('#som-play').addEventListener('click', alternarAudio);
  $('#estudio-audio').addEventListener('click', alternarAudio);
  $('#estudio-limpar').addEventListener('click', limparMomentos);
  $('#gv-marcar').addEventListener('click', () => $('#estudio').dispatchEvent(new MouseEvent('click')));

  function atualizarBotoesSom() {
    $('#som-play').innerHTML = audioAtivo ? ICONE_PAUSA : ICONE_PLAY;
    $('#estudio-audio').classList.toggle('gravando', audioAtivo);
    $('#estudio-audio').setAttribute('aria-pressed', String(audioAtivo));
    $('#estudio-audio').setAttribute('aria-label', audioAtivo ? 'Parar a escuta' : 'Ouvir o áudio do sistema');
    $('#som-titulo').textContent = audioAtivo ? (rms > .004 ? 'Tocando agora' : 'Silêncio') : 'Silêncio';
    $('#som-sub').textContent = audioAtivo ? 'Loopback do sistema · 48 kHz' : 'Toque para ouvir o que sai do PC';
  }
  atualizarBotoesSom();

  let tetoVibra = .05;
  function aoReceberNiveis(d) {
    bandas = Array.isArray(d.bandas) ? d.bandas : bandas;
    rms = Number(d.rms) || 0;
    pico = Number(d.pico) || 0;
    if (musicaNoBalao && musicaNoBalao.tocando) {
      tetoVibra = Math.max(.05, tetoVibra * .97, ...bandas);
      const media = bandas.reduce((s, v) => s + v, 0) / (bandas.length || 1);
      $$('.balao-vibra').forEach(grupo => [...grupo.children].forEach((barra, i) => {
        const banda = Number(bandas[(i * 3) % bandas.length]) || 0;
        const relativo = lim((banda - media * .8) / Math.max(.05, tetoVibra - media * .8), 0, 1);
        const onda = .12 * Math.sin(performance.now() / 110 + i * 1.7);
        barra.style.setProperty('--nivel', (rms < .004 ? .12 : lim(.16 + .74 * relativo + onda, .12, 1)).toFixed(2));
      }));
    }
    historicoOnda.push(rms); historicoOnda.shift();
    const acesos = Math.round(lim(pico * 1.4, 0, 1) * 16);
    $$('i', leds).forEach((l, i) => { l.className = i < acesos ? ('on' + (i >= 13 ? ' pico' : i >= 10 ? ' quente' : '')) : ''; });
    const silencio = !!d.silencio;
    $('#som-titulo').textContent = silencio ? 'Silêncio' : 'Tocando agora';
    $('#estudio-estado').textContent = silencio ? 'Ouvindo · sem som agora' : 'Ouvindo o áudio do sistema';
    $$('i', gvMedidor).forEach((l, i) => { const acesos = Math.round(lim(pico * 1.4, 0, 1) * 16); l.className = i < acesos ? (i >= 13 ? 'on pico' : i >= 10 ? 'on quente' : 'on') : ''; });
  }

  function aoEstadoAudio(texto) {
    if (texto === 'conectando') { $('#estudio-estado').textContent = 'Conectando ao áudio do sistema…'; return; }
    if (texto === 'ativo' || texto === 'parado') {
      const era = audioAtivo;
      audioAtivo = texto === 'ativo';
      if (!audioAtivo) { bandas = bandas.map(() => 0); rms = 0; pico = 0; }
      $('#estudio-estado').textContent = audioAtivo ? 'Ouvindo o áudio do sistema' : 'Captura parada';
      if (audioAtivo && !era) falar('Ouvindo o som do PC. A cor segue a música.', 'sistema', 'calmo');
    } else {
      audioAtivo = false;
      $('#estudio-estado').textContent = texto;
      falar(texto, 'sistema', 'alerta');
    }
    atualizarBotoesSom();
  }

  function desenharSomMini() {
    const c = $('#som-mini'), ctx = c.getContext('2d');
    const w = c.clientWidth, h = c.clientHeight;
    if (!w || !h) return;
    ajustarCanvas(c, w, h);
    ctx.setTransform(DPR(), 0, 0, DPR(), 0, 0);
    const c1 = `rgb(${cor.a1.map(Math.round)})`, c2 = `rgb(${cor.a2.map(Math.round)})`;
    const fundo = ctx.createLinearGradient(0, 0, w, h);
    fundo.addColorStop(0, c2); fundo.addColorStop(1, '#07080d');
    ctx.fillStyle = fundo; ctx.fillRect(0, 0, w, h);
    // sol que respira com o nível
    const r = 38 + rms * 260;
    const sol = ctx.createRadialGradient(w * .72, h * .32, 4, w * .72, h * .32, r);
    sol.addColorStop(0, 'rgba(255,255,255,.85)'); sol.addColorStop(.35, c1); sol.addColorStop(1, 'rgba(0,0,0,0)');
    ctx.fillStyle = sol; ctx.fillRect(0, 0, w, h);
    // onda que flui da direita para a esquerda
    const meio = h * .62, n = historicoOnda.length;
    ctx.beginPath();
    for (let i = 0; i < n; i++) {
      const x = i / (n - 1) * w, a = Math.min(1, historicoOnda[i] * 9) * h * .26 + 1.5;
      ctx.lineTo(x, meio - a);
    }
    for (let i = n - 1; i >= 0; i--) {
      const x = i / (n - 1) * w, a = Math.min(1, historicoOnda[i] * 9) * h * .26 + 1.5;
      ctx.lineTo(x, meio + a);
    }
    ctx.closePath();
    ctx.fillStyle = 'rgba(255,255,255,.22)'; ctx.fill();
  }

  // estúdio: espectro radial + fita de onda + campo que reage ao mouse + marcas
  const estudio = (() => {
    const c = $('#estudio'), ctx = c.getContext('2d');
    let mouse = null, giro = 0;
    c.addEventListener('mousemove', e => { const b = c.getBoundingClientRect(); mouse = { x: e.clientX - b.left, y: e.clientY - b.top }; });
    c.addEventListener('mouseleave', () => { mouse = null; });
    c.addEventListener('click', marcar);
    document.addEventListener('keydown', e => {
      if (vista === 'som' && aberta && (e.key === 'm' || e.key === 'M') && document.activeElement.tagName !== 'TEXTAREA') marcar();
    });
    function marcar() {
      marcas.push({ idade: 0 });
      if (marcas.length > 12) marcas.shift();
      registrarMomento();
      orbe.explodir();
    }
    function desenhar(dt) {
      const w = c.clientWidth, h = c.clientHeight;
      if (!w || !h) return;
      ajustarCanvas(c, w, h);
      ctx.setTransform(DPR(), 0, 0, DPR(), 0, 0);
      const c1 = `rgb(${cor.a1.map(Math.round)})`, c2 = `rgb(${cor.a2.map(Math.round)})`;
      ctx.fillStyle = 'rgba(7,8,13,.35)'; ctx.fillRect(0, 0, w, h);   // rastro: cada quadro apaga só um pouco
      giro += dt * (.15 + rms * 4);
      const cx = w / 2, cy = h * .42, base = Math.min(w, h) * .13;
      // campo de pontos que se afasta do mouse
      ctx.fillStyle = 'rgba(255,255,255,.08)';
      for (let gx = 20; gx < w; gx += 34) {
        for (let gy = 20; gy < h; gy += 34) {
          let x = gx, y = gy;
          if (mouse) {
            const dx = gx - mouse.x, dy = gy - mouse.y, d = Math.hypot(dx, dy);
            if (d < 120) { const f = (1 - d / 120) * 18; x += dx / (d || 1) * f; y += dy / (d || 1) * f; }
          }
          ctx.fillRect(x, y, 1.6, 1.6);
        }
      }
      // espectro radial espelhado
      const n = bandas.length;
      ctx.lineCap = 'round';
      for (let i = 0; i < n * 2; i++) {
        const v = bandas[i < n ? i : n * 2 - 1 - i] || 0;
        const a = giro + i / (n * 2) * Math.PI * 2;
        const r1 = base, r2 = base + 6 + v * base * 1.05;
        ctx.strokeStyle = i % 2 ? c1 : c2;
        ctx.lineWidth = 4;
        ctx.globalAlpha = .35 + v * .65;
        ctx.beginPath(); ctx.moveTo(cx + Math.cos(a) * r1, cy + Math.sin(a) * r1); ctx.lineTo(cx + Math.cos(a) * r2, cy + Math.sin(a) * r2); ctx.stroke();
      }
      ctx.globalAlpha = 1;
      const nucleoG = ctx.createRadialGradient(cx, cy, 2, cx, cy, base * (.9 + rms * 4));
      nucleoG.addColorStop(0, '#fff'); nucleoG.addColorStop(.3, c1); nucleoG.addColorStop(1, 'rgba(0,0,0,0)');
      ctx.fillStyle = nucleoG; ctx.beginPath(); ctx.arc(cx, cy, base * (.9 + rms * 4), 0, Math.PI * 2); ctx.fill();
      // fita de onda no rodapé
      const y0 = h * .86, nn = historicoOnda.length;
      ctx.beginPath();
      historicoOnda.forEach((v, i) => { const x = i / (nn - 1) * w, a = Math.min(1, v * 9) * h * .09 + 1; ctx.lineTo(x, y0 - a); });
      for (let i = nn - 1; i >= 0; i--) { const x = i / (nn - 1) * w, a = Math.min(1, historicoOnda[i] * 9) * h * .09 + 1; ctx.lineTo(x, y0 + a); }
      ctx.closePath(); ctx.fillStyle = c1; ctx.globalAlpha = .55; ctx.fill(); ctx.globalAlpha = 1;
      // marcas viajam junto com a fita (da direita para a esquerda)
      marcas.forEach(m => {
        m.idade += dt;
        const x = w - m.idade * (w / (nn / 21));
        if (x < 0) return;
        ctx.strokeStyle = '#fff'; ctx.lineWidth = 1.5;
        ctx.beginPath(); ctx.moveTo(x, y0 - h * .12); ctx.lineTo(x, y0 + h * .12); ctx.stroke();
        ctx.fillStyle = c2; ctx.beginPath(); ctx.arc(x, y0 - h * .12, 4, 0, Math.PI * 2); ctx.fill();
      });
      marcas = marcas.filter(m => w - m.idade * (w / (nn / 21)) > -10);
    }
    return { desenhar };
  })();

  /* ======================= momentos e cronômetro (aba Som) ======================= */
  const gvMedidor = $('#gv-medidor');
  for (let i = 0; i < 16; i++) gvMedidor.appendChild(document.createElement('i'));
  const listaMomentos = $('#gv-lista');
  let numMomentos = 0, tempoAudio = 0;
  const fmtTempo = s => `${String(Math.floor(s / 60)).padStart(2, '0')}:${String(Math.floor(s % 60)).padStart(2, '0')}`;
  function registrarMomento() {
    numMomentos++;
    listaMomentos.querySelector('.gv-vazio')?.remove();
    const li = document.createElement('li');
    li.textContent = `${fmtTempo(tempoAudio)} · pico ${Math.round(lim(pico, 0, 1) * 100)}%`;
    listaMomentos.prepend(li);
    while (listaMomentos.children.length > 12) listaMomentos.lastChild.remove();
    $('#gv-contagem').textContent = numMomentos;
  }
  function limparMomentos() {
    marcas = []; numMomentos = 0;
    listaMomentos.replaceChildren(Object.assign(document.createElement('li'), { className: 'gv-vazio', textContent: 'Nenhum momento marcado ainda' }));
    $('#gv-contagem').textContent = 0;
  }
  setInterval(() => {
    if (audioAtivo) tempoAudio += .1;
    if (!aberta || vista !== 'som') return;      // contador escondido não toca no DOM
    $('#gv-tempo').textContent = fmtTempo(tempoAudio);
    $('#gv-decimo').textContent = '.' + (Math.floor(tempoAudio * 10) % 10);
  }, 100);

  /* ======================= foco (pomodoro) ======================= */
  let focoTotal = 25 * 60, focoResta = focoTotal, focoRodando = false, focoTimer = null;
  const fmt = s => String(Math.floor(s / 60)).padStart(2, '0') + ':' + String(s % 60).padStart(2, '0');
  function pintarFoco() {
    $('#foco-tempo').textContent = fmt(focoResta);
    $('#foco-sub').textContent = focoRodando ? 'Focando' : focoResta === focoTotal ? 'Pronto' : 'Pausado';
    $('#foco-play').innerHTML = focoRodando ? ICONE_PAUSA : ICONE_PLAY;
  }
  $('#foco-play').addEventListener('click', () => {
    focoRodando = !focoRodando;
    clearInterval(focoTimer);
    if (focoRodando) {
      falar(`Foco de ${Math.round(focoTotal / 60)} minutos. Eu seguro as pontas.`, 'sistema', 'calmo');
      focoTimer = setInterval(() => {
        focoResta = Math.max(0, focoResta - 1);
        if (!focoResta) {
          focoRodando = false; clearInterval(focoTimer); focoResta = focoTotal;
          falar('Foco concluído! Que tal uma pausa de 5 minutos?', 'sistema', 'alerta');
        }
        pintarFoco();
      }, 1000);
    }
    pintarFoco();
  });
  const ajustarFoco = d => { if (focoRodando) return; focoTotal = lim(focoTotal + d * 60, 5 * 60, 90 * 60); focoResta = focoTotal; pintarFoco(); };
  $('#foco-menos').addEventListener('click', () => ajustarFoco(-5));
  $('#foco-mais').addEventListener('click', () => ajustarFoco(5));
  pintarFoco();

  /* ======================= quadros (Moxen) ======================= */
  function enviar(quadro, dados) { if (quadro && quadro.contentWindow) quadro.contentWindow.postMessage(dados, '*'); }

  function enviarInicio(quadro) {
    if (!ponte) return;
    if (quadro.dataset.quadro === 'parrilla') {
      ponte.carregar('layout', t => enviar(quadro, { tipo: 'init', layout: t ? JSON.parse(t) : null }));
    }
    enviarMetricas();
  }

  window.addEventListener('message', ev => {
    const d = ev.data || {};
    const quadro = $$('iframe').find(f => f.contentWindow === ev.source);
    if (!quadro || !ponte) return;
    if (d.tipo === 'salvar' && DIAGRAMAS.includes(d.nome)) {
      ponte.salvar_grafo(d.nome, String(d.origem || ''), d.dados);
    } else if (d.tipo === 'salvar') {
      clearTimeout(quadro._salvar);
      quadro._salvar = setTimeout(() => ponte.salvar(d.nome, d.dados), 350);
    } else if (d.tipo === 'acao') {
      ponte.acao(d.nome, !!d.valor);
    } else if (d.tipo === 'pedir') {
      ponte.carregar(String(d.nome), t => enviar(quadro, { tipo: 'dados', nome: d.nome, texto: t }));
    } else if (d.tipo === 'testar') {
      ponte.testar_grafo(String(d.nome), String(d.evento || 'manual'), String(d.texto || ''), JSON.stringify(d.dados || {}));
    } else if (d.tipo === 'janela') {
      ponte.abrir_editor(String(d.nome));
    }
  });

  function enviarMetricas() {
    const e = estado;
    const dados = {
      // rótulos prontos
      energia: `${e.energia ?? 0}%`, atividade: `${e.atividade ?? 0}%`, estimulo: e.estimulacao ?? 0,
      energia_pct: `${e.energia ?? 0}%`, insatisfacao_pct: `${e.insatisfacao ?? 0}%`, atividade_pct: `${e.atividade ?? 0}%`,
      estimulo_pct: `${e.estimulacao ?? 0}%`, emocao: e.emocao || '—', pet: e.pet || 'Pestinha',
      mente: e.mente || '',
      // números puros (sparklines e barras)
      energia_n: e.energia ?? 0, atividade_n: e.atividade ?? 0, estimulo_n: e.estimulacao ?? 0,
      insatisfacao_n: e.insatisfacao ?? 0,
      // chaves de estado (data-on acende quando verdadeiro)
      pausado: !!e.pausado, processando: !!e.processando, voz: !!e.voz, travessuras: !!e.travessuras,
      solo: !!e.solo, mente_llm: !!e.mente_llm, offline: !!e.offline, carinho: !!e.carinho,
      ia_arquivos: e.ia_arquivos !== false,
      logs: e.logs || [],
    };
    $$('iframe[data-quadro="parrilla"]').forEach(f => enviar(f, { tipo: 'metricas', dados }));
  }

  /* ======================= chat local ======================= */
  const mensagens = $('#mensagens'), entrada = $('#entrada');
  const ehNuvem = m => /(:|-)cloud\b/i.test(m);

  function mostrarErro(texto, persistente = false) {
    const caixa = $('#erro');
    caixa.textContent = texto; caixa.hidden = false;
    clearTimeout(caixa._t);
    if (!persistente) caixa._t = setTimeout(() => { caixa.hidden = true; }, 7000);
  }

  // ----- conversa: mensagens com avatar, autor e hora (estilo chat profissional) -----
  let ultimoAutor = null;
  const horaAgora = () => new Date().toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' });

  // avatar 30×30 desenhado na hora: o fantasma do Núcleo de um lado, você do outro
  function avatarPapel(cv, papel) {
    const c = cv.getContext('2d'), s = cv.width;
    c.clearRect(0, 0, s, s);
    if (papel === 'usuario') {
      const g = c.createLinearGradient(0, 0, s, s);
      g.addColorStop(0, '#45e6ff'); g.addColorStop(1, '#7c6bff');
      c.fillStyle = g;
      c.beginPath(); c.arc(s / 2, s / 2, s / 2, 0, Math.PI * 2); c.fill();
      c.fillStyle = '#0a0c14';
      c.beginPath(); c.arc(s / 2, s * .40, s * .16, 0, Math.PI * 2); c.fill();                    // cabeça
      c.beginPath(); c.arc(s / 2, s * .92, s * .30, Math.PI, 0); c.fill();                        // ombros
    } else {
      const g = c.createLinearGradient(0, s * .06, 0, s * .9);
      g.addColorStop(0, '#fcf8f2'); g.addColorStop(1, '#eae0d2');
      c.fillStyle = g;
      c.beginPath();
      c.moveTo(s * .18, s * .52);
      c.bezierCurveTo(s * .18, s * .04, s * .82, s * .04, s * .82, s * .52);                      // cúpula
      c.lineTo(s * .82, s * .8);
      for (let i = 6; i >= 0; i--) {
        const u = i / 6;
        c.lineTo(s * (.18 + u * .64), s * .8 + Math.sin(u * Math.PI * 3) * s * .055 * Math.sin(u * Math.PI));
      }
      c.closePath(); c.fill();
      c.fillStyle = '#18181b';
      c.beginPath(); c.ellipse(s * .38, s * .42, s * .055, s * .07, 0, 0, 7); c.fill();           // olhos
      c.beginPath(); c.ellipse(s * .62, s * .42, s * .055, s * .07, 0, 0, 7); c.fill();
    }
  }

  function bolha(papel, texto) {
    const seguida = ultimoAutor === papel;
    ultimoAutor = papel;
    const msg = document.createElement('div');
    msg.className = 'msg ' + papel + (seguida ? ' seguida' : '');
    const avatar = document.createElement('canvas');
    avatar.className = 'msg-avatar'; avatar.width = avatar.height = 30;
    avatarPapel(avatar, papel);
    const copo = document.createElement('div'); copo.className = 'msg-copo';
    const meta = document.createElement('div'); meta.className = 'msg-meta';
    const b_autor = document.createElement('b');
    b_autor.textContent = papel === 'usuario' ? 'Você' : (estado.mente || 'Núcleo');
    const t = document.createElement('time'); t.textContent = horaAgora();
    meta.append(b_autor, t);
    const b = document.createElement('div'); b.className = 'msg-bolha';
    b.textContent = texto;
    copo.append(meta, b);
    msg.append(avatar, copo);
    mensagens.appendChild(msg); mensagens.scrollTop = mensagens.scrollHeight;
    return b;   // o elemento de conteúdo: texto puro (usuário) ou markdown (assistente)
  }

  function adicionarOpcoesWhatsapp(bolhaElemento, opcoes, token, fotos) {
    if (!Array.isArray(opcoes) || opcoes.length < 2) return;
    const lista = document.createElement('div');
    lista.className = 'whatsapp-contatos';
    opcoes.forEach((nome, indice) => {
      const opcao = document.createElement('button');
      opcao.type = 'button';
      opcao.className = 'whatsapp-opcao';
      opcao.setAttribute('aria-label', 'Selecionar contato ' + nome);
      const foto = fotos && fotos[nome];
      const inicial = foto && String(foto).startsWith('data:image/')
        ? Object.assign(document.createElement('img'), { className: 'whatsapp-opcao-foto', src: foto, alt: '' })
        : Object.assign(document.createElement('span'), { className: 'whatsapp-opcao-inicial',
            textContent: String(nome).trim().slice(0, 1).toUpperCase() || '?' });
      const rotulo = document.createElement('span');
      rotulo.className = 'whatsapp-opcao-nome';
      rotulo.textContent = nome;
      const seta = document.createElement('span');
      seta.className = 'whatsapp-opcao-seta';
      seta.textContent = '›';
      opcao.append(inicial, rotulo, seta);
      opcao.addEventListener('click', e => {
        e.stopPropagation();
        if (!ponte || opcao.disabled) return;
        lista.querySelectorAll('button').forEach(b => { b.disabled = true; });
        ponte.selecionar_contato_whatsapp(Number(token), indice);
      });
      lista.append(opcao);
    });
    bolhaElemento.append(lista);
  }

  // permissões do agente Devin: mesma lista clicável do WhatsApp — cada botão responde o request
  function adicionarOpcoesDevin(bolhaElemento, opcoes, token) {
    if (!Array.isArray(opcoes) || !opcoes.length) return;
    const lista = document.createElement('div');
    lista.className = 'whatsapp-contatos';
    opcoes.forEach((nome, indice) => {
      const opcao = document.createElement('button');
      opcao.type = 'button';
      opcao.className = 'whatsapp-opcao';
      opcao.setAttribute('aria-label', nome);
      const rotulo = document.createElement('span');
      rotulo.className = 'whatsapp-opcao-nome';
      rotulo.textContent = nome;
      const seta = document.createElement('span');
      seta.className = 'whatsapp-opcao-seta';
      seta.textContent = '›';
      opcao.append(rotulo, seta);
      opcao.addEventListener('click', e => {
        e.stopPropagation();
        if (!ponte || opcao.disabled) return;
        lista.querySelectorAll('button').forEach(b => { b.disabled = true; });
        ponte.devin_permitir(Number(token), indice);
      });
      lista.append(opcao);
    });
    bolhaElemento.append(lista);
  }

  /* ---- card de atividade do Devin: checklist de ferramentas + diffs + saídas (estilo painel) ---- */
  let devinCard = null;   // {el, itens:{toolCallId→div}, alterados:Set}
  const DEVIN_TIPOS = { read: 'Read', edit: 'Edit', delete: 'Delete', move: 'Move', execute: 'Run',
                        search: 'Search', fetch: 'Fetch', think: 'Think', switch_mode: 'Mode', other: 'Tool' };
  function cardDevin() {
    if (devinCard) return devinCard;
    let alvo = bolhaAtual;
    if (!alvo) alvo = bolha('assistente', '');            // ferramenta antes de qualquer texto
    devinCard = { el: document.createElement('div'), itens: {}, alterados: new Set() };
    devinCard.el.className = 'devin-atv';
    alvo.parentElement.insertBefore(devinCard.el, alvo);  // irmão da bolha: renderMdPara não apaga
    return devinCard;
  }
  function aoDevinFerramenta(u) {
    if (respondendo) setOcupado(true);   // usando ferramentas sem texto não é resposta perdida
    const card = cardDevin();
    const tipo = u.sessionUpdate;
    if (tipo === 'plan') {
      for (const e of u.entries || []) {
        const linha = document.createElement('div');
        linha.className = 'devin-atv-linha plano';
        const ico = document.createElement('span'); ico.className = 'devin-atv-ico';
        ico.textContent = e.status === 'completed' ? '✓' : e.status === 'in_progress' ? '◔' : '·';
        const nome = document.createElement('span'); nome.className = 'devin-atv-nome';
        nome.textContent = e.content || '';
        linha.append(ico, nome);
        card.el.append(linha);
      }
      return;
    }
    if (tipo !== 'tool_call' && tipo !== 'tool_call_update') return;
    const id = u.toolCallId || '?';
    let linha = card.itens[id];
    if (!linha) {
      linha = document.createElement('div');
      linha.className = 'devin-atv-linha';
      const ico = document.createElement('span'); ico.className = 'devin-atv-ico';
      const nome = document.createElement('span'); nome.className = 'devin-atv-nome';
      nome.textContent = rotuloFerramenta(u);
      linha.append(ico, nome);
      card.el.append(linha);
      card.itens[id] = linha;
    } else if (u.title) {
      linha.querySelector('.devin-atv-nome').textContent = rotuloFerramenta(u);
    }
    const st = u.status || 'in_progress';
    linha.dataset.status = st;
    linha.querySelector('.devin-atv-ico').textContent =
      st === 'completed' ? '✓' : st === 'failed' ? '✗' : '◔';
    for (const c of u.content || []) {
      if (c.type === 'diff') { card.alterados.add(c.path); adicionarDiff(card.el, c); }
      else if (c.type === 'content' && (c.content || {}).type === 'text') adicionarSaida(card.el, c.content.text);
    }
    mensagens.scrollTop = mensagens.scrollHeight;
  }
  function rotuloFerramenta(u) {
    const k = DEVIN_TIPOS[u.kind] || 'Tool';
    const titulo = String(u.title || '').split('\n')[0].trim();
    return titulo ? `${k} · ${titulo.slice(0, 60)}` : k;
  }
  function adicionarDiff(cardEl, c) {
    const bloco = document.createElement('div');
    bloco.className = 'devin-atv-diff';
    const cab = document.createElement('div'); cab.className = 'devin-atv-diff-cab';
    cab.textContent = String(c.path || 'arquivo').split(/[\\/]/).pop();
    bloco.append(cab);
    const linhas = [];
    String(c.oldText || '').split('\n').slice(0, 4).forEach(l => linhas.push(['-', l]));
    String(c.newText || '').split('\n').slice(0, 4).forEach(l => linhas.push(['+', l]));
    for (const [sinal, l] of linhas.slice(0, 10)) {
      const d = document.createElement('div');
      d.className = sinal === '-' ? 'menos' : 'mais';
      d.textContent = sinal + ' ' + l;
      bloco.append(d);
    }
    cardEl.append(bloco);
  }
  function adicionarSaida(cardEl, texto) {
    if (!texto || !String(texto).trim()) return;
    const pre = document.createElement('pre');
    pre.className = 'devin-atv-out';
    pre.textContent = String(texto).slice(0, 600);
    cardEl.append(pre);
  }
  function devinResumoFim() {
    if (!devinCard) return;
    const n = devinCard.alterados.size;
    const falhas = Object.values(devinCard.itens).filter(l => l.dataset.status === 'failed').length;
    const fim = document.createElement('div');
    fim.className = 'devin-atv-fim' + (falhas ? ' falhou' : '');
    fim.textContent = falhas ? `⚠ ${falhas} ação(ões) falharam`
      : n ? `Pronto — ${n} arquivo(s) alterado(s)` : 'Pronto';
    devinCard.el.append(fim);
    devinCard = null;
  }

  function adicionarConfirmacaoWhatsapp(bolhaElemento, previa) {
    const contato = String(previa && previa.contato || '').trim();
    const mensagem = String(previa && previa.mensagem || '');
    if (!contato || !mensagem) return;
    const card = document.createElement('div');
    card.className = 'whatsapp-previa';
    const cab = document.createElement('div');
    cab.className = 'whatsapp-previa-cab';
    const inicial = previa.foto && String(previa.foto).startsWith('data:image/')
      ? Object.assign(document.createElement('img'), { className: 'whatsapp-previa-foto', src: previa.foto, alt: '' })
      : Object.assign(document.createElement('span'), { className: 'whatsapp-previa-inicial',
          textContent: contato.slice(0, 1).toUpperCase() });
    const ident = document.createElement('span');
    ident.className = 'whatsapp-previa-ident';
    const nome = document.createElement('span');
    nome.className = 'whatsapp-previa-nome';
    nome.textContent = contato;
    const tag = document.createElement('span');
    tag.className = 'whatsapp-previa-tag';
    tag.textContent = 'WhatsApp';
    ident.append(nome, tag);
    cab.append(inicial, ident);
    const msg = document.createElement('div');
    msg.className = 'whatsapp-previa-msg';
    msg.textContent = mensagem;
    const acoes = document.createElement('div');
    acoes.className = 'whatsapp-previa-acoes';
    const nao = document.createElement('button');
    nao.type = 'button'; nao.className = 'wp-nao'; nao.textContent = 'Não';
    const sim = document.createElement('button');
    sim.type = 'button'; sim.className = 'wp-sim'; sim.textContent = 'Sim, manda!';
    const resolver = ok => {
      if (!ponte || card.classList.contains('resolvido')) return;
      card.classList.add('resolvido');
      nao.disabled = sim.disabled = true;
      ponte.confirmar_voz(ok);
    };
    nao.addEventListener('click', e => { e.stopPropagation(); resolver(false); });
    sim.addEventListener('click', e => { e.stopPropagation(); resolver(true); });
    acoes.append(nao, sim);
    card.append(cab, msg, acoes);
    bolhaElemento.append(card);
  }

  // ----- markdown mínimo e seguro: negrito/itálico/código/listas + blocos cercados -----
  const escHtml = s => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
  const inlineMd = s => escHtml(s)
    .replace(/`([^`\n]+)`/g, '<code class="mi">$1</code>')
    .replace(/\*\*([^*]+)\*\*/g, '<b>$1</b>')
    .replace(/(^|[\s(])_([^_\n]+)_/g, '$1<i>$2</i>');

  function renderBlocos(el, texto) {
    for (const trecho of texto.split(/\n{2,}/)) {
      if (!trecho.trim()) continue;
      const linhas = trecho.split('\n');
      if (linhas.every(l => /^\s*[-•]\s+/.test(l))) {
        const ul = document.createElement('ul'); ul.className = 'msg-lista';
        linhas.forEach(l => { const li = document.createElement('li'); li.innerHTML = inlineMd(l.replace(/^\s*[-•]\s+/, '')); ul.appendChild(li); });
        el.appendChild(ul);
      } else if (linhas.every(l => /^\s*\d+[.)]\s+/.test(l))) {
        const ol = document.createElement('ol'); ol.className = 'msg-lista';
        linhas.forEach(l => { const li = document.createElement('li'); li.innerHTML = inlineMd(l.replace(/^\s*\d+[.)]\s+/, '')); ol.appendChild(li); });
        el.appendChild(ol);
      } else {
        const p = document.createElement('p');
        p.innerHTML = linhas.map(inlineMd).join('<br>');
        el.appendChild(p);
      }
    }
  }

  function codigoCard(el, corpo, lang) {
    const card = document.createElement('div'); card.className = 'msg-codigo';
    const cab = document.createElement('div'); cab.className = 'msg-codigo-cab';
    const nome = document.createElement('span'); nome.textContent = lang || 'código';
    const copiar = document.createElement('button'); copiar.type = 'button'; copiar.textContent = 'Copiar';
    copiar.addEventListener('click', () => {
      (navigator.clipboard?.writeText(corpo) || Promise.reject()).then(
        () => { copiar.textContent = 'Copiado'; },
        () => { const ta = document.createElement('textarea'); ta.value = corpo; document.body.appendChild(ta); ta.select(); document.execCommand('copy'); ta.remove(); copiar.textContent = 'Copiado'; });
      setTimeout(() => { copiar.textContent = 'Copiar'; }, 1600);
    });
    const pre = document.createElement('pre'); const code = document.createElement('code');
    code.textContent = corpo; pre.appendChild(code);
    cab.append(nome, copiar); card.append(cab, pre); el.appendChild(card);
  }

  // ```arquivo:nome.ext``` vira um anexo baixável (permissão "IA pode criar arquivos")
  function anexoCard(el, nome, conteudo) {
    const card = document.createElement('div'); card.className = 'msg-anexo';
    card.innerHTML = '<svg viewBox="0 0 24 24"><path d="M14 3H6v18h12V7z"/><path d="M14 3v4h4"/></svg>';
    const info = document.createElement('div'); info.className = 'msg-anexo-i';
    const b = document.createElement('b'); b.textContent = nome;
    const tam = document.createElement('small');
    tam.textContent = conteudo.length > 1024 ? (conteudo.length / 1024).toFixed(1) + ' KB' : conteudo.length + ' B';
    info.append(b, tam);
    card.appendChild(info);
    if (estado.ia_arquivos === false || !ponte) {
      const aviso = document.createElement('small'); aviso.className = 'msg-anexo-off';
      aviso.textContent = 'criação de arquivos desligada';
      card.appendChild(aviso);
    } else {
      const baixar = document.createElement('button'); baixar.type = 'button'; baixar.textContent = 'Baixar';
      baixar.addEventListener('click', () => ponte.salvar_arquivo(nome, conteudo));
      const como = document.createElement('button'); como.type = 'button'; como.className = 'sec';
      como.textContent = 'Salvar como…';
      como.addEventListener('click', () => ponte.salvar_arquivo_como(nome, conteudo));
      card.append(baixar, como);
    }
    el.appendChild(card);
  }

  function renderMdPara(el, texto) {
    el.textContent = '';
    const partes = texto.split('```');
    for (let i = 0; i < partes.length; i++) {
      if (i % 2 === 0) { renderBlocos(el, partes[i]); continue; }
      const br = partes[i].indexOf('\n');
      const lang = (br === -1 ? partes[i] : partes[i].slice(0, br)).trim();
      const corpo = (br === -1 ? '' : partes[i].slice(br + 1)).replace(/\n$/, '');
      if (lang.startsWith('arquivo:')) anexoCard(el, lang.slice(8).trim() || 'arquivo.txt', corpo);
      else codigoCard(el, corpo, lang);
    }
  }

  // ----- status resumido do chat -----
  function atividade(txt) {
    const el = $('#chat-activity'); if (el) el.textContent = txt;
  }
  function fichaStatus(s) {
    const el = $('#ficha-status');
    el.dataset.s = s;
    el.lastChild.textContent = s;
  }
  function atualizarFicha() {
    const total = historico.filter(m => m.role !== 'system').length;
    const remoto = estado.provedor_llm !== 'ollama';
    const nomeModelo = remoto ? (estado.provedor_llm === 'openrouter' ? (estado.openrouter_modelo || 'openrouter/free')
      : estado.provedor_llm === 'nvidia' ? (estado.nvidia_modelo || 'nvidia/nemotron-3.5-lightning-30b-a3b')
      : estado.provedor_llm === 'devin' ? 'Devin (agente)'
      : (estado.glm_modelo || 'glm-4.7-flash')) : ($('#modelo').value || 'sem modelo');
    $('#chat-modelo').textContent = nomeModelo;
    const el = $('#chat-msg-count'); if (el) el.textContent = `${total} ${total === 1 ? 'mensagem' : 'mensagens'}`;
  }
  atualizarFicha();

  // a conversa fica salva neste PC e volta depois de reiniciar ou recarregar; só "Limpar" apaga
  let conversa = [], armadoLimpar = null;
  function gravarConversa() {
    if (!ponte) return;
    let dados = JSON.stringify(conversa);
    while (dados.length > 180000 && conversa.length > 1) { conversa.shift(); dados = JSON.stringify(conversa); }
    ponte.salvar('chat', dados);
  }
  function guardarConversa(role, content) {
    conversa.push({ role, content: String(content).slice(0, 8000) });
    conversa = conversa.slice(-300);
    gravarConversa();
  }
  function restaurarConversa(texto) {
    let salvas = [];
    try { salvas = JSON.parse(texto || '[]'); } catch { return; }
    if (!Array.isArray(salvas) || !salvas.length || conversa.length) return;
    conversa = salvas;
    salvas.forEach(m => {
      const b = bolha(m.role === 'user' ? 'usuario' : 'assistente', m.content);
      if (m.role !== 'user') renderMdPara(b, m.content);
    });
    historico = salvas.slice(-MAX_HISTORICO).map(m => ({ role: m.role, content: m.content }));
    atualizarFicha();
  }
  $('#abrir-canais').addEventListener('click', () => {
    $('#menu-chat').open = false;
    if (ponte) ponte.abrir_hub_em('canais');
  });
  $('#chat-limpar').addEventListener('click', e => {
    const botao = e.currentTarget;
    if (!armadoLimpar) {                       // dois cliques: apagar sem querer não acontece
      botao.textContent = 'Clique de novo para apagar';
      armadoLimpar = setTimeout(() => { armadoLimpar = null; botao.textContent = 'Limpar conversa'; }, 4000);
      return;
    }
    clearTimeout(armadoLimpar); armadoLimpar = null; botao.textContent = 'Limpar conversa';
    mensagens.replaceChildren(); historico = []; ultimoAutor = null; atualizarFicha();
    conversa = []; gravarConversa();
    atividade('Conversa limpa');
    $('#menu-chat').open = false;
  });
  $('#chat-exportar').addEventListener('click', () => {
    if (!historico.length || !ponte) return;
    const md = '# Conversa com ' + (estado.mente || 'Núcleo') + ' — ' + new Date().toLocaleString('pt-BR') + '\n\n' +
      historico.filter(m => m.role !== 'system')
        .map(m => (m.role === 'user' ? '**Você**' : '**' + (estado.mente || 'Núcleo') + '**') + ': ' + m.content)
        .join('\n\n') + '\n';
    ponte.salvar_arquivo('conversa-' + new Date().toISOString().slice(0, 16).replace(/[:T]/g, '-') + '.md', md);
    $('#menu-chat').open = false;
  });
  let falaTimer = null;
  function fichaFalando() {   // envelope de voz chegando: "falando" por ~1,2 s sem envelope
    fichaStatus('falando');
    clearTimeout(falaTimer);
    falaTimer = setTimeout(() => fichaStatus(respondendo ? 'pensando' : 'pronto'), 1200);
  }

  let ocupadoTimer = null;
  function setOcupado(v) {
    respondendo = v;
    $('#analisar').disabled = v; $('#parar').hidden = !v;
    fichaStatus(v ? 'pensando' : 'pronto');
    clearTimeout(ocupadoTimer);
    if (v) ocupadoTimer = setTimeout(() => {
      // nenhum fragmento em 120 s: a resposta se perdeu no caminho — destrava a caixa
      if (respondendo && !textoAtual) {
        if (bolhaAtual) { bolhaAtual.remove(); bolhaAtual = null; }
        mostrarErro('O Núcleo demorou demais para responder. Tente de novo.');
        setOcupado(false);
        atualizarFicha();
      }
    }, 120000);
  }

  // a caixa cresce até ~5 linhas sozinha
  entrada.addEventListener('input', () => {
    entrada.style.height = 'auto';
    entrada.style.height = Math.min(110, entrada.scrollHeight) + 'px';
  });

  // pedido de silêncio digitado: o Núcleo para de conversar sem chamar o modelo
  const PEDIDO_SILENCIO = /\b(volta|volte|pode|vai|dorme|descansa)\b.*\b(dormir|descansar)\b|\b(tchau|encerra)\b|^(pode )?(dormir|descansar|parar)$/;
  const pendentesDevin = [];              // "Ok chat" falado enquanto outra resposta ainda chegava
  function enviarChat(texto, exibido, paraDevin) {
    const semAcento = String(texto).normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase()
      .replace(/[^\w\s]/g, ' ').replace(/\s+/g, ' ').trim();
    if (ponte && !paraDevin && semAcento.length <= 80 && PEDIDO_SILENCIO.test(semAcento)) {
      bolha('usuario', exibido || texto);
      bolha('assistente', 'Tá bom, fico quieto.');
      guardarConversa('user', exibido || texto); guardarConversa('assistant', 'Tá bom, fico quieto.');
      ponte.dormir_chat();
      return;
    }
    const modelo = $('#modelo').value;
    if (!ponte || respondendo) return;
    const provedorRemoto = estado.provedor_llm === 'glm' || estado.provedor_llm === 'openrouter'
      || estado.provedor_llm === 'nvidia' || estado.provedor_llm === 'devin' || paraDevin;
    if (!modelo && !provedorRemoto) { mostrarErro('Nenhum modelo selecionado. Abra o Ollama e clique em Atualizar.'); return; }
    const imagens = anexos.filter(a => a.tipo !== 'texto').map(a => a.b64);
    const arquivos = anexos.filter(a => a.tipo === 'texto');
    anexos = []; pintarAnexos();
    const conteudo = arquivos.length
      ? arquivos.map(a => `Arquivo "${a.nome}":\n\`\`\`\n${a.texto}\n\`\`\``).join('\n\n') + '\n\n' + texto
      : texto;
    bolha('usuario', (exibido || texto) + (imagens.length ? `  · ${imagens.length} imagem(ns)` : '')
      + (arquivos.length ? `  · ${arquivos.map(a => a.nome).join(', ')}` : ''));
    historico.push({ role: 'user', content: conteudo });
    historico = historico.slice(-MAX_HISTORICO);
    guardarConversa('user', exibido || texto);
    bolhaAtual = bolha('assistente', '');
    bolhaAtual.innerHTML = '<span class="digit" aria-label="escrevendo"><i></i><i></i><i></i></span>';
    textoAtual = '';
    devinCard = null;   // a atividade do Devin desta resposta ganha um card novo
    setOcupado(true);
    atividade('pergunta enviada');
    atualizarFicha();
    bipe(520, 70, .025);
    jorgeIlha.acordar(9000);   // você chamou: ele acorda para responder
    const ultima = imagens.length ? { role: 'user', content: conteudo, images: imagens } : { role: 'user', content: conteudo };
    if (paraDevin) ponte.enviar_devin(conteudo);
    else ponte.enviar_chat(modelo, JSON.stringify([...historico.slice(0, -1), ultima]));
  }

  /* anexos do chat: o Núcleo analisa imagens com o modelo local (precisa de um modelo com visão) */
  const anexosEl = $('#anexos'), arquivoImagem = $('#arquivo-imagem');
  function pintarAnexos() {
    anexosEl.hidden = !anexos.length;
    anexosEl.replaceChildren(...anexos.map((a, i) => {
      const b = document.createElement('button');
      b.type = 'button';
      if (a.tipo === 'texto') { b.className = 'anexo-arquivo'; b.title = 'Tirar este arquivo'; b.textContent = a.nome; }
      else { b.title = 'Tirar esta imagem'; const img = document.createElement('img'); img.src = a.url; img.alt = ''; b.append(img); }
      b.addEventListener('click', () => { anexos.splice(i, 1); pintarAnexos(); });
      return b;
    }));
  }
  // reduz para no máximo 1024 px (JPEG): a mensagem fica leve e o modelo lê o essencial
  function reduzirImagem(arquivo) {
    return new Promise((ok, falha) => {
      const url = URL.createObjectURL(arquivo), im = new Image();
      im.onload = () => {
        const f = Math.min(1, 1024 / Math.max(im.width, im.height));
        const c = document.createElement('canvas');
        c.width = Math.round(im.width * f); c.height = Math.round(im.height * f);
        const ctx = c.getContext('2d');
        ctx.fillStyle = '#fff'; ctx.fillRect(0, 0, c.width, c.height);
        ctx.drawImage(im, 0, 0, c.width, c.height);
        URL.revokeObjectURL(url);
        ok(c.toDataURL('image/jpeg', .85));
      };
      im.onerror = () => { URL.revokeObjectURL(url); falha(new Error('imagem inválida')); };
      im.src = url;
    });
  }
  // arquivos de texto (código, notas, dados) entram como contexto da mensagem; imagens seguem para o modelo com visão
  const TEXTO_EXT = /\.(txt|md|py|js|jsx|ts|tsx|json|csv|log|html|css|xml|ya?ml|ini|toml|sql|bat|ps1|sh|c|cpp|h|java|go|rs)$/i;
  const TEXTO_MAX = 40000;
  function lerTexto(arquivo) {
    return new Promise((ok, falha) => {
      const leitor = new FileReader();
      leitor.onload = () => ok(String(leitor.result).slice(0, TEXTO_MAX));
      leitor.onerror = falha;
      leitor.readAsText(arquivo, 'utf-8');
    });
  }
  async function adicionarArquivos(arquivos) {
    for (const f of arquivos) {
      if (anexos.length >= 6) break;
      if (/^image\//.test(f.type)) {
        if (estado.jorge_visao === false) { mostrarErro('A análise de imagens está desligada no Hub.'); continue; }
        if (anexos.filter(a => a.tipo !== 'texto').length >= 4) continue;
        try { const url = await reduzirImagem(f); anexos.push({ url, b64: url.slice(url.indexOf(',') + 1) }); } catch (_) { /* arquivo ignorado */ }
        continue;
      }
      if (TEXTO_EXT.test(f.name) || /^text\//.test(f.type)) {
        try { anexos.push({ tipo: 'texto', nome: f.name, texto: await lerTexto(f) }); } catch (_) { /* arquivo ignorado */ }
        continue;
      }
      if (/\.(pdf|docx)$/i.test(f.name)) {
        const b64 = await new Promise((ok, falha) => {
          const leitor = new FileReader();
          leitor.onload = () => ok(String(leitor.result).split(',')[1] || '');
          leitor.onerror = falha;
          leitor.readAsDataURL(f);
        });
        if (ponte) ponte.extrair_documento(f.name, b64);
        continue;
      }
      mostrarErro(`"${f.name}": por enquanto o Núcleo lê arquivos de texto, PDF, Word e imagens.`);
    }
    pintarAnexos();
  }
  $('#anexar').addEventListener('click', () => arquivoImagem.click());
  arquivoImagem.addEventListener('change', () => { adicionarArquivos([...arquivoImagem.files]); arquivoImagem.value = ''; });
  entrada.addEventListener('paste', e => {
    const arquivos = [...(e.clipboardData ? e.clipboardData.files : [])].filter(f => f.type.startsWith('image/'));
    if (arquivos.length) { e.preventDefault(); adicionarArquivos(arquivos); }
  });
  const composer = $('.composer');
  composer.addEventListener('dragover', e => { if (e.dataTransfer && [...e.dataTransfer.types].includes('Files')) e.preventDefault(); });
  composer.addEventListener('drop', e => { e.preventDefault(); adicionarArquivos([...e.dataTransfer.files]); });

  function enviarPelaCaixa() {
    const t = entrada.value.trim();
    if (!t && !anexos.length) return;
    entrada.value = '';
    enviarChat(t || 'Analise a(s) imagem(ns) e me diga o que vê.');
  }

  entrada.addEventListener('keydown', e => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); enviarPelaCaixa(); } });
  $('#enviar').addEventListener('click', enviarPelaCaixa);
  $$('#chat-sugestoes .pilula').forEach(b => b.addEventListener('click', () => {
    entrada.value = b.dataset.prompt || b.textContent;
    enviarPelaCaixa();
  }));
  $('#parar').addEventListener('click', () => { if (ponte) ponte.cancelar_chat(); });
  // voz do Núcleo: controle segmentado que comanda o select oculto (continua sendo a fonte dos dados)
  const VOZES_EDGE = new Set(['feminina']);   // vozes online: falam sem o pacote Kokoro
  let ttsInfo = { pronto: false, edge: false };
  function pintarVoz() {
    const sel = $('#ficha-tts');
    $$('.seg-voz [data-genero]').forEach(b => {
      const online = VOZES_EDGE.has(b.dataset.genero);
      b.setAttribute('aria-pressed', String(b.dataset.genero === sel.value));
      b.disabled = sel.disabled || (online ? !ttsInfo.edge : !ttsInfo.pronto);
    });
    // o aviso de download só faz sentido quando a voz escolhida precisa do Kokoro
    $('#tts-baixar').hidden = ttsInfo.pronto || (VOZES_EDGE.has(sel.value) && ttsInfo.edge) || sel.disabled;
  }
  $$('.seg-voz [data-genero]').forEach(b => b.addEventListener('click', () => {
    const sel = $('#ficha-tts');
    if (sel.disabled || b.disabled || sel.value === b.dataset.genero) return;
    sel.value = b.dataset.genero;
    sel.dispatchEvent(new Event('change'));
    pintarVoz();
  }));
  $('#atualizar').addEventListener('click', () => { if (ponte) ponte.listar_modelos(); });
  $('#ouvir').addEventListener('click', () => { if (ponte) ponte.ouvir(); });
  $('#analisar').addEventListener('click', () => {
    const contexto = { metricas: { energia: estado.energia, estimulacao: estado.estimulacao, insatisfacao: estado.insatisfacao,
      atividade: estado.atividade, emocao: estado.emocao, pausado: estado.pausado }, logs_recentes: (estado.logs || []).slice(-12) };
    enviarChat(PROMPT_ANALISE + JSON.stringify(contexto, null, 1), 'Analisar resultados do projeto');
  });
  $('#modelo').addEventListener('change', e => {
    localStorage.setItem('pestinha.modelo', e.target.value);
    $('#aviso-nuvem').hidden = !ehNuvem(e.target.value);
    if (ponte) ponte.definir_modelo(e.target.value);
    renderizarEscolha();
  });

  // Provedor do cérebro (GLM Free / OpenRouter grátis / Ollama local): mesma lista própria do seletor de modelo
  const PROVEDORES = [
    { valor: 'glm', rotulo: 'Nuvem · GLM Free (Z.ai)', dica: 'glm-4.7-flash para texto e glm-4.6v-flash para imagens. Gratuito, sujeito aos limites da conta Z.ai.' },
    { valor: 'openrouter', rotulo: 'Nuvem · OpenRouter (só :free)', dica: 'Somente openrouter/free ou modelos terminados em :free; configure no Hub.' },
    { valor: 'nvidia', rotulo: 'Nuvem · NVIDIA NIM', dica: 'Nemotron e outros do catálogo build.nvidia.com, gratuito com limite; configure no Hub.' },
    { valor: 'devin', rotulo: 'Agente · Devin (este PC)', dica: 'Pergunte ao agente Devin instalado: sessão própria com contexto; pode pedir permissão para agir.' },
    { valor: 'ollama', rotulo: 'Local · Ollama', dica: 'Roda no seu PC, sem nuvem e sem cota.' },
  ];
  const provedorBotao = $('#provedor-atual'), provedorLista = $('#provedor-lista');
  function provedorAtual() { return PROVEDORES.find(p => p.valor === estado.provedor_llm) || PROVEDORES[0]; }
  function renderizarProvedor() {
    const atual = provedorAtual();
    provedorLista.replaceChildren(...PROVEDORES.map(p => {
      const li = document.createElement('li');
      li.setAttribute('role', 'option');
      li.dataset.valor = p.valor;
      li.textContent = p.rotulo;
      li.classList.toggle('atual', p.valor === atual.valor);
      li.classList.toggle('nuvem', p.valor !== 'ollama');
      li.setAttribute('aria-selected', String(p.valor === atual.valor));
      return li;
    }));
    provedorBotao.textContent = atual.rotulo;
    provedorBotao.classList.toggle('nuvem', atual.valor !== 'ollama');
    $('#provedor-dica').textContent = atual.dica;
    const local = atual.valor === 'ollama';
    $('#escolha').hidden = !local;
    $('#atualizar').hidden = !local;
    $('#aviso-nuvem').hidden = local ? !ehNuvem($('#modelo').value) : true;
    provedorLista.hidden = true;
    provedorBotao.setAttribute('aria-expanded', 'false');
    if (estado.provedor_llm === 'devin' && ponte) ponte.devin_estado();
    pintarDevin();
    atualizarFicha();
  }
  provedorBotao.addEventListener('click', e => {
    e.stopPropagation();
    const abre = provedorLista.hidden;
    provedorLista.hidden = !abre;
    provedorBotao.setAttribute('aria-expanded', String(abre));
  });
  provedorLista.addEventListener('click', e => {
    const li = e.target.closest('li');
    if (!li) return;
    estado = { ...estado, provedor_llm: li.dataset.valor };
    if (ponte) ponte.hub_definir('provedor_llm', li.dataset.valor);
    renderizarProvedor();
  });
  document.addEventListener('click', e => {
    if (!$('#escolha-provedor').contains(e.target)) { provedorLista.hidden = true; provedorBotao.setAttribute('aria-expanded', 'false'); }
  });

  provedorUiPronta = true;

  /* ---- barra do Devin: modo/modelo ao vivo da sessão ACP + continuar no Devin ---- */
  let devinCfg = null;
  function escolhaAbrir(botao, lista, abre) {
    lista.hidden = !abre;
    botao.setAttribute('aria-expanded', String(abre));
  }
  function pintarDevinSeletor(botao, lista, opcao) {
    const atual = opcao && opcao.currentValue;
    const nomeAtual = ((opcao && opcao.options) || []).find(o => o.value === atual);
    botao.textContent = (nomeAtual && nomeAtual.name) || atual || '—';
    lista.replaceChildren(...((opcao && opcao.options) || []).map(o => {
      const li = document.createElement('li');
      li.setAttribute('role', 'option');
      li.dataset.valor = o.value;
      li.textContent = o.name || o.value;
      li.title = o.description || '';
      li.classList.toggle('atual', o.value === atual);
      li.setAttribute('aria-selected', String(o.value === atual));
      return li;
    }));
    if (lista.children.length <= 15) return;
    const linha = document.createElement('li'), busca = document.createElement('input');   // centenas de modelos
    linha.className = 'escolha-busca'; busca.type = 'search'; busca.placeholder = 'Filtrar…';
    busca.setAttribute('aria-label', 'Filtrar a lista');
    busca.addEventListener('input', () => {
      const t = busca.value.trim().toLowerCase();
      [...lista.children].slice(1).forEach(li => { li.hidden = !li.textContent.toLowerCase().includes(t); });
    });
    linha.append(busca);
    lista.prepend(linha);
  }
  function pintarDevin() {
    const ativo = estado.provedor_llm === 'devin';
    $('#devin-bar').hidden = !ativo;
    if (!ativo) return;
    const opcoes = (devinCfg && devinCfg.opcoes) || {};
    pintarDevinSeletor($('#devin-modo-atual'), $('#devin-modo-lista'), opcoes.mode);
    pintarDevinSeletor($('#devin-modelo-atual'), $('#devin-modelo-lista'), opcoes.model);
    const cwd = (devinCfg && devinCfg.cwd) || '';
    const pastas = ((devinCfg && devinCfg.pastas) || []).map(p => ({ value: p.valor, name: p.rotulo, description: p.valor }));
    pintarDevinSeletor($('#devin-pasta-atual'), $('#devin-pasta-lista'),
      { currentValue: cwd, options: [...pastas, { value: '?', name: 'Escolher pasta…' }] });
    const botaoPasta = $('#devin-pasta-atual');
    botaoPasta.textContent = cwd.split(/[\\/]/).filter(Boolean).pop() || 'Pasta';
    botaoPasta.title = cwd || 'Pasta em que o Devin trabalha';
  }
  function ligarDevinEscolha(botaoSel, listaSel, configId) {
    const botao = $(botaoSel), lista = $(listaSel);
    botao.addEventListener('click', e => { e.stopPropagation(); escolhaAbrir(botao, lista, lista.hidden); });
    lista.addEventListener('click', e => {
      const li = e.target.closest('li');
      if (!li || li.classList.contains('escolha-busca')) return;
      escolhaAbrir(botao, lista, false);
      if (configId === 'pasta' && ponte) ponte.devin_pasta(li.dataset.valor);
      else if (configId && ponte) ponte.devin_config(configId, li.dataset.valor);
      else if (ponte) ponte.devin_transferir(li.dataset.alvo);
    });
  }
  ligarDevinEscolha('#devin-modo-atual', '#devin-modo-lista', 'mode');
  ligarDevinEscolha('#devin-modelo-atual', '#devin-modelo-lista', 'model');
  ligarDevinEscolha('#devin-transferir-bt', '#devin-transferir-lista', null);
  ligarDevinEscolha('#devin-pasta-atual', '#devin-pasta-lista', 'pasta');
  document.addEventListener('click', e => {
    if (e.target.closest('#devin-bar')) return;
    [['#devin-modo-atual', '#devin-modo-lista'], ['#devin-modelo-atual', '#devin-modelo-lista'],
     ['#devin-transferir-bt', '#devin-transferir-lista'], ['#devin-pasta-atual', '#devin-pasta-lista']]
      .forEach(([b, l]) => escolhaAbrir($(b), $(l), false));
  });
  renderizarProvedor();

  const whatsappTransportes = [
    { valor: 'desktop', rotulo: 'WhatsApp Desktop', dica: 'Usa a janela do Desktop; pode ficar visível durante a preparação.' },
    { valor: 'web', rotulo: 'WhatsApp Web (experimental)', dica: 'Sessão local por QR; pode quebrar quando o WhatsApp atualizar a página.' },
  ];
  const whatsappBotao = $('#whatsapp-transporte-atual'), whatsappLista = $('#whatsapp-transporte-lista');
  function renderizarWhatsapp() {
    const atual = whatsappTransportes.find(item => item.valor === estado.whatsapp_transporte) || whatsappTransportes[0];
    whatsappLista.replaceChildren(...whatsappTransportes.map(item => {
      const li = document.createElement('li');
      li.setAttribute('role', 'option');
      li.dataset.valor = item.valor;
      li.textContent = item.rotulo;
      li.classList.toggle('atual', item.valor === atual.valor);
      li.setAttribute('aria-selected', String(item.valor === atual.valor));
      return li;
    }));
    whatsappBotao.textContent = atual.rotulo;
    whatsappLista.hidden = true;
    whatsappBotao.setAttribute('aria-expanded', 'false');
    $('#whatsapp-voz-confirma').checked = !!estado.whatsapp_voz_confirma;
  }
  whatsappBotao.addEventListener('click', e => {
    e.stopPropagation();
    const abre = whatsappLista.hidden;
    whatsappLista.hidden = !abre;
    whatsappBotao.setAttribute('aria-expanded', String(abre));
  });
  whatsappLista.addEventListener('click', e => {
    const li = e.target.closest('li');
    if (!li) return;
    estado = { ...estado, whatsapp_transporte: li.dataset.valor };
    if (ponte) ponte.hub_definir('whatsapp_transporte', li.dataset.valor);
    renderizarWhatsapp();
  });
  $('#whatsapp-web-conectar').addEventListener('click', () => {
    if (ponte) ponte.conectar_whatsapp_web();
    $('#menu-chat').open = false;
  });
  $('#whatsapp-voz-confirma').addEventListener('change', e => {
    estado = { ...estado, whatsapp_voz_confirma: e.target.checked };
    if (ponte) ponte.hub_definir('whatsapp_voz_confirma', e.target.checked ? '1' : '0');
  });
  document.addEventListener('click', e => {
    if (!$('#escolha-whatsapp').contains(e.target)) {
      whatsappLista.hidden = true;
      whatsappBotao.setAttribute('aria-expanded', 'false');
    }
  });
  whatsappUiPronta = true;
  renderizarWhatsapp();

  // Lista de modelos própria: fica dentro da ilha, então passar o mouse por ela não fecha nada.
  // O <select> oculto continua sendo a fonte da verdade (o resto do código lê dele).
  const escolhaBotao = $('#modelo-atual'), escolhaLista = $('#modelo-lista');
  function renderizarEscolha() {
    const sel = $('#modelo');
    const nomes = [...sel.options].map(o => ({ valor: o.value, texto: o.textContent }));
    escolhaLista.replaceChildren(...nomes.map(m => {
      const li = document.createElement('li');
      li.setAttribute('role', 'option');
      li.dataset.valor = m.valor;
      li.textContent = m.texto;
      li.setAttribute('aria-selected', String(m.valor === sel.value));
      li.classList.toggle('atual', m.valor === sel.value);
      li.classList.toggle('nuvem', ehNuvem(m.valor));
      return li;
    }));
    escolhaBotao.textContent = sel.value ? (ehNuvem(sel.value) ? sel.value + ' (nuvem)' : sel.value) : 'Sem modelo';
    escolhaBotao.classList.toggle('nuvem', ehNuvem(sel.value));
    escolhaBotao.disabled = !sel.options.length;
    escolhaBotao.title = 'Trocar de modelo (os já baixados no Ollama)';
    escolhaLista.hidden = true;
  }
  escolhaBotao.addEventListener('click', e => {
    e.stopPropagation();
    const abre = escolhaLista.hidden;
    escolhaLista.hidden = !abre;
    escolhaBotao.setAttribute('aria-expanded', String(abre));
  });
  escolhaLista.addEventListener('click', e => {
    const li = e.target.closest('li');
    if (!li) return;
    const sel = $('#modelo');
    sel.value = li.dataset.valor;
    sel.dispatchEvent(new Event('change'));
    escolhaLista.hidden = true;
    escolhaBotao.setAttribute('aria-expanded', 'false');
  });
  document.addEventListener('click', e => {
    if (!$('#escolha').contains(e.target)) { escolhaLista.hidden = true; escolhaBotao.setAttribute('aria-expanded', 'false'); }
  });

  // o chat trabalha fixo na lfm3-omni (texto + voz no mesmo modelo); sem ela, oferece o download
  const MODELO_FIXO = 'lfm3-omni';
  function aoModelos(lista) {
    modelos = Array.isArray(lista) ? lista : [];
    const sel = $('#modelo'), salvo = localStorage.getItem('pestinha.modelo');
    sel.innerHTML = '';
    modelos.forEach(m => { const o = document.createElement('option'); o.value = m; o.textContent = ehNuvem(m) ? m + ' (nuvem)' : m; sel.appendChild(o); });
    const fixo = modelos.find(m => m === MODELO_FIXO || m.startsWith(MODELO_FIXO + ':'));
    const local = modelos.find(m => !ehNuvem(m));
    // padrão: lfm3-omni; a sua escolha salva vale se ainda estiver baixada; sem nenhuma, o primeiro local
    if (salvo && modelos.includes(salvo)) sel.value = salvo; else if (fixo) sel.value = fixo; else if (local) sel.value = local;
    $('#modelo-pull').hidden = !!fixo;
    sel.disabled = false;
    $('#aviso-nuvem').hidden = !ehNuvem(sel.value);
    if (ponte && sel.value) ponte.definir_modelo(sel.value);
    renderizarEscolha();
    if (modelos.length) $('#erro').hidden = true;
    else mostrarErro('Nenhum modelo instalado encontrado no Ollama local.', true);
  }

  // Voz: perguntou falando, a resposta também é falada (voz do LLM; sem ela, a do Windows)
  let veioDeVoz = false, pendenteVoz = false;
  function aoModeloVoz(s) {
    const caixa = $('#voz-baixar');
    if (s === 'ausente') { caixa.hidden = false; $('#voz-baixar-bt').disabled = false; $('#voz-progresso').textContent = ''; }
    else if (s === 'baixando') { caixa.hidden = false; $('#voz-baixar-bt').disabled = true; $('#voz-progresso').textContent = '0%'; }
    else if (s === 'pronto') { caixa.hidden = true; falar('Modelo de voz pronto. Clique em Falar e pergunte.', 'sistema', 'calmo'); }
    else { $('#voz-baixar-bt').disabled = false; mostrarErro(s); }
  }
  $('#voz-baixar-bt').addEventListener('click', () => { if (ponte) ponte.baixar_modelo_voz(); });

  // Voz fixa (Kokoro): baixada → fala com a voz do Núcleo; senão, chip de download na ficha
  function aoTtsEstado(s) {
    const caixa = $('#tts-baixar');
    if (s === 'ausente') { $('#tts-baixar-bt').disabled = false; $('#tts-progresso').textContent = ''; $('#ficha-tts').disabled = !ttsInfo.edge; }
    else if (s === 'baixando') { caixa.hidden = false; $('#tts-baixar-bt').disabled = true; $('#tts-progresso').textContent = '0%'; }
    else if (s === 'pronto') { caixa.hidden = true; $('#ficha-tts').disabled = false; ttsInfo.pronto = true; falar('Voz fixa pronta — aperte "Ler resposta" para ouvir.', 'sistema', 'calmo'); }
    else { $('#tts-baixar-bt').disabled = false; mostrarErro(s); }
    pintarVoz();
  }
  $('#tts-baixar-bt').addEventListener('click', () => { if (ponte) ponte.baixar_voz_tts(); });
  $('#ficha-tts').addEventListener('change', e => { if (ponte) ponte.salvar('voz', JSON.stringify({ genero: e.target.value })); });

  // download do modelo fixo: o chip some quando a lfm3-omni aparece na lista
  $('#modelo-pull-bt').addEventListener('click', () => {
    if (!ponte) return;
    $('#modelo-pull-bt').disabled = true;
    $('#modelo-pull-p').textContent = '…';
    ponte.baixar_modelo(MODELO_FIXO);
  });
  function aoModeloPull(d) {
    const bt = $('#modelo-pull-bt'), p = $('#modelo-pull-p');
    if (d.status === 'pronto') { $('#modelo-pull').hidden = true; if (ponte) ponte.listar_modelos(); return; }
    bt.disabled = true;
    p.textContent = d.pct != null ? d.pct + '%' : d.status;
  }

  function aoToken(t) {
    vibra.pulsar(.5);
    if (!bolhaAtual) return;
    textoAtual += t;
    renderMdPara(bolhaAtual, textoAtual);   // a resposta cresce já formatada
    mensagens.scrollTop = mensagens.scrollHeight;
  }

  // o que vai para a voz: cercas de código somem; um anexo curto de texto é lido
  // em voz alta (o modelo às vezes embrulha a própria resposta num arquivo)
  const EXT_CODIGO = /\.(py|js|ts|json|html|css|sh|bat|ps1|sql|csv|xml|ya?ml|rs|go|java|c|cpp|exe|bin)$/i;
  function textoParaVoz(t) {
    const partes = String(t).split('```');
    let prosa = '';
    for (let i = 0; i < partes.length; i++) {
      if (i % 2 === 0) { prosa += ' ' + partes[i]; continue; }
      const br = partes[i].indexOf('\n');
      const lang = (br === -1 ? partes[i] : partes[i].slice(0, br)).trim();
      const corpo = (br === -1 ? '' : partes[i].slice(br + 1)).trim();
      if (lang.startsWith('arquivo:')) {
        const nome = lang.slice(8).trim();
        if (corpo && corpo.length <= 600 && !EXT_CODIGO.test(nome)) prosa += ' ' + corpo;
      }
    }
    return prosa.replace(/\s+/g, ' ').trim();
  }

  function aoFim() {
    devinResumoFim();
    if (bolhaAtual && textoAtual) {
      historico.push({ role: 'assistant', content: textoAtual });
      guardarConversa('assistant', textoAtual);
      historico = historico.slice(-MAX_HISTORICO);
      // lê só esta resposta: por "Ler respostas" ligado, ou porque a pergunta veio pela sua voz
      if (($('#ler').checked || veioDeVoz) && ponte) {
        ponte.falar_resposta($('#modelo').value, textoParaVoz(textoAtual) || 'Te mandei um arquivo — dá uma olhada no chat.');
      }
      // ilha fechada: a resposta passa na legenda (se for falada, o áudio traz a legenda no tempo da voz)
      if (!aberta) legenda(textoParaVoz(textoAtual), lim(textoAtual.length * 70, 4000, 30000));
      else if (!chatAberto()) falar('Respondi no chat, quer dar uma olhada?', 'sistema', 'calmo');
    } else if (bolhaAtual) bolhaAtual.remove();
    bolhaAtual = null;
    setOcupado(false);
    atualizarFicha();
    // pergunta por voz que chegou enquanto ele respondia: envia agora que terminou
    if (pendentesDevin.length) enviarChat(pendentesDevin.shift(), null, true);
    else if (pendenteVoz) { pendenteVoz = false; enviarPelaCaixa(); }
    else veioDeVoz = false;                 // a marca da voz vale só para a resposta a que ela deu origem
  }

  // parada forçada: corta a fala do Núcleo na hora (botão no campo e a tecla Esc)
  function pararVoz() {
    if (ponte) ponte.parar_audio();
    nivelFalaAte = 0;
    $('.composer').classList.remove('falando');
  }
  $('#parar-voz').addEventListener('click', pararVoz);
  document.addEventListener('keydown', e => { if (e.key === 'Escape' && nivelFalaAte > performance.now()) pararVoz(); });
  let escAnterior = 0;
  document.addEventListener('keydown', e => {
    if (e.key !== 'Escape') return;
    const agora = performance.now();
    if (agora - escAnterior < 800) { escAnterior = 0; if (ponte) ponte.parar_agente(); }
    else escAnterior = agora;
  });

  function aoErro(texto) {
    mostrarErro(texto, /desconectad/i.test(texto));
    alertaAte = performance.now() + 3000;
    if (respondendo && bolhaAtual && !textoAtual) { bolhaAtual.remove(); bolhaAtual = null; }
  }

  /* ======================= diagramas (Persona e Automações) ======================= */
  // Os diagramas são editados no iframe (moxen/grafo). A ilha só encaminha pedidos e respostas.
  function mostrarFluxo(modo) {
    $$('[data-fluxo]').forEach(b => b.classList.toggle('ligada', b.dataset.fluxo === modo));
    ['persona', 'automacao'].forEach(nome => {
      const quadro = $(`[data-quadro="${nome}"]`);
      quadro.hidden = nome !== modo;
      if (nome === modo) carregarQuadro(quadro);
    });
  }
  $$('[data-fluxo]').forEach(b => b.addEventListener('click', () => mostrarFluxo(b.dataset.fluxo)));

  /* ======================= laço de animação ======================= */
  function redimensionarCanvases() { grafico.desenhar(); desenharSomMini(); }
  window.addEventListener('resize', redimensionarCanvases);

  let ultimo = performance.now(), ultimoOrbe = 0, ultimoHome = 0;
  function quadro(t) {
    const dt = lim((t - ultimo) / 1000, 0, .05);
    ultimo = t;
    const humor = atualizarCores();
    // recolhida e sem balão, o orbe anima a 30 fps (o cap de 8 da era software-raster
    // deixava o orbe do repouso visivelmente picotado — era o "poucos frames")
    const ocioso = !aberta && !balaoOcupado && !respondendo && !pensandoNarrador;
    const fpsOcioso = 30;
    if (!ocioso || t - ultimoOrbe >= 1000 / fpsOcioso) {
      orbe.desenhar(humor, lim((t - (ultimoOrbe || t)) / 1000, 0, .1));
      jorgeIlha.desenhar(t);
      ultimoOrbe = t;
    }
    if (aberta && vista === 'monitor' && t - ultimoHome >= 33) { ultimoHome = t; grafico.desenhar(); desenharSomMini(); }
    if (aberta && vista === 'som') estudio.desenhar(dt);
    if (aberta && chatAberto()) vibra.desenhar(dt);
    if (aberta && vista === 'cerebro') cerebro.desenhar(dt);
    if (aberta && chatAberto() && estado.mente) { jorgito.desenhar(t); jorgito.pensando(respondendo || estado.processando); }
    requestAnimationFrame(quadro);
  }
  requestAnimationFrame(quadro);
  aplicarForma();

  /* ======================= a mente (Núcleo): mini-mascote do chat ======================= */
  // Casca dourada + tela escura + olhos dourados + gravata — a aparência do pets/jorge.json
  // desenhada em 34 px. Pisca devagar parado; pulsa dourado quando a LLM está pensando.
  // sons do Núcleo: bipes curtos e baixos (WebAudio), ligados pelo menu ⋮ ("Sons do Núcleo")
  let bipCtx = null;
  function bipe(freq, ms, vol = .03) {
    if (!$('#sons-chat') || !$('#sons-chat').checked) return;
    try {
      bipCtx = bipCtx || new (window.AudioContext || window.webkitAudioContext)();
      if (bipCtx.state === 'suspended') bipCtx.resume();
      const t = bipCtx.currentTime, osc = bipCtx.createOscillator(), g = bipCtx.createGain();
      osc.type = 'sine'; osc.frequency.value = freq;
      g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(vol, t + .01);
      g.gain.exponentialRampToValueAtTime(.0001, t + ms / 1000);
      osc.connect(g); g.connect(bipCtx.destination); osc.start(t); osc.stop(t + ms / 1000 + .02);
    } catch (erro) { /* sem áudio disponível: segue sem som */ }
  }
  // o olhar do Núcleo: os olhos andam em direção ao cursor, de leve (máximo de 1,2 px)
  let cursorChat = null;
  document.addEventListener('pointermove', e => { cursorChat = { x: e.clientX, y: e.clientY }; }, { passive: true });
  function olharPara(cv) {
    if (!cursorChat) return [0, 0];
    const r = cv.getBoundingClientRect();
    const dx = (cursorChat.x - (r.left + r.width / 2)) / (r.width * 2), dy = (cursorChat.y - (r.top + r.height / 2)) / (r.height * 2);
    return [lim(dx, -1, 1) * 1.2, lim(dy, -1, 1) * 1.2];
  }
  /* ======================= fantasma do Núcleo (canvas, estilo Coucou) =======================
     Corpo de gota com base ondulada, mola física e olhos esféricos que seguem o cursor.
     estados: 'idle' | 'listening' | 'talking' | 'thinking' | 'erro' (olhos em X);
     `sono` 0..1 fecha os olhos (arcos) e `lookX/lookY` vêm do cursor (-1..1). */
  function criarFantasma() { return window.criarFantasma(); }
  // o nome do Núcleo aparece no cabeçalho do chat; o indicador do Núcleo é o da barra (um só)
  const jorgito = (() => {
    const cv = $('#jorgito'), wrap = $('#jorgito-wrap');
    if (!cv) return { desenhar() {}, configurar(dados) { const n = $('#chat-nome'); if (n && dados) n.textContent = dados.nome || 'Núcleo'; }, pensando() {}, visivel() {} };
    const ctx = cv.getContext('2d');
    const fant = criarFantasma();
    cv.addEventListener('click', () => { bipe(780, 70, .03); entrada.focus(); });
    let nome = 'Núcleo';
    function configurar(dados) {
      nome = dados.nome || 'Núcleo';
      const b = $('#jorgito-nome'); if (b) b.textContent = nome;
    }
    function desenhar(t) {
      ajustarCanvas(cv, 34, 34);
      ctx.setTransform(DPR(), 0, 0, DPR(), 0, 0);
      ctx.clearRect(0, 0, 34, 34);
      const [ox, oy] = olharPara(cv);
      fant.desenhar(ctx, t, { w: 34, h: 34,
        estado: wrap.classList.contains('pensando') ? 'thinking' : 'idle', sono: 0, lookX: ox, lookY: oy });
    }
    function pensando(v) { wrap.classList.toggle('pensando', v); }
    function visivel(v) { wrap.hidden = !v; }
    return { desenhar, configurar, pensando, visivel };
  })();

  /* ======================= Núcleo na pílula: dorme, acorda quando chamado ======================= */
  // Do outro lado do orbe (Bryan à esquerda, ele à direita). Dorme apagado soltando
  // "Zzz"; acorda quando a LLM pensa/responde, quando o balão fala em nome dele,
  // e quando você clica nele — o clique abre o chat, que é onde ele mora.
  // movimento do Núcleo só com som: a voz dele tocando (envelope) ou o seu microfone captando
  let nivelVoz = 0, nivelT = 0, nivelFalaAte = 0;
  function falandoAgora() {
    const agora = performance.now();
    return agora < nivelFalaAte || (agora - nivelT < 250 && nivelVoz > .02);
  }
  const jorgeIlha = (() => {
    const cv = $('#jorge-ilha');
    if (!cv) return { desenhar() {}, acordar() {}, visivel() {} };
    const ctx = cv.getContext('2d');
    const W = 40, H = 44;
    const fant = criarFantasma();
    let abertura = 0, acordadoAte = 0, ultimoT = 0;
    // humor vindo do Python (escutando, pensando, falando, erro): vira o estado do fantasma
    let humorAtual = 'ocioso';
    function humor(h) { humorAtual = String(h || 'ocioso'); }

    cv.addEventListener('pointerdown', e => e.stopPropagation());
    cv.addEventListener('click', () => {
      acordar(6000);
      abrir(true); mostrarVista('chat');
      falar('acordei… manda, chefe.', 'jorge', 'calmo');
    });
    function acordar(ms) { acordadoAte = performance.now() + (ms || 5000); }
    function visivel(v) { cv.style.visibility = v ? '' : 'hidden'; }
    const noChat = () => cv.parentElement && cv.parentElement.id === 'chat-jorge-slot';

    function desenhar(t) {
      const dt = ultimoT ? (t - ultimoT) / 1000 : 0; ultimoT = t;
      const alvo = (falandoAgora() || noChat() || performance.now() < acordadoAte) ? 1 : 0;
      abertura += (alvo - abertura) * Math.min(1, dt * 5);   // pálpebra: abre rápido, fecha devagar
      cv.classList.toggle('acordado', abertura > .6);

      ajustarCanvas(cv, W, H);
      ctx.setTransform(DPR(), 0, 0, DPR(), 0, 0);
      ctx.clearRect(0, 0, W, H);
      const ab = Math.max(0, Math.min(1, abertura));
      const falando = respondendo || estado.processando;
      const est = humorAtual === 'erro' ? 'erro'
        : humorAtual === 'escutando' ? 'listening'
        : humorAtual === 'pensando' ? 'thinking'
        : (humorAtual === 'falando' || falando) ? 'talking'
        : 'idle';
      const [ox, oy] = olharPara(cv);
      fant.desenhar(ctx, t, { w: W, h: H, estado: est, sono: 1 - ab, lookX: ox, lookY: oy });
      // "Zzz" subindo enquanto ele dorme
      if (abertura < .35) {
        const alfa = 1 - abertura / .35;
        ctx.fillStyle = 'rgba(245, 239, 230, ' + (.8 * alfa) + ')';
        ctx.font = '700 8px system-ui'; ctx.textAlign = 'center';
        for (let i = 0; i < 3; i++) {
          const p = ((t / 1800) + i / 3) % 1;
          ctx.globalAlpha = alfa * Math.sin(p * Math.PI);
          ctx.fillText('z', 33 - p * 7, 14 - p * 11);
        }
        ctx.globalAlpha = 1;
      }
    }
    return { desenhar, acordar, visivel, humor };
  })();
  if (window.QWebChannel && window.qt) {
    new QWebChannel(qt.webChannelTransport, canal => {
      ponte = canal.objects.ponte;
      if (window.nucleoCompacta && canal.objects.compacta) window.nucleoCompacta.conectar(canal.objects.compacta);
      ponte.grafo_mudou.connect((nome, origem, dados) => {
        $$('iframe[data-quadro]').forEach(q => {
          if (q.dataset.quadro === nome || (nome === 'automacao_apps' && q.dataset.quadro === 'automacao'))
            enviar(q, { tipo: 'remoto', nome, origem, texto: dados });
        });
      });
      try {   // diagnóstico: quadro > 120 ms vai para o log com o script responsável
        new PerformanceObserver(lista => {
          for (const e of lista.getEntries()) {
            if (e.duration < 120) continue;
            ponte.registrar_lag(JSON.stringify({ ms: Math.round(e.duration), vista, aberta,
              scripts: (e.scripts || []).slice(0, 3).map(x => ({ fn: x.sourceFunctionName || x.invoker, arq: String(x.sourceURL || '').split('/').pop().split('?')[0], pos: x.sourceCharPosition, ms: Math.round(x.duration) })) }));
          }
        }).observe({ type: 'long-animation-frame', buffered: false });
      } catch (_) { /* navegador sem long-animation-frame */ }
      ponte.modo_inicial(m => aplicarModo(m));
      ponte.modo_mudou.connect(m => aplicarModo(m));
      ponte.abrir_aba.connect(aba => { if (window.nucleoCompacta) window.nucleoCompacta.mostrarAba(aba); });
      ponte.mostrar_chat.connect(() => { abrir(true); mostrarVista('chat'); });
      ponte.modo_piloto.connect(ativo => nucleo.classList.toggle('modo-piloto', ativo));
      ponte.devin_voz.connect(t => { if (respondendo) pendentesDevin.push(t); else enviarChat(t, null, true); });
      ponte.aparencia_pet(s => mascote.configurar(JSON.parse(s)));
      ponte.estado.connect(s => aplicarEstado(JSON.parse(s)));
      ponte.modo_jorge.connect(ativo => {
        nucleo.classList.toggle('modo-jorge', ativo);
        if (ativo) jorgeIlha.acordar(60000);
      });
      ponte.documento_extraido.connect(s => {
        const d = JSON.parse(s);
        if (d.texto && anexos.length < 6) anexos.push({ tipo: 'texto', nome: d.nome, texto: d.texto });
        else if (!d.texto) mostrarErro(`Não consegui ler o texto de "${d.nome}".`);
        pintarAnexos();
      });
      ponte.chat_voz.connect(s => {
        const m = JSON.parse(s);
        const b = bolha(m.role === 'user' ? 'usuario' : 'assistente', m.texto);
        if (m.linhas) b.style.whiteSpace = 'pre-line';
        if (m.qr) {   // QR do canal WhatsApp: arte ASCII escaneável no próprio chat
          const pre = document.createElement('pre');
          pre.className = 'msg-qr'; pre.textContent = m.qr; b.appendChild(pre);
        }
        if (m.whatsapp_opcoes) adicionarOpcoesWhatsapp(b, m.whatsapp_opcoes, m.whatsapp_token, m.whatsapp_fotos);
        if (m.whatsapp_confirma) adicionarConfirmacaoWhatsapp(b, m.whatsapp_confirma);
        if (m.devin_opcoes) adicionarOpcoesDevin(b, m.devin_opcoes, m.devin_token);
        historico.push({ role: m.role, content: m.texto });
        guardarConversa(m.role, m.texto);
        historico = historico.slice(-MAX_HISTORICO);
      });
      ponte.devin_cfg.connect(s => {
        devinCfg = JSON.parse(s);
        pintarDevin();
      });
      ponte.devin_ferramenta.connect(s => aoDevinFerramenta(JSON.parse(s)));
      ponte.aviso.connect(s => {
        const a = JSON.parse(s);
        falar(a.texto, a.origem, a.tom, !!a.confirmar);
        if (a.origem === 'jorge') jorgeIlha.acordar(4000);
      });
      ponte.jorge_humor.connect(h => {
        jorgeIlha.humor(h);
        ouvindoNucleo = h === 'escutando';
        clearTimeout(limiteOuvindo);
        if (ouvindoNucleo) limiteOuvindo = setTimeout(() => {   // humor 'escutando' dura segundos; se o canal
          ouvindoNucleo = false; atualizarOuvindo();            // morreu nenhum sinal volta — não fica preso para sempre
        }, 60000);
        atualizarOuvindo();
      });
      ponte.ping_web.connect(() => { window.__hb_vivo = Date.now(); });   // batimento: o vigia da janela lê isso
      $('#confirma-sim').addEventListener('click', e => { e.stopPropagation(); if (ponte) ponte.confirmar_voz(true); proximoBalao(); });
      $('#confirma-nao').addEventListener('click', e => { e.stopPropagation(); if (ponte) ponte.confirmar_voz(false); proximoBalao(); });
      ponte.narrador_estado.connect(s => { pensandoNarrador = s === 'pensando'; });
      ponte.niveis.connect(s => aoReceberNiveis(JSON.parse(s)));
      ponte.audio_estado.connect(aoEstadoAudio);
      ponte.modelos.connect(s => aoModelos(JSON.parse(s)));
      ponte.token.connect(aoToken);
      ponte.chat_fim.connect(aoFim);
      ponte.erro.connect(aoErro);
      ponte.transcrito.connect(texto => {
        veioDeVoz = true;
        entrada.value = texto;
        if (respondendo) pendenteVoz = true;   // LLM ocupada: o texto fica na caixa e vai ao terminar
        else enviarPelaCaixa();
      });
      ponte.envelope.connect(s => {
        const d = JSON.parse(s);
        vibra.falar(d, 'modelo'); fichaFalando();
        legenda(d.texto, (Number(d.duracao) || 2) * 1000);
        nivelFalaAte = performance.now() + (Number(d.duracao) || 1500);   // o Núcleo se mexe enquanto a voz toca
        const comp = $('.composer');
        comp.classList.add('falando');
        clearTimeout(comp._fimFala);
        comp._fimFala = setTimeout(() => comp.classList.remove('falando'), Number(d.duracao) || 1500);
      });
      // onda do campo de texto e faixa de escuta do núcleo: seguem o volume do seu microfone, na hora
      const barrasOnda = [...document.querySelectorAll('.onda i')];
      const barrasNucleo = [...document.querySelectorAll('#nucleo-ondas i')];
      const historicoNivel = new Array(barrasNucleo.length).fill(0);
      const nucleoEl = document.getElementById('nucleo');
      function atualizarOuvindo() {
        // a escuta acende SÓ com a palavra "Ok Núcleo" (humor 'escutando'): a escuta contínua
        // deixa o microfone sempre aberto, então animar por volume ligava com qualquer fala
        if (nucleoEl.classList.contains('ouvindo') !== ouvindoNucleo) agendarRepouso();
        nucleoEl.classList.toggle('ouvindo', ouvindoNucleo);
      }
      ponte.voz_nivel.connect(v => {
        const agora = performance.now();
        nivelVoz = v; nivelT = agora;
        const jorgeFalando = agora < nivelFalaAte;            // o microfone ouvindo a voz do próprio Núcleo não conta
        // as barras só existem na tela ditando (.composer.ouvindo) ou com a faixa de escuta do núcleo;
        // escrever o estilo de 22 <i> ocultas a 15 Hz invalidava o estilo da página à toa
        if (document.querySelector('.composer').classList.contains('ouvindo')) barrasOnda.forEach(b => {
          b.style.animation = 'none';
          b.style.height = Math.max(4, Math.min(24, 4 + v * 90 * (.4 + Math.random() * .8))).toFixed(1) + 'px';
        });
        historicoNivel.push(jorgeFalando ? 0 : v); historicoNivel.shift();
        if (nucleoEl.classList.contains('ouvindo')) barrasNucleo.forEach((b, i) => {
          const x = historicoNivel[i];
          b.style.height = Math.max(4, Math.min(34, 4 + x * 260 * (.75 + Math.random() * .5))).toFixed(1) + 'px';
        });
      });
      ponte.voz_estado.connect(s => {
        const bt = $('#ouvir');
        bt.title = s === 'ouvindo' ? 'Parar de ouvir' : s === 'transcrevendo' ? 'Entendendo…' : 'Falar';
        $('.composer').classList.toggle('ouvindo', s === 'ouvindo' || s === 'transcrevendo');
        if (s === 'ouvindo') bipe(640, 90, .03);
        bt.classList.toggle('ouvindo', s === 'ouvindo' || s === 'transcrevendo');
        if (s === 'ouvindo' || s === 'transcrevendo') fichaStatus('ouvindo');
        else fichaStatus(respondendo ? 'pensando' : 'pronto');
        if (chatAberto()) $('#vibra-estado').textContent = s === 'ouvindo' ? 'Ouvindo você…' : s === 'transcrevendo' ? 'Entendendo…' : 'Pronta';
      });
      ponte.voz_modelo.connect(aoModeloVoz);
      ponte.tts_estado.connect(aoTtsEstado);
      ponte.tts_download.connect(p => { $('#tts-progresso').textContent = p + '%'; });
      ponte.estado_voz_tts(j => {
        const d = JSON.parse(j);
        ttsInfo = { pronto: !!d.pronto, edge: !!d.edge };
        const sel = $('#ficha-tts');
        const genero = d.genero === 'francisca' ? 'feminina' : d.genero;
        sel.value = [...sel.options].some(o => o.value === genero) ? genero : 'masculina';
        if (d.pronto || d.edge) $('#ficha-tts').disabled = false; else aoTtsEstado('ausente');
        pintarVoz();
      });
      ponte.modelo_pull.connect(s => aoModeloPull(JSON.parse(s)));
      ponte.gesto.connect(a => mascote.aoGesto(a));
      ponte.emocao.connect(a => mascote.definirEmocao(a));   // emoção instantânea, sem o atraso do snapshot
      ponte.solo_livre.connect(v => mascote.definirFora(estado.solo && v));  // saiu/voltou na hora
      ponte.midia.connect(aoMidia);
      ponte.midia_seek_resultado.connect((pedido, aceito) => {
        if (pedido !== seekPedidoAtual) return;
        seekPendente = false;
        seekFalhou = !aceito;
        pintarProgressoMidia();
      });
      ponte.midia_volume_resultado.connect((pedido, aceito) => {
        if (pedido !== volumePedidoAtual || aceito) return;
        $('#midia-volume').disabled = true;
        $('#midia-volume-status').textContent = '—';
        $('#midia-volume').title = 'Volume por aplicativo indisponível';
      });
      ponte.voz_download.connect(p => { $('#voz-progresso').textContent = p + '%'; });
      ponte.obter_estado(s => aplicarEstado(JSON.parse(s)));
      ponte.carregar('chat', restaurarConversa);
      if (window.nucleoHub) window.nucleoHub.conectou();
      ponte.mente_dados(s => jorgito.configurar(JSON.parse(s)));
      ponte.listar_modelos();
      informarRegiao(mola.w, mola.h);
    });
  }

  /* ======================= música do Windows (cartão do trilho) ======================= */
  // O cartão só aparece com uma sessão de mídia ativa; os botões mandam teclas de mídia pela ponte.
  let midiaAtual = null;
  let midiaAtualizadaEm = 0, arrastandoSeek = false, seekFalhou = false, seekPendente = false;
  let identidadeMidia = '', seekPedidoAtual = '', proximoPedidoSeek = 0;
  let letraIdentidade = '';
  let volumeArrastando = false;
  let volumePedidoAtual = '';
  function formatarTempoMidia(segundos) {
    const total = Math.max(0, Math.floor(Number(segundos) || 0));
    const h = Math.floor(total / 3600), m = Math.floor((total % 3600) / 60), s = total % 60;
    return h ? `${h}:${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}` : `${m}:${String(s).padStart(2, '0')}`;
  }
  function pintarProgressoMidia() {
    const controle = $('#midia-progresso'), barra = $('#midia-seek'), m = midiaAtual;
    const duracao = Number(m && m.duracao);
    if (!Number.isFinite(duracao) || duracao <= 0) {
      controle.hidden = true;
      return;
    }
    controle.hidden = false;
    $('#midia-tempo-total').textContent = formatarTempoMidia(duracao);
    barra.disabled = !m.seekavel || seekFalhou;
    const aviso = $('#midia-seek-status');
    aviso.hidden = !barra.disabled && !seekPendente;
    aviso.textContent = seekPendente ? 'Buscando...' : seekFalhou ? 'Busca não aceita por este player' : 'Somente reprodução';
    if (!arrastandoSeek) {
      const base = Math.max(0, Number(m.posicao) || 0);
      const decorrido = Math.min(duracao, base + (m.tocando ? (performance.now() - midiaAtualizadaEm) / 1000 : 0));
      barra.value = String(Math.round(decorrido / duracao * 1000));
      $('#midia-tempo-atual').textContent = formatarTempoMidia(decorrido);
    } else {
      $('#midia-tempo-atual').textContent = formatarTempoMidia(Number(barra.value) / 1000 * duracao);
    }
    barra.style.setProperty('--midia-progresso', `${Number(barra.value) / 10}%`);
  }
  $('#midia-seek').addEventListener('input', () => {
    arrastandoSeek = true;
    pintarProgressoMidia();
  });
  $('#midia-seek').addEventListener('change', () => {
    if (!arrastandoSeek || !midiaAtual || !midiaAtual.seekavel || seekFalhou) return;
    const duracao = Number(midiaAtual.duracao);
    const segundos = Number($('#midia-seek').value) / 1000 * duracao;
    arrastandoSeek = false;
    midiaAtual.posicao = segundos;
    midiaAtualizadaEm = performance.now();
    seekPedidoAtual = String(++proximoPedidoSeek);
    seekPendente = true;
    pintarProgressoMidia();
    if (ponte) ponte.midia_buscar(segundos, seekPedidoAtual);
    else { seekPendente = false; seekFalhou = true; pintarProgressoMidia(); }
  });
  setInterval(() => { if (aberta || arrastandoSeek) pintarProgressoMidia(); }, 200);   // recolhida, o cartão nem aparece
  // posição real agora: a última leitura do Windows + o tempo que passou tocando
  function posicaoMidiaAgora(m) {
    if (!m) return 0;
    const base = Math.max(0, Number(m.posicao) || 0), duracao = Number(m.duracao) || Infinity;
    return Math.min(duracao, base + (m.tocando ? (performance.now() - midiaAtualizadaEm) / 1000 : 0));
  }
  // linha cantada: com tempos (LRCLIB) é calculada aqui, pelo relógio; sem tempos, vem da tela do Spotify
  function indiceLetra(m) {
    if (!m || !Array.isArray(m.letras) || !m.letras.length) return -1;
    const tempos = m.letras_tempos;
    if (Array.isArray(tempos) && tempos.length === m.letras.length) {
      const ms = posicaoMidiaAgora(m) * 1000;
      let i = -1;
      for (let k = 0; k < tempos.length && tempos[k] <= ms; k++) i = k;
      return i;
    }
    return Number.isInteger(m.letra_atual) ? m.letra_atual : -1;
  }
  function textoSemLetra(m) {
    if (Array.isArray(m.letras) && m.letras.length) return '♪';
    if (m.letras_estado === 'aguardando') return 'Procurando a letra…';
    return m.letras_online ? 'Sem letra sincronizada para esta faixa'
      : 'Abra a letra no Spotify ou ligue "Letras online"';
  }
  let ultimoIndiceLetra = -2;
  function acompanharLetra() {
    const m = midiaAtual;
    if (!m || !Array.isArray(m.letras_tempos)) return;
    const i = indiceLetra(m);
    if (i === ultimoIndiceLetra) return;
    ultimoIndiceLetra = i;
    atualizarLetras(m);
    atualizarBalaoMidia(m);
  }
  setInterval(acompanharLetra, 120);
  function atualizarLetras(m) {
    const spotify = !!m && /spotify/i.test(String(m.app || ''));
    const linhas = spotify && Array.isArray(m.letras) ? m.letras : [];
    const preview = $('#midia-letra-preview'), modal = $('#midia-letra-modal');
    preview.hidden = !spotify;
    if (!spotify) {
      modal.hidden = true;
      letraIdentidade = '';
      return;
    }
    const ativa = indiceLetra(m);
    $('#midia-letra-atual').textContent = linhas.length ? (linhas[ativa] || '♪') : textoSemLetra(m);
    $('#midia-letra-proxima').textContent = linhas.length ? String(linhas[ativa + 1] || '') : '';
    $('#midia-letra-abrir').hidden = !linhas.length;
    const online = $('#midia-letra-online');
    online.classList.toggle('ligada', !!m.letras_online);
    online.setAttribute('aria-pressed', String(!!m.letras_online));
    online.title = m.letras_fonte === 'lrclib' ? 'Letra com tempo por linha (LRCLIB)'
      : 'Buscar letra sincronizada no LRCLIB (envia título e artista)';
    const identidade = `${m.titulo}|${m.artista}|${linhas.length}`;
    if (identidade === letraIdentidade) {
      const elementos = $('#midia-letra-lista').children;
      for (let i = 0; i < elementos.length; i++) elementos[i].classList.toggle('atual', i === ativa);
      if (!modal.hidden && ativa >= 0 && elementos[ativa]) elementos[ativa].scrollIntoView({ block: 'center', behavior: 'smooth' });
      return;
    }
    letraIdentidade = identidade;
    const lista = $('#midia-letra-lista');
    lista.replaceChildren();
    linhas.forEach((linha, indice) => {
      const item = document.createElement('p');
      item.textContent = String(linha);
      if (indice === ativa) item.classList.add('atual');
      lista.append(item);
    });
  }
  function atualizarVolume(m) {
    const suportado = !!m && m.app === 'Spotify';
    const controle = $('#midia-volume'), volume = m && m.volume != null ? Number(m.volume) : NaN;
    $('#midia-volume-wrap').hidden = !suportado;
    controle.disabled = !suportado || !Number.isFinite(volume);
    controle.title = controle.disabled ? 'Volume por aplicativo indisponível' : `Volume de ${m.app}`;
    if (controle.disabled) $('#midia-volume-status').textContent = '—';
    if (!volumeArrastando && Number.isFinite(volume)) {
      controle.value = String(Math.round(Math.max(0, Math.min(1, volume)) * 100));
      $('#midia-volume-status').textContent = `${controle.value}%`;
    }
  }
  function aplicarPaletaCapa(capa) {
    const cartao = $('#midia'), canvas = document.createElement('canvas');
    canvas.width = canvas.height = 12;
    try {
      const ctx = canvas.getContext('2d', { willReadFrequently: true });
      ctx.drawImage(capa, 0, 0, 12, 12);
      const dados = ctx.getImageData(0, 0, 12, 12).data, amostras = [];
      for (let i = 0; i < dados.length; i += 4) {
        const r = dados[i], g = dados[i + 1], b = dados[i + 2];
        const brilho = (r + g + b) / 3, saturacao = Math.max(r, g, b) - Math.min(r, g, b);
        if (dados[i + 3] > 80 && brilho > 24 && brilho < 232) amostras.push({ r, g, b, peso: saturacao + 8 });
      }
      if (!amostras.length) return;
      amostras.sort((a, b) => b.peso - a.peso);
      const principal = amostras[0], secundarias = amostras.slice(1, 18);
      const media = campo => Math.round(secundarias.reduce((s, c) => s + c[campo], 0) / Math.max(1, secundarias.length));
      cartao.style.setProperty('--midia-cor-a', `rgba(${principal.r}, ${principal.g}, ${principal.b}, .27)`);
      cartao.style.setProperty('--midia-cor-b', `rgba(${media('r')}, ${media('g')}, ${media('b')}, .16)`);
      $('#midia-letra-modal').style.setProperty('--midia-cor-a', `rgba(${principal.r}, ${principal.g}, ${principal.b}, .27)`);
      $('#midia-letra-modal').style.setProperty('--midia-cor-b', `rgba(${media('r')}, ${media('g')}, ${media('b')}, .16)`);
    } catch (_) {
      cartao.style.removeProperty('--midia-cor-a');
      cartao.style.removeProperty('--midia-cor-b');
      $('#midia-letra-modal').style.removeProperty('--midia-cor-a');
      $('#midia-letra-modal').style.removeProperty('--midia-cor-b');
    }
  }
  function aoMidia(texto) {
    const anterior = midiaAtual;
    midiaAtual = texto ? JSON.parse(texto) : null;
    const identidade = midiaAtual ? `${midiaAtual.app}|${midiaAtual.titulo}|${midiaAtual.artista}` : '';
    const faixaMudou = identidade !== identidadeMidia;
    const agora = performance.now();
    if (faixaMudou) {
      identidadeMidia = identidade;
      seekFalhou = false;
      seekPendente = false;
      seekPedidoAtual = '';
      arrastandoSeek = false;
    }
    const posicaoAnterior = anterior ? Number(anterior.posicao) : NaN;
    const posicaoNova = midiaAtual ? Number(midiaAtual.posicao) : NaN;
    const posicaoMudou = Number.isFinite(posicaoNova)
      && (!Number.isFinite(posicaoAnterior) || Math.abs(posicaoNova - posicaoAnterior) >= .5);
    const tocavaAntes = !!(anterior && anterior.tocando);
    const tocaAgora = !!(midiaAtual && midiaAtual.tocando);
    const estadoMudou = !!anterior && tocavaAntes !== tocaAgora;
    // Letras, volume e capa podem chegar em ciclos diferentes; não reinicie o relógio por metadados.
    if (faixaMudou || !anterior || estadoMudou || posicaoMudou) midiaAtualizadaEm = agora;
    ultimoIndiceLetra = -2;
    atualizarBalaoMidia(midiaAtual);     // depois de ancorar o relógio, senão a linha sai da posição velha
    pintarMidia();
  }
  /* ----- painel da música (vista 'musica'): capa, tempo, controles e letra ao lado ----- */
  let letraMusicaId = '', letraMusicaIdx = -2, musSeekArrastando = false;
  const elemento = (tag, cls, texto) => { const n = document.createElement(tag); if (cls) n.className = cls; if (texto != null) n.textContent = texto; return n; };
  function pintarMusica() {
    const m = midiaAtual;
    if (!m || !$('#mus')) return;
    $('#mus-titulo').textContent = m.titulo || 'Sem título';
    $('#mus-artista').textContent = m.artista || m.album || '';
    const capa = $('#mus-capa');
    capa.hidden = !m.capa;
    if (m.capa && capa.getAttribute('src') !== m.capa) capa.src = m.capa;
    $('#mus-play').classList.toggle('tocando', !!m.tocando);
    const vol = $('#mus-volume');
    vol.disabled = m.volume == null;
    if (document.activeElement !== vol && m.volume != null) vol.value = String(Math.round(m.volume * 100));
    const cc = $('#mus-cc');
    cc.classList.toggle('ligada', !!m.letras_online);
    cc.setAttribute('aria-pressed', String(!!m.letras_online));
    cc.title = m.letras_online ? 'Letras com tempo (LRCLIB) ligadas' : 'Ligar letras com tempo (LRCLIB)';
    $('#mus').classList.toggle('com-letra', musicaLetraAberta);
    const dur = Number(m.duracao) || 0, pos = Math.min(dur || Infinity, posicaoMidiaAgora(m));
    $('#mus-pos').textContent = formatarTempoMidia(pos);
    $('#mus-resta').textContent = dur ? '-' + formatarTempoMidia(Math.max(0, dur - pos)) : '';
    const seek = $('#mus-seek');
    seek.disabled = !m.seekavel || !dur;
    if (!musSeekArrastando) seek.value = dur ? String(Math.round(pos / dur * 1000)) : '0';
    seek.style.setProperty('--mus-p', `${Number(seek.value) / 10}%`);
    if (!musicaLetraAberta) return;
    const linhas = Array.isArray(m.letras) ? m.letras : [], idx = indiceLetra(m);
    const id = `${m.titulo}|${m.artista}|${linhas.length}`, lista = $('#mus-letra-lista');
    $('#mus-fonte').textContent = m.letras_fonte === 'lrclib' ? 'LRCLIB · com tempo por linha'
      : m.letras_fonte === 'spotify' ? 'Letra do Spotify' : '';
    if (id !== letraMusicaId) {
      letraMusicaId = id; letraMusicaIdx = -2; lista.replaceChildren();
      if (!linhas.length) lista.append(elemento('p', 'mus-vazio', textoSemLetra(m)));
      linhas.forEach(t => lista.append(elemento('p', '', String(t))));
    }
    if (!linhas.length || idx === letraMusicaIdx) return;
    letraMusicaIdx = idx;
    [...lista.children].forEach((p, i) => p.classList.toggle('atual', i === idx));
    const atual = lista.children[idx];
    if (atual) atual.scrollIntoView({ block: 'center', behavior: 'smooth' });
  }
  $('#mus-volume').addEventListener('change', e => {
    if (ponte) ponte.midia_volume('Spotify', Number(e.target.value) / 100, `mus-${Date.now()}`);
    e.target.blur();
  });
  $('#mus-seek').addEventListener('input', () => { musSeekArrastando = true; });
  $('#mus-seek').addEventListener('change', e => {
    musSeekArrastando = false;
    const m = midiaAtual;
    if (!m || !m.seekavel || !ponte) return;
    ponte.midia_buscar(Number(e.target.value) / 1000 * (Number(m.duracao) || 0), 'mus-' + Date.now());
  });
  $$('#mus [data-midia]').forEach(b => b.addEventListener('click', () => {
    // resposta imediata: o relógio para (ou volta) já, sem esperar a próxima leitura do Windows
    if (midiaAtual && b.dataset.midia === 'tocar_pausar') {
      midiaAtual.posicao = posicaoMidiaAgora(midiaAtual);
      midiaAtual.tocando = !midiaAtual.tocando;
      const agoraClique = performance.now();
      midiaAtualizadaEm = agoraClique;
      pintarMidia();
    }
    if (ponte) ponte.midia_comando(b.dataset.midia);
  }));
  $('#mus-cc').addEventListener('click', () => { if (ponte && midiaAtual) ponte.acao('letras_online', !midiaAtual.letras_online); });
  $('#mus-exp').addEventListener('click', () => {
    musicaLetraAberta = !musicaLetraAberta;
    $('#mus-exp').setAttribute('aria-pressed', String(musicaLetraAberta));
    letraMusicaId = '';
    if (aberta) moverPara(tamanhoAtual());
    pintarMusica();
  });
  setInterval(() => { if (vista === 'musica') pintarMusica(); }, 200);

  function pintarMidia() {
    const cartao = $('#midia');
    const m = midiaAtual;
    const visivel = !!m && estado.ilha_midia !== false;
    cartao.hidden = !visivel;
    $('#trilho').classList.toggle('tem-midia', visivel);
    if (!m) {
      cartao.style.removeProperty('--midia-cor-a');
      cartao.style.removeProperty('--midia-cor-b');
      $('#midia-letra-modal').hidden = true;
      $('#midia-letra-preview').hidden = true;
      $('#midia-volume-wrap').hidden = true;
      return;
    }
    $('#midia-titulo').textContent = m.titulo || 'Sem título';
    $('#midia-artista').textContent = m.artista || m.album || '';
    $('#midia-app').textContent = m.app || 'Música';
    $('#midia-app').disabled = true;
    $('#midia-app').title = 'Spotify';
    atualizarLetras(m);
    atualizarVolume(m);
    const capa = $('#midia-capa');
    capa.hidden = !m.capa;
    if (m.capa && capa.getAttribute('src') !== m.capa) {
      capa.onload = () => aplicarPaletaCapa(capa);
      capa.src = m.capa;
    } else if (!m.capa) {
      cartao.style.removeProperty('--midia-cor-a');
      cartao.style.removeProperty('--midia-cor-b');
      $('#midia-letra-modal').style.removeProperty('--midia-cor-a');
      $('#midia-letra-modal').style.removeProperty('--midia-cor-b');
    }
    $('#midia-play').classList.toggle('tocando', !!m.tocando);
    pintarProgressoMidia();
    pintarMusica();
  }
  $('#midia').querySelectorAll('[data-midia]').forEach(botao => botao.addEventListener('click', () => {
    if (ponte) ponte.midia_comando(botao.dataset.midia);
  }));
  $('#midia-letra-online').addEventListener('click', () => {
    if (ponte && midiaAtual) ponte.acao('letras_online', !midiaAtual.letras_online);
  });
  $('#midia-volume').addEventListener('pointerdown', () => { volumeArrastando = true; });
  $('#midia-volume').addEventListener('input', e => { $('#midia-volume-status').textContent = `${e.target.value}%`; });
  $('#midia-volume').addEventListener('change', e => {
    volumeArrastando = false;
    if (ponte && midiaAtual) {
      volumePedidoAtual = String(Date.now());
      ponte.midia_volume(midiaAtual.app, Number(e.target.value) / 100, volumePedidoAtual);
    }
  });
  $('#midia-letra-abrir').addEventListener('click', () => {
    $('#midia-letra-modal').hidden = false;
    const atual = $('#midia-letra-lista').querySelector('.atual');
    if (atual) atual.scrollIntoView({ block: 'center' });
  });
  $('#midia-letra-fechar').addEventListener('click', () => { $('#midia-letra-modal').hidden = true; });
  document.addEventListener('keydown', e => {
    if (e.key === 'Escape' && !$('#midia-letra-modal').hidden) $('#midia-letra-modal').hidden = true;
  });

  mostrarFluxo('persona');
  // porta de entrada para a janela do Hub (e outros): abrir uma vista por fora da página
  window.nucleoIlha = { abertura, abrirVista(nome) { abrir(true); if (nome && nome !== 'hub') mostrarVista(nome); } };
  if (window.nucleoHub) window.nucleoHub.iniciar({
    vista: () => vista, ponte: () => ponte, abrir,
    mostrarVista, compacta: estiloCompacta,
    // o Hub troca o estilo na hora: não depende do eco do Python (que chega depois e não muda nada)
    definirEstilo(valor) { estado = { ...estado, ilha_estilo: valor }; aplicarAparencia(); ajustarVistaAoEstilo(true); },
  });
  if (window.nucleoCompacta) window.nucleoCompacta.iniciar({
    vista: () => vista, mostrarVista, abrir, compacta: estiloCompacta, ponte: () => ponte,
    midia: () => midiaAtual, posicaoMidia: posicaoMidiaAgora, indiceLetra, textoSemLetra,
    bipe: () => bipe(880, 160, .05),
    // a aba mudou (ex.: chat): a ilha pode precisar de outro tamanho e o indicador do Núcleo de outro lugar
    abaMudou(nome) {
      if (aberta) moverPara(tamanhoAtual());
      levarJorge(aberta && chatAberto());
      const quadro = $(`.cp-painel[data-aba="${nome}"] iframe`);
      if (quadro && !quadro.hidden) carregarQuadro(quadro);   // iframes sob demanda (grade, fluxos)
      if (nome === 'cerebro') cerebro.pedir();                // o mapa da memória atualiza ao abrir
      setTimeout(redimensionarCanvases, 60);
    },
  });
  // o pet e o Jorge saíram da ilha: aparecem animados nos cartões do Início, no lugar dos ícones
  function montarPersonasNoInicio() {
    const pet = $('#mascote'), jorge = $('#jorge-slot-ilha');
    const cartaoPet = document.querySelector('.c-bryan .atalho-icone');
    const cartaoJorge = document.querySelector('.c-jorge .atalho-icone');
    if (pet && cartaoPet) cartaoPet.replaceChildren(pet);
    if (jorge && cartaoJorge) cartaoJorge.replaceChildren(jorge);
  }
  montarPersonasNoInicio();
  window.nucleoDebug = { abrir, mostrarVista, pontePronta: () => !!ponte,
    falar, niveis: aoReceberNiveis, audio: aoEstadoAudio, modelos: aoModelos, agendar: agendarRecolher,
    controles: atualizarControles, marcar: () => $("#estudio").dispatchEvent(new MouseEvent("click")),
    repouso: { ativo: () => emRepouso, fila: () => filaBalao.length, entrar: entrarRepouso, sair: sairRepouso },
    cerebro, jorgeIlha };   // testes e capturas
})();
