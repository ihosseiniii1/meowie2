/* ---------- status ---------- */
let proxy = {}, skew = 0, accs = [], cards = new Map(), settings = {}, status_transfer = null, features = {}, filter = 'all', query = '';
const STATUS = () => ({online:[t('online'),'on'], reconnecting:[t('reconnecting'),'wait'], offline:[t('offline_long'),'bad'], nosession:[t('nosession'),'bad']});
const nowS = () => Date.now() / 1000 + skew;
function fmtLeft(ts){
  const d = Math.ceil((ts || 0) - nowS());
  if (!ts || d <= 0) return t('ready');
  const h = Math.floor(d / 3600), m = Math.floor(d % 3600 / 60), s = d % 60, p = n => String(n).padStart(2, '0');
  return (h ? h + ':' : '') + p(m) + ':' + p(s);
}
/* one rule for every job timer (cards + fish / meow pages): why it is not counting, else the countdown */
function jobWhy(a, key){
  const own = key.split('_')[0];
  if (!a.running) return t('stopped');
  if (a.status !== 'online') return t('offline_short');
  if ((own === 'meow' || own === 'fish') && (settings[own + '_enabled'] === false || a[own + '_on'] === false)) return t('off_switch');
  if (['cal_at','snow_at','tree_at'].includes(key) && a.xmas_ok === false) return t('waiting_level');
  return (a.jobs || {})[key] === 'run' ? t('running_ellipsis') : '';
}
function setTimer(el, a, key){
  const why = jobWhy(a, key);
  if (why){ el.removeAttribute('data-ts'); setT(el, why); el.classList.remove('rdy'); return; }
  el.dataset.retry = (a.jobs || {})[key] === 'retry' ? '1' : '';
  setAttr(el, 'data-ts', String(+a[key] || 0)); setT(el, timerText(el));
}
function timerText(el){
  const v = fmtLeft(+el.dataset.ts);
  return el.dataset.retry && v !== t('ready') ? t('retry_pre') + v : v === t('ready') ? t('in_queue') : v;
}
function tick(){
  document.querySelectorAll('[data-ts]').forEach(el => { const v = timerText(el); if (el.textContent !== v) el.textContent = v; el.classList.toggle('rdy', v === t('in_queue')); });
}
const hue = uid => { let h = 0; for (const c of String(uid)) h = (h * 31 + c.charCodeAt(0)) % 360; return 220 + h % 50; };   // blue-violet only: same family as --acc
const isBad = a => a.status !== 'online' || !!a.need_level || !!a.gb_full;
const isRun = a => a.running && a.status === 'online';

/* «+1416…  🇨🇦 کانادا» */
function telHtml(phone, cc){
  if (!phone) return '';
  const num = `<bdi dir="ltr">+${esc(String(phone).replace(/\D/g, ''))}</bdi>`;
  return cc ? `${num} <span class="flag">${cc.flag}</span> ${esc(cc.name)}${cc.exact ? '' : ' ' + t('maybe_country')}` : num;
}

