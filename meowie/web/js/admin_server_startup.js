/* ---------- page: group tree ---------- */
function renderTree(){
  const list = accs.filter(a => +a.gb_cap_at > 0), on = settings.candy_enabled !== false;
  $('#nTree').textContent = list.length;
  if (page !== 'tree') return;
  const total = k => list.reduce((t, a) => t + (+a[k] || 0), 0);
  setH($('#trStats'), tile('users', t('tree_t_eligible'), tf('tree_t_of', {a: list.length, b: accs.length})) + tile('candy', t('tree_t_candy'), short(total('candy_bought')))
    + tile('zap', t('tree_t_spent'), short(total('candy_spent'))) + tile('candy-bow', t('tree_t_donated'), short(total('tree_n')), 'ok'));
  $('#cdOn').checked = on;
  $('#cdNow').disabled = !on || !list.length;
  setH($('#cdList'), list.length ? list.map(a => {
    const run = a.running && a.status === 'online';
    const when = !on ? t('off_switch') : !run ? t('stopped') : `<b class="ltr" data-ts="${+a.candy_at || 0}">${fmtLeft(a.candy_at)}</b>`;
    return `<div class="trow ${run && on ? 'done' : ''}"><span><b>${esc(a.name || a.uid)}</b><div class="hint" style="margin:0">${tf('tree_row', {snow: a.snow_bal ?? '—', left: a.candy_left ?? '—', max: a.candy_max ?? '—', bought: +a.candy_bought || 0, donated: +a.tree_n || 0, level: +a.tree_level || 0})}${a.candy_msg ? '<br>' + esc(a.candy_msg) : ''}</div></span><span class="s">${when}</span></div>`;
  }).join('') : `<div class="placeholder">${t('tree_none')}</div>`);
}
$('#cdOn').onchange = async () => { try { await api('/api/candy', 'POST', {enabled: $('#cdOn').checked}); toast(t('saved')); } catch(e){ toast(e.message, true); } refresh(); };
$('#cdNow').onclick = async () => { try { const r = await api('/api/candy', 'POST', {now: true}); toast(r.total ? tf('candy_queued', {n: r.total}) : t('candy_none'), !r.total); } catch(e){ toast(e.message, true); } };

/* ---------- page: admin (limited viewer, owner only) ---------- */
let admState = {};
const fmtWhen = ts => ts ? new Date(ts * 1000).toLocaleString(t.loc()) : '—';
function renderAdmin(){
  const a = admState;
  $('#admOn').checked = !!a.enabled;
  $('#admInfo').textContent = (a.has_password ? t('admin_has_pw') : t('admin_no_pw'))
    + ' · ' + tf('admin_state', {st: a.enabled ? t('admin_en') : t('admin_dis')}) + ' · ' + tf('admin_sess', {n: a.sessions || 0}) + ' · ' + tf('admin_last', {when: fmtWhen(a.last)}) + (a.ip ? ' (' + a.ip + ')' : '');
}
async function loadAdmin(){
  $('#admErr').textContent = '';
  try { admState = await api('/api/admin'); renderAdmin(); } catch(e){ $('#admErr').textContent = e.message; }
}
$('#admSave').onclick = async () => {
  $('#admErr').textContent = '';
  const pw = $('#admPw').value, body = {enabled: $('#admOn').checked};
  if (pw) body.password = pw;
  try { admState = await api('/api/admin', 'POST', body); renderAdmin(); toast(t('saved')); if (pw) $('#admPw').type = 'password'; }
  catch(e){ $('#admErr').textContent = e.message; }
};
$('#admGen').onclick = async () => {
  const al = 'abcdefghjkmnpqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789', v = new Uint32Array(14);
  crypto.getRandomValues(v);
  $('#admPw').type = 'text'; $('#admPw').value = [...v].map(x => al[x % al.length]).join('');
  const k = await copyText($('#admPw').value);          /* copied by itself, nothing to select by hand */
  toast(k ? t('pw_gen_ok') : t('pw_gen_nocopy'), !k);
};
$('#admCopy').onclick = async () => {
  const v = $('#admPw').value; if (!v){ toast(t('pw_none'), true); return; }
  if (await copyText(v)) toast(t('copied_generic'));
  else { $('#admPw').select(); toast(t('pw_copy_ctrl'), true); }
};
$('#admKick').onclick = async () => {
  try { admState = await api('/api/admin/revoke', 'POST'); renderAdmin(); toast(t('admin_kick_ok')); }
  catch(e){ $('#admErr').textContent = e.message; }
};

