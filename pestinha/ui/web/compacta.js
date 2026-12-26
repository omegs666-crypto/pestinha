/* Ilha compacta: uma faixa de ícones e uma função por aba (Música, Busca, IA, Calendário, Notas,
   Prateleira, Wallpapers, Clipboard, Controles, Tempo de tela e Tarefas).
   Funcionalidades inspiradas no PixelPerch (MIT © 2026 Rover1218); código próprio do Pestinha.
   Carregado antes do ilha.js: o ilha.js entrega os ganchos (iniciar) e o objeto `compacta` do canal (conectar). */
(function () {
  'use strict';

  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => Array.from(r.querySelectorAll(s));
  const el = (tag, cls, texto) => {
    const n = document.createElement(tag);
    if (cls) n.className = cls;
    if (texto != null) n.textContent = texto;
    return n;
  };
  const pad = n => String(n).padStart(2, '0');
  const isoDia = d => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
  const tempo = s => {
    const t = Math.max(0, Math.floor(Number(s) || 0));
    return `${Math.floor(t / 60)}:${pad(t % 60)}`;
  };
  const duracaoHumana = s => {
    const m = Math.round((Number(s) || 0) / 60);
    return m >= 60 ? `${Math.floor(m / 60)} h ${pad(m % 60)} min` : `${m} min`;
  };
  const MESES = ['Janeiro', 'Fevereiro', 'Março', 'Abril', 'Maio', 'Junho', 'Julho', 'Agosto', 'Setembro',
    'Outubro', 'Novembro', 'Dezembro'];
  const DIAS = ['Domingo', 'Segunda', 'Terça', 'Quarta', 'Quinta', 'Sexta', 'Sábado'];

  let G = null;          // ganchos do ilha.js
  let C = null;          // objeto `compacta` do QWebChannel
  let aba = 'musica';
  let buscaPendente = false;
  let ondaLoop = false;  // quadro da onda da música ativo
  let notificacoesAtivas = false;
  let promptMascotes = null;
  let promptFrame = 0;
  const ativos = () => G && G.vista() === 'compacto';

  /* ======================= abas ======================= */
  function mostrarAba(nome) {
    aba = nome;
    $$('.cp-abas button[data-aba]').forEach(b => b.classList.toggle('ativo', b.dataset.aba === nome));
    $$('.cp-painel').forEach(p => { p.hidden = p.dataset.aba !== nome; });
    const entrar = { busca: () => { $('#cp-busca').focus(); buscar(); }, calendario: pintarCalendario,
      notas: carregarNotas, prateleira: pedirPrateleira, wallpapers: () => pedirWallpapers(secaoWall, 1),
      clipboard: pedirClipboard, controles: pedirControles, tempo: pedirTempo, tarefas: pedirTarefas,
      ia: pintarIAs, musica: () => { pintarMusica(); ligarOnda(); }, ferramentas: () => {},
      chat: () => {
        const p = G && G.ponte();
        if (p && p.listar_modelos) p.listar_modelos();
        carregarResumoChat();
        const e = $('#entrada'); if (e) e.focus();
      } };
    entrar.notificacoes = pedirNotificacoes;
    if (entrar[nome]) entrar[nome]();
    if (G && G.abaMudou) G.abaMudou(nome);
    controlarMascotesPrompt();
  }
  $$('.cp-abas button[data-aba]').forEach(b => b.addEventListener('click', () => mostrarAba(b.dataset.aba)));
  $$('.cp-abas button[data-vista-classica]').forEach(b => b.addEventListener('click', () => G && G.mostrarVista(b.dataset.vistaClassica)));
  $$('[data-chat-aba]').forEach(b => b.addEventListener('click', () => mostrarAba(b.dataset.chatAba)));
  $('.cp-abas').addEventListener('wheel', e => { e.currentTarget.scrollLeft += e.deltaY; }, { passive: true });

  /* ======================= atalhos com mascotes ======================= */
  const CORES_PROMPT = ['#fcf8f2', '#8ee6d0', '#ffb777', '#9ed9ff'];
  function montarMascotesPrompt() {
    if (promptMascotes || !window.criarFantasma) return;
    promptMascotes = $$('#chat-sugestoes canvas').map((canvas, i) => {
      canvas.width = 64; canvas.height = 64;
      const ctx = canvas.getContext('2d');
      let lookX = 0, lookY = 0;
      canvas.parentElement.addEventListener('pointermove', ev => {
        const r = canvas.getBoundingClientRect();
        lookX = Math.max(-1, Math.min(1, (ev.clientX - r.left - r.width / 2) / (r.width / 2)));
        lookY = Math.max(-1, Math.min(1, (ev.clientY - r.top - r.height / 2) / (r.height / 2)));
      });
      canvas.parentElement.addEventListener('pointerleave', () => { lookX = 0; lookY = 0; });
      return { canvas, ctx, fantasma: window.criarFantasma(), cor: CORES_PROMPT[i % CORES_PROMPT.length],
        olhar: () => ({ lookX, lookY }) };
    });
  }
  function desenharMascotesPrompt(now) {
    promptFrame = 0;
    if (aba !== 'chat' || !G || !ativos() || document.visibilityState !== 'visible') return;
    montarMascotesPrompt();
    if (!promptMascotes) return;
    promptMascotes.forEach(({ canvas, ctx, fantasma, cor, olhar }, i) => {
      if (!ctx) return;
      const look = olhar();
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      fantasma.desenhar(ctx, now, { w: canvas.width, h: canvas.height, estado: 'idle', sono: 0,
        lookX: look.lookX || Math.sin(now / 1300 + i) * .35,
        lookY: look.lookY || Math.sin(now / 1800 + i) * .18, cor });
    });
    promptFrame = requestAnimationFrame(desenharMascotesPrompt);
  }
  function controlarMascotesPrompt() {
    const ativo = aba === 'chat' && ativos() && document.visibilityState === 'visible';
    if (ativo) {
      montarMascotesPrompt();
      if (!promptFrame) promptFrame = requestAnimationFrame(desenharMascotesPrompt);
    } else if (promptFrame) {
      cancelAnimationFrame(promptFrame);
      promptFrame = 0;
    }
  }
  document.addEventListener('visibilitychange', controlarMascotesPrompt);

  /* ======================= cartões rápidos do chat ======================= */
  function mostrarClipboardChat() {
    const lista = $('#chat-clipboard-lista');
    if (!lista) return;
    lista.replaceChildren();
    if (!clipDados.ligado) {
      lista.append(el('span', 'chat-card-vazio', 'Histórico desligado. Ative para guardar textos copiados.'));
      return;
    }
    const vistos = new Set();
    const itens = (clipDados.itens || []).filter(item => {
      const texto = String(item.texto || '').replace(/\s+/g, ' ').trim();
      if (!texto || vistos.has(texto)) return false;
      vistos.add(texto);
      return true;
    }).slice(0, 2);
    if (!itens.length) {
      lista.append(el('span', 'chat-card-vazio', 'Copie algo para ver aqui.'));
      return;
    }
    itens.forEach(item => {
      const texto = String(item.texto || '').replace(/\s+/g, ' ').trim();
      const resumo = texto.length > 32 ? `${texto.slice(0, 22)}…${texto.slice(-8)}` : texto;
      const b = el('button', 'chat-clip-item', resumo);
      b.type = 'button';
      b.title = 'Copiar novamente';
      b.addEventListener('click', () => C && C.copiar_do_clipboard(item.id));
      lista.append(b);
    });
  }
  function mostrarNotasChat(texto) {
    const resumo = $('#chat-notas-resumo');
    if (!resumo) return;
    resumo.replaceChildren();
    const linhas = String(texto || '').split(/\r?\n/).map(s => s.trim()).filter(Boolean).slice(0, 3);
    if (!linhas.length) {
      resumo.append(el('span', 'chat-card-vazio', 'Suas notas salvas aparecem aqui.'));
      return;
    }
    linhas.forEach(linha => resumo.append(el('p', '', linha.slice(0, 76))));
  }
  function carregarResumoChat() {
    if (C) {
      C.listar_clipboard(t => {
        clipDados = JSON.parse(t || '{"ligado":false,"itens":[]}');
        pintarClipboard();
        mostrarClipboardChat();
      });
      C.ler_notas(mostrarNotasChat);
    } else {
      mostrarClipboardChat();
      mostrarNotasChat('');
    }
  }

  /* ======================= música (somente Spotify) ======================= */
  const onda = $('#cp-onda');
  let ondaFase = 0;
  function pintarMusica() {
    if (!G) return;
    const m = G.midia();
    const vazio = !m;
    $('#cp-musica-vazia').hidden = !vazio;
    $('#cp-musica-cheia').hidden = vazio;
    if (vazio) return;
    $('#cp-m-titulo').textContent = m.titulo || 'Sem título';
    $('#cp-m-artista').textContent = m.artista || m.album || '';
    const capa = $('#cp-m-capa');
    capa.hidden = !m.capa;
    if (m.capa && capa.getAttribute('src') !== m.capa) capa.src = m.capa;
    $('#cp-m-play').classList.toggle('tocando', !!m.tocando);
    const vol = $('#cp-m-volume');
    vol.disabled = m.volume == null;
    if (document.activeElement !== vol && m.volume != null) vol.value = String(Math.round(m.volume * 100));
    const i = G.indiceLetra(m), linhas = Array.isArray(m.letras) ? m.letras : [];
    $('#cp-letra-atual').textContent = linhas.length ? (linhas[i] || '♪') : G.textoSemLetra(m);
    $('#cp-letra-prox').textContent = linhas.length ? String(linhas[i + 1] || '') : '';
    $('#cp-m-online').classList.toggle('ligada', !!m.letras_online);
  }
  function desenharOnda() {
    if (!G || !ativos() || aba !== 'musica') return;
    const m = G.midia();
    if (!m) return;
    const w = onda.clientWidth, h = onda.clientHeight, dpr = window.devicePixelRatio || 1;
    if (!w || !h) return;
    if (onda.width !== Math.round(w * dpr)) { onda.width = Math.round(w * dpr); onda.height = Math.round(h * dpr); }
    const ctx = onda.getContext('2d');
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, w, h);
    const dur = Number(m.duracao) || 0, pos = G.posicaoMidia(m);
    const frac = dur > 0 ? Math.min(1, pos / dur) : 0, x = 6 + frac * (w - 12), meio = h / 2;
    if (m.tocando) ondaFase += .18;
    ctx.lineWidth = 2.4; ctx.lineCap = 'round';
    ctx.strokeStyle = getComputedStyle(document.body).getPropertyValue('--cp-acento').trim() || '#f6a26b';
    ctx.beginPath();
    for (let px = 6; px <= x; px += 2) ctx.lineTo(px, meio + Math.sin(px / 5 - ondaFase) * (m.tocando ? 3.2 : 1.2));
    ctx.stroke();
    ctx.strokeStyle = 'rgba(255,255,255,.22)';
    ctx.beginPath(); ctx.moveTo(x, meio); ctx.lineTo(w - 6, meio); ctx.stroke();
    ctx.fillStyle = '#f4f5f8';
    ctx.beginPath(); ctx.roundRect(x - 2, meio - 8, 4, 16, 2); ctx.fill();
    $('#cp-m-pos').textContent = tempo(pos);
    $('#cp-m-resta').textContent = dur ? `-${tempo(dur - pos)}` : '';
  }
  onda.addEventListener('click', e => {
    const m = G && G.midia();
    if (!m || !m.seekavel || !G.ponte()) return;
    const r = onda.getBoundingClientRect();
    const frac = Math.min(1, Math.max(0, (e.clientX - r.left - 6) / (r.width - 12)));
    G.ponte().midia_buscar(frac * Number(m.duracao || 0), `cp-${Date.now()}`);
  });
  $('#cp-abrir-spotify').addEventListener('click', () => G && G.ponte() && G.ponte().abrir_spotify());
  $$('#cp-musica-cheia [data-midia]').forEach(b => b.addEventListener('click', () => G && G.ponte() && G.ponte().midia_comando(b.dataset.midia)));
  $('#cp-m-volume').addEventListener('change', e => {
    if (G && G.ponte()) G.ponte().midia_volume('Spotify', Number(e.target.value) / 100, `cp-${Date.now()}`);
  });
  $('#cp-m-online').addEventListener('click', () => {
    const m = G && G.midia();
    if (m && G.ponte()) G.ponte().acao('letras_online', !m.letras_online);
  });
  // a onda só redesenha enquanto a aba Música está visível (antes rodava a cada quadro, sempre)
  function loopOnda() {
    if (!ondaLoop) return;
    if (!(ativos() && aba === 'musica')) { ondaLoop = false; return; }
    desenharOnda();
    requestAnimationFrame(loopOnda);
  }
  function ligarOnda() { if (!ondaLoop && ativos() && aba === 'musica') { ondaLoop = true; requestAnimationFrame(loopOnda); } }
  setInterval(() => { if (ativos() && aba === 'musica') { pintarMusica(); ligarOnda(); } }, 250);

  /* ======================= busca ======================= */
  let resultados = [], selecionado = 0, buscaTimer = 0;
  function buscar() {
    if (!C) return;
    C.buscar($('#cp-busca').value, texto => {
      resultados = JSON.parse(texto || '[]');
      selecionado = 0;
      pintarBusca();
    });
  }
  function pintarBusca() {
    const lista = $('#cp-busca-lista'), vazio = !$('#cp-busca').value.trim();
    $('#cp-busca-rotulo').textContent = vazio ? 'Recentes' : 'Resultados';
    $('#cp-busca-limpar').hidden = !vazio || !resultados.length;
    lista.replaceChildren();
    if (!resultados.length) lista.append(el('li', 'cp-vazio', vazio ? 'O que você abrir por aqui aparece nesta lista.' : 'Nada encontrado.'));
    resultados.forEach((r, i) => {
      const li = el('li', i === selecionado ? 'sel' : '');
      li.append(el('i', `cp-ico-${r.tipo}`), el('span', '', r.nome));
      const fora = el('button', 'cp-x', '×');
      fora.title = vazio ? 'Tirar dos recentes' : 'Mostrar na pasta';
      fora.hidden = !vazio;
      fora.addEventListener('click', ev => { ev.stopPropagation(); C.esquecer_resultado(r.id); buscar(); });
      li.append(fora);
      li.addEventListener('click', ev => abrirResultado(r, ev.ctrlKey));
      lista.append(li);
    });
  }
  function abrirResultado(r, pasta) {
    if (!r || !C) return;
    C.abrir_resultado(r.id, !!pasta);
    if (G) G.abrir(false);
  }
  $('#cp-busca').addEventListener('input', () => { clearTimeout(buscaTimer); buscaTimer = setTimeout(buscar, 140); });
  $('#cp-busca').addEventListener('keydown', e => {
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
      selecionado = Math.max(0, Math.min(resultados.length - 1, selecionado + (e.key === 'ArrowDown' ? 1 : -1)));
      pintarBusca(); e.preventDefault();
    } else if (e.key === 'Enter') abrirResultado(resultados[selecionado], e.ctrlKey);
    else if (e.key === 'Escape' && G) G.abrir(false);
  });
  $('#cp-busca-limpar').addEventListener('click', () => { if (C) { C.esquecer_resultado(''); buscar(); } });

  /* ======================= IA ======================= */
  let iasPintadas = false;
  function pintarIAs() {
    if (iasPintadas || !C) return;
    C.listar_ias(texto => {
      const grade = $('#cp-ia-grade');
      grade.replaceChildren();
      JSON.parse(texto || '[]').forEach(ia => {
        const b = el('button', 'cp-ia');
        b.type = 'button';
        b.title = `Abrir ${ia.nome} no navegador`;
        const ico = el('span', 'cp-ia-logo');
        if (ia.svg) ico.innerHTML = ia.svg;      // arquivos locais do próprio app (marcas/)
        else if (ia.logo) { const img = el('img'); img.src = ia.logo; img.alt = ''; ico.append(img); }
        else ico.textContent = ia.nome.slice(0, 1);
        b.append(ico, el('small', '', ia.nome));
        b.addEventListener('click', () => C.abrir_ia(ia.id));
        grade.append(b);
      });
      iasPintadas = true;
    });
  }

  /* ======================= calendário e lembretes ======================= */
  let mesVisto = new Date(); mesVisto.setDate(1);
  let diaEscolhido = isoDia(new Date());
  let lembretes = [];
  function pintarCalendario() {
    const hoje = new Date();
    const escolhido = new Date(`${diaEscolhido}T12:00`);
    $('#cp-cal-dia').textContent = escolhido.getDate();
    $('#cp-cal-semana').textContent = DIAS[escolhido.getDay()];
    const inicioAno = new Date(escolhido.getFullYear(), 0, 1);
    const semana = Math.ceil(((escolhido - inicioAno) / 864e5 + inicioAno.getDay() + 1) / 7);
    $('#cp-cal-sub').textContent = `${isoDia(hoje) === diaEscolhido ? 'Hoje' : escolhido.toLocaleDateString('pt-BR')} · S${semana}`;
    $('#cp-cal-mes').textContent = `${MESES[mesVisto.getMonth()]} ${mesVisto.getFullYear()}`;
    const grade = $('#cp-cal-grade');
    grade.replaceChildren(...['D', 'S', 'T', 'Q', 'Q', 'S', 'S'].map(d => el('b', '', d)));
    const comLembrete = new Set(lembretes.map(l => String(l.quando).slice(0, 10)));
    const primeiro = new Date(mesVisto); primeiro.setDate(1 - mesVisto.getDay());
    for (let n = 0; n < 42; n++) {
      const d = new Date(primeiro); d.setDate(primeiro.getDate() + n);
      const iso = isoDia(d), b = el('button', '', d.getDate());
      b.type = 'button';
      b.classList.toggle('fora', d.getMonth() !== mesVisto.getMonth());
      b.classList.toggle('hoje', iso === isoDia(hoje));
      b.classList.toggle('sel', iso === diaEscolhido);
      b.classList.toggle('ponto', comLembrete.has(iso));
      b.addEventListener('click', () => { diaEscolhido = iso; pintarCalendario(); });
      grade.append(b);
    }
    const lista = $('#cp-lembretes');
    lista.replaceChildren();
    const doDia = lembretes.filter(l => String(l.quando).slice(0, 10) === diaEscolhido);
    if (!doDia.length) lista.append(el('li', 'cp-vazio', 'Sem lembretes neste dia.'));
    doDia.forEach(l => {
      const li = el('li', l.avisado ? 'feito' : '');
      li.append(el('time', '', String(l.quando).slice(11, 16)), el('span', '', l.texto));
      const x = el('button', 'cp-x', '×');
      x.title = 'Apagar lembrete';
      x.addEventListener('click', () => C && C.remover_lembrete(l.id));
      li.append(x);
      lista.append(li);
    });
  }
  function carregarLembretes() {
    if (C) C.listar_lembretes(t => { lembretes = JSON.parse(t || '[]'); if (aba === 'calendario') pintarCalendario(); });
  }
  $('#cp-cal-ant').addEventListener('click', () => { mesVisto.setMonth(mesVisto.getMonth() - 1); pintarCalendario(); });
  $('#cp-cal-prox').addEventListener('click', () => { mesVisto.setMonth(mesVisto.getMonth() + 1); pintarCalendario(); });
  let entendeTimer = 0;
  $('#cp-lembrete').addEventListener('input', e => {
    clearTimeout(entendeTimer);
    entendeTimer = setTimeout(() => {
      if (!C || !e.target.value.trim()) { $('#cp-lembrete-dica').textContent = 'ex.: ligar pra mãe 18h · dentista amanhã 9:30'; return; }
      C.entender_lembrete(e.target.value, diaEscolhido, t => {
        const r = t ? JSON.parse(t) : null;
        $('#cp-lembrete-dica').textContent = r
          ? `${r.texto} — ${new Date(r.quando).toLocaleString('pt-BR', { weekday: 'short', day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit' })}`
          : 'Diga quando: 18h, amanhã 9:30, sexta 10h, em 5 min…';
      });
    }, 120);
  });
  $('#cp-lembrete').addEventListener('keydown', e => {
    if (e.key !== 'Enter' || !C || !e.target.value.trim()) return;
    C.adicionar_lembrete(e.target.value, diaEscolhido, t => {
      if (!t) return;
      const item = JSON.parse(t);
      diaEscolhido = String(item.quando).slice(0, 10);
      e.target.value = '';
      $('#cp-lembrete-dica').textContent = 'Anotado. A ilha avisa na hora.';
    });
  });

  /* ======================= notas ======================= */
  let notasTimer = 0, notasCarregadas = false;
  function carregarNotas() {
    if (notasCarregadas || !C) return;
    C.ler_notas(t => { $('#cp-notas').value = t || ''; notasCarregadas = true; $('#cp-notas').focus(); });
  }
  $('#cp-notas').addEventListener('input', e => {
    clearTimeout(notasTimer);
    $('#cp-notas-estado').textContent = 'Editando…';
    notasTimer = setTimeout(() => { if (C) C.salvar_notas(e.target.value); $('#cp-notas-estado').textContent = 'Salvo'; }, 600);
  });

  /* ======================= tradutor ======================= */
  const TRAD_IDIOMAS = [['en', 'Inglês'], ['pt', 'Português'], ['es', 'Espanhol'], ['fr', 'Francês'],
    ['de', 'Alemão'], ['it', 'Italiano'], ['ja', 'Japonês'], ['ko', 'Coreano'], ['zh', 'Chinês']];
  let tradDestino = 'en', tradOcupado = false;
  const tradBotao = $('#trad-destino-botao'), tradLista = $('#trad-destino-lista');
  tradLista.replaceChildren(...TRAD_IDIOMAS.map(([valor, nome]) => {
    const li = el('li', valor === tradDestino ? 'atual' : '', nome);
    li.setAttribute('role', 'option');
    li.dataset.valor = valor;
    return li;
  }));
  tradBotao.addEventListener('click', e => {
    e.stopPropagation();
    tradLista.hidden = !tradLista.hidden;
    tradBotao.setAttribute('aria-expanded', String(!tradLista.hidden));
  });
  tradLista.addEventListener('click', e => {
    const li = e.target.closest('li');
    if (!li) return;
    tradDestino = li.dataset.valor;
    tradBotao.textContent = li.textContent;
    tradBotao.setAttribute('aria-expanded', 'false');
    tradLista.hidden = true;
    $$('#trad-destino-lista li').forEach(l => l.classList.toggle('atual', l === li));
  });
  document.addEventListener('click', e => {
    if (!$('#trad-escolha').contains(e.target)) { tradLista.hidden = true; tradBotao.setAttribute('aria-expanded', 'false'); }
  });
  function traduzirAgora() {
    const texto = $('#trad-origem').value.trim();
    if (!texto || tradOcupado || !C) return;
    tradOcupado = true;
    $('#trad-estado').textContent = 'Traduzindo…';
    C.traduzir_aba(texto, tradDestino);
  }
  $('#trad-bt').addEventListener('click', traduzirAgora);
  $('#trad-origem').addEventListener('keydown', e => {
    if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); traduzirAgora(); }
  });
  function tradutorResposta(json) {
    tradOcupado = false;
    let texto = '';
    try { texto = (JSON.parse(json || '{}').texto || '').trim(); } catch (e) { texto = ''; }
    const saida = $('#trad-saida');
    saida.replaceChildren();
    if (texto) {
      saida.textContent = texto;
      $('#trad-estado').textContent = '';
      $('#trad-copiar').hidden = false;
    } else {
      saida.append(el('span', 'cp-dica', 'A tradução aparece aqui.'));
      $('#trad-estado').textContent = 'Não veio tradução dessa vez.';
    }
  }
  $('#trad-copiar').addEventListener('click', () => {
    const texto = $('#trad-saida').textContent;
    if (navigator.clipboard && texto) navigator.clipboard.writeText(texto);
  });

  /* ======================= prateleira ======================= */
  function pedirPrateleira() { if (C) C.listar_prateleira(pintarPrateleira); }
  function pintarPrateleira(texto) {
    const dados = JSON.parse(texto || '{"itens":[]}');
    $$('#cp-prat-modo button').forEach(b => b.classList.toggle('ativo', (b.dataset.mover === '1') === !!dados.mover));
    const lista = $('#cp-prat-lista');
    lista.replaceChildren();
    if (!dados.itens.length) lista.append(el('li', 'cp-vazio', 'Solte fotos e arquivos em cima da ilha para guardar aqui.'));
    dados.itens.forEach(item => {
      const li = el('li', 'cp-prat-item');
      const miniatura = el('span', 'cp-prat-mini');
      if (item.url) { const img = el('img'); img.src = item.url; img.alt = ''; img.loading = 'lazy'; miniatura.append(img); }
      else miniatura.textContent = item.pasta ? '📁' : '📄';
      li.title = 'Arraste para uma pasta ou app · clique para abrir';
      li.append(miniatura, el('span', 'cp-prat-nome', item.nome));
      const pasta = el('button', 'cp-x', '↗'); pasta.title = 'Mostrar na pasta';
      pasta.addEventListener('click', ev => { ev.stopPropagation(); C.abrir_da_prateleira(item.id, true); });
      const x = el('button', 'cp-x', '×'); x.title = 'Tirar da prateleira';
      x.addEventListener('click', ev => { ev.stopPropagation(); C.remover_da_prateleira(item.id); });
      li.append(pasta, x);
      let inicio = null;
      li.addEventListener('pointerdown', ev => { if (!ev.target.closest('button')) inicio = { x: ev.clientX, y: ev.clientY }; });
      li.addEventListener('pointermove', ev => {
        if (inicio && Math.hypot(ev.clientX - inicio.x, ev.clientY - inicio.y) > 6) { inicio = null; C.arrastar_da_prateleira(item.id); }
      });
      li.addEventListener('pointerup', ev => { if (inicio && !ev.target.closest('button')) C.abrir_da_prateleira(item.id, false); inicio = null; });
      lista.append(li);
    });
  }
  $$('#cp-prat-modo button').forEach(b => b.addEventListener('click', () => {
    if (!C) return;
    C.prateleira_modo_mover(b.dataset.mover === '1');
    $$('#cp-prat-modo button').forEach(o => o.classList.toggle('ativo', o === b));
  }));
  $('#cp-prat-add').addEventListener('click', () => C && C.escolher_arquivos());

  /* ======================= wallpapers ======================= */
  let secaoWall = 'fotos', paginaWall = 1;
  function pedirWallpapers(secao, pagina) {
    secaoWall = secao; paginaWall = pagina;
    $$('#cp-wall-secoes button').forEach(b => b.classList.toggle('ativo', b.dataset.secao === secao));
    $('#cp-wall-pasta').hidden = secao !== 'suas';
    $('#cp-wall-mais').hidden = secao !== 'fotos';
    if (pagina === 1) $('#cp-wall-grade').replaceChildren(el('p', 'cp-vazio', 'Carregando…'));
    if (C) C.pedir_wallpapers(secao, pagina);
  }
  function pintarWallpapers(texto) {
    const d = JSON.parse(texto || '{}');
    if (d.secao !== secaoWall) return;
    $('#cp-wall-diario').checked = !!d.diario;
    const grade = $('#cp-wall-grade');
    if (d.pagina === 1) grade.replaceChildren();
    if (d.pagina === 1 && secaoWall === 'fotos') {
      const hoje = el('button', 'cp-wall hoje');
      hoje.type = 'button';
      hoje.append(el('span', '', 'Foto do dia'));
      hoje.addEventListener('click', () => C.aplicar_wallpaper('diario'));
      grade.append(hoje);
    }
    if (d.erro) grade.append(el('p', 'cp-vazio', d.erro));
    (d.itens || []).forEach(item => {
      const b = el('button', 'cp-wall');
      b.type = 'button';
      b.title = `${item.autor} · ${item.fonte}${item.tipo ? ' · ' + item.tipo : ''}`;
      if (item.miniatura) b.style.backgroundImage = `url("${item.miniatura}")`;
      b.append(el('span', '', item.autor));
      b.addEventListener('click', () => C.aplicar_wallpaper(item.id));
      grade.append(b);
    });
  }
  $$('#cp-wall-secoes button').forEach(b => b.addEventListener('click', () => pedirWallpapers(b.dataset.secao, 1)));
  $('#cp-wall-mais').addEventListener('click', () => pedirWallpapers('fotos', paginaWall + 1));
  $('#cp-wall-pasta').addEventListener('click', () => C && C.escolher_pasta_wallpaper());
  $('#cp-wall-diario').addEventListener('change', e => C && C.wallpaper_diario(e.target.checked));

  /* ======================= clipboard ======================= */
  let clipDados = { ligado: false, itens: [] };
  function pedirClipboard() { if (C) C.listar_clipboard(t => { clipDados = JSON.parse(t || '{}'); pintarClipboard(); }); }
  function pintarClipboard() {
    $('#cp-clip-liga').checked = !!clipDados.ligado;
    const filtro = $('#cp-clip-busca').value.trim().toLowerCase();
    const lista = $('#cp-clip-lista');
    lista.replaceChildren();
    const itens = (clipDados.itens || []).filter(i => !filtro || i.texto.toLowerCase().includes(filtro));
    if (!itens.length) lista.append(el('li', 'cp-vazio', clipDados.ligado ? 'Copie algo para aparecer aqui.' : 'Ligue para guardar o que você copiar (só texto, fica no PC).'));
    itens.forEach(i => {
      const li = el('li', i.fixo ? 'fixo' : '');
      li.append(el('span', '', i.texto.replace(/\s+/g, ' ').slice(0, 140)));
      const pino = el('button', 'cp-x', i.fixo ? '★' : '☆'); pino.title = 'Fixar';
      pino.addEventListener('click', ev => { ev.stopPropagation(); C.fixar_clipboard(i.id); });
      const x = el('button', 'cp-x', '×'); x.title = 'Apagar';
      x.addEventListener('click', ev => { ev.stopPropagation(); C.remover_clipboard(i.id); });
      li.append(pino, x);
      li.title = 'Clique para copiar';
      li.addEventListener('click', () => { C.copiar_do_clipboard(i.id); $('#cp-clip-estado').textContent = 'Copiado'; });
      lista.append(li);
    });
  }
  $('#cp-clip-busca').addEventListener('input', pintarClipboard);
  $('#cp-clip-liga').addEventListener('change', e => G && G.ponte() && G.ponte().acao('clipboard_historico', e.target.checked));
  $('#cp-clip-limpar').addEventListener('click', () => C && C.limpar_clipboard());

  /* ======================= controles rápidos ======================= */
  function pedirControles() { if (C) C.pedir_controles(); }
  function pintarControles(texto) {
    const d = JSON.parse(texto || '{}');
    const vol = $('#cp-ctl-volume');
    vol.disabled = d.volume == null;
    if (d.volume != null && document.activeElement !== vol) vol.value = String(Math.round(d.volume * 100));
    $('#cp-ctl-mudo').classList.toggle('ligada', !!d.mudo);
    const brilho = $('#cp-ctl-brilho');
    brilho.disabled = d.brilho == null;
    brilho.title = d.brilho == null ? 'Brilho só pelo monitor (sem controle do Windows)' : 'Brilho';
    if (d.brilho != null && document.activeElement !== brilho) brilho.value = String(d.brilho);
  }
  $('#cp-ctl-volume').addEventListener('input', e => C && C.ajustar_volume(Number(e.target.value) / 100));
  $('#cp-ctl-mudo').addEventListener('click', e => {
    const ligado = !e.currentTarget.classList.contains('ligada');
    e.currentTarget.classList.toggle('ligada', ligado);
    if (C) C.ajustar_mudo(ligado);
  });
  $('#cp-ctl-brilho').addEventListener('change', e => C && C.ajustar_brilho(Number(e.target.value)));
  $$('#cp-ctl-atalhos [data-atalho]').forEach(b => b.addEventListener('click', () => C && C.abrir_atalho(b.dataset.atalho)));
  $('#cp-ctl-bloquear').addEventListener('click', () => C && C.bloquear_tela());

  /* ======================= tempo de tela ======================= */
  function pedirTempo() {
    if (!C) return;
    C.resumo_tempo(t => {
      const d = JSON.parse(t || '{}');
      $('#cp-tempo-hoje').textContent = duracaoHumana(d.hoje);
      const maior = Math.max(1, ...(d.apps || []).map(a => a.segundos));
      const lista = $('#cp-tempo-apps');
      lista.replaceChildren();
      if (!(d.apps || []).length) lista.append(el('li', 'cp-vazio', 'Ainda contando o uso de hoje…'));
      (d.apps || []).forEach(a => {
        const li = el('li');
        const barra = el('i'); barra.style.setProperty('--p', (a.segundos / maior).toFixed(3));
        li.append(el('span', '', a.nome), barra, el('small', '', duracaoHumana(a.segundos)));
        lista.append(li);
      });
      const maxDia = Math.max(1, ...(d.semana || []).map(s => s.segundos));
      const semana = $('#cp-tempo-semana');
      semana.replaceChildren();
      (d.semana || []).forEach(s => {
        const col = el('span');
        const b = el('i'); b.style.setProperty('--p', (s.segundos / maxDia).toFixed(3));
        col.title = `${new Date(`${s.dia}T12:00`).toLocaleDateString('pt-BR', { weekday: 'long' })}: ${duracaoHumana(s.segundos)}`;
        col.append(b, el('small', '', DIAS[new Date(`${s.dia}T12:00`).getDay()].slice(0, 1)));
        semana.append(col);
      });
    });
  }

  /* ======================= tarefas ======================= */
  let confirmarPid = 0;
  function pedirTarefas() {
    const lista = $('#cp-tar-lista');
    if (!lista.children.length) lista.append(el('li', 'cp-vazio', 'Carregando…'));
    if (C) C.pedir_tarefas();
  }
  function pintarTarefas(texto) {
    const d = JSON.parse(texto || '{}');
    $('#cp-tar-resumo').textContent = `CPU ${Math.round(d.cpu || 0)}% · Memória ${Math.round(d.mem || 0)}%`;
    $('#cp-tar-discos').textContent = (d.discos || []).map(x => `${x.nome} ${x.uso}% (${x.livre_gb} GB livres)`).join(' · ');
    const lista = $('#cp-tar-lista');
    lista.replaceChildren();
    (d.processos || []).forEach(p => {
      const li = el('li');
      li.append(el('span', '', p.nome), el('small', '', `${p.cpu}%`), el('small', '', `${p.mem} MB`));
      const x = el('button', 'cp-x', confirmarPid === p.pid ? 'Encerrar?' : '×');
      x.disabled = p.protegido;
      x.title = p.protegido ? 'Processo do sistema' : 'Encerrar este programa';
      x.addEventListener('click', () => {
        if (confirmarPid !== p.pid) { confirmarPid = p.pid; x.textContent = 'Encerrar?'; return; }
        confirmarPid = 0;
        C.encerrar_tarefa(p.pid, () => setTimeout(pedirTarefas, 400));
      });
      li.append(x);
      lista.append(li);
    });
  }
  setInterval(() => { if (ativos() && aba === 'tarefas') pedirTarefas(); }, 2500);

  function ferramentasResposta(texto) {
    const d = JSON.parse(texto || '{}');
    if (d.tipo === 'arquivos') {
      $('#cp-converter-arquivos').replaceChildren(...(d.arquivos || []).map(n => el('li', '', n)));
      $('#cp-converter-formato').replaceChildren(...(d.formatos || []).map(f => {
        const o = el('option', '', f.toUpperCase()); o.value = f; return o;
      }));
      $('#cp-converter-executar').disabled = !(d.arquivos || []).length || !(d.formatos || []).length;
      $('#cp-ferramentas-estado').textContent = d.arquivos?.length
        ? (d.formatos?.length ? `${d.arquivos.length} arquivo(s) selecionado(s).`
          : 'Sem formato disponível; áudio/vídeo requer FFmpeg.')
        : 'Selecione arquivos de imagem, áudio ou vídeo.';
      return;
    }
    const nome = p => String(p || '').split(/[\\/]/).pop();
    const feitos = (d.arquivos || []).map(nome).join(', ');
    $('#cp-ferramentas-estado').textContent = d.tipo === 'captura'
      ? (d.ok ? `Captura salva: ${nome(d.arquivo)}` : (d.erro || 'Captura falhou.'))
      : (d.ok ? `Convertido: ${feitos}${d.falhas?.length ? ` · Falhas: ${d.falhas.join(' · ')}` : ''}`
        : ((d.falhas || []).join(' · ') || d.erro || 'Conversão falhou.'));
  }
  $('#cp-capturar').addEventListener('click', () => C && C.capturar_tela());
  $('#cp-capturas-pasta').addEventListener('click', () => C && C.abrir_pasta_capturas());
  $('#cp-converter-escolher').addEventListener('click', () => C && C.escolher_arquivos_conversao(ferramentasResposta));
  $('#cp-converter-executar').addEventListener('click', () => C && C.converter_imagens($('#cp-converter-formato').value));

  function pedirNotificacoes() { if (C) C.pedir_notificacoes(); }
  function pintarNotificacoes(texto) {
    const d = JSON.parse(texto || '{}'), lista = $('#cp-notif-lista');
    const mensagens = {
      requer_msix: 'Para ler notificações recebidas, instale Pestinha como pacote MSIX com a capacidade necessária.',
      sem_permissao: 'A permissão de notificações foi negada no Windows. Altere-a nas Configurações do sistema.',
      componente_ausente: 'O componente WinRT de notificações não está instalado nesta distribuição.',
      nao_windows: 'O leitor de notificações está disponível apenas no Windows.',
      indisponivel: 'O Windows não conseguiu acessar as notificações agora.',
      id_invalido: 'A notificação selecionada não é válida.',
    };
    notificacoesAtivas = d.estado === 'disponivel';
    $('#cp-notif-estado').textContent = mensagens[d.estado] || `${(d.itens || []).length} notificação(ões).`;
    $('#cp-notif-limpar').hidden = !notificacoesAtivas || !(d.itens || []).length;
    lista.replaceChildren();
    if (notificacoesAtivas && !(d.itens || []).length) lista.append(el('li', 'cp-vazio', 'Nenhuma notificação pendente.'));
    (d.itens || []).forEach(item => {
      const li = el('li', 'cp-notif-item');
      const texto = el('span', 'cp-notif-texto');
      texto.append(el('b', '', item.titulo), el('small', '', item.app), el('span', '', item.corpo));
      const fechar = el('button', 'cp-x', '×');
      fechar.type = 'button'; fechar.title = 'Dispensar notificação';
      fechar.addEventListener('click', () => C && C.dispensar_notificacao(item.id));
      li.append(texto, fechar); lista.append(li);
    });
  }
  $('#cp-notif-atualizar').addEventListener('click', pedirNotificacoes);
  $('#cp-notif-limpar').addEventListener('click', () => C && C.limpar_notificacoes());
  setInterval(() => { if (ativos() && aba === 'notificacoes' && notificacoesAtivas) pedirNotificacoes(); }, 15000);

  /* ======================= ligação com o ilha.js ======================= */
  function conectar(objeto) {
    C = objeto;
    if (buscaPendente) { buscaPendente = false; buscar(); }
    C.lembretes_mudaram.connect(t => { lembretes = JSON.parse(t || '[]'); if (aba === 'calendario') pintarCalendario(); });
    C.lembrete_aviso.connect(t => {
      const item = JSON.parse(t || '{}');
      if (G) G.bipe();
      if (G && G.ponte() && G.vista() !== 'compacto') return;
      $('#cp-lembrete-dica').textContent = `⏰ ${item.texto}`;
    });
    C.prateleira_mudou.connect(t => { if (aba === 'prateleira') pintarPrateleira(t); });
    C.arquivos_chegando.connect(() => {
      if (!G || !G.compacta()) return;
      G.abrir(true);
      G.mostrarVista('compacto');
      mostrarAba('prateleira');
    });
    C.clipboard_mudou.connect(t => {
      clipDados = JSON.parse(t || '{}');
      if (aba === 'clipboard') pintarClipboard();
      if (aba === 'chat') mostrarClipboardChat();
    });
    C.wallpapers_prontos.connect(pintarWallpapers);
    C.wallpaper_estado.connect(t => { $('#cp-wall-estado').textContent = t; });
    C.controles_prontos.connect(pintarControles);
    C.tarefas_prontas.connect(pintarTarefas);
    C.ferramentas_prontas.connect(ferramentasResposta);
    C.notificacoes_prontas.connect(pintarNotificacoes);
    C.tradutor_pronto.connect(tradutorResposta);
    if (aba === 'notificacoes') pedirNotificacoes();
    if (aba === 'chat') carregarResumoChat();
    carregarLembretes();
  }
  // o hub decide quais abas aparecem; a aba aberta nunca fica escondida
  function abas(lista) {
    $$('.cp-abas button[data-aba]').forEach(b => { b.hidden = !lista.includes(b.dataset.aba); });
    if (!lista.includes(aba) && lista.length) mostrarAba(lista[0]);
  }
  function iniciar(ganchos) {
    G = ganchos;
    mostrarAba('musica');
  }
  function abrirBusca() {
    if (!G) return false;
    G.abrir(true);
    G.mostrarVista('compacto');
    mostrarAba('busca');
    if (!C) buscaPendente = true;
    setTimeout(() => { $('#cp-busca').focus(); $('#cp-busca').select(); }, 80);
    return true;
  }
  window.nucleoCompacta = { conectar, iniciar, mostrarAba, abas, abrirBusca, aba: () => aba };
})();