/* The list shows only who the account is and how it is doing; everything else is on its own page (profile.js). */
function accPill(a){
  if (a.status !== 'online') return STATUS()[a.status] || [a.status, 'off'];
  if (a.running && a.need_level) return [t('locked_level') + a.need_level, 'lock'];
  return a.running ? [t('running_now'), 'on'] : [t('stopped_pill'), ''];
}
function cardSkel(a){
  const h = hue(a.uid);
  return `<a class="acc" href="/accounts/${a.uid}">
    <span class="avw"><span class="av" data-f="av" style="background:linear-gradient(135deg,hsl(${h} 62% 58%),hsl(${h + 18} 58% 46%))"></span><i class="dot" data-f="dot"></i></span>
    <span class="who"><span class="nm" data-f="nm"></span><span class="id ltr">${a.uid}</span><span class="tel" data-f="tel"></span></span>
    <span class="gmark" data-f="gfull" title="${esc(t('gfull_title'))}" hidden><svg class="ic"><use href="#i-nav-gift"/></svg></span>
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
    sel.innerHTML = `<option value="0">${t('all_accounts')}</option>` + accs.map(a => `<option value="${a.uid}">${esc(a.name) || a.uid}</option>`).join('');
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
  $('#emptyT').textContent = none ? t('empty_none_t') : t('empty_filt_t');
  $('#emptyP').textContent = none ? t('empty_none_p') : t('empty_filt_p');
  $('#emptyAct').hidden = !none;
  $$('#ftabs button').forEach(b => b.classList.toggle('on', b.dataset.f === filter));
}
/* the donuts: how many, WHICH accounts are the exception (tap = its page), a shortcut to the filtered list + money */
function renderInsights(run, on, bad){
  const total = accs.length, box = $('#donuts');
  box.hidden = !total;
  if (!total) return;
  const num = v => +String(v ?? '').replace(/\D/g, '') || 0, full = n => n.toLocaleString('en-US');
  const card = (n, c, cb, label, others, othersT, okT, f) => {
    const p = Math.round(n * 100 / total);
    const chips = others.slice(0, 3).map(a => `<button type="button" class="chip" data-uid="${a.uid}">${esc(a.name || a.uid)}</button>`).join('')
      + (others.length > 3 ? `<span class="chip more">+${others.length - 3}</span>` : '');
    return `<div class="donut-item" data-key="${f}">
      <button type="button" class="donut" data-filter="${f}" title="${t('dn_show')}" style="--p:${p};--c:var(${c});--cb:var(${cb})"><b><span>${n}<i>/${total}</i></span><small>${p}%</small></b></button>
      <strong>${label}</strong>
      <div class="dn-note">${others.length ? `<span>${othersT}: ${others.length}</span><div class="chips">${chips}</div>` : `<span class="good">✓ ${okT}</span>`}</div></div>`;
  };
  const cash = accs.reduce((s, a) => s + num(a.meow_bal), 0), bank = accs.reduce((s, a) => s + (+a.bank_bal || 0), 0);
  const read = accs.filter(a => a.bank_bal != null).length, ready = accs.filter(a => num(a.meow_bal) >= 5e6).length;
  const money = (label, value, note) => `<button type="button" class="money" data-money><small>${label}</small><b class="ltr">${value}</b><em>${note}</em></button>`;
  setH(box, `<h3>${t('dn_title')}</h3><p>${t('dn_sub')}</p><div class="donuts">`
    + card(run, '--acc2', '--okbg', t('st_running'), accs.filter(a => !isRun(a)), t('f_stop'), t('dn_all_run'), 'run')
    + card(on, '--blue', '--bluebg', t('st_online'), accs.filter(a => a.status !== 'online'), t('dn_offline'), t('dn_all_on'), 'all')
    + card(bad, '--bad', '--badbg', t('st_attention'), accs.filter(isBad), t('dn_check'), t('dn_all_ok'), 'bad')
    + `</div><div class="moneys">`
    + money(t('dn_cash'), full(cash), t('dn_cash_n'))
    + money(t('dn_bank'), read ? full(bank) : '—', tf('dn_bank_n', {n: read, total}))
    + money(t('dn_ready'), ready, t('dn_ready_n'))
    + `</div>`);
}
$('#donuts').addEventListener('click', e => {
  const chip = e.target.closest('[data-uid]'), ring = e.target.closest('[data-filter]');
  if (chip) go('accounts/' + chip.dataset.uid);
  else if (e.target.closest('[data-money]')) go('bank');
  else if (ring){
    /* «running» / «online» at 100% have no exception to show: the whole list */
    const f = ring.dataset.filter;
    filter = f === 'run' && accs.some(a => !isRun(a)) ? 'stop' : f === 'run' ? 'all' : f;
    applyFilter(); $('#ftabs').scrollIntoView({behavior: 'smooth', block: 'start'});
  }
});
function renderCounts(){
  const bad = accs.filter(isBad).length, run = accs.filter(isRun).length;
  $('#cAll').textContent = accs.length; $('#cRun').textContent = run; $('#cStop').textContent = accs.filter(a => !isRun(a)).length;
  $('#cBad').textContent = bad; $('#cBad').classList.toggle('hot', bad > 0);
  $('#nAcc').textContent = accs.length;
  const on = accs.filter(a => a.status === 'online').length;
  $('#stats').hidden = !accs.length;
  const tiles = tile('users', t('st_total'), accs.length) + tile('wifi', t('st_online'), on, 'ok') + tile('play', t('st_running'), run, 'gold') + tile(bad ? 'alert' : 'check', t('st_attention'), bad, bad ? 'bad' : 'ok');
  if ($('#stats').dataset.sig !== tiles){ $('#stats').dataset.sig = tiles; $('#stats').innerHTML = tiles; }
  renderInsights(run, on, bad);
  $('#accSub').textContent = accs.length ? tf('acc_sub_line', {on: accs.filter(a => a.status === 'online').length, total: accs.length, run}) : t('accounts_sub');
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
  $('#liveT').textContent = on ? t('connected') : t('conn_lost');
}
let refBusy = false, refAgain = false, lastRef = 0, lastCol = 0;
async function refresh(){
  if (refBusy){ refAgain = true; return; }              /* never two status requests at once */
  refBusy = true;
  try {
    const j = await api('/api/status');
    if (typeof checkVer === 'function') checkVer(j.ver);   /* a restart with a NEW build -> reload by itself */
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

