/* Os pets no banner do Hub: o mesmo desenho de body/desenho_rosto.py, em canvas.
   Mesma interface do fantasma (desenhar / impulso), para andar, pular e ser arrastado igual. */
(function () {
  'use strict';
  const CORES = {
    bryan: { moldura: '#63e56f', casca: '#101512', tela: '#171e19', olho: '#3ee877', brilho: '#c8ffd8', bracos: true },
    jorge: { moldura: '#e2b13c', casca: '#14120c', tela: '#1c1a12', olho: '#ffd166', brilho: '#fff3c4', gravata: '#b3261e' },
  };
  const BW = 120, BH = 90;

  function caixa(c, x, y, w, h, r, cor) {
    c.fillStyle = cor;
    c.beginPath(); c.roundRect(x, y, w, h, r); c.fill();
  }

  function arco(c, x, y, largura, altura, cor, espessura) {
    c.strokeStyle = cor; c.lineWidth = espessura; c.lineCap = 'round';
    c.beginPath(); c.moveTo(x - largura / 2, y); c.quadraticCurveTo(x, y + altura, x + largura / 2, y); c.stroke();
  }

  function bracos(c, cor, aceno) {
    for (const lado of [-1, 1]) {
      const mx = lado * 70, my = 34 + (lado === 1 ? aceno : 0);
      c.lineCap = 'round';
      for (const [tinta, grossura] of [[cor, 12], ['#1e222b', 6]]) {
        c.strokeStyle = tinta; c.lineWidth = grossura;
        c.beginPath(); c.moveTo(lado * 52, 26); c.quadraticCurveTo(lado * 72, 20, mx, my); c.stroke();
      }
      caixa(c, mx - 13, my - 9, 26, 19, 9, '#1e222b');
      c.strokeStyle = cor; c.lineWidth = 4; c.beginPath(); c.roundRect(mx - 13, my - 9, 26, 19, 9); c.stroke();
    }
  }

  function zzz(c, t, cor) {
    c.fillStyle = cor; c.textAlign = 'center';
    for (let i = 0; i < 3; i++) {
      const f = (t / 2.4 + i / 3) % 1;
      c.globalAlpha = Math.min(1, f * 5) * (1 - f);
      c.font = `700 ${12 + 14 * f}px Consolas, monospace`;
      c.fillText('Z', 46 + 34 * f + 5 * Math.sin(f * 9), -40 - 40 * f);
    }
    c.globalAlpha = 1;
  }

  window.criarPet = function (nome) {
    const p = CORES[nome] || CORES.jorge;
    let susto = 0;
    return {
      nome,
      impulso() { susto = 1; },
      desenhar(c, ms, o) {
        const t = ms / 1000, escala = o.w / 150, dorme = o.estado === 'dormindo';
        susto = Math.max(0, susto - .04);
        const respiro = dorme ? Math.sin(t * 1.8) * .03 : Math.sin(t * 5) * .012;
        c.save();
        c.translate(o.w / 2, o.h * .78);
        c.scale(escala * (1 - respiro + susto * .08), escala * (1 + respiro - susto * .08));
        c.translate(0, -BH / 2 - 3);
        if (p.bracos) bracos(c, p.moldura, dorme ? 14 : o.estado === 'brincando' ? Math.sin(t * 9) * 14 - 12 : 0);
        caixa(c, -BW / 2, -BH / 2, BW, BH, 20, p.casca);
        c.strokeStyle = p.moldura; c.lineWidth = 5;
        c.beginPath(); c.roundRect(-BW / 2, -BH / 2, BW, BH, 20); c.stroke();
        caixa(c, -BW / 2 + 11, -BH / 2 + 11, BW - 22, BH - 22, 12, p.tela);
        const piscando = !dorme && t % 4 < .13;
        for (const lado of [-1, 1]) {
          const x = lado * 24 + o.lookX * 4, y = -4 + o.lookY * 3;
          if (dorme) arco(c, lado * 24, 0, 24, 8, p.olho, 4);
          else if (o.estado === 'brincando') arco(c, lado * 24, 2, 26, -20, p.olho, 6);
          else if (piscando) arco(c, x, y, 22, 0, p.olho, 4);
          else {
            const h = o.estado === 'preso' ? 36 : 30;
            caixa(c, x - 11, y - h / 2, 22, h, 9, p.olho);
            c.fillStyle = p.brilho;
            c.beginPath(); c.arc(x - 4 + o.lookX * 3, y - h / 4, 3.6, 0, 7); c.fill();
          }
        }
        if (o.estado === 'brincando') arco(c, 0, 20, 30, 14, p.olho, 3);
        if (o.estado === 'preso') { c.fillStyle = p.olho; c.beginPath(); c.arc(0, 24, 4.5, 0, 7); c.fill(); }
        if (p.gravata) {
          c.fillStyle = p.gravata;
          c.beginPath();
          c.moveTo(-4, 29); c.lineTo(4, 29); c.lineTo(3, 34); c.lineTo(6, 45); c.lineTo(0, 49);
          c.lineTo(-6, 45); c.lineTo(-3, 34); c.closePath(); c.fill();
        }
        if (dorme) zzz(c, t, p.olho);
        c.restore();
      },
    };
  };
})();
