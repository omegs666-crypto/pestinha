/* Dock do Pestinha — faixa de apps fixados + janelas abertas. */
"use strict";

const $ = s => document.querySelector(s);
const faixa = $("#faixa");
const ctx = $("#ctx");
let ponte = null;
let cfg = { posicao: "rodape", zoom: true };

function bolha(nome) {
  const b = document.createElement("span");
  b.className = "inicial";
  b.textContent = (nome || "?").trim().charAt(0).toUpperCase() || "?";
  return b;
}

function icone(app, tipo) {
  const btn = document.createElement("button");
  btn.className = "icone-dock" + (app.minimizada ? " minimizada" : "");
  btn.title = app.titulo || app.nome || "";
  btn.dataset.tipo = tipo;
  if (tipo === "janela") btn.dataset.hwnd = app.hwnd;
  else { btn.dataset.caminho = app.caminho; btn.dataset.nome = app.nome || ""; }
  if (app.icone) {
    const img = document.createElement("img");
    img.src = app.icone;
    img.alt = "";
    btn.appendChild(img);
  } else {
    btn.appendChild(bolha(app.nome));
  }
  if (tipo === "janela") {
    const ponto = document.createElement("span");
    ponto.className = "ponto";
    btn.appendChild(ponto);
  }
  btn.addEventListener("click", () => {
    if (tipo === "janela") ponte.focar(app.hwnd);
    else ponte.abrir_app(app.caminho);
  });
  btn.addEventListener("contextmenu", evento => {
    evento.preventDefault();
    abrirCtx(evento.clientX, evento.clientY, app, tipo);
  });
  return btn;
}

function renderizar(dados) {
  cfg = dados.cfg || cfg;
  faixa.className = cfg.posicao === "lateral" ? "lateral"
    : cfg.posicao === "rodape-cheio" ? "cheio" : "";
  const fixados = $("#fixados"), janelas = $("#janelas"), sep = $("#sep");
  fixados.replaceChildren(...(dados.fixados || []).map(a => icone(a, "fixado")));
  janelas.replaceChildren(...(dados.janelas || []).map(a => icone(a, "janela")));
  sep.hidden = !(dados.fixados || []).length || !(dados.janelas || []).length;
  esconderCtx();
  requestAnimationFrame(() => {
    const r = faixa.getBoundingClientRect();
    ponte.redimensionar(Math.ceil(r.width) + 8, Math.ceil(r.height) + 8);
  });
}

function widgets(dados) {
  faixa.classList.toggle("sem-widgets", dados === null);
  if (!dados) return;
  $("#wd-hora").textContent = dados.hora || "";
  $("#wd-data").textContent = dados.data || "";
  const m = $("#wd-midia");
  if (dados.midia && dados.midia.titulo) {
    m.textContent = `${dados.midia.titulo} — ${dados.midia.artista}`;
    m.classList.toggle("tocando", !!dados.midia.tocando);
  } else {
    m.textContent = "";
    m.classList.remove("tocando");
  }
}

/* zoom estilo macOS: escala por distância gaussiana, sem reflow */
let rafZoom = 0;
faixa.addEventListener("mousemove", evento => {
  if (!cfg.zoom || rafZoom) return;
  rafZoom = requestAnimationFrame(() => {
    rafZoom = 0;
    const vertical = cfg.posicao === "lateral";
    const p = vertical ? evento.clientY : evento.clientX;
    for (const ic of faixa.querySelectorAll(".icone-dock")) {
      const r = ic.getBoundingClientRect();
      const c = (vertical ? r.top + r.height / 2 : r.left + r.width / 2);
      const d = p - c;
      const escala = 1 + 0.35 * Math.exp(-(d * d) / (2 * 70 * 70));
      ic.style.transform = `scale(${escala.toFixed(3)})`;
    }
  });
});
faixa.addEventListener("mouseleave", () => {
  for (const ic of faixa.querySelectorAll(".icone-dock")) ic.style.transform = "";
});

/* menu de contexto: fixar / desafixar */
function abrirCtx(x, y, app, tipo) {
  const item = document.createElement("li");
  if (tipo === "janela") {
    item.textContent = "Fixar no dock";
    item.addEventListener("click", () => {
      if (app.exe) ponte.fixar(app.exe, app.nome || app.titulo || "");
      esconderCtx();
    });
  } else {
    item.textContent = "Desafixar";
    item.addEventListener("click", () => {
      ponte.desafixar(app.caminho);
      esconderCtx();
    });
  }
  ctx.replaceChildren(item);
  ctx.hidden = false;
  ctx.style.left = Math.min(x, innerWidth - 140) + "px";
  ctx.style.top = Math.min(y, innerHeight - 60) + "px";
}
function esconderCtx() { ctx.hidden = true; }
document.addEventListener("click", evento => {
  if (!ctx.contains(evento.target)) esconderCtx();
});

new QWebChannel(qt.webChannelTransport, canal => {
  ponte = canal.objects.ponte;
  ponte.apps.connect(texto => renderizar(JSON.parse(texto)));
  ponte.widgets.connect(texto => widgets(JSON.parse(texto)));
  window.dockPronto = true;
});
