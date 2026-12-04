// Utilitaires partagés : thème clair/sombre et tracé de courbes sur <canvas>.
(function () {
  const btn = document.getElementById('theme');
  const racine = document.documentElement;
  const sauve = localStorage.getItem('theme');
  if (sauve) racine.dataset.theme = sauve;
  if (btn) btn.addEventListener('click', () => {
    const sombre = getComputedStyle(racine).getPropertyValue('--bg').trim() === '#141413';
    racine.dataset.theme = sombre ? 'light' : 'dark';
    localStorage.setItem('theme', racine.dataset.theme);
    window.dispatchEvent(new Event('theme'));
  });
})();

function couleur(nom) {
  return getComputedStyle(document.documentElement).getPropertyValue(nom).trim();
}

// Prépare un canvas net sur écran haute densité ; renvoie le contexte et la taille CSS.
function preparer(canvas, ratio) {
  const dpr = window.devicePixelRatio || 1;
  const w = canvas.clientWidth;
  const h = Math.round(w * (ratio || 0.62));
  canvas.style.height = h + 'px';
  if (canvas.width !== Math.round(w * dpr) || canvas.height !== Math.round(h * dpr)) {
    canvas.width = Math.round(w * dpr);
    canvas.height = Math.round(h * dpr);
  }
  const ctx = canvas.getContext('2d');
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  return { ctx, w, h };
}

// Tracé minimal : séries [{x:[], y:[], couleur, label, points}] avec axes et légende.
function tracer(canvas, series, opt) {
  opt = opt || {};
  const { ctx, w, h } = preparer(canvas, opt.ratio);
  const m = { g: 58, d: 14, h: 22, b: 40 };
  ctx.clearRect(0, 0, w, h);
  let xmin = opt.xmin, xmax = opt.xmax, ymin = opt.ymin, ymax = opt.ymax;
  const tous = (k) => series.flatMap((s) => s[k].filter(Number.isFinite));
  const log = !!opt.logy;
  const ty = (v) => (log ? Math.log10(Math.max(v, 1e-300)) : v);
  if (xmin === undefined) xmin = Math.min(...tous('x'));
  if (xmax === undefined) xmax = Math.max(...tous('x'));
  if (ymin === undefined) ymin = Math.min(...tous('y').map(ty)); else ymin = ty(ymin);
  if (ymax === undefined) ymax = Math.max(...tous('y').map(ty)); else ymax = ty(ymax);
  if (!(xmax > xmin)) xmax = xmin + 1;
  if (!(ymax > ymin)) { ymax = ymin + 1; ymin -= 1; }
  const X = (x) => m.g + ((x - xmin) / (xmax - xmin)) * (w - m.g - m.d);
  const Y = (y) => h - m.b - ((ty(y) - ymin) / (ymax - ymin)) * (h - m.h - m.b);
  const fg = couleur('--fg'), muted = couleur('--muted'), line = couleur('--line');
  ctx.font = '11px "JetBrains Mono", monospace';
  ctx.strokeStyle = line; ctx.fillStyle = muted; ctx.lineWidth = 1;
  // graduations
  const ticks = (a, b, n) => { const out = []; for (let i = 0; i <= n; i++) out.push(a + (i * (b - a)) / n); return out; };
  const fmt = (v) => { const a = Math.abs(v); if (a !== 0 && (a < 1e-2 || a >= 1e4)) return v.toExponential(0); return +v.toFixed(a < 1 ? 2 : a < 10 ? 1 : 0) + ''; };
  ctx.textAlign = 'center';
  for (const t of ticks(xmin, xmax, 5)) { const px = X(t); ctx.beginPath(); ctx.moveTo(px, m.h); ctx.lineTo(px, h - m.b); ctx.stroke(); ctx.fillText(fmt(t), px, h - m.b + 15); }
  ctx.textAlign = 'right';
  for (const t of ticks(ymin, ymax, 4)) {
    const py = h - m.b - ((t - ymin) / (ymax - ymin)) * (h - m.h - m.b);
    ctx.beginPath(); ctx.moveTo(m.g, py); ctx.lineTo(w - m.d, py); ctx.stroke();
    ctx.fillText(log ? '1e' + t.toFixed(0) : fmt(t), m.g - 6, py + 4);
  }
  ctx.fillStyle = fg; ctx.textAlign = 'center';
  if (opt.xlabel) ctx.fillText(opt.xlabel, (m.g + w - m.d) / 2, h - 6);
  if (opt.ylabel) { ctx.save(); ctx.translate(12, (m.h + h - m.b) / 2); ctx.rotate(-Math.PI / 2); ctx.fillText(opt.ylabel, 0, 0); ctx.restore(); }
  // courbes
  ctx.save(); ctx.beginPath(); ctx.rect(m.g, m.h - 2, w - m.g - m.d, h - m.h - m.b + 4); ctx.clip();
  for (const s of series) {
    ctx.strokeStyle = ctx.fillStyle = s.couleur || fg;
    ctx.lineWidth = s.epaisseur || 1.6;
    if (s.tirets) ctx.setLineDash([5, 4]); else ctx.setLineDash([]);
    if (s.points) {
      for (let i = 0; i < s.x.length; i++) { ctx.beginPath(); ctx.arc(X(s.x[i]), Y(s.y[i]), 2.6, 0, 7); ctx.fill(); }
    } else {
      ctx.beginPath(); let debut = true;
      for (let i = 0; i < s.x.length; i++) {
        if (!Number.isFinite(s.y[i])) { debut = true; continue; }
        const px = X(s.x[i]), py = Y(s.y[i]);
        if (debut) { ctx.moveTo(px, py); debut = false; } else ctx.lineTo(px, py);
      }
      ctx.stroke();
    }
  }
  ctx.restore(); ctx.setLineDash([]);
  // légende
  let ly = m.h + 6; ctx.textAlign = 'left';
  for (const s of series) {
    if (!s.label) continue;
    ctx.fillStyle = s.couleur || fg; ctx.fillRect(w - m.d - 150, ly, 14, 3);
    ctx.fillStyle = fg; ctx.fillText(s.label, w - m.d - 130, ly + 5); ly += 15;
  }
}

function fmtNombre(v, n) { return Number.isFinite(v) ? v.toFixed(n === undefined ? 3 : n).replace('.', ',') : '—'; }

// Générateur pseudo-aléatoire reproductible (mulberry32).
function rng(seed) {
  let a = seed >>> 0;
  return function () {
    a = (a + 0x6d2b79f5) >>> 0; let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}
