/* ---------- status ---------- */
let proxy = {}, skew = 0, accs = [], cards = new Map(), settings = {}, status_transfer = null, features = {}, filter = 'all', query = '';
const STATUS = {
  online:['آنلاین','on'], reconnecting:['اتصال مجدد…','wait'], offline:['آفلاین (سشن لود نشد)','bad'], nosession:['سشن حذف شده','bad']
};
const nowS = () => Date.now() / 1000 + skew;
function fmtLeft(ts){
  const d = Math.ceil((ts || 0) - nowS());
  if (!ts || d <= 0) return 'آماده';
  const h = Math.floor(d / 3600), m = Math.floor(d % 3600 / 60), s = d % 60, p = n => String(n).padStart(2, '0');
  return (h ? h + ':' : '') + p(m) + ':' + p(s);
}
/* one rule for every job timer (cards + fish / meow pages): why it is not counting, else the countdown */
function jobWhy(a, key){
  const own = key.split('_')[0];
  if (!a.running) return 'متوقف';
  if (a.status !== 'online') return 'آفلاین';
  if ((own === 'meow' || own === 'fish') && (settings[own + '_enabled'] === false || a[own + '_on'] === false)) return 'خاموش';
  if (['cal_at','snow_at','tree_at'].includes(key) && a.xmas_ok === false) return 'در انتظار سطح';
  return (a.jobs || {})[key] === 'run' ? 'در حال اجرا…' : '';
}
function setTimer(el, a, key){
  const why = jobWhy(a, key);
  if (why){ el.removeAttribute('data-ts'); setT(el, why); el.classList.remove('rdy'); return; }
  el.dataset.retry = (a.jobs || {})[key] === 'retry' ? '1' : '';
  setAttr(el, 'data-ts', String(+a[key] || 0)); setT(el, timerText(el));
}
function timerText(el){
  const t = fmtLeft(+el.dataset.ts);
  return el.dataset.retry && t !== 'آماده' ? 'خطا، دوباره ' + t : t === 'آماده' ? 'در نوبت' : t;
}
function tick(){
  document.querySelectorAll('[data-ts]').forEach(el => { const t = timerText(el); if (el.textContent !== t) el.textContent = t; el.classList.toggle('rdy', t === 'در نوبت'); });
}
const hue = uid => { let h = 0; for (const c of String(uid)) h = (h * 31 + c.charCodeAt(0)) % 360; return 220 + h % 50; };   // blue-violet only: same family as --acc
const isBad = a => a.status !== 'online' || !!a.need_level || !!a.gb_full;
const isRun = a => a.running && a.status === 'online';

/* «+1416…  🇨🇦 کانادا» */
function telHtml(phone, cc){
  if (!phone) return '';
  const num = `<bdi dir="ltr">+${esc(String(phone).replace(/\D/g, ''))}</bdi>`;
  return cc ? `${num} <span class="flag">${cc.flag}</span> ${esc(cc.name)}${cc.exact ? '' : ' (احتمالی)'}` : num;
}

/* The list shows only who the account is and how it is doing; everything else is on its own page (profile.js). */
function accPill(a){
  if (a.status !== 'online') return STATUS[a.status] || [a.status, 'off'];
  if (a.running && a.need_level) return ['قفل تا سطح ' + a.need_level, 'lock'];
  return a.running ? ['در حال اجرا', 'on'] : ['متوقف', ''];
}
function cardSkel(a){
  const h = hue(a.uid);
  return `<a class="acc" href="/accounts/${a.uid}">
    <span class="avw"><span class="av" data-f="av" style="background:linear-gradient(135deg,hsl(${h} 62% 58%),hsl(${h + 18} 58% 46%))"></span><i class="dot" data-f="dot"></i></span>
    <span class="who"><span class="nm" data-f="nm"></span><span class="id ltr">${a.uid}</span><span class="tel" data-f="tel"></span></span>
    <span class="gmark" data-f="gfull" title="جای گیفت‌ها پر است" hidden><svg class="ic"><use href="#i-nav-gift"/></svg></span>
    <span class="pill" data-f="pill"></span><i class="go"></i></a>`;
}

