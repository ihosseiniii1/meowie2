
/* ---------- snow: falling flakes, piles that grow on the cards (every one different), brush them off to the ground ---------- */
(() => {
  const root = document.documentElement, cv = document.createElement('canvas'), g = cv.getContext('2d');
  cv.id = 'snow'; cv.setAttribute('aria-hidden', 'true'); document.body.appendChild(cv);
  const STEP = 7, INSET = 7, GROUND_MAX = 26;
  const rnd = (a, b) => a + Math.random() * (b - a);
  const piles = new WeakMap();
  let w = 0, h = 0, flakes = [], chunks = [], ground = [], cards = [], frame = 0, last = 0, scanAt = 0, prev = null;

  const flake = y => ({x: rnd(0, w), y: y ?? rnd(0, h), r: rnd(.6, 2.4), v: rnd(14, 42), p: rnd(0, 6.3), a: rnd(.25, .8)});
  function size(){
    const d = Math.min(devicePixelRatio || 1, 2);
    w = innerWidth; h = innerHeight; cv.width = w * d; cv.height = h * d; g.setTransform(d, 0, 0, d, 0, 0);
    flakes = Array.from({length: Math.min(130, Math.round(w * h / 11000))}, () => flake());
    ground = new Array(Math.ceil(w / STEP) + 1).fill(0);
  }

  /* one pile: its own final shape (height, bumps, ripples), filling speed and starting amount */
  function makePile(width){
    const n = Math.max(3, Math.round((width - INSET * 2) / STEP) + 1), max = rnd(15, 25), phase = rnd(0, 6.3), wave = rnd(.18, .6);
    const bumps = Array.from({length: 1 + Math.floor(rnd(0, 3))}, () => ({c: rnd(.08, .92) * n, s: rnd(3, 9), a: rnd(.35, 1)}));
    const goal = Array.from({length: n}, (_, i) => {
      let v = max * (.48 + .12 * Math.sin(i * wave + phase) + .07 * Math.sin(i * wave * 2.7)) + rnd(-.5, .5);
      for (const b of bumps) v += max * b.a * .7 * Math.exp(-(((i - b.c) / b.s) ** 2));
      return Math.max(1, v * Math.min(1, Math.min(i, n - 1 - i) / 3 + .15));      // thin at both ends
    });
    const fill = rnd(.45, .8);
    return {width, goal, cur: goal.map(v => v * fill), speed: rnd(.008, .024)};
  }

  /* where the card is, only while its top edge is really visible (not scrolled away, not under a dialog or bar) */
  function place(el){
    const r = el.getBoundingClientRect();
    if (r.width < 60 || r.top < 0 || r.top > h) return null;
    const hit = [.2, .5, .8].some(k => el.contains(document.elementFromPoint(r.left + r.width * k, r.top + 3)));
    return hit ? r : null;
  }

  function shape(left, base, heights, gap){
    g.beginPath(); g.moveTo(left, base);
    let x = left, y = base - heights[0];
    g.lineTo(x, y);
    for (let i = 1; i < heights.length; i++){
      const nx = left + i * gap, ny = base - heights[i];
      g.quadraticCurveTo(x, y, (x + nx) / 2, (y + ny) / 2); x = nx; y = ny;
    }
    g.lineTo(x, y); g.lineTo(x, base); g.closePath();
  }
  function paint(left, base, heights, gap){
    const light = root.dataset.theme === 'light';
    g.globalAlpha = 1;
    g.fillStyle = light ? '#aebfd8' : '#bcc4d3'; shape(left, base + 2.5, heights.map(v => v > .4 ? v + .5 : 0), gap); g.fill();
    g.fillStyle = light ? '#fff' : '#eceef2'; shape(left, base, heights, gap); g.fill();
  }

  function drawPiles(dt){
    for (const el of cards){
      const r = place(el); if (!r) continue;
      let p = piles.get(el);
      if (!p || Math.abs(p.width - r.width) > 12) piles.set(el, p = makePile(r.width));
      for (let i = 0; i < p.cur.length; i++) p.cur[i] = Math.min(p.goal[i], p.cur[i] + p.goal[i] * p.speed * dt);
      p.left = r.left + INSET; p.base = r.top + 2; p.gap = (r.width - INSET * 2) / (p.cur.length - 1); p.seen = last;
      paint(p.left, p.base, p.cur, p.gap);
    }
  }

  /* brushing: everything near the pointer's path comes off the pile and falls */
  function brush(x, y, vx){
    for (const el of cards){
      const p = piles.get(el);
      if (!p || last - p.seen > 100) continue;
      for (let i = 0; i < p.cur.length; i++){
        const px = p.left + i * p.gap;
        if (Math.abs(px - x) > 16 || y < p.base - p.cur[i] - 12 || y > p.base + 12 || p.cur[i] < 1.5) continue;
        const bits = Math.min(5, Math.ceil(p.cur[i] / 3));
        for (let k = 0; k < bits && chunks.length < 600; k++)
          chunks.push({x: px + rnd(-4, 4), y: p.base - rnd(0, p.cur[i]), vx: vx * rnd(.1, .35) + rnd(-35, 35),
            vy: rnd(-90, 10), r: rnd(1.4, 3.6)});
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

  /* the ground: the bottom of the window (on phones: the top of the bottom bar); it slowly melts */
  function floorY(){
    const bar = document.querySelector('.side');
    if (bar && getComputedStyle(bar).position === 'fixed'){ const r = bar.getBoundingClientRect(); if (r.height) return r.top; }
    return h;
  }
  function drawChunks(dt){
    const floor = floorY();
    g.fillStyle = root.dataset.theme === 'light' ? '#9db2d1' : '#eceef2'; g.globalAlpha = .95;
    chunks = chunks.filter(c => {
      c.vy += 620 * dt; c.x += c.vx * dt; c.y += c.vy * dt; c.vx *= 1 - dt;
      const col = Math.max(0, Math.min(ground.length - 1, Math.round(c.x / STEP)));
      if (c.y >= floor - ground[col]){
        for (const [o, k] of [[-2, .12], [-1, .22], [0, .32], [1, .22], [2, .12]])
          if (ground[col + o] !== undefined) ground[col + o] = Math.min(GROUND_MAX, ground[col + o] + c.r * c.r * k * .5);
        return false;
      }
      g.beginPath(); g.arc(c.x, c.y, c.r, 0, 6.3); g.fill();
      return true;
    });
    let any = false;
    for (let i = 0; i < ground.length; i++){ ground[i] = Math.max(0, ground[i] - dt * (.25 + ground[i] * .012)); if (ground[i] > .3) any = true; }
    if (any) paint(0, floor, ground, STEP);
  }

  function tick(t){
    const dt = Math.min((t - last) / 1000 || 0, .05); last = t;
    if (t > scanAt){ scanAt = t + 500; cards = [...document.querySelectorAll('.card, .stat')]; }
    g.clearRect(0, 0, w, h);
    drawPiles(dt);
    drawChunks(dt);
    g.fillStyle = root.dataset.theme === 'light' ? '#8aa3c4' : '#fff';
    for (const f of flakes){
      f.y += f.v * dt; f.p += dt; f.x += Math.sin(f.p) * 9 * dt;
      if (f.y > h + 3) Object.assign(f, flake(-3));
      g.globalAlpha = f.a; g.beginPath(); g.arc(f.x, f.y, f.r, 0, 6.3); g.fill();
    }
    frame = requestAnimationFrame(tick);
  }
  function setSnow(on){
    root.dataset.snow = on ? 'on' : 'off'; cv.hidden = !on;
    cancelAnimationFrame(frame); last = 0; scanAt = 0; chunks = [];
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
