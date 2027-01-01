
const $ = s => document.querySelector(s), $$ = s => [...document.querySelectorAll(s)];
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const ic = (n, c = '') => `<svg class="ic ${c}" aria-hidden="true"><use href="#i-${n}"/></svg>`;
/* bidi-isolate a value: numbers + latin units (7 ms / 88 MiB / 512 GiB) never scramble inside RTL text;
   pure-Persian values keep their RTL order because <bdi dir=auto> follows the first strong character */
const bdi = v => `<bdi dir="auto">${esc(v)}</bdi>`;

const tile = (icon, label, value, cls = '') => `<div class="stat ${cls}"><span>${ic(icon, 'lg')}</span><div><b>${bdi(value)}</b><small>${esc(label)}</small></div></div>`;

/* ---------- update in place: only the nodes that really changed are touched (scroll, focus, images survive) ---------- */
const morphHooks = {before: () => {}, after: () => {}};
function setH(el, html){
  if (el._h === html) return;
  el._h = html;
  const t = document.createElement('template'); t.innerHTML = html;
  morphHooks.before(el); morphKids(el, t.content); morphHooks.after(el);
}
function morphKids(old, neu){
  const keyed = new Map();
  for (const c of old.children) if (c.dataset.key) keyed.set(c.dataset.key, c);
  let cur = old.firstChild;
  for (const n of [...neu.childNodes]){
    const key = n.nodeType === 1 ? n.dataset.key : '';
    let o = key ? keyed.get(key) : cur;
    if (key) keyed.delete(key);
    else if (o?.nodeType === 1 && o.dataset.key) o = null;
    if (!o || o.nodeName !== n.nodeName || (n.nodeType === 1 && o.dataset.still !== n.dataset.still)){ old.insertBefore(n, cur); continue; }
    if (o === cur) cur = o.nextSibling; else old.insertBefore(o, cur);
    morphNode(o, n);
  }
  while (cur){ const next = cur.nextSibling; cur.remove(); cur = next; }
}
function morphNode(o, n){
  if (o.nodeType !== 1){ if (o.nodeValue !== n.nodeValue) o.nodeValue = n.nodeValue; return; }
  if (o.dataset.still) return;                                  /* gift picture already drawn */
  for (const a of [...o.attributes]) if (!n.hasAttribute(a.name)) o.removeAttribute(a.name);
  for (const a of n.attributes) if (o.getAttribute(a.name) !== a.value) o.setAttribute(a.name, a.value);
  if (o.tagName === 'INPUT'){ o.checked = n.hasAttribute('checked'); return; }
  if (o.tagName === 'SELECT' && document.activeElement === o) return;
  const value = o.tagName === 'SELECT' ? n.value : null;
  morphKids(o, n);
  if (value !== null) o.value = value;
}