const setT = (el, v) => { v = String(v); if (el.textContent !== v) el.textContent = v; };
const setC = (el, v) => { if (el.className !== v) el.className = v; };
const setAttr = (el, k, v) => { if (el.getAttribute(k) !== v) el.setAttribute(k, v); };
const setDis = (el, v) => { if (el.disabled !== v) el.disabled = v; };
const setHid = (el, v) => { if (el.hidden !== v) el.hidden = v; };

function patchCard(c, a){
  const q = c.q, pill = accPill(a);
  setC(q.av.closest('.acc'), 'acc' + (a.gb_full || a.status !== 'online' ? ' warn' : ''));
  setT(q.av, (a.name || '?').trim().charAt(0).toUpperCase() || '?');
  setT(q.nm, a.name || '—');
  setH(q.tel, telHtml(a.phone, a.cc));
  setC(q.pill, 'pill ' + pill[1]); setT(q.pill, pill[0]); setC(q.dot, 'dot ' + pill[1]);
  setHid(q.gfull, !a.gb_full);
}

/* sort order of the account cards (kept in localStorage): default / by name / online first, issues on top */
let accSortKey = 'default';
try { accSortKey = localStorage.getItem('meowie_sort') || 'default'; } catch {}
const _cmpName = (x, y) => String(x.name || '').localeCompare(String(y.name || ''), 'fa');
function sortAccs(list){
  if (accSortKey === 'name') return [...list].sort(_cmpName);
  if (accSortKey === 'status') return [...list].sort((x, y) => (isRun(y) - isRun(x)) || (isBad(y) - isBad(x)) || _cmpName(x, y));
  return list;
}
function render(){
  const grid = $('#grid'), seen = new Set(), ordered = sortAccs(accs);
  accs.forEach(a => {
    seen.add(a.uid);
    let c = cards.get(a.uid);
    if (!c){
      const el = document.createElement('div');
      el.dataset.uid = a.uid; el.innerHTML = cardSkel(a);
      const q = {}; el.querySelectorAll('[data-f]').forEach(n => q[n.dataset.f] = n);
      c = {el, q, sig: ''}; cards.set(a.uid, c); grid.appendChild(el);
    }
    const sig = JSON.stringify([a.name, a.phone, a.status, a.running, a.need_level, a.gb_full]);
    if (c.sig !== sig){ c.sig = sig; patchCard(c, a); }
  });
  for (const [uid, c] of cards) if (!seen.has(uid)){ c.el.remove(); cards.delete(uid); }
  const want = ordered.map(a => cards.get(a.uid).el), cur = Array.from(grid.children);
  if (want.length !== cur.length || want.some((el, i) => el !== cur[i])) want.forEach(el => grid.appendChild(el));
  applyFilter();
  renderProfile();
  const sel = $('#logSel'), cur2 = sel.value, wantSel = ['0', ...accs.map(a => a.uid)].join(',');
  if (sel.dataset.sig !== wantSel){
    sel.dataset.sig = wantSel;
    sel.innerHTML = '<option value="0">همه‌ی اکانت‌ها</option>' + accs.map(a => `<option value="${a.uid}">${esc(a.name) || a.uid}</option>`).join('');
    sel.value = [...sel.options].some(o => o.value === cur2) ? cur2 : '0';
  }
}
function applyFilter(){
  const q = query.trim().toLowerCase();
  let shown = 0;
  accs.forEach(a => {
    const okF = filter === 'all' || (filter === 'run' && isRun(a)) || (filter === 'stop' && !isRun(a)) || (filter === 'bad' && isBad(a));
    const okQ = !q || [a.name, a.uid, a.chat, a.phone, a.cc && a.cc.name].some(v => String(v ?? '').toLowerCase().includes(q));
    const el = cards.get(a.uid)?.el; if (el) el.hidden = !(okF && okQ);
    if (okF && okQ) shown++;
  });
  const none = accs.length === 0, filtered = !none && shown === 0;
  $('#empty').hidden = !(none || filtered);
  $('#emptyT').textContent = none ? 'هنوز اکانتی اضافه نشده' : 'نتیجه‌ای پیدا نشد';
  $('#emptyP').textContent = none ? 'با شماره تلفن، QR یا فایل سشن، اولین اکانت را اضافه کن.' : 'فیلتر یا عبارت جستجو را تغییر بده.';
  $('#emptyAct').hidden = !none;
  $$('#ftabs button').forEach(b => b.classList.toggle('on', b.dataset.f === filter));
}
function renderCounts(){
  const bad = accs.filter(isBad).length, run = accs.filter(isRun).length;
  $('#cAll').textContent = accs.length; $('#cRun').textContent = run; $('#cStop').textContent = accs.filter(a => !isRun(a)).length;
  $('#cBad').textContent = bad; $('#cBad').classList.toggle('hot', bad > 0);
  $('#nAcc').textContent = accs.length;
  const on = accs.filter(a => a.status === 'online').length;
  $('#stats').hidden = !accs.length;
  const tiles = tile('users', 'کل اکانت‌ها', accs.length) + tile('wifi', 'آنلاین', on, 'ok') + tile('play', 'در حال اجرا', run, 'gold') + tile('alert', 'نیازمند توجه', bad, bad ? 'bad' : 'ok');
  if ($('#stats').dataset.sig !== tiles){ $('#stats').dataset.sig = tiles; $('#stats').innerHTML = tiles; }
  $('#accSub').textContent = accs.length ? `${accs.filter(a => a.status === 'online').length} آنلاین از ${accs.length} اکانت · ${run} در حال اجرا` : 'مدیریت و وضعیت لحظه‌ای همه‌ی اکانت‌ها';
}
$$('#ftabs button').forEach(b => b.onclick = () => { filter = b.dataset.f; applyFilter(); });
$('#q').addEventListener('input', e => { query = e.target.value; applyFilter(); });
if ($('#accSort')){
  $('#accSort').value = accSortKey;
  $('#accSort').onchange = () => { accSortKey = $('#accSort').value; try { localStorage.setItem('meowie_sort', accSortKey); } catch {} render(); };
}
document.addEventListener('keydown', e => {
  if (e.key === '/' && !/INPUT|TEXTAREA|SELECT/.test(document.activeElement.tagName) && !$('#app').hidden){ e.preventDefault(); go('accounts'); $('#q').focus(); }
});

function setLive(on){
  $('#live').classList.toggle('off', !on); $('#liveM').classList.toggle('off', !on);
  $('#liveT').textContent = on ? 'متصل' : 'ارتباط قطع است';
}
let refBusy = false, refAgain = false, lastRef = 0, lastCol = 0;
async function refresh(){
  if (refBusy){ refAgain = true; return; }              /* never two status requests at once */
  refBusy = true;
  try {
    const j = await api('/api/status');
    skew = j.server_time - Date.now() / 1000;
    accs = j.accounts; settings = j.settings; status_transfer = j.transfer || null; status_gg = j.ggroups || null; features = j.features || {}; proxy = j.proxy || {}; perf = j.perf || {};
    lastRef = Date.now();
    setLive(true);
    render(); renderCounts(); renderTree(); tick();
    if (page === 'ggroups') renderGG(ggJob || status_gg);
    if ((page === 'collection' || page === 'gift' || page === 'profile') && Date.now() - lastCol > 2500){ lastCol = Date.now(); loadCollection(); }
  } catch(e){ if (e.message !== 'unauthorized') setLive(false); }
  finally { refBusy = false; if (refAgain){ refAgain = false; setTimeout(refresh, 0); } }
}
let perf = {};

