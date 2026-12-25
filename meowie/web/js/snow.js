/* ---------- snow: three depth layers of falling flakes, capped at every device's taste.
   The white PILES on top of the cards are gone (they looked like glitches on dark screens and
   cost CPU: every card was measured 60x per second). Nothing sticks anywhere any more. ---------- */
(() => {
  const root = document.documentElement, cv = document.createElement('canvas'), g = cv.getContext('2d');
  cv.id = 'snow'; cv.setAttribute('aria-hidden', 'true'); document.body.appendChild(cv);
  const rnd = (a, b) => a + Math.random() * (b - a);
  /* share, radius, fall speed (px/s), opacity, how much the wind moves it */
  const LAYERS = [[.55, .7, 1.5, 16, 30, .25, .55, .45], [.32, 1.5, 2.6, 30, 52, .45, .8, .8], [.13, 2.8, 4.6, 50, 80, .35, .75, 1.25]];
  const sprites = {};
  let w = 0, h = 0, flakes = [], frame = 0, last = 0, clock = 0;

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

  const dot = (s, x, y, r, a) => { g.globalAlpha = a; g.drawImage(s, x - r * 1.5, y - r * 1.5, r * 3, r * 3); };
  function tick(t){
    const dt = Math.min((t - last) / 1000 || 0, .05); last = t; clock += dt;
    g.clearRect(0, 0, w, h);
    const s = sprite(), wind = windAt(clock);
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
    cancelAnimationFrame(frame); last = performance.now();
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