/* ---------- theme ---------- */
const darkMq = matchMedia('(prefers-color-scheme: dark)');
function applyTheme(mode){                              /* light | dark | system */
  const t = mode === 'system' ? (darkMq.matches ? 'dark' : 'light') : mode;
  Object.assign(document.documentElement.dataset, {theme: t, themeMode: mode});
  $$('.js-theme').forEach(b => b.innerHTML = ic(t === 'dark' ? 'sun' : 'moon'));
  $$('[data-theme-set]').forEach(b => b.classList.toggle('on', b.dataset.themeSet === mode));
  try { localStorage.setItem('meowie_theme', mode); } catch {}
}
/* the new theme spreads as a circle from the pressed button (View Transitions; plain switch where unsupported) */
function switchTheme(mode, from){
  const now = document.documentElement.dataset.theme;
  const next = mode === 'system' ? (darkMq.matches ? 'dark' : 'light') : mode;
  if (next === now || !document.startViewTransition || matchMedia('(prefers-reduced-motion: reduce)').matches) return applyTheme(mode);
  const b = from.getBoundingClientRect(), x = b.left + b.width / 2, y = b.top + b.height / 2;
  const r = Math.hypot(Math.max(x, innerWidth - x), Math.max(y, innerHeight - y));
  document.startViewTransition(() => applyTheme(mode)).ready.then(() => document.documentElement.animate(
    {clipPath: [`circle(0px at ${x}px ${y}px)`, `circle(${r}px at ${x}px ${y}px)`]},
    {duration: 700, easing: 'cubic-bezier(.65,0,.25,1)', pseudoElement: '::view-transition-new(root)'})).catch(() => {});
}
$$('.js-theme').forEach(b => b.onclick = () => switchTheme(document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark', b));
$$('[data-theme-set]').forEach(b => b.onclick = () => switchTheme(b.dataset.themeSet, b));
darkMq.addEventListener('change', () => { if (document.documentElement.dataset.themeMode === 'system') applyTheme('system'); });
applyTheme(document.documentElement.dataset.themeMode || 'light');

/* ---------- top bar: popovers and shortcuts ---------- */
document.addEventListener('click', e => {
  const opener = e.target.closest('[data-pop]'), inside = e.target.closest('.pop'), to = e.target.closest('[data-go]');
  $$('.pop').forEach(p => { if (opener && p.id === opener.dataset.pop) p.hidden = !p.hidden; else if (p !== inside || to) p.hidden = true; });
  if (to) go(to.dataset.go);
});
document.addEventListener('keydown', e => { if (e.key === 'Escape') $$('.pop').forEach(p => p.hidden = true); });

/* ---------- toasts: a stack — several results can be on screen at once; click one to dismiss it ---------- */
const toastBox = $('#toasts');
function toast(msg, bad, ms){
  if (!toastBox) return;
  const t = document.createElement('div');
  t.className = 'toast' + (bad ? ' bad' : '');
  t.innerHTML = ic(bad ? 'alert' : 'check', 'sm') + '<span>' + esc(msg) + '</span>';
  toastBox.appendChild(t);
  requestAnimationFrame(() => t.classList.add('in'));
  const kill = () => { if (!t.isConnected) return; t.classList.remove('in'); setTimeout(() => t.remove(), 250); };
  t.onclick = kill;
  while (toastBox.children.length > 4) toastBox.firstChild.remove();
  setTimeout(kill, ms || 3600);
}

/* ---------- copy to clipboard: also works on plain HTTP (the panel is served from IP:port, where navigator.clipboard does not exist) ---------- */
async function copyText(text){
  text = String(text);
  try { if (navigator.clipboard && window.isSecureContext){ await navigator.clipboard.writeText(text); return true; } } catch {}
  const ta = document.createElement('textarea');
  ta.value = text; ta.setAttribute('readonly', '');
  ta.style.cssText = 'position:fixed;top:0;left:0;width:1px;height:1px;opacity:0;pointer-events:none';
  document.body.appendChild(ta);
  const prev = document.activeElement;
  ta.focus(); ta.select(); ta.setSelectionRange(0, text.length);
  let ok = false;
  try { ok = document.execCommand('copy'); } catch {}
  ta.remove();
  try { prev && prev.focus && prev.focus(); } catch {}
  return ok;
}

/* ---------- api: every request has its own timeout, one silent retry for transient drops
   (half-open mobile / Wi-Fi / proxy), then a readable Persian error ---------- */
const NO_SERVER = () => t('no_server');
async function _fetchOnce(path, opts, ms){
  const c = new AbortController();
  const t = setTimeout(() => c.abort(new DOMException('timeout', 'TimeoutError')), ms);
  try { return await fetch(path, {...opts, signal: c.signal}); }
  finally { clearTimeout(t); }
}
async function api(path, method = 'GET', body, raw){
  const opts = {method, credentials:'same-origin',
    headers: raw ? {'X-Panel':'1'} : {'X-Panel':'1','Content-Type':'application/json'},
    body: raw ? body : (body ? JSON.stringify(body) : undefined)};
  let r;
  try { r = await _fetchOnce(path, opts, 12000); }
  catch(e){                                                    /* one retry: only network-level failures */
    try { r = await _fetchOnce(path, opts, 20000); }
    catch { throw new Error(NO_SERVER()); }
  }
  if (r.status === 401 && path !== '/api/auth/login'){ showLogin(); throw new Error('unauthorized'); }
  let j; try { j = await r.json(); } catch { j = {ok:false, error:NO_SERVER()}; }
  if (!j.ok) throw new Error(j.error || t('api_err'));
  return j;
}

/* ---------- confirm dialog ---------- */
function ask({title, text, actions}){
  return new Promise(res => {
    const m = $('#mCf'); $('#cfT').textContent = title; $('#cfP').textContent = text || '';
    const box = $('#cfA'); box.innerHTML = '';
    const done = v => { m.hidden = true; document.removeEventListener('keydown', onKey, true); res(v); };
    const onKey = e => { if (e.key === 'Escape'){ e.stopPropagation(); done(null); } };
    actions.forEach(a => { const b = document.createElement('button'); b.className = 'btn ' + (a.cls || ''); b.textContent = a.label; b.onclick = () => done(a.value); box.appendChild(b); });
    document.addEventListener('keydown', onKey, true);
    m.hidden = false; box.querySelector('button')?.focus();
  });
}

/* ---------- router (one page at a time, hash based) ---------- */
const OWNER_PAGES = ['accounts', 'transfer', 'ggroups', 'tree', 'gift', 'collection', 'fish', 'meow', 'admin', 'system', 'logs', 'backup', 'settings', 'cores', 'calendar', 'garden', 'ranking', 'points', 'bank', 'heist'];
let ROLE = 'owner';
const isViewer = () => ROLE === 'viewer';
let PAGES = OWNER_PAGES;
let page = 'accounts', profileUid = 0, teamId = '';
function applyRole(role){
  ROLE = role === 'viewer' ? 'viewer' : 'owner';
  document.body.dataset.role = ROLE;
  if ($('#tbName')) $('#tbName').textContent = ROLE === 'viewer' ? 'Viewer' : 'Admin';
  PAGES = isViewer() ? ['collection'] : OWNER_PAGES;
  $$('.vw-only').forEach(e => e.hidden = !isViewer());
  if (isViewer()){
    $('#gbTitle').textContent = t('viewer_title');
    $('#gbSub').textContent = t('viewer_sub');
  }
}
function go(p){ if (location.pathname !== '/' + p) history.pushState(null, '', '/' + p); route(); }
function route(){
  const old = (location.hash.match(/^#\/(\w+)/) || [])[1];          /* old «#/page» bookmarks still work */
  const p = old || location.pathname.slice(1);
  const one = !isViewer() && p.match(/^accounts\/(\d+)$/);
  profileUid = one ? +one[1] : 0;
  const team = !isViewer() && p.match(/^heist\/([0-9a-f]+)$/);
  teamId = team ? team[1] : '';
  page = one ? 'profile' : team ? 'team' : PAGES.includes(p) ? p : PAGES[0];
  const path = '/' + (one || team ? p : page);
  if (old || location.pathname !== path) history.replaceState(null, '', path);
  $$('.page').forEach(s => s.hidden = s.dataset.page !== page);
  $$('#nav a').forEach(a => a.classList.toggle('on', a.dataset.p === (page === 'profile' ? 'accounts' : page === 'team' ? 'heist' : page)));
  closePop(); palClose(); window.scrollTo(0, 0); document.querySelector('.mainwrap').scrollTop = 0;
  if (page === 'cores') setTimeout(loadCores, 0);
  if (page === 'logs'){ logErr = 0; setNavErr(); box.scrollTop = box.scrollHeight; }
  if (page === 'settings') fillSettings();
  if (page === 'transfer') fillTransfer();
  if (page === 'ggroups'){ fillGG(); loadGW(); }
  if (page === 'tree') renderTree();
  if (page === 'backup') fillBackup();
  if (page === 'collection' || page === 'gift' || page === 'profile') loadCollection();
  renderProfile();
  if (page === 'admin') loadAdmin();
  stopSys(); if (page === 'system') startSys();
  window.dispatchEvent(new Event('page'));
}
$$('#nav a').forEach(a => {
  a.href = '/' + a.dataset.p;                                  /* open in a new tab works */
  a.onclick = e => { if (e.ctrlKey || e.metaKey || e.shiftKey) return; e.preventDefault(); go(a.dataset.p); };
});
window.addEventListener('popstate', route); window.addEventListener('hashchange', route);

/* ---------- command palette (Ctrl+K / ⌘K): jump to any page or account without touching the mouse ---------- */
/* page titles come from the nav keys: one source for both the sidebar and the palette */
const pal = document.createElement('div');
pal.id = 'pal'; pal.hidden = true;
pal.innerHTML = `<div class="palbox" role="dialog" aria-label="جستجوی سریع">
  <div class="palin">${ic('search')}<input id="palQ" placeholder="برو به صفحه یا اکانت…  (نام، آیدی، شماره)" data-ip="pal_ph" autocomplete="off" spellcheck="false"></div>
  <div class="pallist" id="palList"></div>
  <div class="palfoot"><span><b>↑↓</b> <span data-i="pal_key_sel">انتخاب</span></span><span><b>Enter</b> <span data-i="pal_key_open">باز کردن</span></span><span><b>Esc</b> <span data-i="pal_key_close">بستن</span></span></div></div>`;
document.body.appendChild(pal);
let palOpen_ = false, palSel = 0, palRows = [];
function palClose(){ pal.hidden = true; palOpen_ = false; pal.classList.remove('in'); $('#palBtn')?.classList.remove('on'); pal.querySelector('#palQ').value = ''; }
function palGo(row){
  palClose();
  if (row.kind === 'page') go(row.id);
  else { go('accounts/' + row.id); }
}
function palRender(){
  const q = pal.querySelector('#palQ').value.trim().toLowerCase();
  const hit = s => !q || String(s ?? '').toLowerCase().includes(q);
  palRows = [];
  if (!isViewer()) for (const p of PAGES){ const ttl = t('nav_' + p); if (hit(ttl) || hit(p)) palRows.push({kind:'page', id:p, t:ttl || p, icn:palIcon(p), tag:t('pal_page')}); }
  for (const a of accs) if (hit(a.name) || hit(a.uid) || hit(a.phone) || hit(a.chat))
    palRows.push({kind:'acc', id:a.uid, t:a.name || (t('pal_acc') + ' ' + a.uid), icn:'users', tag:t('pal_acc'), sub:String(a.uid)});
  palRows = palRows.slice(0, 12);
  palSel = Math.min(palSel, Math.max(0, palRows.length - 1));
  pal.querySelector('#palList').innerHTML = palRows.map((r, i) =>
    `<button type="button" class="${i === palSel ? 'on' : ''}" data-i="${i}">${ic(r.icn, 'sm')}<span class="t">${esc(r.t)}</span><small>${r.sub ? `<bdi class="ltr">${esc(r.sub)}</bdi> · ` : ''}${r.tag}</small>${ic('chev', 'sm go')}</button>`).join('')
    || `<div class="palempty">${t('pal_empty')}</div>`;
}
const palIcon = p => ({heist:'heist', points:'points', bank:'bank', accounts:'users', fish:'nav-fish', meow:'paw', transfer:'nav-transfer', logs:'nav-logs', backup:'nav-backup', settings:'nav-settings', system:'zap', cores:'refresh', calendar:'cal', garden:'leaf', ranking:'candy-cross', tree:'tree', gift:'nav-gift', collection:'nav-gift', ggroups:'nav-ggroups', admin:'shield'})[p] || 'search';
function palShow(){
  if ($('#app').hidden) return;
  pal.hidden = false; palOpen_ = true; palSel = 0;
  requestAnimationFrame(() => pal.classList.add('in'));
  $('#palBtn')?.classList.add('on');
  palRender();
  setTimeout(() => pal.querySelector('#palQ').focus(), 30);
}
pal.addEventListener('mousedown', e => { if (e.target === pal) palClose(); });
pal.addEventListener('click', e => { const b = e.target.closest('button[data-i]'); if (b) palGo(palRows[+b.dataset.i]); });
pal.addEventListener('input', () => { palSel = 0; palRender(); });
pal.addEventListener('keydown', e => {
  if (e.key === 'Escape'){ e.stopPropagation(); palClose(); }
  else if (e.key === 'ArrowDown'){ e.preventDefault(); palSel = Math.min(palSel + 1, palRows.length - 1); palRender(); }
  else if (e.key === 'ArrowUp'){ e.preventDefault(); palSel = Math.max(palSel - 1, 0); palRender(); }
  else if (e.key === 'Enter' && palRows[palSel]){ e.preventDefault(); palGo(palRows[palSel]); }
});
if ($('#palBtn')) $('#palBtn').onclick = palShow;
document.addEventListener('keydown', e => {
  if ((e.ctrlKey || e.metaKey) && !e.altKey && !e.shiftKey && (e.key === 'k' || e.key === 'K' || e.key === 'پ')){
    e.preventDefault(); palOpen_ ? palClose() : palShow();
  }
});

/* ---------- auth ---------- */
let pollT = null, logT = null, tickT = null;
function showLogin(){
  $('#app').hidden = true; $('#login').hidden = false;
  palClose();
  stopLive(); stopSys();
  clearInterval(pollT); clearInterval(logT); clearInterval(tickT);
  $$('.modal').forEach(m => m.hidden = true);
  setTimeout(() => $('#pw').focus(), 50);
}
function showApp(role){
  applyRole(role);
  $('#login').hidden = true; $('#app').hidden = false;
  clearInterval(pollT); clearInterval(logT); clearInterval(tickT);
  if (isViewer()){                       /* the limited admin never touches status / logs / accounts */
    route();
    pollT = setInterval(() => { if (page === 'collection' && !document.hidden) loadCollection(); }, 8000);
    return;
  }
  route(); refresh(); pollLogs(); startLive();
  /* slow safety-net polling: it only works when the push stream is down or silent */
  pollT = setInterval(() => { if (!document.hidden && (!sseOn || Date.now() - lastRef > 8000)) refresh(); }, 2000);
  logT = setInterval(() => { if (!document.hidden && (!sseOn || Date.now() - lastPush > 8000)) pollLogs(); }, 2000);
  tickT = setInterval(tick, 250);
}
/* show / hide the admin password while typing it */
$('#pwEye').onclick = () => {
  const p = $('#pw'), show = p.type === 'password';
  p.type = show ? 'text' : 'password';
  $('#pwEye').classList.toggle('on', show);
  p.focus();
};
$('#loginForm').addEventListener('submit', async e => {
  e.preventDefault();
  $('#loginErr').textContent = ''; $('#loginBtn').disabled = true; $('#loginBtn').classList.add('busy');
  try {
    const r = await api('/api/auth/login', 'POST', {password: $('#pw').value});
    $('#pw').value = '';
    if (r.ver && window.__VER && r.ver !== window.__VER){ location.reload(); return; }   /* a newer build is waiting */
    window.__VER = r.ver;               /* from now on this tab knows which build it runs (auto-reload check) */
    showApp(r.role);
  }
  catch(err){
    $('#loginErr').textContent = err.message;
    const f = $('#loginForm');                       /* the card shakes so «wrong password» is felt, not only read */
    f.classList.remove('shake'); void f.offsetWidth; f.classList.add('shake');
  }
  $('#loginBtn').disabled = false; $('#loginBtn').classList.remove('busy');
});
['keydown', 'keyup'].forEach(ev => $('#pw').addEventListener(ev, e => { if (e.getModifierState) $('#capsHint').hidden = !e.getModifierState('CapsLock'); }));
$('#pw').addEventListener('input', () => { $('#loginErr').textContent = ''; });
$$('.js-out').forEach(b => b.onclick = async () => { try { await api('/api/auth/logout', 'POST'); } catch{} showLogin(); });

/* big numbers: 1151514 -> 1.151M · 1658887500 -> 1.658B (cut, never rounded up); below a million as it is */
function short(v){
  const n = +String(v ?? '').replace(/[,٬]/g, '') || 0, a = Math.abs(n);
  const [d, unit] = a >= 1e9 ? [1e9, 'B'] : a >= 1e6 ? [1e6, 'M'] : [0, ''];
  return d ? (Math.trunc(n / (d / 1000)) / 1000).toFixed(3) + unit : n.toLocaleString('en-US');
}
