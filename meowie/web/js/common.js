
const $ = s => document.querySelector(s), $$ = s => [...document.querySelectorAll(s)];
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const ic = (n, c = '') => `<svg class="ic ${c}" aria-hidden="true"><use href="#i-${n}"/></svg>`;

const tile = (icon, label, value, cls = '') => `<div class="stat ${cls}"><span>${ic(icon, 'lg')}</span><div><b>${value}</b><small>${label}</small></div></div>`;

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
function applyTheme(t){
  document.documentElement.dataset.theme = t;
  $$('.js-theme').forEach(b => b.innerHTML = ic(t === 'dark' ? 'sun' : 'moon'));
  try { localStorage.setItem('meowie_theme', t); } catch {}
}
$$('.js-theme').forEach(b => b.onclick = () => applyTheme(document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark'));
applyTheme(document.documentElement.dataset.theme || 'dark');

/* ---------- toast ---------- */
let toastT;
function toast(msg, bad){
  const t = $('#toast'); t.innerHTML = ic(bad ? 'alert' : 'check', 'sm') + '<span>' + esc(msg) + '</span>';
  t.className = 'show' + (bad ? ' bad' : '');
  clearTimeout(toastT); toastT = setTimeout(() => t.className = '', 3400);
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

/* ---------- api ---------- */
const NO_SERVER = 'سرور پنل جواب نمی‌دهد. مطمئن شو برنامه در حال اجراست و صفحه را از آدرس سرور باز کرده‌ای (نه با دوبار کلیک روی index.html).';
async function api(path, method = 'GET', body, raw){
  const r = await fetch(path, {method, credentials:'same-origin',
    headers: raw ? {'X-Panel':'1'} : {'X-Panel':'1','Content-Type':'application/json'},
    body: raw ? body : (body ? JSON.stringify(body) : undefined)});
  if (r.status === 401 && path !== '/api/auth/login'){ showLogin(); throw new Error('unauthorized'); }
  let j; try { j = await r.json(); } catch { j = {ok:false, error:NO_SERVER}; }
  if (!j.ok) throw new Error(j.error || 'خطا');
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
const OWNER_PAGES = ['accounts', 'transfer', 'ggroups', 'tree', 'gift', 'collection', 'fish', 'meow', 'admin', 'system', 'logs', 'backup', 'settings', 'cores'];
let ROLE = 'owner';
const isViewer = () => ROLE === 'viewer';
let PAGES = OWNER_PAGES;
let page = 'accounts', profileUid = 0;
function applyRole(role){
  ROLE = role === 'viewer' ? 'viewer' : 'owner';
  document.body.dataset.role = ROLE;
  PAGES = isViewer() ? ['collection'] : OWNER_PAGES;
  $$('.vw-only').forEach(e => e.hidden = !isViewer());
  if (isViewer()){
    $('#gbTitle').textContent = 'گیفت‌ها';
    $('#gbSub').textContent = 'لیدربرد ارزش گیفت‌ها و گیفت باکس میویی (فقط مشاهده). روی هر گیفت بزن تا ببینی.';
  }
}
function go(p){ if (location.pathname !== '/' + p) history.pushState(null, '', '/' + p); route(); }
function route(){
  const old = (location.hash.match(/^#\/(\w+)/) || [])[1];          /* old «#/page» bookmarks still work */
  const p = old || location.pathname.slice(1);
  const one = !isViewer() && p.match(/^accounts\/(\d+)$/);
  profileUid = one ? +one[1] : 0;
  page = one ? 'profile' : PAGES.includes(p) ? p : PAGES[0];
  const path = '/' + (one ? p : page);
  if (old || location.pathname !== path) history.replaceState(null, '', path);
  $$('.page').forEach(s => s.hidden = s.dataset.page !== page);
  $$('#nav a').forEach(a => a.classList.toggle('on', a.dataset.p === (page === 'profile' ? 'accounts' : page)));
  closePop(); window.scrollTo(0, 0); document.querySelector('.mainwrap').scrollTop = 0;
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

/* ---------- auth ---------- */
let pollT = null, logT = null, tickT = null;
function showLogin(){
  $('#app').hidden = true; $('#login').hidden = false;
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
$('#loginForm').addEventListener('submit', async e => {
  e.preventDefault();
  $('#loginErr').textContent = ''; $('#loginBtn').disabled = true;
  try { const r = await api('/api/auth/login', 'POST', {password: $('#pw').value}); $('#pw').value = ''; showApp(r.role); }
  catch(err){ $('#loginErr').textContent = err.message; }
  $('#loginBtn').disabled = false;
});
$$('.js-out').forEach(b => b.onclick = async () => { try { await api('/api/auth/logout', 'POST'); } catch{} showLogin(); });

/* big numbers: 1151514 -> 1.151M · 1658887500 -> 1.658B (cut, never rounded up); below a million as it is */
function short(v){
  const n = +String(v ?? '').replace(/[,٬]/g, '') || 0, a = Math.abs(n);
  const [d, unit] = a >= 1e9 ? [1e9, 'B'] : a >= 1e6 ? [1e6, 'M'] : [0, ''];
  return d ? (Math.trunc(n / (d / 1000)) / 1000).toFixed(3) + unit : n.toLocaleString('en-US');
}
