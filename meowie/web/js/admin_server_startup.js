/* ---------- page: group tree ---------- */
function renderTree(){
  const list = accs.filter(a => +a.gb_cap_at > 0), on = settings.candy_enabled !== false;
  $('#nTree').textContent = list.length;
  if (page !== 'tree') return;
  const total = k => list.reduce((t, a) => t + (+a[k] || 0), 0);
  setH($('#trStats'), tile('users', 'اکانت‌های واجد شرایط', `${list.length} از ${accs.length}`) + tile('folder', 'آبنبات خریده‌شده', short(total('candy_bought')))
    + tile('zap', 'برف خرج‌شده', short(total('candy_spent'))) + tile('target', 'آبنبات اهداشده', short(total('tree_n')), 'ok'));
  $('#cdOn').checked = on;
  $('#cdNow').disabled = !on || !list.length;
  setH($('#cdList'), list.length ? list.map(a => {
    const run = a.running && a.status === 'online';
    const when = !on ? 'خاموش' : !run ? 'متوقف' : `<b class="ltr" data-ts="${+a.candy_at || 0}">${fmtLeft(a.candy_at)}</b>`;
    return `<div class="trow ${run && on ? 'done' : ''}"><span><b>${esc(a.name || a.uid)}</b><div class="hint" style="margin:0">برف ${a.snow_bal ?? '—'} · مانده ${a.candy_left ?? '—'} از ${a.candy_max ?? '—'} · خریده ${+a.candy_bought || 0} · اهدا ${+a.tree_n || 0} · سطح درخت ${+a.tree_level || 0}${a.candy_msg ? '<br>' + esc(a.candy_msg) : ''}</div></span><span class="s">${when}</span></div>`;
  }).join('') : '<div class="placeholder">هنوز اکانتی ۳ خرید گیفتش را تمام نکرده.</div>');
}
$('#cdOn').onchange = async () => { try { await api('/api/candy', 'POST', {enabled: $('#cdOn').checked}); toast('ذخیره شد'); } catch(e){ toast(e.message, true); } refresh(); };
$('#cdNow').onclick = async () => { try { const r = await api('/api/candy', 'POST', {now: true}); toast(r.total ? `${r.total} اکانت در صف خرید` : 'اکانت شروع‌شده‌ای نیست', !r.total); } catch(e){ toast(e.message, true); } };

/* ---------- page: admin (limited viewer, owner only) ---------- */
let admState = {};
const fmtWhen = t => t ? new Date(t * 1000).toLocaleString('fa-IR') : '—';
function renderAdmin(){
  const a = admState;
  $('#admOn').checked = !!a.enabled;
  $('#admInfo').textContent = (a.has_password ? 'رمز ادمین ثبت شده است.' : 'هنوز رمزی برای ادمین ثبت نشده.')
    + ` · وضعیت: ${a.enabled ? 'فعال' : 'غیرفعال'} · نشست باز: ${a.sessions || 0} · آخرین ورود: ${fmtWhen(a.last)}${a.ip ? ' (' + a.ip + ')' : ''}`;
}
async function loadAdmin(){
  $('#admErr').textContent = '';
  try { admState = await api('/api/admin'); renderAdmin(); } catch(e){ $('#admErr').textContent = e.message; }
}
$('#admSave').onclick = async () => {
  $('#admErr').textContent = '';
  const pw = $('#admPw').value, body = {enabled: $('#admOn').checked};
  if (pw) body.password = pw;
  try { admState = await api('/api/admin', 'POST', body); renderAdmin(); toast('ذخیره شد'); if (pw) $('#admPw').type = 'password'; }
  catch(e){ $('#admErr').textContent = e.message; }
};
$('#admGen').onclick = async () => {
  const al = 'abcdefghjkmnpqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789', v = new Uint32Array(14);
  crypto.getRandomValues(v);
  $('#admPw').type = 'text'; $('#admPw').value = [...v].map(x => al[x % al.length]).join('');
  const k = await copyText($('#admPw').value);          /* copied by itself, nothing to select by hand */
  toast(k ? 'رمز ساخته و کپی شد؛ برای اعمال «ذخیره» را بزن' : 'رمز ساخته شد؛ برای اعمال «ذخیره» را بزن (کپی خودکار ممکن نشد)', !k);
};
$('#admCopy').onclick = async () => {
  const v = $('#admPw').value; if (!v){ toast('رمزی برای کپی نیست', true); return; }
  if (await copyText(v)) toast('کپی شد');
  else { $('#admPw').select(); toast('کپی ممکن نشد؛ متن انتخاب شد، Ctrl+C بزن', true); }
};
$('#admKick').onclick = async () => {
  try { admState = await api('/api/admin/revoke', 'POST'); renderAdmin(); toast('نشست‌های ادمین بسته شد'); }
  catch(e){ $('#admErr').textContent = e.message; }
};

