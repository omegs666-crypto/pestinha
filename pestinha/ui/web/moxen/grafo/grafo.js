(() => {
  'use strict';
  const $ = s => document.querySelector(s);
  const triggerNames = {
    manual: 'Início manual', mensagem: 'Mensagem recebida', bravo: 'Emoção: bravo', feliz: 'Emoção: feliz',
    contente: 'Emoção: contente', curioso: 'Emoção: curioso', triste: 'Emoção: triste',
    observando: 'Emoção: observando', assustado: 'Emoção: assustado',
    preso: 'Pet preso', fuga: 'Pet escapou', notebook: 'Sentou no notebook',
    arremesso: 'Pet arremessado', dispensa: 'Travessura dispensada',
    cutucada: 'Você cutucou', carinho: 'Você fez carinho',
  };
  const titles = { gatilho: 'Gatilho', condicao: 'Condição', espera: 'Esperar', acao: 'Ação', fim: 'Fim' };
  const icons = { gatilho: '↯', condicao: '◇', espera: '◷', acao: '↗', fim: '✓' };
  const fields = {
    evento: 'Evento', mensagem: 'Mensagem recebida', emocao: 'Emoção', energia: 'Energia (%)',
    estimulacao: 'Estimulação (%)', contato: 'Contato (%)', atividade: 'Atividade', pausado: 'Pausado',
  };
  const freshId = prefix => prefix + '-' + (crypto.randomUUID ? crypto.randomUUID().slice(0, 8) : Math.random().toString(16).slice(2, 10));
  const makeNode = (tipo, x, y) => {
    const names = { gatilho: 'Início manual', condicao: 'Verificar condição', espera: 'Esperar', acao: 'Nova ação', fim: 'Fim' };
    const configs = {
      gatilho: { evento: 'manual' },
      condicao: { campo: 'energia', operador: 'maior', valor: 30 },
      espera: { segundos: 3 },
      acao: { acao: 'falar', texto: 'O fluxo local está funcionando.' },
      fim: {},
    };
    return { id: freshId(tipo), tipo, nome: names[tipo], x, y, config: { ...configs[tipo] } };
  };
  const demonstracao = () => {
    const a = makeNode('gatilho', 60, 100), b = makeNode('condicao', 330, 100);
    const c = makeNode('acao', 630, 70), d = makeNode('espera', 630, 285);
    d.config.segundos = 3;
    const e = makeNode('acao', 900, 285);
    e.config = { acao: 'falar_voz', texto: 'Estou precisando recarregar.' };
    a.nome = 'Iniciar teste'; b.nome = 'Checar energia'; c.nome = 'Falar com você';
    d.nome = 'Esperar recarga'; e.nome = 'Avisar em voz';
    return { versao: 1, ativo: false, nos: [a, b, c, d, e], arestas: [
      { id: freshId('e'), origem: a.id, porta: 'saida', destino: b.id },
      { id: freshId('e'), origem: b.id, porta: 'sim', destino: c.id },
      { id: freshId('e'), origem: b.id, porta: 'nao', destino: d.id },
      { id: freshId('e'), origem: d.id, porta: 'saida', destino: e.id },
    ] };
  };

  const viewport = $('#viewport'), world = $('#world'), layer = $('#nodes'), wires = $('#wires');
  const state = { graph: demonstracao(), selected: null, scale: .58, panX: 12, panY: 15, connect: null, saveTimer: 0 };
  const say = text => {
    const live = $('#live'); live.textContent = text; live.classList.add('visivel');
    clearTimeout(live._timer); live._timer = setTimeout(() => live.classList.remove('visivel'), 2400);
  };
  const nodeById = id => state.graph.nos.find(n => n.id === id);
  const setWorld = () => { world.style.transform = `translate(${state.panX}px,${state.panY}px) scale(${state.scale})`; $('#zoom').textContent = Math.round(state.scale * 100) + '%'; };
  function saveSoon() {
    $('#salvo').textContent = 'Salvando…'; $('#salvo').classList.add('pendente');
    clearTimeout(state.saveTimer);
    state.saveTimer = setTimeout(() => {
      window.parent.postMessage({ tipo: 'salvar', nome: 'grafo', dados: JSON.stringify(state.graph) }, '*');
      $('#salvo').textContent = 'Salvo neste computador'; $('#salvo').classList.remove('pendente');
    }, 280);
  }

  function renderWires() {
    wires.replaceChildren();
    for (const edge of state.graph.arestas) {
      const from = nodeById(edge.origem), to = nodeById(edge.destino);
      if (!from || !to) continue;
      const sy = from.y + (from.tipo === 'condicao' ? (edge.porta === 'sim' ? 57 : 76) : 39);
      const sx = from.x + 226, tx = to.x, ty = to.y + 39;
      const curve = Math.max(40, Math.abs(tx - sx) * .45);
      const path = document.createElementNS('http://www.w3.org/2000/svg', 'path');
      path.setAttribute('d', `M ${sx} ${sy} C ${sx + curve} ${sy}, ${tx - curve} ${ty}, ${tx} ${ty}`);
      path.setAttribute('class', 'wire'); wires.append(path);
    }
    if (state.connect) {
      const { x, y, from, port } = state.connect, n = nodeById(from);
      if (n) {
        const sy = n.y + (n.tipo === 'condicao' ? (port === 'sim' ? 57 : 76) : 39);
        const sx = n.x + 226, curve = Math.max(40, Math.abs(x - sx) * .45);
        const path = document.createElementNS('http://www.w3.org/2000/svg', 'path');
        path.setAttribute('d', `M ${sx} ${sy} C ${sx + curve} ${sy}, ${x - curve} ${y}, ${x} ${y}`);
        path.setAttribute('class', 'wire-preview'); wires.append(path);
      }
    }
  }

  function summary(n) {
    const c = n.config;
    if (n.tipo === 'gatilho') return triggerNames[c.evento] || 'Evento local';
    if (n.tipo === 'condicao') return `${fields[c.campo] || c.campo} ${({ igual: '=', diferente: '≠', contem: 'contém', maior: '>', menor: '<' })[c.operador]} ${c.valor}`;
    if (n.tipo === 'espera') return `Pausa de ${c.segundos} s`;
    if (n.tipo === 'fim') return 'Encerra este caminho';
    return ({ falar: 'Balão do Pestinha', falar_voz: 'Balão + voz', emocao: `Emoção: ${c.emocao}`, carinho: 'Reação de carinho', painel: `Abrir painel: ${c.painel}` })[c.acao] || 'Ação local';
  }
  function makePort(className, attrs = {}) {
    const p = document.createElement('button'); p.type = 'button'; p.className = 'port ' + className;
    Object.entries(attrs).forEach(([k, v]) => p.dataset[k] = v); p.setAttribute('aria-label', className === 'in' ? 'Entrada do nó' : 'Saída do nó');
    return p;
  }
  function renderNodes() {
    layer.replaceChildren();
    for (const n of state.graph.nos) {
      const box = document.createElement('article');
      box.className = 'node' + (state.selected === n.id ? ' selecionado' : '');
      box.dataset.id = n.id; box.dataset.type = n.tipo;
      box.style.left = n.x + 'px'; box.style.top = n.y + 'px';
      const head = document.createElement('div'); head.className = 'node-head';
      const icon = document.createElement('span'); icon.className = 'node-icon'; icon.textContent = icons[n.tipo];
      const title = document.createElement('span'); title.className = 'node-title'; title.textContent = n.nome || titles[n.tipo];
      const type = document.createElement('span'); type.className = 'node-type'; type.textContent = n.tipo;
      head.append(icon, title, type);
      const body = document.createElement('div'); body.className = 'node-body'; body.textContent = summary(n);
      box.append(head, body);
      if (n.tipo !== 'gatilho') box.append(makePort('in', { in: '1' }));
      if (n.tipo === 'condicao') {
        const sim = makePort('out', { out: 'sim' }), nao = makePort('out', { out: 'nao' });
        const ls = document.createElement('span'); ls.className = 'port-label sim'; ls.textContent = 'Sim';
        const ln = document.createElement('span'); ln.className = 'port-label nao'; ln.textContent = 'Não';
        box.append(sim, nao, ls, ln);
      } else if (n.tipo !== 'fim') box.append(makePort('out', { out: 'saida' }));
      box.addEventListener('pointerdown', e => {
        if (e.target.closest('.port')) return;
        selectNode(n.id);
      });
      head.addEventListener('pointerdown', e => startMove(e, n));
      layer.append(box);
    }
  }

  function selectNode(id) {
    state.selected = id;
    layer.querySelectorAll('.node').forEach(el => el.classList.toggle('selecionado', el.dataset.id === id));
    renderInspector();
  }

  function startMove(e, n) {
    if (e.button !== 0) return;
    e.preventDefault(); e.stopPropagation();
    selectNode(n.id);
    const startX = e.clientX, startY = e.clientY, x = n.x, y = n.y;
    const move = ev => { n.x = Math.round(x + (ev.clientX - startX) / state.scale); n.y = Math.round(y + (ev.clientY - startY) / state.scale); renderNodes(); renderWires(); };
    const up = () => { document.removeEventListener('pointermove', move); document.removeEventListener('pointerup', up); changed(); };
    document.addEventListener('pointermove', move); document.addEventListener('pointerup', up, { once: true });
  }
  function changed() { state.graph.configurado = true; renderNodes(); renderWires(); renderInspector(); saveSoon(); }

  function label(text) { const l = document.createElement('label'); l.className = 'campo'; l.append(document.createElement('span')); l.firstChild.textContent = text; return l; }
  function field(text, control, change) {
    const l = label(text); l.append(control); control.addEventListener('change', () => { change(control.value); changed(); }); return l;
  }
  function select(options, current) {
    const s = document.createElement('select');
    Object.entries(options).forEach(([v, name]) => { const o = document.createElement('option'); o.value = v; o.textContent = name; o.selected = v === String(current); s.append(o); });
    return s;
  }
  function input(value, type = 'text') { const i = document.createElement('input'); i.type = type; i.value = value ?? ''; return i; }
  function renderInspector() {
    const n = nodeById(state.selected), body = $('#insp-body');
    body.replaceChildren(); $('#remover').hidden = !n;
    $('#insp-titulo').textContent = n ? (n.nome || titles[n.tipo]) : 'Selecione um nó';
    if (!n) { const p = document.createElement('p'); p.className = 'vazio'; p.textContent = 'Clique em um bloco do fluxo para editar seus parâmetros.'; body.append(p); return; }
    const c = n.config;
    const nome = input(n.nome || titles[n.tipo]);
    nome.maxLength = 60;
    body.append(field('Nome do nó', nome, v => n.nome = v.slice(0, 60)));
    if (n.tipo === 'gatilho') {
      body.append(field('Evento de início', select(triggerNames, c.evento), v => c.evento = v));
      body.append(note('O fluxo começa quando o evento selecionado acontece. O botão “Testar fluxo” simula este gatilho.'));
    } else if (n.tipo === 'condicao') {
      body.append(field('Dado local', select(fields, c.campo), v => { c.campo = v; }));
      body.append(field('Operador', select({ igual: 'é igual a', diferente: 'é diferente de', contem: 'contém', maior: 'maior que', menor: 'menor que' }, c.operador), v => c.operador = v));
      if (c.campo === 'pausado') {
        body.append(field('Valor', select({ true: 'Sim', false: 'Não' }, String(c.valor)), v => c.valor = v === 'true'));
      } else {
        const numeric = ['energia', 'estimulacao', 'contato'].includes(c.campo);
        body.append(field('Valor', input(c.valor, numeric ? 'number' : 'text'), v => c.valor = numeric ? Number(v) || 0 : v));
      }
      body.append(note('Conecte as saídas Sim e Não a caminhos diferentes.'));
    } else if (n.tipo === 'espera') {
      const i = input(c.segundos, 'number'); i.min = 0; i.max = 120; i.step = 1;
      body.append(field('Duração (segundos)', i, v => c.segundos = Math.max(0, Math.min(120, Number(v) || 0))));
    } else if (n.tipo === 'acao') {
      body.append(field('Ação permitida', select({ falar: 'Falar no balão', falar_voz: 'Falar com voz', emocao: 'Expressar emoção', carinho: 'Ficar contente', painel: 'Abrir painel' }, c.acao), v => { c.acao = v; changed(); }));
      if (c.acao === 'falar' || c.acao === 'falar_voz') {
        const t = document.createElement('textarea'); t.maxLength = 500; t.value = c.texto || '';
        body.append(field('Mensagem', t, v => c.texto = v));
      } else if (c.acao === 'emocao') {
        body.append(field('Emoção', select({ feliz: 'Feliz', contente: 'Contente', curioso: 'Curioso', bravo: 'Bravo', triste: 'Triste', assustado: 'Assustado', observando: 'Observando' }, c.emocao), v => c.emocao = v));
        const sec = input(c.segundos || 2, 'number'); sec.min = .1; sec.max = 10; sec.step = .1;
        body.append(field('Duração (segundos)', sec, v => c.segundos = Math.max(.1, Math.min(10, Number(v) || 2))));
      } else if (c.acao === 'painel') {
        body.append(field('Painel', select({ neural: 'Monitor neural', greve: 'Painel de protesto', mlp: 'Laboratório MLP' }, c.painel), v => c.painel = v));
      }
      body.append(note('As ações são locais e limitadas aos recursos do Pestinha; este editor não executa scripts externos.'));
    } else {
      body.append(note('Este caminho termina aqui.'));
    }
  }
  function note(text) { const p = document.createElement('p'); p.className = 'nota'; p.textContent = text; return p; }

  function render() { $('#ativo').checked = state.graph.ativo; renderNodes(); renderWires(); renderInspector(); setWorld(); }
  function addNode(tipo) {
    const n = makeNode(tipo, Math.round((viewport.clientWidth / 2 - state.panX) / state.scale), Math.round((viewport.clientHeight / 2 - state.panY) / state.scale));
    state.graph.nos.push(n); state.selected = n.id; $('#menu').hidden = true; changed();
  }
  $('#adicionar').addEventListener('click', () => { $('#menu').hidden = !$('#menu').hidden; });
  const menu = $('#menu');
  for (const [tipo, nome] of Object.entries({ gatilho: '＋ Gatilho', condicao: '◇ Condição', espera: '◷ Esperar', acao: '↗ Ação', fim: '✓ Fim' })) {
    const b = document.createElement('button'); b.type = 'button'; b.textContent = nome;
    b.addEventListener('click', () => addNode(tipo)); menu.append(b);
  }
  $('#remover').addEventListener('click', () => {
    const id = state.selected; if (!id) return;
    state.graph.nos = state.graph.nos.filter(n => n.id !== id);
    state.graph.arestas = state.graph.arestas.filter(a => a.origem !== id && a.destino !== id);
    state.selected = null; changed();
  });
  document.addEventListener('keydown', e => {
    if (e.key === 'Escape') { state.connect = null; $('#menu').hidden = true; renderWires(); }
    if ((e.key === 'Delete' || e.key === 'Backspace') && state.selected
        && !e.target.closest('input, textarea, select')) $('#remover').click();
  });
  $('#ativo').addEventListener('change', e => { state.graph.ativo = e.target.checked; changed(); });
  $('#testar').addEventListener('click', () => {
    const trigger = state.graph.nos.find(n => n.tipo === 'gatilho');
    if (!trigger) { say('Adicione um gatilho antes de testar.'); return; }
    state.graph.configurado = true;
    window.parent.postMessage({ tipo: 'testar_grafo', evento: trigger.config.evento, grafo: state.graph }, '*');
    say('Teste iniciado para: ' + (triggerNames[trigger.config.evento] || trigger.config.evento));
  });
  $('#mais').addEventListener('click', () => { state.scale = Math.min(1.45, state.scale + .1); setWorld(); });
  $('#menos').addEventListener('click', () => { state.scale = Math.max(.45, state.scale - .1); setWorld(); });
  $('#centralizar').addEventListener('click', () => { state.panX = 12; state.panY = 15; state.scale = .58; setWorld(); });
  viewport.addEventListener('wheel', e => { e.preventDefault(); state.scale = Math.max(.45, Math.min(1.45, state.scale + (e.deltaY < 0 ? .06 : -.06))); setWorld(); }, { passive: false });
  viewport.addEventListener('pointerdown', e => {
    if (e.button !== 0 || e.target.closest('.node, .zoom-controls, .menu, #adicionar')) return;
    const x = e.clientX, y = e.clientY, px = state.panX, py = state.panY;
    const move = ev => { state.panX = px + ev.clientX - x; state.panY = py + ev.clientY - y; setWorld(); };
    const up = () => { document.removeEventListener('pointermove', move); document.removeEventListener('pointerup', up); };
    document.addEventListener('pointermove', move); document.addEventListener('pointerup', up, { once: true });
  });
  viewport.addEventListener('pointermove', e => {
    if (!state.connect) return;
    const r = viewport.getBoundingClientRect();
    state.connect.x = (e.clientX - r.left - state.panX) / state.scale;
    state.connect.y = (e.clientY - r.top - state.panY) / state.scale; renderWires();
  });
  viewport.addEventListener('click', e => {
    if (state.connect && !e.target.closest('.node')) { state.connect = null; renderWires(); }
    if (e.target === viewport || e.target === world || e.target === wires) state.selected = null, renderInspector(), renderNodes();
  });
  document.addEventListener('pointerup', e => {
    if (!state.connect) return;
    const target = e.target.closest && e.target.closest('[data-in]');
    if (target) {
      const n = target.closest('.node'), edge = { id: freshId('e'), origem: state.connect.from, porta: state.connect.port, destino: n.dataset.id };
      if (edge.origem !== edge.destino && !state.graph.arestas.some(a => a.origem === edge.origem && a.porta === edge.porta && a.destino === edge.destino)) {
        state.graph.arestas.push(edge); changed();
      }
    } else if (e.target.closest && e.target.closest('[data-out]')) {
      say('Saída selecionada. Arraste até uma entrada ou clique em uma entrada.');
      state.connect.dragging = false;
      renderWires(); return;
    }
    state.connect = null; renderWires();
  });
  $('#nodes').addEventListener('pointerdown', e => {
    const output = e.target.closest('[data-out]');
    if (!output) return;
    e.preventDefault(); e.stopPropagation();
    const n = output.closest('.node');
    selectNode(n.dataset.id);
    state.connect = { from: n.dataset.id, port: output.dataset.out, x: n.offsetLeft + 260, y: n.offsetTop + 39 };
    renderWires();
  }, true);
  window.addEventListener('message', e => {
    if (e.source !== window.parent || e.data?.tipo !== 'init') return;
    const incoming = e.data.grafo;
    if (incoming && incoming.versao && incoming.configurado && Array.isArray(incoming.nos)) state.graph = incoming;
    else { state.graph = demonstracao(); state.graph.configurado = true; saveSoon(); }
    render();
  });
  render();
})();
