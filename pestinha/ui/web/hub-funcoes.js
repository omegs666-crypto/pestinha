/* Aba "Funções": filtros, painéis com cena animada e o detalhe de cada função.
   Não grava nada sozinho: liga/desliga, abre e "Início" são os caminhos que o hub.js já tem. */
(function () {
  'use strict';
  const el = (tag, cls, texto) => {
    const n = document.createElement(tag);
    if (cls) n.className = cls;
    if (texto != null) n.textContent = texto;
    return n;
  };
  // --i atrasa cada peça: é o que faz a cena "acontecer" em sequência
  const passo = (n, i) => { n.style.setProperty('--i', i); n.classList.add('sobe'); return n; };
  const junta = (pai, filhos) => { pai.append(...filhos); return pai; };

  const CENAS = {
    chat: falas => falas.map(([quem, texto], i) => passo(el('p', 'c-bolha c-' + quem, texto), i)),
    fone: (topo, falas) => [junta(el('div', 'c-fone'), [el('b', '', topo), ...CENAS.chat(falas)])],
    onda: (frase, resposta) => {
      const onda = el('div', 'c-onda');
      for (let i = 0; i < 26; i++) passo(onda.appendChild(el('i')), i);
      return [el('p', 'c-bolha c-eu', frase), onda, passo(el('p', 'c-bolha c-ele', resposta), 3)];
    },
    tela: (titulo, texto, passos) => [
      junta(el('div', 'c-janela'), [el('b', '', titulo), el('pre', 'c-digita', texto)]),
      junta(el('div', 'c-passos'), passos.map((p, i) => passo(el('span', '', '✓ ' + p), i))),
      el('i', 'c-cursor'),
    ],
    lista: (titulo, linhas) => [junta(el('div', 'c-janela c-cheia'), [el('b', '', titulo),
      ...linhas.map(([icone, texto, direita], i) => passo(junta(el('div', 'c-linha'),
        [el('em', '', icone), el('span', '', texto), el('small', '', direita)]), i))])],
    barras: linhas => [junta(el('div', 'c-barras'), linhas.map(([rotulo, pct], i) => {
      const cheio = el('i');
      cheio.style.width = pct + '%';
      return passo(junta(el('div'), [el('span', '', rotulo), junta(el('div'), [cheio]), el('small', '', pct + '%')]), i);
    }))],
    cards: nomes => [junta(el('div', 'c-cards'), nomes.map((n, i) => passo(el('span', '', n), i)))],
    fluxo: nos => [junta(el('div', 'c-fluxo'), nos.flatMap((n, i) =>
      (i ? [passo(el('i'), i * 2 - 1)] : []).concat(passo(el('span', '', n), i * 2))))],
    ilha: (titulo, sub, rodape) => [junta(el('div', 'c-ilha'), [el('b', '', titulo), el('small', '', sub),
      junta(el('div', 'c-progresso'), [el('i')])]), passo(el('p', 'c-legenda', rodape), 2)],
    cal: frase => {
      const grade = el('div', 'c-cal');
      for (let d = 1; d <= 28; d++) grade.append(el('span', d === 17 ? 'dia' : '', String(d)));
      return [el('p', 'c-bolha c-eu', frase), grade];
    },
    pet: fala => [passo(el('p', 'c-bolha c-ele c-fala', fala), 1),
      junta(el('div', 'c-fantasma'), [el('i'), el('i')])],
  };

  function cena(funcao) {
    const [tipo, ...dados] = funcao.cena;
    const caixa = el('div', `cena cena-${tipo}`);
    caixa.setAttribute('aria-hidden', 'true');
    caixa.append(...CENAS[tipo](...dados));
    return caixa;
  }

  // só anima o que está à vista
  const vigia = window.IntersectionObserver && new IntersectionObserver(entradas =>
    entradas.forEach(e => e.target.classList.toggle('viva', e.isIntersecting)));

  let filtro = 'tudo', aberta = null, api = null, lista = null;
  const ligada = f => (f.padrao ? api.estado()[f.chave] !== false : !!api.estado()[f.chave]);

  function selo(f) {
    if (f.novo) return el('span', 'fn-selo novo', 'NOVO');
    if (!f.chave) return el('span', 'fn-selo', 'PRONTA');
    return el('span', 'fn-selo' + (ligada(f) ? ' on' : ''), ligada(f) ? 'ATIVA' : 'DESLIGADA');
  }

  function cartao(f) {
    const c = el('button', 'hub-page-card');
    c.type = 'button';
    c.dataset.funcao = f.id;
    c.style.setProperty('--cor', f.cor);
    c.append(cena(f), junta(el('div', 'fn-info'), [api.icone(f),
      junta(el('div'), [el('b', '', f.nome), el('span', '', f.frase)]), selo(f)]));
    c.addEventListener('click', () => { aberta = f.id; pintar(); });
    if (vigia) vigia.observe(c); else c.classList.add('viva');
    return c;
  }

  function botao(texto, classe, acao, aoClicar) {
    const b = el('button', 'hub-acao ' + classe, texto);
    b.type = 'button';
    b.dataset.acao = acao;
    b.addEventListener('click', aoClicar);
    return b;
  }

  function fechar() { aberta = null; pintar(); }

  function detalhe(f) {
    const fundo = el('div', 'fn-fundo');
    fundo.addEventListener('click', e => { if (e.target === fundo) fechar(); });
    const d = el('aside', 'fn-detalhe viva');
    d.style.setProperty('--cor', f.cor);
    d.setAttribute('role', 'dialog');
    d.setAttribute('aria-label', f.nome);
    const bloco = (titulo, itens, classe) => [el('h3', '', titulo), ...itens.map(t => el('p', classe, t))];
    d.append(botao('✕', 'fn-fechar', 'fechar', fechar), cena(f),
      junta(el('h2'), [api.icone(f), el('span', '', f.nome), selo(f)]), el('p', 'fn-frase', f.frase),
      ...bloco('O que dá para fazer', f.fazer, 'fn-item'),
      ...bloco('Como pedir', f.pedir, 'fn-pedir'),
      ...(f.precisa ? bloco('O que precisa', [f.precisa], 'fn-precisa') : []),
      ...bloco('Cuidados', [f.cuidado || 'Nada especial: funciona no seu PC.'], 'fn-cuidado'));
    const acoes = el('div', 'fn-acoes');
    if (f.chave) acoes.append(botao(ligada(f) ? 'Desligar' : 'Ligar', 'principal', 'chave', () => api.alternar(f, ligada(f))));
    const destino = f.inicio || f.aba;
    if (destino) acoes.append(botao('Abrir', f.chave ? '' : 'principal', 'abrir', () => api.abrir(destino)));
    if (f.inicio) {
      const no = (api.estado().home_atalhos || []).includes(f.inicio);
      acoes.append(botao(no ? 'Remover do Início' : 'Adicionar ao Início', '', 'inicio', () => api.alternarInicio(f.inicio)));
    }
    acoes.append(botao('✦ Pergunte ao Núcleo', '', 'perguntar', () => api.perguntar(f)));
    d.append(acoes);
    fundo.append(d);
    return fundo;
  }

  function pintar() {
    const todas = window.HUB_FUNCOES;
    const passa = (f, id) => id === 'tudo' || (id === 'novos' ? !!f.novo : f.cat === id);
    const filtros = el('div', 'fn-filtros');
    for (const [id, nome] of [['tudo', 'Tudo'], ['novos', '✦ Novos'], ...window.HUB_CATEGORIAS]) {
      const b = el('button', 'fn-filtro' + (filtro === id ? ' on' : ''), nome);
      b.type = 'button';
      b.append(el('b', '', String(todas.filter(f => passa(f, id)).length)));
      b.addEventListener('click', () => { filtro = id; aberta = null; pintar(); });
      filtros.append(b);
    }
    const rolagem = lista.closest('.hub-pagina')?.scrollTop;
    if (vigia) vigia.disconnect();
    const grade = junta(el('div', 'fn-grade'), todas.filter(f => passa(f, filtro)).map(cartao));
    const escolhida = todas.find(f => f.id === aberta);
    lista.replaceChildren(filtros, grade, ...(escolhida ? [detalhe(escolhida)] : []));
    if (rolagem != null) lista.closest('.hub-pagina').scrollTop = rolagem;
  }

  document.addEventListener('keydown', e => {
    if (e.key === 'Escape' && aberta && lista?.querySelector('.fn-detalhe')) fechar();
  });

  window.hubFuncoes = {
    pintar(alvo, ganchos) { lista = alvo; api = ganchos; pintar(); },
    // tudo o que muda o desenho: o hub.js repinta quando isto muda
    assinatura: estado => window.HUB_FUNCOES.map(f => (f.chave ? String(estado[f.chave]) : '')).join(','),
  };
})();
