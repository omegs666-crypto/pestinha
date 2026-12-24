/* Fantasma compartilhado (estilo Coucou): corpo de gota com base ondulada, mola
   física, olhos que seguem o cursor, piscadas e estados idle/listening/talking/
   thinking/erro. Uso: fant = criarFantasma(); fant.desenhar(ctx, t, {w, h,
   estado, sono, lookX, lookY, cor}). `cor` tinge o corpo (padrão: creme). */
(function () {
  'use strict';

  function mistura(hex, f) {
    const n = parseInt(hex.slice(1), 16);
    const c = (v) => Math.round(v * f);
    return `rgb(${c(n >> 16 & 255)}, ${c(n >> 8 & 255)}, ${c(n & 255)})`;
  }

  window.criarFantasma = function criarFantasma() {
    const mola = { sx: 1, vx: 0, sy: 1, vy: 0, tilt: 0, vt: 0 };
    const olho = { x: 0, y: 0 };
    let tempo = 0, ultimoT = 0, piscAte = 0, proxPisc = 1600 + Math.random() * 2400;
    function desenhar(ctx, t, { w, h, estado, sono, lookX, lookY, cor }) {
      const dt = ultimoT ? Math.min((t - ultimoT) / 1000, .05) : 0; ultimoT = t;
      tempo += dt;
      const quica = Math.abs(Math.sin(tempo * 11));
      const alvo = estado === 'listening'
        ? { sx: .96, sy: 1.05, tilt: -.12, off: -2 }                       // inclina a "orelha"
        : estado === 'talking'
          ? { sx: 1 - quica * .08, sy: 1 + quica * .1, tilt: Math.sin(tempo * 5.5) * .06, off: -quica * 4 }
          : estado === 'thinking'
            ? { sx: 1.03, sy: .97, tilt: Math.sin(tempo * 2) * .08, off: Math.sin(tempo * 3) * 3.5 }
            : { sx: 1 + Math.sin(tempo * 2.5) * .025, sy: 1 - Math.sin(tempo * 2.5) * .025,
                tilt: 0, off: Math.sin(tempo * 2.5) * 2 };               // idle: respiração
      const K = 180, C = 14;
      mola.vx += ((alvo.sx - mola.sx) * K - mola.vx * C) * dt;
      mola.vy += ((alvo.sy - mola.sy) * K - mola.vy * C) * dt;
      mola.vt += ((alvo.tilt - mola.tilt) * K - mola.vt * C) * dt;
      mola.sx += mola.vx * dt; mola.sy += mola.vy * dt; mola.tilt += mola.vt * dt;
      if (t > proxPisc) { piscAte = t + 120; proxPisc = t + 2200 + Math.random() * 2800; }
      // lookX/lookY inválidos (NaN/Infinity vindos de rect zerado) não podem apagar os olhos pra sempre
      const lx = Number.isFinite(lookX) ? lookX : 0, ly = Number.isFinite(lookY) ? lookY : 0;
      if (!Number.isFinite(olho.x)) { olho.x = 0; olho.y = 0; }
      const alvoOlhoX = estado === 'thinking' ? Math.sin(tempo * 2.2) * w * .07 : lx * w * .1;
      const alvoOlhoY = estado === 'thinking' ? -h * .11 : ly * h * .1;
      olho.x += (alvoOlhoX - olho.x) * Math.min(1, dt * 10);
      olho.y += (alvoOlhoY - olho.y) * Math.min(1, dt * 10);

      const bw = w * .74, bh = h * .76;
      ctx.save();
      ctx.translate(w / 2, h * .5 + alvo.off * (h / 120));
      if (estado === 'erro') ctx.translate(Math.sin(tempo * 60) * w * .012, 0);
      ctx.rotate(mola.tilt);
      ctx.scale(mola.sx, mola.sy);
      const topY = -bh * .52, botY = bh * .48;
      const velOnda = estado === 'talking' ? 12 : 4.5, ampOnda = (estado === 'talking' ? 3.5 : 2.2) * bh / 62;
      ctx.beginPath();
      ctx.moveTo(-bw / 2, 0);
      ctx.bezierCurveTo(-bw / 2, topY - bh * .13, bw / 2, topY - bh * .13, bw / 2, 0);
      ctx.lineTo(bw / 2, botY);
      for (let i = 24; i >= 0; i--) {
        const u = i / 24;
        ctx.lineTo(-bw / 2 + u * bw, botY + Math.sin(u * Math.PI * 3 + tempo * velOnda) * ampOnda * Math.sin(u * Math.PI));
      }
      ctx.closePath();
      const grad = ctx.createLinearGradient(0, topY, 0, botY);
      grad.addColorStop(0, cor || '#fcf8f2');
      grad.addColorStop(1, cor ? mistura(cor, .82) : '#eae0d2');
      ctx.fillStyle = grad; ctx.fill();

      const espaco = bw * .22, olhoY = -bh * .1, pisca = t < piscAte;
      for (const lado of [-1, 1]) {
        const ex = lado * espaco + olho.x, ey = olhoY + olho.y;
        if (estado === 'erro') {
          const r = bw * .075;
          ctx.strokeStyle = '#18181b'; ctx.lineWidth = bw * .045; ctx.lineCap = 'round';
          ctx.beginPath();
          ctx.moveTo(ex - r, ey - r); ctx.lineTo(ex + r, ey + r);
          ctx.moveTo(ex + r, ey - r); ctx.lineTo(ex - r, ey + r);
          ctx.stroke();
        } else if (sono > .55 || pisca) {
          ctx.strokeStyle = '#18181b'; ctx.lineWidth = bw * .045; ctx.lineCap = 'round';
          ctx.beginPath();
          ctx.moveTo(ex - bw * .08, ey + bw * .02);
          ctx.quadraticCurveTo(ex, ey + bw * .09, ex + bw * .08, ey + bw * .02);
          ctx.stroke();
        } else {
          const ry = bw * .1 * (estado === 'listening' ? 1.1 : 1) * (1 - sono * .4);
          ctx.fillStyle = '#18181b';
          ctx.beginPath(); ctx.ellipse(ex, ey, bw * .088, ry, 0, 0, 7); ctx.fill();
          ctx.fillStyle = '#fff';
          ctx.beginPath(); ctx.arc(ex - bw * .03, ey - ry * .33, bw * .028, 0, 7); ctx.fill();
        }
      }
      if (estado === 'talking') {
        ctx.fillStyle = '#18181b';
        ctx.beginPath(); ctx.ellipse(olho.x * .8, bh * .1 + olho.y * .6, bw * .075,
          Math.abs(Math.sin(tempo * 14)) * bh * .11 + bh * .04, 0, 0, 7); ctx.fill();
      } else if (estado !== 'erro' && sono < .4) {
        // sorrisinho de descanso — some quando dorme (olhos fechados) ou erra
        ctx.strokeStyle = '#18181b'; ctx.lineWidth = bw * .038; ctx.lineCap = 'round';
        ctx.beginPath();
        ctx.arc(olho.x * .6, bh * .02 + olho.y * .7, bw * .11, .18 * Math.PI, .82 * Math.PI);
        ctx.stroke();
      }
      if (estado === 'listening' && Math.sin(t / 300) > 0) {
        ctx.fillStyle = '#ff5a6e';                                       // luz de gravação
        ctx.beginPath(); ctx.arc(bw * .34, -bh * .3, bw * .045, 0, 7); ctx.fill();
      }
      ctx.restore();
    }
    // impulso de mola — "amassar" no clique ou celebrar uma troca de seção
    function impulso(vx, vy) { mola.vx += vx || 0; mola.vy += vy || 0; }
    return { desenhar, impulso };
  };
})();
