/* ---------- COREs page ---------- */
let coreFlow = null;
const CORE_STATE = {ok: 'سالم', warn: 'نیاز به توجه', off: 'قطع'};
function coreBody(c){
  /* every line is «label: value»; a line without «: » still shows up as the headline value */
  const rows = c.lines.map(l => { const i = l.indexOf(': '); return i < 0 ? [l, ''] : [l.slice(0, i), l.slice(i + 2)]; });
  const [label, value] = rows.shift();
  const n = c.key === 'comm' ? (value.match(/\d+/g) || []) : null;   // "online از total"
  return `<div class="cx-main"><small>${esc(label)}</small><strong>${bdi(value)}</strong>`
    + (n && n.length >= 2 ? `<div class="cx-bar"><i style="width:${+n[1] ? n[0] / n[1] * 100 : 0}%"></i></div>` : '')
    + `</div><dl>${rows.filter(r => r[0] || r[1]).map(([k, v]) => `<div><dt>${esc(k)}</dt><dd>${bdi(v)}</dd></div>`).join('')}</dl>`
    + `<small>نسخه <span class="ltr">${esc(c.version)}</span></small>`;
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
    coreSummary('off', 'ارتباط با سرور برقرار نیست', 'اعداد زیر آخرین وضعیت دریافت‌شده‌اند');
    $$('.cx-node, .cx-flow li').forEach(e => { e.dataset.s = 'off'; e.classList.remove('flowing'); });
    $$('.cx-node em').forEach(e => e.textContent = CORE_STATE.off);
    return;
  }
  const state = {};
  list.forEach(c => {
    state[c.key] = c.state;
    const node = $('#n-' + c.key);
    node.dataset.s = c.state;
    node.querySelector('em').textContent = CORE_STATE[c.state];
    node.querySelector('.cx-body').innerHTML = coreBody(c);
  });
  const bad = list.filter(c => c.state !== 'ok');
  coreSummary(bad.some(c => c.state === 'off') ? 'off' : bad.length ? 'warn' : 'ok',
    bad.length ? 'بررسی لازم است: ' + bad.map(c => c.title).join('، ') : 'همه‌ی هسته‌ها سالم‌اند',
    'آخرین به‌روزرسانی: ' + new Date().toLocaleTimeString('fa-IR'));
  for (const [k, a, b] of [['cm','comm','manage'], ['cl','comm','log'], ['ml','manage','log']]){
    const w = $('#w-' + k), s = [state[a], state[b]];
    w.dataset.s = s.includes('off') ? 'off' : s.includes('warn') ? 'warn' : 'ok';
    w.classList.toggle('flowing', !!coreFlow && flow[k] > coreFlow[k] && w.dataset.s !== 'off');   // dot only on new data
  }
  coreFlow = flow;
}
setInterval(loadCores, 2000);