/* ---------- garden location (own group / main group) ---------- */
let gwData = null;
const GW_NAME = {own: 'گروه خود اکانت', main: 'گروه اصلی'};
function renderGW(){
  const j = gwData; if (!j) return;
  $$('#gwGlobal button').forEach(b => b.classList.toggle('pri', b.dataset.w === j.global));
  const c = j.counts;
  $('#gwCounts').textContent = `اکانت‌های روشن: ${c.own} در گروه خودشان · ${c.main} در گروه اصلی` + (c.wait ? ` · ${c.wait} آماده نیست (گروه ناقص)` : '');
  setH($('#gwList'), j.rows.map(r => `<div class="trow ${r.on && !r.ready ? 'error' : ''}"><span>${esc(r.name)}${r.on ? '' : ' <small class="s">(باغچه خاموش)</small>'}</span>`
    + `<span class="s">${r.ready ? '' : esc(r.why) + ' · '}<select data-gw="${r.uid}" style="min-width:150px">`
    + ['', 'own', 'main'].map(v => `<option value="${v}"${v === r.override ? ' selected' : ''}>${v ? GW_NAME[v] : 'پیش‌فرض (' + GW_NAME[j.global] + ')'}</option>`).join('') + '</select></span></div>').join(''));
}
async function loadGW(){
  try { gwData = await api('/api/garden/where'); renderGW(); } catch(e){ $('#gwErr').textContent = e.message; }
}
async function setGW(body){
  $('#gwErr').textContent = '';
  try { gwData = await api('/api/garden/where', 'POST', body); renderGW(); toast(gwData.changed ? 'محل باغچه ذخیره شد' : 'بدون تغییر'); }
  catch(e){ $('#gwErr').textContent = e.message; }
}
$$('#gwGlobal button').forEach(b => b.onclick = () => setGW({global: b.dataset.w}));
$('#gwBulkGo').onclick = () => setGW({where: $('#gwBulk').value});
$('#gwList').addEventListener('change', e => { const sel = e.target.closest('select[data-gw]'); if (sel) setGW({uids: [+sel.dataset.gw], where: sel.value}); });

/* ---------- page: server resources ---------- */
const fmtB = n => { n = +n || 0; const u = ['B', 'KiB', 'MiB', 'GiB', 'TiB']; let i = 0; while (n >= 1024 && i < 4){ n /= 1024; i++; } return (i > 1 ? n.toFixed(2) : n.toFixed(i ? 1 : 0)) + ' ' + u[i]; };
const SPN = 100;
function sparkPath(vals, max, close){
  if (!vals.length) return '';
  const W = 300, H = 84, off = SPN - vals.length;
  const pt = (v, i) => [((i + off) / (SPN - 1) * W).toFixed(1), (H - 3 - Math.min(1, v / (max || 1)) * (H - 14)).toFixed(1)];
  let d = vals.map((v, i) => (i ? 'L' : 'M') + pt(v, i).join(' ')).join(' ');
  if (close) d += ` L${W} ${H} L${((off) / (SPN - 1) * W).toFixed(1)} ${H} Z`;
  return d;
}
function drawSpark(id, a, maxA, b, limAt){
  const el = $('#' + id); if (!el) return;
  const max = maxA || Math.max(1, ...a, ...(b || []), ...(limAt ? [limAt] : []));
  let h = `<path class="a" d="${sparkPath(a, max, true)}"/>` + (b ? `<path class="b" d="${sparkPath(b, max, false)}"/>` : '');
  if (limAt) h += `<path class="lim" d="M0 ${(84 - 3 - Math.min(1, limAt / max) * (84 - 14)).toFixed(1)} H300"/>`;
  el.innerHTML = h;
}
const fmtUp = s => { const d = Math.floor(s / 86400), h = Math.floor(s % 86400 / 3600), m = Math.floor(s % 3600 / 60);
  /* compact: «3روز و 2ساعت» / «2ساعت و 5دقیقه» / «7دقیقه» — so the stat tile never wraps or overlaps */
  if (d) return d + 'روز' + (h ? ' و ' + h + 'ساعت' : '');
  if (h) return h + 'ساعت' + (m ? ' و ' + m + 'دقیقه' : '');
  return Math.max(1, m) + 'دقیقه'; };