/* ---------- garden location (own group / main group) ---------- */
let gwData = null;
const GW_NAME = () => ({own: t('gw_name_own'), main: t('gw_name_main')});
function renderGW(){
  const j = gwData; if (!j) return;
  $$('#gwGlobal button').forEach(b => b.classList.toggle('pri', b.dataset.w === j.global));
  const c = j.counts;
  $('#gwCounts').textContent = tf('gw_counts', {own: c.own, main: c.main, wait: c.wait ? tf('gw_counts_wait', {n: c.wait}) : ''});
  setH($('#gwList'), j.rows.map(r => `<div class="trow ${r.on && !r.ready ? 'error' : ''}"><span>${esc(r.name)}${r.on ? '' : ` <small class="s">${t('gg_garden_off_s')}</small>`}</span>`
    + `<span class="s">${r.ready ? '' : esc(r.why) + ' · '}<select data-gw="${r.uid}" style="min-width:150px">`
    + ['', 'own', 'main'].map(v => `<option value="${v}"${v === r.override ? ' selected' : ''}>${v ? GW_NAME()[v] : tf('gw_default', {v: GW_NAME()[j.global]})}</option>`).join('') + '</select></span></div>').join(''));
}
async function loadGW(){
  try { gwData = await api('/api/garden/where'); renderGW(); } catch(e){ $('#gwErr').textContent = e.message; }
}
async function setGW(body){
  $('#gwErr').textContent = '';
  try { gwData = await api('/api/garden/where', 'POST', body); renderGW(); toast(gwData.changed ? t('gw_saved') : t('gw_same')); }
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
  const u = (n, k) => n + ' ' + t(k);
  if (d) return u(d, 'up_d') + (h ? t('up_and') + u(h, 'up_h') : '');
  if (h) return u(h, 'up_h') + (m ? t('up_and') + u(m, 'up_m') : '');
  return u(Math.max(1, m), 'up_m'); };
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
  const s = (fmt === 'pct' ? (d > 0 ? '+' : '−') + Math.abs(d).toFixed(1) + t('pct')
    : (d > 0 ? '+' : '−') + fmtB(Math.abs(d)));
  return `<i class="trend ${d > 0 ? 'up' : 'dn'}"><svg class="ic sm"><use href="#i-chev"/></svg>${bdi(s)}</i>`;
}
function renderSys(j){
  const h = j.hist || [], m = j.mem || {}, lim = j.cpu_limit || 0;
  const mp = m.limit ? m.used / m.limit * 100 : 0, cp = lim ? j.cpu / lim * 100 : j.cpu;
  setH($('#sCpu'), `${bdi((+j.cpu).toFixed(2) + '%')}${lim ? t('of_value') + bdi(lim + '%') : ''}${trendOf(h.map(x => x.cpu), 'pct')}`);
  $('#sCpuS').textContent = lim ? tf('sys_cpu_lim', {lim}) : t('sys_cpu_free');
  $('#cCpu').className = 'card syscard ' + lvl(cp, 80, 100);
  setH($('#sMem'), `${bdi(fmtB(m.used))}${t('of_value')}${bdi(fmtB(m.limit))}${trendOf(h.map(x => x.mem))}`);
  $('#sMemS').innerHTML = `${mp.toFixed(0)}${t('pct')} ${m.limited ? t('sys_mem_lim') : t('sys_mem_all')} · ${tf('sys_panel_proc', {v: bdi(fmtB(m.rss))})}`;
  $('#cMem').className = 'card syscard ' + lvl(mp, 80, 92);
  setH($('#sNet'), `${bdi(fmtB(j.rx_total))} / ${bdi(fmtB(j.tx_total))}`);
  $('#sNetS').innerHTML = `${bdi('↓ ' + fmtB(j.rx_rate) + '/s')} · ${bdi('↑ ' + fmtB(j.tx_rate) + '/s')} ${t('sys_net_from')}`;
  drawSpark('spCpu', h.map(x => x.cpu), Math.max(lim || 0, ...h.map(x => x.cpu), 1), null, lim || 0);
  drawSpark('spMem', h.map(x => x.mem), m.limit || 0, null, m.limited ? m.limit : 0);
  drawSpark('spNet', h.map(x => x.rx), 0, h.map(x => x.tx));
  const pf = j.perf || {};
  setH($('#sysStats'), tile('clock', t('sys_t_lag'), j.lag + ' ms', j.lag > 200 ? 'gold' : 'ok') + tile('users', t('sys_t_workers'), `${j.accounts} / ${j.workers}`)
    + tile('zap', t('sys_t_tasks'), j.tasks) + tile('term', t('sys_t_threads'), `${j.threads} / ${j.fds}`)
    + tile('target', t('sys_t_botlat'), pf.panel_lat ? pf.panel_lat + ' s' : '—') + tile('refresh', t('sys_t_retype'), `${pf.cmd_retyped || 0} / ${pf.cmd_sent || 0}`) + tile('zap', t('sys_t_gbskip'), `${pf.gb_skip_snow || 0} / ${pf.gb_skip_cap || 0}`)
    + tile('clock', t('sys_t_uptime'), fmtUp(j.uptime)));
  const lo = j.last_opt;
  $('#sysOptR').innerHTML = lo ? tf('opt_last', {why: lo.why === 'manual' ? t('opt_manual_why') : t('opt_auto_why'), before: bdi(fmtB(lo.rss_before)), after: bdi(fmtB(lo.rss_after)), objects: lo.objects, ms: bdi(lo.ms + 'ms')}) + '<br>' + tf('opt_more', {c: lo.caches, i: lo.inbox, e: lo.entities, l: lo.logs}) : t('opt_never');
  /* one honest line about the overall health of the panel */
  const bad = j.lag > 500 ? tf('health_lag', {ms: j.lag})
    : m.limited && mp >= 92 ? t('health_mem')
    : lim && cp >= 100 ? t('health_cpu') : '';
  $('#sysHealth').innerHTML = bad ? `<span class="bad">${ic('alert', 'sm')} ${esc(bad)}</span>`
    : `<span class="ok">${ic('check', 'sm')} ${tf('health_ok', {cpu: bdi((+j.cpu).toFixed(0) + '%'), cpulim: lim ? tf('health_ok_lim', {lim: bdi(lim + '%')}) : '', mem: bdi(mp.toFixed(0) + '%'), lag: bdi(j.lag + ' ms')})}</span>`;
  if (document.activeElement !== $('#sysPct')) $('#sysPct').value = j.auto.pct;
  if (document.activeElement !== $('#sysAuto')) $('#sysAuto').checked = !!j.auto.enabled;
}
$('#sysOpt').onclick = async () => {
  const b = $('#sysOpt'); b.disabled = true; $('#sysErr').textContent = '';
  try {
    const r = (await api('/api/system/optimize', 'POST')).result;
    const d = r.rss_before - r.rss_after;
    toast(d > 0 ? tf('opt_freed', {v: fmtB(d)}) : t('opt_nothing'));
    await loadSys();
  } catch(e){ $('#sysErr').textContent = e.message; }
  b.disabled = false;
};
$('#sysAutoSave').onclick = async () => {
  $('#sysErr').textContent = '';
  try { await api('/api/system/auto', 'POST', {enabled: $('#sysAuto').checked, pct: +$('#sysPct').value}); toast(t('saved')); }
  catch(e){ $('#sysErr').textContent = e.message; }
};
document.addEventListener('visibilitychange', () => {
  if (document.hidden || $('#app').hidden || isViewer()) return;
  refresh(); pollLogs(); if (page === 'system') loadSys();
});

/* ---------- boot ---------- */
(async () => {
  try {
    const r = await api('/api/auth/me');
    window.__VER = r.ver;                 /* the build hash this tab must match (auto-reload on a new build) */
    showApp(r.role);
  } catch { showLogin(); }
})();
