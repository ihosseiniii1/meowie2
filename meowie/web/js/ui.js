/* ---------- UI v2: motion (entrance, spotlight, ripple, dock), page-header icons, settings quick links ---------- */
(() => {
  /* every page header carries the icon of its menu entry (follows the icon pack) */
  const decorate = () => {
    $$('.page[data-page]').forEach(p => {
      const head = p.querySelector('.ph'), use = $(`#nav a[data-p="${p.dataset.page}"] use`);
      if (!head || !use) return;
      let ic = head.querySelector('.ph-ic');
      if (!ic){ head.insertAdjacentHTML('afterbegin', '<svg class="ic ph-ic"><use/></svg>'); ic = head.firstElementChild; }
      ic.firstElementChild.setAttribute('href', use.getAttribute('href'));
    });
    const grid = $('.page[data-page="settings"] .sgrid');
    if (!grid) return;
    let bar = $('.jump');
    if (!bar){ bar = document.createElement('div'); bar.className = 'jump'; grid.before(bar); }
    bar.replaceChildren(...[...grid.querySelectorAll('.card > h2')].map(h => {
      const b = document.createElement('button'); b.type = 'button'; b.className = 'btn sm'; b.textContent = h.textContent.trim();
      b.onclick = () => h.parentElement.scrollIntoView({behavior: 'smooth', block: 'start'});
      return b;
    }));
  };
  const calm = matchMedia('(prefers-reduced-motion: reduce)');
  /* cards of the opened page come in one after another; the class is removed so live re-renders don't replay it */
  const enter = () => $$(`.page[data-page="${page}"] :is(.ph,.stat,.card,.rk-board)`).filter(e => e.offsetParent).slice(0, 14).forEach((e, i) => {
    e.style.setProperty('--i', i); e.classList.add('in');
    e.addEventListener('animationend', () => e.classList.remove('in'), {once: true});
  });
  window.addEventListener('page', () => setTimeout(enter));
  document.addEventListener('pointermove', e => {
    const c = e.target.closest?.('.card,.stat');
    if (c){ const r = c.getBoundingClientRect(); c.style.setProperty('--mx', e.clientX - r.left + 'px'); c.style.setProperty('--my', e.clientY - r.top + 'px'); }
  });
  document.addEventListener('pointerdown', e => {
    const b = e.target.closest('.btn');
    if (!b || calm.matches) return;
    const r = b.getBoundingClientRect(), d = document.createElement('i');
    d.className = 'rip'; d.style.left = e.clientX - r.left + 'px'; d.style.top = e.clientY - r.top + 'px';
    b.append(d); setTimeout(() => d.remove(), 600);
  });
  /* dock magnification (desktop) */
  const dock = $('#nav');
  dock.addEventListener('pointermove', e => {
    if (innerWidth <= 860 || calm.matches) return;
    $$('#nav a').forEach(a => { const r = a.getBoundingClientRect(); a.style.setProperty('--s', 1 + .45 * Math.max(0, 1 - Math.abs(e.clientX - r.left - r.width / 2) / 120)); });
  });
  dock.addEventListener('pointerleave', () => $$('#nav a').forEach(a => a.style.removeProperty('--s')));
  decorate(); enter();
  window.addEventListener('page', decorate);
  document.addEventListener('click', e => { if (e.target.closest('[data-pack],.js-lang')) setTimeout(decorate); });
})();
