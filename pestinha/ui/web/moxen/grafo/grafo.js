(() => {
  'use strict';
  const $ = s => document.querySelector(s);
  const NS = 'http://www.w3.org/2000/svg';
  const params = new URLSearchParams(location.search);
  const TIPO = params.get('tipo') === 'automacao' ? 'automacao' : 'persona';
  const DIRETO = window.parent === window;
  const ORIGEM = Math.random().toString(36).slice(2, 10);
  const LARGURA = 226, PORTA_Y = 39, PORTA_SIM = 57, PORTA_NAO = 76;
  const ICONES = { gatilho: '↯', condicao: '◇', espera: '◷', esperar_reacao: '⧗', acao: '↗', fim: '✓' };
  const TEXTOS = {
    persona: { sub: 'PERSONA DO PET', titulo: 'Persona do pet', rodape: 'Falas, gestos e reações do pet. Os modelos trazem reações adversas prontas para editar.' },
    automacao: { sub: 'AUTOMAÇÃO LOCAL', titulo: 'Automações', rodape: 'Só ações locais e apps que você cadastrou. Nada executa código.' },
  };
  const viewport = $('#viewport'), world = $('#world'), layer = $('#nodes'), wires = $('#wires');
  const state = { grafo: null, catalogo: null, apps: [], selecionado: null, mostrarApps: false,
                  escala: .6, panX: 16, panY: 16, conectar: null, timerSalvar: 0 };
  let ponte = null;

  const freshId = p => p + '-' + (crypto.randomUUID ? crypto.randomUUID().slice(0, 8) : Math.random().toString(16).slice(2, 10));
  const el = (tag, classe, texto) => { const e = document.createElement(tag); if (classe) e.className = classe; if (texto != null) e.textContent = texto; return e; };
  const nomeDe = (lista, id) => (lista || []).find(i => i.id === id)?.nome || id || '';
  const tipoDe = id => state.catalogo.tipos.find(t => t.id === id);
  const nodeById = id => state.grafo.nos.find(n => n.id === id);
  const say = text => { const live = $('#live'); live.textContent = text; live.classList.add('visivel'); clearTimeout(live._t); live._t = setTimeout(() => live.classList.remove('visivel'), 2400); };

  function enviar(msg) {
    if (!DIRETO) return window.parent.postMessage(msg, '*');
    if (!ponte) return;
    if (msg.tipo === 'pedir') ponte.carregar(msg.nome, t => receber({ tipo: 'dados', nome: msg.nome, texto: t }));
    else if (msg.tipo === 'salvar') ponte.salvar_grafo(msg.nome, ORIGEM, msg.dados);
    else if (msg.tipo === 'testar') ponte.testar_grafo(msg.nome, msg.evento, msg.texto, msg.dados);
    else if (msg.tipo === 'janela') ponte.abrir_editor(msg.nome);
  }
  function receber(d) {
    if (!d || !d.texto) return;
    const dados = JSON.parse(d.texto);
    if (d.nome === 'automacao_apps') { state.apps = dados.apps || []; renderInspector(); }
    else if (d.nome === TIPO) { state.grafo = dados.grafo; state.catalogo = dados.catalogo; render(); }
  }
  function remoto(nome, origem, texto) {
    if (origem === ORIGEM || !texto || !state.grafo) return;
    const dados = JSON.parse(texto);
    if (nome === 'automacao_apps') { state.apps = dados.apps || []; renderInspector(); return; }
    if (nome !== TIPO) return;
    clearTimeout(state.timerSalvar);
    $('#salvo').textContent = 'Salvo neste computador'; $('#salvo').classList.remove('pendente');
    state.grafo = dados;
    if (!nodeById(state.selecionado)) state.selecionado = null;
    render();
    say('Atualizado pela outra tela');
  }
  window.addEventListener('message', e => {
    if (e.source !== window.parent) return;
    if (e.data?.tipo === 'dados') receber(e.data);
    if (e.data?.tipo === 'remoto') remoto(e.data.nome, e.data.origem, e.data.texto);
  });
  function iniciar() {
    enviar({ tipo: 'pedir', nome: TIPO });
    if (TIPO === 'automacao') enviar({ tipo: 'pedir', nome: 'automacao_apps' });
  }

  function configurarTela() {
    const t = TEXTOS[TIPO];
    $('#marca-sub').textContent = t.sub; $('#marca-titulo').textContent = t.titulo; $('#rodape').textContent = t.rodape;
    $('#insp-titulo').textContent = 'Selecione um bloco';
    $('#rotulo-ia').hidden = TIPO !== 'persona';
    $('#apps-botao').hidden = TIPO !== 'automacao';
    $('#janela').hidden = DIRETO;
    $('#legenda').textContent = 'Arraste uma saída até uma entrada · Del remove · Esc cancela';
  }

  function salvarDepois() {
    $('#salvo').textContent = 'Salvando…'; $('#salvo').classList.add('pendente');
    clearTimeout(state.timerSalvar);
    state.timerSalvar = setTimeout(() => {
      enviar({ tipo: 'salvar', nome: TIPO, origem: ORIGEM, dados: JSON.stringify(state.grafo) });
      $('#salvo').textContent = 'Salvo neste computador'; $('#salvo').classList.remove('pendente');
    }, 280);
  }
  function mudou() { renderNodes(); renderWires(); renderInspector(); salvarDepois(); }

  function setWorld() {
    world.style.transform = `translate(${state.panX}px,${state.panY}px) scale(${state.escala})`;
    $('#zoom').textContent = Math.round(state.escala * 100) + '%';
  }
  function mundo(ev) {
    const r = viewport.getBoundingClientRect();
    return { x: (ev.clientX - r.left - state.panX) / state.escala, y: (ev.clientY - r.top - state.panY) / state.escala };
  }
  function centro() {
    return { x: Math.round((viewport.clientWidth / 2 - state.panX) / state.escala), y: Math.round((viewport.clientHeight / 2 - state.panY) / state.escala) };
  }

  function resumo(n) {
    const c = n.config || {}, cat = state.catalogo;
    if (n.tipo === 'gatilho') return nomeDe(cat.gatilhos, c.evento) + (c.filtro ? ` · “${c.filtro}”` : '');
    if (n.tipo === 'condicao') return `${nomeDe(cat.campos, c.campo)} ${nomeDe(cat.operadores, c.operador)} “${c.valor ?? ''}”`;
    if (n.tipo === 'espera') return `Pausa de ${c.segundos} s`;
    if (n.tipo === 'esperar_reacao') return `Até ${c.segundos} s por uma reação sua`;
    if (n.tipo === 'acao') return nomeDe(cat.acoes, c.acao) + (c.texto ? `: ${String(c.texto).slice(0, 36)}` : '');
    return 'Encerra este caminho';
  }
  function saidaXY(n, porta) {
    return { x: n.x + LARGURA, y: n.y + (porta === 'sim' ? PORTA_SIM : porta === 'nao' ? PORTA_NAO : PORTA_Y) };
  }
  function curva(a, b, classe) {
    const c = Math.max(40, Math.abs(b.x - a.x) * .45);
    const p = document.createElementNS(NS, 'path');
    p.setAttribute('class', classe);
    p.setAttribute('d', `M ${a.x} ${a.y} C ${a.x + c} ${a.y}, ${b.x - c} ${b.y}, ${b.x} ${b.y}`);
    return p;
  }
  function renderWires() {
    wires.replaceChildren();
    for (const a of state.grafo.arestas) {
      const de = nodeById(a.origem), para = nodeById(a.destino);
      if (de && para) wires.append(curva(saidaXY(de, a.porta), { x: para.x, y: para.y + PORTA_Y }, 'wire'));
    }
    if (state.conectar) {
      const de = nodeById(state.conectar.de);
      if (de) wires.append(curva(saidaXY(de, state.conectar.porta), { x: state.conectar.x, y: state.conectar.y }, 'wire-preview'));
    }
  }

  function cartao(n) {
    const info = tipoDe(n.tipo) || { nome: n.tipo, portas: [] };
    const box = el('article', 'node' + (state.selecionado === n.id ? ' selecionado' : ''));
    box.dataset.id = n.id; box.dataset.type = n.tipo;
    box.style.left = n.x + 'px'; box.style.top = n.y + 'px';
    const head = el('div', 'node-head');
    head.append(el('span', 'node-icon', ICONES[n.tipo] || '•'), el('span', 'node-title', n.nome || info.nome), el('span', 'node-type', info.nome));
    box.append(head, el('div', 'node-body', resumo(n)));
    if (n.tipo !== 'gatilho') { const e = el('button', 'port in'); e.type = 'button'; e.dataset.in = '1'; e.setAttribute('aria-label', 'Entrada'); box.append(e); }
    for (const p of info.portas) {
      const s = el('button', 'port out'); s.type = 'button'; s.dataset.out = p; s.setAttribute('aria-label', `Saída ${p}`);
      box.append(s);
      if (p === 'sim' || p === 'nao') box.append(el('span', 'port-label ' + p, p === 'sim' ? 'Sim' : 'Não'));
    }
    head.addEventListener('pointerdown', ev => iniciarMover(ev, n));
    box.addEventListener('pointerdown', ev => { if (!ev.target.closest('.port')) selecionar(n.id); });
    return box;
  }
  function renderNodes() {
    layer.replaceChildren();
    for (const n of state.grafo.nos) layer.append(cartao(n));
  }
  function selecionar(id) {
    state.selecionado = id;
    layer.querySelectorAll('.node').forEach(b => b.classList.toggle('selecionado', b.dataset.id === id));
    renderInspector();
  }
  function iniciarMover(ev, n) {
    if (ev.button !== 0) return;
    ev.preventDefault(); ev.stopPropagation();
    selecionar(n.id);
    const x0 = ev.clientX, y0 = ev.clientY, nx = n.x, ny = n.y;
    const mover = e => {
      n.x = Math.round(nx + (e.clientX - x0) / state.escala); n.y = Math.round(ny + (e.clientY - y0) / state.escala);
      renderNodes(); renderWires();
    };
    const soltar = () => { document.removeEventListener('pointermove', mover); mudou(); };
    document.addEventListener('pointermove', mover);
    document.addEventListener('pointerup', soltar, { once: true });
  }

  function criarAresta(de, porta, para) {
    state.conectar = null;
    if (de !== para && !state.grafo.arestas.some(a => a.origem === de && a.porta === porta && a.destino === para)) {
      state.grafo.arestas.push({ id: freshId('e'), origem: de, porta, destino: para });
      mudou();
    } else renderWires();
  }
  layer.addEventListener('pointerdown', ev => {
    const entrada = ev.target.closest('[data-in]');
    if (entrada && state.conectar) {
      ev.preventDefault(); ev.stopPropagation();
      return criarAresta(state.conectar.de, state.conectar.porta, entrada.closest('.node').dataset.id);
    }
    const saida = ev.target.closest('[data-out]');
    if (!saida) return;
    ev.preventDefault(); ev.stopPropagation();
    const box = saida.closest('.node');
    selecionar(box.dataset.id);
    state.conectar = { de: box.dataset.id, porta: saida.dataset.out, x: 0, y: 0 };
    const p = mundo(ev); state.conectar.x = p.x; state.conectar.y = p.y;
    renderWires();
  }, true);
  document.addEventListener('pointerup', ev => {
    if (!state.conectar) return;
    const entrada = ev.target.closest && ev.target.closest('[data-in]');
    if (entrada) return criarAresta(state.conectar.de, state.conectar.porta, entrada.closest('.node').dataset.id);
    if (ev.target.closest && ev.target.closest('[data-out]')) { say('Agora clique na entrada do bloco de destino.'); return; }
    state.conectar = null; renderWires();
  });
  viewport.addEventListener('pointermove', ev => {
    if (!state.conectar) return;
    const p = mundo(ev); state.conectar.x = p.x; state.conectar.y = p.y; renderWires();
  });
  viewport.addEventListener('pointerdown', ev => {
    if (ev.button !== 0 || ev.target.closest('.node, .zoom-controls, .menu, .tool, .legenda')) return;
    if (state.conectar) { state.conectar = null; renderWires(); return; }
    selecionar(null);
    const x0 = ev.clientX, y0 = ev.clientY, px = state.panX, py = state.panY;
    const mover = e => { state.panX = px + e.clientX - x0; state.panY = py + e.clientY - y0; setWorld(); };
    const soltar = () => document.removeEventListener('pointermove', mover);
    document.addEventListener('pointermove', mover);
    document.addEventListener('pointerup', soltar, { once: true });
  });
  viewport.addEventListener('wheel', ev => {
    ev.preventDefault();
    state.escala = Math.max(.45, Math.min(1.45, state.escala + (ev.deltaY < 0 ? .06 : -.06))); setWorld();
  }, { passive: false });

  function configPadrao(tipo) {
    const cat = state.catalogo;
    if (tipo === 'gatilho') return { evento: cat.gatilhos[0].id, filtro: '' };
    if (tipo === 'condicao') return { campo: cat.campos[0].id, operador: 'igual', valor: '' };
    if (tipo === 'espera') return { segundos: 3 };
    if (tipo === 'esperar_reacao') return { segundos: 10 };
    if (tipo === 'acao') return configAcao(cat.acoes[0].id);
    return {};
  }
  function configAcao(acaoId) {
    const acao = state.catalogo.acoes.find(a => a.id === acaoId);
    const c = { acao: acaoId };
    (acao ? acao.campos : []).forEach(f => { c[f.chave] = f.padrao ?? ''; });
    return c;
  }
  function addNode(tipo, x, y) {
    const n = { id: freshId(tipo.replace('_', '-')), tipo, nome: '', x, y, config: configPadrao(tipo) };
    state.grafo.nos.push(n);
    state.selecionado = n.id;
    mudou();
  }
  function inserirModelo(m) {
    const p = centro(), mapa = {};
    const novos = m.nos.map(no => {
      const id = freshId(no.tipo.replace('_', '-'));
      mapa[no.ref] = id;
      return { id, tipo: no.tipo, nome: '', x: p.x + no.x, y: p.y + no.y, config: JSON.parse(JSON.stringify(no.config)) };
    });
    state.grafo.nos.push(...novos);
    m.arestas.forEach(([o, porta, d]) => state.grafo.arestas.push({ id: freshId('e'), origem: mapa[o], porta, destino: mapa[d] }));
    state.selecionado = novos[0] ? novos[0].id : null;
    say(`Modelo “${m.nome}” inserido`);
    mudou();
  }
  function removerSelecionado() {
    const id = state.selecionado;
    if (!id) return;
    state.grafo.nos = state.grafo.nos.filter(n => n.id !== id);
    state.grafo.arestas = state.grafo.arestas.filter(a => a.origem !== id && a.destino !== id);
    state.selecionado = null;
    mudou();
  }

  function campo(rotulo, controle) { const l = el('label', 'campo'); l.append(el('span', '', rotulo), controle); return l; }
  function nota(texto) { return el('p', 'nota', texto); }
  function input(valor, tipo, aoMudar, max) {
    const i = el('input'); i.type = tipo || 'text'; i.value = valor ?? '';
    if (max) i.maxLength = max;
    i.addEventListener('change', () => { aoMudar(i.value); mudou(); });
    return i;
  }
  function numero(valor, min, max, passo, aoMudar) {
    const i = input(valor, 'number', v => aoMudar(Number(v)));
    i.min = min; i.max = max; i.step = passo;
    return i;
  }
  function select(itens, atual, aoMudar, vazio) {
    const s = el('select');
    if (vazio) s.append(opcao('', vazio, !atual));
    itens.forEach(i => s.append(opcao(i.id, i.nome, i.id === atual)));
    s.addEventListener('change', () => { aoMudar(s.value); mudou(); });
    return s;
  }
  function opcao(valor, texto, marcada) { const o = el('option', '', texto); o.value = valor; o.selected = !!marcada; return o; }
  function campoDaAcao(f, c, corpo) {
    if (f.tipo === 'numero') return corpo.append(campo(f.rotulo, numero(c[f.chave], f.min, f.max, .1, v => { c[f.chave] = v; })));
    if (f.tipo === 'opcao') return corpo.append(campo(f.rotulo, select(f.opcoes, c[f.chave], v => { c[f.chave] = v; })));
    if (f.tipo === 'app') {
      const vazio = state.apps.length ? 'Escolha um app' : 'Cadastre um app em “Apps permitidos”';
      return corpo.append(campo(f.rotulo, select(state.apps, c[f.chave], v => { c[f.chave] = v; }, vazio)));
    }
    const longo = (f.max || 0) > 80;
    const ctrl = longo ? el('textarea') : el('input');
    if (!longo) ctrl.type = 'text';
    ctrl.value = c[f.chave] ?? '';
    if (f.max) ctrl.maxLength = f.max;
    ctrl.addEventListener('change', () => { c[f.chave] = ctrl.value; mudou(); });
    corpo.append(campo(f.rotulo, ctrl));
  }
  function painelApps(corpo) {
    corpo.append(nota('Só estes aplicativos podem ser abertos ou fechados pelas automações. Use o caminho completo de um .exe.'));
    state.apps.forEach(a => {
      const linha = el('div', 'app-linha');
      linha.append(el('span', 'app-nome', a.nome), el('span', 'app-caminho', a.caminho));
      const x = el('button', 'app-remover', 'Remover'); x.type = 'button';
      x.addEventListener('click', () => { state.apps = state.apps.filter(i => i.id !== a.id); salvarApps(); renderInspector(); });
      linha.append(x);
      corpo.append(linha);
    });
    const nome = el('input'); nome.type = 'text'; nome.maxLength = 40; nome.placeholder = 'Ex.: Spotify';
    const caminho = el('input'); caminho.type = 'text'; caminho.maxLength = 260; caminho.placeholder = 'C:\\Programas\\app.exe';
    const adicionar = el('button', 'tool primary', 'Adicionar app'); adicionar.type = 'button';
    adicionar.addEventListener('click', () => {
      const c = caminho.value.trim();
      if (!c.toLowerCase().endsWith('.exe')) { say('O caminho precisa terminar em .exe'); return; }
      state.apps.push({ id: freshId('app'), nome: nome.value.trim() || c.split(/[\\/]/).pop(), caminho: c });
      salvarApps(); renderInspector();
    });
    corpo.append(campo('Nome', nome), campo('Caminho do .exe', caminho), adicionar);
  }
  function salvarApps() { enviar({ tipo: 'salvar', nome: 'automacao_apps', origem: ORIGEM, dados: JSON.stringify({ apps: state.apps }) }); }

  function renderInspector() {
    const corpo = $('#insp-body');
    corpo.replaceChildren();
    if (!state.grafo || !state.catalogo) { corpo.append(nota('Carregando…')); return; }
    const n = nodeById(state.selecionado);
    $('#remover').hidden = !n;
    if (!n) {
      if (state.mostrarApps && TIPO === 'automacao') { $('#insp-titulo').textContent = 'Apps permitidos'; painelApps(corpo); }
      else { $('#insp-titulo').textContent = 'Selecione um bloco'; corpo.append(nota('Clique em um bloco para editar. Arraste uma saída até uma entrada para ligar dois blocos.')); }
      return;
    }
    const info = tipoDe(n.tipo) || { nome: n.tipo };
    const c = n.config, cat = state.catalogo;
    $('#insp-titulo').textContent = n.nome || info.nome;
    $('#insp-sub').textContent = info.nome.toUpperCase();
    corpo.append(campo('Nome do bloco', input(n.nome || '', 'text', v => { n.nome = v.slice(0, 60); }, 60)));
    if (n.tipo === 'gatilho') {
      corpo.append(campo('Quando', select(cat.gatilhos, c.evento, v => { c.evento = v; })));
      corpo.append(campo('Só se o texto contiver (opcional)', input(c.filtro, 'text', v => { c.filtro = v; }, 80)));
    } else if (n.tipo === 'condicao') {
      corpo.append(campo('Verificar', select(cat.campos, c.campo, v => { c.campo = v; })));
      corpo.append(campo('Operador', select(cat.operadores, c.operador, v => { c.operador = v; })));
      corpo.append(campo('Valor', input(c.valor, 'text', v => { c.valor = v; }, 200)));
      corpo.append(nota('A saída “Sim” segue quando for verdadeiro; “Não” caso contrário.'));
    } else if (n.tipo === 'espera' || n.tipo === 'esperar_reacao') {
      const minimo = n.tipo === 'espera' ? 0 : 1;
      corpo.append(campo(n.tipo === 'espera' ? 'Duração (segundos)' : 'Tempo para você reagir (segundos)',
        numero(c.segundos, minimo, 120, 1, v => { c.segundos = v; })));
      if (n.tipo === 'esperar_reacao') corpo.append(nota('Se você reagir a tempo (ex.: cutucar de novo), segue a saída “Sim”. Se o tempo acabar, segue “Não”.'));
    } else if (n.tipo === 'acao') {
      corpo.append(campo('Ação', select(cat.acoes, c.acao, v => { n.config = configAcao(v); renderInspector(); })));
      const acao = cat.acoes.find(a => a.id === c.acao);
      (acao ? acao.campos : []).forEach(f => campoDaAcao(f, c, corpo));
      if (c.acao === 'fechar_app') corpo.append(nota('Pede para o app fechar como no botão X: ele pode perguntar se quer salvar.'));
    } else corpo.append(nota('Este caminho termina aqui.'));
    corpo.append(el('p', 'nota vazio', `Identificador: ${n.id}`));
  }

  function render() {
    $('#ativo').checked = !!state.grafo.ativo;
    $('#ia').checked = state.grafo.ia !== false;
    montarMenus();
    renderNodes(); renderWires(); renderInspector(); setWorld();
  }
  function montarMenus() {
    const menu = $('#menu'); menu.replaceChildren();
    state.catalogo.tipos.forEach(t => {
      const b = el('button', '', `＋ ${t.nome}`); b.type = 'button';
      b.addEventListener('click', () => { menu.hidden = true; const p = centro(); addNode(t.id, p.x, p.y); });
      menu.append(b);
    });
    const modelos = $('#menu-modelos'); modelos.replaceChildren();
    (state.catalogo.modelos || []).forEach(m => {
      const b = el('button', ''); b.type = 'button';
      b.append(el('strong', '', m.nome), el('small', '', m.descricao));
      b.addEventListener('click', () => { modelos.hidden = true; inserirModelo(m); });
      modelos.append(b);
    });
    $('#modelos').hidden = !(state.catalogo.modelos || []).length;
  }

  $('#adicionar').addEventListener('click', () => { $('#menu-modelos').hidden = true; $('#menu').hidden = !$('#menu').hidden; });
  $('#modelos').addEventListener('click', () => { $('#menu').hidden = true; $('#menu-modelos').hidden = !$('#menu-modelos').hidden; });
  $('#apps-botao').addEventListener('click', () => { state.mostrarApps = !state.mostrarApps; selecionar(null); });
  $('#remover').addEventListener('click', removerSelecionado);
  $('#ativo').addEventListener('change', e => { state.grafo.ativo = e.target.checked; mudou(); });
  $('#ia').addEventListener('change', e => { state.grafo.ia = e.target.checked; mudou(); });
  $('#janela').addEventListener('click', () => enviar({ tipo: 'janela', nome: TIPO }));
  $('#testar').addEventListener('click', () => {
    const gatilho = state.grafo && state.grafo.nos.find(n => n.tipo === 'gatilho');
    if (!gatilho) { say('Adicione um gatilho antes de testar.'); return; }
    const texto = $('#texto-teste').value || gatilho.config.filtro || '';
    enviar({ tipo: 'testar', nome: TIPO, evento: gatilho.config.evento, texto, dados: JSON.stringify(state.grafo) });
    say('Teste enviado: ' + nomeDe(state.catalogo.gatilhos, gatilho.config.evento));
  });
  $('#mais').addEventListener('click', () => { state.escala = Math.min(1.45, state.escala + .1); setWorld(); });
  $('#menos').addEventListener('click', () => { state.escala = Math.max(.45, state.escala - .1); setWorld(); });
  $('#centralizar').addEventListener('click', () => { state.panX = 16; state.panY = 16; state.escala = .6; setWorld(); });
  document.addEventListener('keydown', e => {
    if (e.key === 'Escape') { state.conectar = null; $('#menu').hidden = true; $('#menu-modelos').hidden = true; renderWires(); }
    if ((e.key === 'Delete' || e.key === 'Backspace') && state.selecionado && !e.target.closest('input, textarea, select')) removerSelecionado();
  });


  /* fundo orgânico: pontos e correntes de luz que derivam devagar; pausa quando o editor não está visível */
  const fundo = $('#fundo'), fctx = fundo.getContext('2d');
  let pontosFundo = [], correntes = [], fundoAtivo = false, fundoUltimo = 0, fundoVisivel = true;
  function semearFundo() {
    const r = viewport.getBoundingClientRect(), dpr = Math.min(2, window.devicePixelRatio || 1);
    fundo.width = Math.max(1, r.width * dpr); fundo.height = Math.max(1, r.height * dpr);
    fctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    pontosFundo = [];
    for (let y = 18; y < r.height; y += 28) for (let x = 18; x < r.width; x += 28)
      pontosFundo.push({ x, y, f: Math.random() * Math.PI * 2 });
    correntes = [];
    for (let i = 0; i < 5; i++) correntes.push({ y: Math.random() * r.height, a: 30 + Math.random() * 90, p: Math.random() * 6, h: ['#50dbdc', '#e040fb', '#f5d54a'][i % 3] });
  }
  function desenharFundo(t) {
    const w = viewport.clientWidth, h = viewport.clientHeight;
    fctx.clearRect(0, 0, w, h);
    for (const q of pontosFundo) {
      const k = 0.5 + 0.5 * Math.sin(t * 0.0009 + q.f);
      fctx.fillStyle = `rgba(120,170,190,${(0.08 + 0.16 * k).toFixed(3)})`;
      fctx.fillRect(q.x + Math.sin(t * 0.0004 + q.f) * 1.2, q.y, 1.6, 1.6);
    }
    for (const c of correntes) {
      const caminho = new Path2D();
      for (let x = 0; x <= w + 16; x += 16) {
        const y = c.y + Math.sin(x * 0.009 + t * 0.0006 + c.p) * c.a * 0.5 + Math.sin(x * 0.003 - t * 0.0003) * c.a * 0.6;
        x ? caminho.lineTo(x, y) : caminho.moveTo(x, y);
      }
      fctx.strokeStyle = c.h;
      fctx.globalAlpha = 0.10; fctx.lineWidth = 16; fctx.stroke(caminho);
      fctx.globalAlpha = 0.28; fctx.lineWidth = 1.4; fctx.stroke(caminho);
    }
    fctx.globalAlpha = 1;
    for (let k = 0; k < 90; k++) {
      const x = ((k * 71.3 + t * 0.02 * (6 + k % 7)) % (w + 40)) - 20;
      const y = (k * 53.1) % h;
      fctx.fillStyle = `rgba(170,215,255,${(0.2 + 0.2 * Math.sin(t * 0.0017 + k)).toFixed(3)})`;
      fctx.fillRect(x, y, 1.6, 1.6);
    }
  }
  function laçoFundo(t) {
    if (!fundoAtivo) return;
    if (t - fundoUltimo >= 33) { fundoUltimo = t; desenharFundo(t); }
    requestAnimationFrame(laçoFundo);
  }
  function atualizarFundo() {
    const ativo = fundoVisivel && document.visibilityState === 'visible';
    if (ativo && !fundoAtivo) { fundoAtivo = true; requestAnimationFrame(laçoFundo); }
    else if (!ativo) fundoAtivo = false;
  }
  new IntersectionObserver(e => { fundoVisivel = e[0].isIntersecting; atualizarFundo(); }).observe(viewport);
  document.addEventListener('visibilitychange', atualizarFundo);
  window.addEventListener('resize', semearFundo);
  semearFundo(); atualizarFundo();

  configurarTela();
  if (DIRETO) new QWebChannel(qt.webChannelTransport, canal => {
    ponte = canal.objects.ponte;
    ponte.grafo_mudou.connect((nome, origem, texto) => remoto(nome, origem, texto));
    iniciar();
  });
  else iniciar();
})();
