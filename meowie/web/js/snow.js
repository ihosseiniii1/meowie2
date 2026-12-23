/* ---------- snow: three depth layers, gusting wind, thin caps on the cards (brush them off). Nothing piles at the bottom ---------- */
(() => {
  const root = document.documentElement, cv = document.createElement('canvas'), g = cv.getContext('2d');
  cv.id = 'snow'; cv.setAttribute('aria-hidden', 'true'); document.body.appendChild(cv);
  const STEP = 6, INSET = 9;
  const rnd = (a, b) => a + Math.random() * (b - a);
  /* share, radius, fall speed (px/s), opacity, how much the wind moves it */
  const LAYERS = [[.55, .7, 1.5, 16, 30, .25, .55, .45], [.32, 1.5, 2.6, 30, 52, .45, .8, .8], [.13, 2.8, 4.6, 50, 80, .35, .75, 1.25]];
  const piles = new WeakMap(), sprites = {};
  let w = 0, h = 0, flakes = [], chunks = [], cards = [], frame = 0, last = 0, scanAt = 0, prev = null, clock = 0;

  /* one soft round flake, drawn once per theme and then only copied (cheap, no hard edges) */
  function sprite(){
    const light = root.dataset.theme === 'light', key = light ? 'l' : 'd';
    if (sprites[key]) return sprites[key];
    const c = document.createElement('canvas'), x = c.getContext('2d'), rgb = light ? '118,146,190' : '255,255,255';
    c.width = c.height = 32;
    const gr = x.createRadialGradient(16, 16, 0, 16, 16, 16);
    gr.addColorStop(0, `rgba(${rgb},1)`); gr.addColorStop(.45, `rgba(${rgb},.85)`); gr.addColorStop(1, `rgba(${rgb},0)`);
    x.fillStyle = gr; x.fillRect(0, 0, 32, 32);
    return sprites[key] = c;
  }
  function flake(layer, y){
    const [, r0, r1, v0, v1, a0, a1, wind] = LAYERS[layer];
    return {layer, x: rnd(0, w), y: y ?? rnd(0, h), r: rnd(r0, r1), v: rnd(v0, v1), a: rnd(a0, a1), wind,
      p: rnd(0, 6.3), f: rnd(.5, 1.7), s: rnd(6, 22)};
  }
  function fill(){
    const total = Math.max(50, Math.min(190, Math.round(w * h / 7500)));
    flakes = LAYERS.flatMap((l, i) => Array.from({length: Math.round(total * l[0])}, () => flake(i)));
  }
  function size(){
    const d = Math.min(devicePixelRatio || 1, 2), oldW = w, oldH = h;
    w = innerWidth; h = innerHeight; cv.width = w * d; cv.height = h * d; g.setTransform(d, 0, 0, d, 0, 0);
    if (!flakes.length || Math.abs(w - oldW) > 80) fill();           // the phone's address bar must not restart the snow
    else for (const f of flakes){ f.x *= w / oldW; f.y *= h / (oldH || h); }
  }
  /* slow breeze with an occasional stronger gust */
  const windAt = t => 9 * Math.sin(t * .11) + 6 * Math.sin(t * .29 + 1.7) + 22 * Math.pow(Math.max(0, Math.sin(t * .073 + 4)), 6);

  /* a soft cap: a thin base with a few rounded mounds, thinning out at both corners — every card differs */
  function makePile(width){
    const n = Math.max(3, Math.round((width - INSET * 2) / STEP) + 1);
    const mounds = Array.from({length: Math.max(2, Math.round(width / 130))}, () => ({c: rnd(0, n), s: rnd(3, 9), a: rnd(2.5, 6.5)}));
    const goal = Array.from({length: n}, (_, i) => {
      const edge = Math.min(1, Math.min(i, n - 1 - i) / 4);
      let v = 2.2 + rnd(-.35, .35);
      for (const m of mounds) v += m.a * Math.exp(-(((i - m.c) / m.s) ** 2));
      return Math.min(10, v) * Math.sin(edge * Math.PI / 2);
    });
    return {width, goal, cur: goal.map(v => v * .35), speed: rnd(.012, .03)};
  }
  /* where the card is, only while its top edge is really visible (not scrolled away, not under a dialog or bar) */
  function place(el, minTop){
    const r = el.getBoundingClientRect();
    if (r.width < 60 || r.top < minTop || r.top > h) return null;
    const hit = [.2, .5, .8].every(k => el.contains(document.elementFromPoint(r.left + r.width * k, r.top + 3)));
    return hit ? r : null;
  }
  function cap(left, base, v, gap){
    g.beginPath(); g.moveTo(left, base + 1.5);
    let x = left, y = base - v[0];
    g.lineTo(x, y);
    for (let i = 1; i < v.length; i++){
      const nx = left + i * gap, ny = base - v[i];
      g.quadraticCurveTo(x, y, (x + nx) / 2, (y + ny) / 2); x = nx; y = ny;
    }
    g.lineTo(x, y); g.lineTo(x, base + 1.5); g.closePath();
  }
  function drawPiles(dt){
    const light = root.dataset.theme === 'light';
    const wrap = document.querySelector('.mainwrap'), top = wrap ? Math.max(0, wrap.getBoundingClientRect().top) : 0;
    for (const el of cards){
      const r = place(el, top + 6); if (!r) continue;
      let p = piles.get(el);
      if (!p || Math.abs(p.width - r.width) > 12) piles.set(el, p = makePile(r.width));
      for (let i = 0; i < p.cur.length; i++) p.cur[i] = Math.min(p.goal[i], p.cur[i] + p.goal[i] * p.speed * dt);
      p.left = r.left + INSET; p.base = r.top + 1; p.gap = (r.width - INSET * 2) / (p.cur.length - 1); p.seen = last;
      const gr = g.createLinearGradient(0, p.base - 9, 0, p.base + 2);
      gr.addColorStop(0, light ? '#ffffff' : '#f7f9fd'); gr.addColorStop(1, light ? '#c3d2ea' : '#b9c4da');
      g.globalAlpha = 1; g.fillStyle = gr; cap(p.left, p.base, p.cur, p.gap);
      g.shadowColor = light ? 'rgba(70,95,140,.28)' : 'rgba(0,0,0,.35)'; g.shadowBlur = 4; g.shadowOffsetY = 2; g.fill();
      g.shadowColor = 'transparent';
    }
  }
  /* brushing: the snow near the pointer's path comes off the card, falls and fades away */
  function brush(x, y, vx){
    for (const el of cards){
      const p = piles.get(el);
      if (!p || last - p.seen > 100) continue;
      for (let i = 0; i < p.cur.length; i++){
        const px = p.left + i * p.gap;
        if (Math.abs(px - x) > 16 || y < p.base - p.cur[i] - 12 || y > p.base + 12 || p.cur[i] < 1.2) continue;
        for (let k = 0; k < Math.ceil(p.cur[i] / 3) && chunks.length < 300; k++)
          chunks.push({x: px + rnd(-4, 4), y: p.base - rnd(0, p.cur[i]), vx: vx * rnd(.08, .25) + rnd(-30, 30),
            vy: rnd(-70, 10), r: rnd(1.2, 3), life: rnd(.7, 1.4)});
        p.cur[i] = 0;
      }
    }
  }
  function move(x, y){
    if (root.dataset.snow !== 'on') return;
    const now = performance.now();
    if (prev && now - prev.t < 120){
      const d = Math.hypot(x - prev.x, y - prev.y), steps = Math.max(1, Math.ceil(d / 10));
      const vx = Math.max(-500, Math.min(500, (x - prev.x) / Math.max(.016, (now - prev.t) / 1000)));
      for (let s = 1; s <= steps; s++) brush(prev.x + (x - prev.x) * s / steps, prev.y + (y - prev.y) * s / steps, vx);
    } else brush(x, y, 0);
    prev = {x, y, t: now};
  }
  addEventListener('pointermove', e => { if (e.pointerType !== 'touch') move(e.clientX, e.clientY); }, {passive: true});
  addEventListener('touchstart', e => { prev = null; const t = e.touches[0]; move(t.clientX, t.clientY); }, {passive: true});
  addEventListener('touchmove', e => { const t = e.touches[0]; move(t.clientX, t.clientY); }, {passive: true});

  const dot = (s, x, y, r, a) => { g.globalAlpha = a; g.drawImage(s, x - r * 1.5, y - r * 1.5, r * 3, r * 3); };
  function tick(t){
    const dt = Math.min((t - last) / 1000 || 0, .05); last = t; clock += dt;
    if (t > scanAt){ scanAt = t + 500; cards = [...document.querySelectorAll('.card, .stat')].filter(e => !e.closest('[hidden]')); }
    g.clearRect(0, 0, w, h);
    drawPiles(dt);
    const s = sprite(), wind = windAt(clock);
    chunks = chunks.filter(c => {
      c.vy += 420 * dt; c.x += c.vx * dt; c.y += c.vy * dt; c.vx *= 1 - dt * 1.5; c.life -= dt;
      if (c.life <= 0 || c.y > h) return false;
      dot(s, c.x, c.y, c.r, Math.min(1, c.life * 2));
      return true;
    });
    for (const f of flakes){
      f.p += dt * f.f;
      f.y += f.v * (1 + .12 * Math.sin(f.p * 2)) * dt;
      f.x += (wind * f.wind + Math.cos(f.p) * f.s) * dt;
      if (f.y > h + 8) Object.assign(f, flake(f.layer, -8));
      if (f.x > w + 8) f.x -= w + 16; else if (f.x < -8) f.x += w + 16;
      dot(s, f.x, f.y, f.r, f.a);
    }
    frame = requestAnimationFrame(tick);
  }
  function setSnow(on){
    root.dataset.snow = on ? 'on' : 'off'; cv.hidden = !on;
    cancelAnimationFrame(frame); last = performance.now(); scanAt = 0; chunks = [];
    if (on){ size(); frame = requestAnimationFrame(tick); }
    $$('.js-snow').forEach(b => b.setAttribute('aria-pressed', on));
  }
  let saved = null;
  try { saved = localStorage.getItem('meowie_snow'); } catch {}
  setSnow(saved ? saved === 'on' : !matchMedia('(prefers-reduced-motion: reduce)').matches);
  addEventListener('resize', () => { if (root.dataset.snow === 'on') size(); });
  $$('.js-snow').forEach(b => b.onclick = () => {
    const on = root.dataset.snow !== 'on';
    setSnow(on);
    try { localStorage.setItem('meowie_snow', on ? 'on' : 'off'); } catch {}
  });
})();