const lvl = (p, w, b) => p >= b ? 'bad' : p >= w ? 'warn' : '';
let sysT = null, sysBusy = false;
function stopSys(){ clearInterval(sysT); sysT = null; }
function startSys(){ stopSys(); loadSys(); sysT = setInterval(loadSys, 2000); }
async function loadSys(){
  if (document.hidden || sysBusy) return;
  sysBusy = true;
  try { renderSys(await api('/api/system')); } catch{} finally { sysBusy = false; }
}
/* delta over the whole visible history (≈5 minutes): «+2.4٪» / «−18 MiB» — small and honest */
function trendOf(vals, fmt){
  if (!vals || vals.length < 8) return '';
  const d = vals[vals.length - 1] - vals[0];
  if (Math.abs(d) < (fmt === 'pct' ? 0.5 : 1)) return '';
  const s = (fmt === 'pct' ? (d > 0 ? '+' : '−') + Math.abs(d).toFixed(1) + '٪'
    : (d > 0 ? '+' : '−') + fmtB(Math.abs(d)));
  return `<i class="trend ${d > 0 ? 'up' : 'dn'}"><svg class="ic sm"><use href="#i-chev"/></svg>${bdi(s)}</i>`;
}
function renderSys(j){
  const h = j.hist || [], m = j.mem || {}, lim = j.cpu_limit || 0;
  const mp = m.limit ? m.used / m.limit * 100 : 0, cp = lim ? j.cpu / lim * 100 : j.cpu;
  setH($('#sCpu'), `${bdi((+j.cpu).toFixed(2) + '%')}${lim ? ' از ' + bdi(lim + '%') : ''}${trendOf(h.map(x => x.cpu), 'pct')}`);
  $('#sCpuS').textContent = lim ? `سقف CPU سرور: ${lim}٪ یک هسته` : 'بدون سقف CPU';
  $('#cCpu').className = 'card syscard ' + lvl(cp, 80, 100);
  setH($('#sMem'), `${bdi(fmtB(m.used))} از ${bdi(fmtB(m.limit))}${trendOf(h.map(x => x.mem))}`);
  $('#sMemS').innerHTML = `${mp.toFixed(0)}٪ ${m.limited ? 'از سقف رم' : 'از رم کل سیستم (سقفی تنظیم نشده)'} · پروسه‌ی پنل: ${bdi(fmtB(m.rss))}`;
  $('#cMem').className = 'card syscard ' + lvl(mp, 80, 92);
  setH($('#sNet'), `${bdi(fmtB(j.rx_total))} / ${bdi(fmtB(j.tx_total))}`);
  $('#sNetS').innerHTML = `${bdi('↓ ' + fmtB(j.rx_rate) + '/s')} · ${bdi('↑ ' + fmtB(j.tx_rate) + '/s')} (از شروع کانتینر)`;
  drawSpark('spCpu', h.map(x => x.cpu), Math.max(lim || 0, ...h.map(x => x.cpu), 1), null, lim || 0);
  drawSpark('spMem', h.map(x => x.mem), m.limit || 0, null, m.limited ? m.limit : 0);
  drawSpark('spNet', h.map(x => x.rx), 0, h.map(x => x.tx));
  const pf = j.perf || {};
  setH($('#sysStats'), tile('clock', 'تأخیر حلقه‌ی برنامه', j.lag + ' ms', j.lag > 200 ? 'gold' : 'ok') + tile('users', 'اکانت آنلاین / کارگر', `${j.accounts} / ${j.workers}`)
    + tile('zap', 'تسک‌های فعال', j.tasks) + tile('term', 'ترد / فایل باز', `${j.threads} / ${j.fds}`)
    + tile('target', 'سرعت جواب بات', pf.panel_lat ? pf.panel_lat + ' s' : '—') + tile('refresh', 'تایپ تکراری / کل', `${pf.cmd_retyped || 0} / ${pf.cmd_sent || 0}`) + tile('zap', 'گیفت باکس: رد بدون پیام (برف / سقف)', `${pf.gb_skip_snow || 0} / ${pf.gb_skip_cap || 0}`)
    + tile('clock', 'آپتایم پنل', fmtUp(j.uptime)));
  const lo = j.last_opt;
  $('#sysOptR').innerHTML = lo ? `آخرین بهینه‌سازی (${lo.why === 'auto' ? 'خودکار' : 'دستی'}): پروسه ${bdi(fmtB(lo.rss_before))} ← ${bdi(fmtB(lo.rss_after))} · ${lo.objects} آبجکت · ${bdi(lo.ms + 'ms')}` : 'هنوز بهینه‌سازی انجام نشده.';
  /* one honest line about the overall health of the panel */
  const bad = j.lag > 500 ? `حلقه‌ی برنامه کند است (${j.lag} ms)`
    : m.limited && mp >= 92 ? 'رم نزدیک سقف است — «بهینه‌سازی رم» را بزن یا بهینه‌سازی خودکار را روشن کن'
    : lim && cp >= 100 ? 'CPU روی سقف است — سقف هاستینگ را بالا ببر یا بار را کم کن' : '';
  $('#sysHealth').innerHTML = bad ? `<span class="bad">${ic('alert', 'sm')} ${esc(bad)}</span>`
    : `<span class="ok">${ic('check', 'sm')} وضعیت خوب است — ${bdi((+j.cpu).toFixed(0) + '%')} CPU${lim ? ' از سقف ' + bdi(lim + '%') : ''} · ${bdi(mp.toFixed(0) + '%')} رم · تأخیر ${bdi(j.lag + ' ms')}</span>`;
  if (document.activeElement !== $('#sysPct')) $('#sysPct').value = j.auto.pct;
  if (document.activeElement !== $('#sysAuto')) $('#sysAuto').checked = !!j.auto.enabled;
}
$('#sysOpt').onclick = async () => {
  const b = $('#sysOpt'); b.disabled = true; $('#sysErr').textContent = '';
  try {
    const r = (await api('/api/system/optimize', 'POST')).result;
    const d = r.rss_before - r.rss_after;
    toast(d > 0 ? `${fmtB(d)} رم آزاد شد` : 'انجام شد؛ چیزی برای آزادسازی نبود');
    await loadSys();
  } catch(e){ $('#sysErr').textContent = e.message; }
  b.disabled = false;
};
$('#sysAutoSave').onclick = async () => {
  $('#sysErr').textContent = '';
  try { await api('/api/system/auto', 'POST', {enabled: $('#sysAuto').checked, pct: +$('#sysPct').value}); toast('ذخیره شد'); }
  catch(e){ $('#sysErr').textContent = e.message; }
};
document.addEventListener('visibilitychange', () => {
  if (document.hidden || $('#app').hidden || isViewer()) return;
  refresh(); pollLogs(); if (page === 'system') loadSys();
});

/* ---------- boot ---------- */
(async () => { try { const r = await api('/api/auth/me'); showApp(r.role); } catch { showLogin(); } })();
