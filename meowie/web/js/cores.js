/* ---------- COREs page ---------- */
let coreFlow = null;
const CORE_STATE = () => ({ok: t('cx_st_ok'), warn: t('cx_st_warn'), off: t('cx_st_off')});
/* the backend reports titles/labels in Persian; map the known ones so EN gets them translated
   (t() returns the same Persian text in fa mode, so fa never changes) */
const CORE_T = {'هسته‌ی ارتباط':'cx_core_comm', 'هسته‌ی مدیریت':'cx_core_manage', 'هسته‌ی لاگ':'cx_core_log'};
const CORE_LINE = {'اکانت متصل':'cx_comm_label', 'کلیک‌ها':'cx_wire_clicks', 'کلیک نگه‌داشته‌شده':'cx_clicks_held', 'کارهای فعال':'cx_tasks',
  'باغچه در حال کار':'cx_gardens', 'راه‌اندازی دوباره':'cx_restarts', 'خط‌های اخیر':'cx_recent_lines', 'خطا':'cx_errors'};
const coreTitle = x => { const k = CORE_T[String(x).trim()]; return k ? t(k) : x; };
const coreLabel = x => { const k = CORE_LINE[String(x).trim()]; return k ? t(k) : x; };
function coreBody(c){
  /* every line is «label: value»; a line without «: » still shows up as the headline value */
  const rows = c.lines.map(l => { const i = l.indexOf(': '); return i < 0 ? [l, ''] : [l.slice(0, i), l.slice(i + 2)]; });
  const [label0, value0] = rows.shift();
  const n = value0.match(/\d+/g) || [];                            // «اکانت متصل: 4 از 6» -> online of total
  const isOnline = String(label0).trim() === 'اکانت متصل';
  const label = coreLabel(label0);
  const value = isOnline && n.length >= 2 ? tf('cx_online_of', {on: +n[0], total: +n[1]}) : value0;
  return `<div class="cx-main"><small>${esc(label)}</small><strong>${bdi(value)}</strong>`
    + (isOnline && n.length >= 2 ? `<div class="cx-bar"><i style="width:${+n[1] ? n[0] / n[1] * 100 : 0}%"></i></div>` : '')
    + `</div><dl>${rows.filter(r => r[0] || r[1]).map(([k, v]) => `<div><dt>${esc(coreLabel(k))}</dt><dd>${bdi(v)}</dd></div>`).join('')}</dl>`
    + `<small>${esc(tf('cx_version', {v: c.version}))}</small>`;
}
function coreSummary(state, title, note){
  const s = $('#cxSum');
  s.dataset.s = state;
  s.querySelector('b').textContent = title;
  s.querySelector('span').textContent = note;
}
async function loadCores(){
  if (page !== 'cores' || document.hidden) return;
  let list, flow;
  try { ({cores: list, flow} = await api('/api/cores')); }
  catch {
    coreSummary('off', t('cx_dead_title'), t('cx_dead_sub'));
    $$('.cx-node, .cx-flow li').forEach(e => { e.dataset.s = 'off'; e.classList.remove('flowing'); });
    $$('.cx-node em').forEach(e => e.textContent = CORE_STATE().off);
    return;
  }
  const state = {};
  list.forEach(c => {
    state[c.key] = c.state;
    const node = $('#n-' + c.key);
    node.dataset.s = c.state;
    node.querySelector('em').textContent = CORE_STATE()[c.state];
    node.querySelector('.cx-body').innerHTML = coreBody(c);
  });
  const bad = list.filter(c => c.state !== 'ok');
  coreSummary(bad.some(c => c.state === 'off') ? 'off' : bad.length ? 'warn' : 'ok',
    bad.length ? tf('cx_bad_title', {list: bad.map(c => coreTitle(c.title)).join(t('list_sep'))}) : t('cx_ok_title'),
    tf('cx_updated', {time: new Date().toLocaleTimeString(t.loc())}));
  for (const [k, a, b] of [['cm','comm','manage'], ['cl','comm','log'], ['ml','manage','log']]){
    const w = $('#w-' + k), s = [state[a], state[b]];
    w.dataset.s = s.includes('off') ? 'off' : s.includes('warn') ? 'warn' : 'ok';
    w.classList.toggle('flowing', !!coreFlow && flow[k] > coreFlow[k] && w.dataset.s !== 'off');   // dot only on new data
  }
  coreFlow = flow;
}
setInterval(loadCores, 2000);
