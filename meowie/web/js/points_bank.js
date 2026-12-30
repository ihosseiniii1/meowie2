/* ---------- sidebar pages: «میو پوینت» and «بانک میویی» ---------- */
function renderPoints(){
  if (page !== 'points') return;
  const list = accs.filter(a => +a.gb_cap_at > 0), on = settings.points_enabled !== false;
  const total = k => list.reduce((n, a) => n + (+a[k] || 0), 0);
  setH($('#ptStats'), tile('users', t('tree_t_eligible'), tf('tree_t_of', {a: list.length, b: accs.length}))
    + tile('check', t('points_t_got'), short(total('points_bought')), 'ok') + tile('flake', t('tree_t_spent'), short(total('points_spent'))));
  $('#ptOn').checked = on;
  $('#ptNow').disabled = !on || !list.length;
  setH($('#ptList'), list.length ? list.map(a => {
    const run = a.running && a.status === 'online';
    const when = !on ? t('off_switch') : !run ? t('stopped') : `<b class="ltr" data-ts="${+a.points_at || 0}">${fmtLeft(a.points_at)}</b>`;
    return `<div class="trow" data-key="${a.uid}"><span><b>${esc(a.name || a.uid)}</b><div class="hint" style="margin:0">${tf('points_row', {snow: a.snow_bal ?? '—', left: a.points_left ?? '—', max: a.points_max ?? '—', got: short(+a.points_bought || 0)})}${a.points_msg ? '<br>' + esc(a.points_msg) : ''}</div></span><span class="s">${when}</span></div>`;
  }).join('') : `<div class="placeholder">${t('tree_none')}</div>`);
}
/* bank card in the panel theme: the colours come from style.css (.bk-svg), so light / dark follow by themselves */
const BK_DECO = `<g fill="#fff" fill-opacity=".09"><circle cx="385" cy="10" r="120"/><circle cx="20" cy="260" r="130"/></g>`
  + `<text x="30" y="44" fill="#fff" font-size="23" font-weight="800" letter-spacing="-.5" direction="ltr">MEOWIE</text><rect x="134" y="36" width="8" height="8" rx="2.5" fill="#facc15"/>`
  + `<text x="390" y="43" fill="#fff" fill-opacity=".85" font-size="15" font-weight="600" text-anchor="start" direction="rtl">بانک میویی</text>`
  + `<rect x="30" y="70" width="48" height="36" rx="8" fill="#fde68a"/><path d="M30 82h15M30 94h15M63 82h15M63 94h15M45 70v36M63 70v36M45 88h18" stroke="#b7862a" fill="none"/>`
  + `<g fill="none" stroke="#fff" stroke-opacity=".7" stroke-width="2" stroke-linecap="round"><path d="M92 80q6 8 0 16"/><path d="M100 75q10 13 0 26"/><path d="M108 70q14 18 0 36"/></g>`
  + `<g fill="#fff" fill-opacity=".65" font-size="10" font-weight="700" direction="ltr"><text x="30" y="188">CARD HOLDER</text><text x="240" y="188">LEVEL</text><text x="310" y="188">TYPE</text></g>`;
function bankCard(a){
  const no = a.bank_no ? String(a.bank_no).replace(/(.{4})(?=.)/g, '$1 ') : '•••• •••• ••••';
  const name = [...String(a.name || a.uid)], who = name.length > 16 ? name.slice(0, 15).join('') + '…' : name.join('');
  return `<svg class="bk-svg" viewBox="0 0 420 240" role="img" aria-label="${esc(who + ' ' + (a.bank_no || ''))}">${BK_DECO}`
    + `<text x="210" y="150" fill="#fff" font-size="${no.length > 16 ? 23 : 29}" font-weight="700" text-anchor="middle" letter-spacing="3" direction="ltr">${esc(no)}</text>`
    + `<g fill="#fff" font-size="16" font-weight="700" direction="ltr"><text x="30" y="210">${esc(who)}</text><text x="240" y="210">${+a.level || '—'}</text>`
    + `<text x="310" y="210">${esc(a.bank_type || (a.bank_no ? 'عادی' : '—'))}</text></g></svg>`;
}
/* the back of the card (shown on hover): the bank balance at the last look */
function bankBack(a){
  const known = a.bank_bal != null, at = +a.bank_bal_at || 0;
  return `<svg class="bk-svg back" viewBox="0 0 420 240" aria-hidden="true">`
    + `<rect x="150" y="38" width="120" height="30" rx="15" class="bk-pill"/><text x="210" y="58" class="bk-acc" font-size="13" font-weight="700" text-anchor="middle" direction="rtl">موجودی حساب</text>`
    + `<text x="210" y="142" class="bk-num" font-size="44" font-weight="800" text-anchor="middle" direction="ltr">${known ? (+a.bank_bal).toLocaleString('en-US') : '—'}</text>`
    + `<text x="210" y="196" class="bk-mut" font-size="12" text-anchor="middle" direction="rtl">${known && at ? 'آخرین بررسی: ' + new Date(at * 1000).toLocaleString('fa-IR', {month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit'}) : 'هنوز خوانده نشده'}</text></svg>`;
}
function renderBank(){
  if (page !== 'bank') return;
  const have = accs.filter(a => a.bank_no).length;
  $('#bkCount').textContent = tf('bank_count', {n: have, total: accs.length});
  $('#bkCopy').disabled = !have;
  $('#bkAll').disabled = have === accs.length;
  const dest = settings.bank_dest || '', inp = $('#bkDest');
  if (document.activeElement !== inp && !inp.dataset.dirty) inp.value = dest;
  $('#bkWdOn').checked = settings.bank_wd_on !== false;
  if (wdPick === settings.bank_wd_time) wdPick = '';   /* the server has it now */
  showWdTime(wdPick || settings.bank_wd_time || '00:00');
  $('#bkDep').disabled = !have;
  $('#bkSend').disabled = !have || !dest;
  $('#bkStop').disabled = !accs.some(a => a.bank_op);
  $('#bkBal').disabled = !have;
  setH($('#bkList'), accs.map(a => {
    if (a.bank_no){
      const wait = a.bank_op && +a.bank_op_at > Date.now() / 1000 ? ` · <b class="ltr" data-ts="${+a.bank_op_at}">${fmtLeft(a.bank_op_at)}</b>` : '';
      const st = a.bank_op ? (esc(a.bank_op_msg || t('bank_queued')) + wait + (a.running ? '' : ' · ' + t('bank_wait_run'))) : esc(a.bank_op_msg === 'پول نقد بیشتر از ۵۰۰k نیست' ? '' : a.bank_op_msg || '');   /* old, not an error */
      const acts = a.bank_op ? `<button type="button" class="btn sm" data-op="cancel" data-uid="${a.uid}">${t('cancel')}</button>`
        : `<button type="button" class="btn sm" data-op="dep" data-uid="${a.uid}">${t('bank_dep')}</button>`
          + `<button type="button" class="btn sm" data-op="send" data-uid="${a.uid}" ${dest && dest !== a.bank_no ? '' : 'disabled'}>${t('bank_send_all')}</button>`;
      const bal = a.bank_bal == null ? '' : `<b>${t('bank_bal')}: <span class="ltr">${(+a.bank_bal).toLocaleString('en-US')}</span></b><br>`;
      return `<div class="bk-item" data-key="${a.uid}"><button type="button" class="bk-card" data-copy="${esc(a.bank_no)}" title="${t('bank_copy')}"><span class="bk-flip">${bankCard(a)}${bankBack(a)}</span></button>
        <div class="bk-foot"><small>${bal}${st}${a.wd_msg ? (st ? '<br>' : '') + esc(a.wd_msg) : ''}</small>${acts}</div></div>`;
    }
    const run = a.running && a.status === 'online';
    const state = !a.bank_want ? t('bank_none') : !run ? t('bank_wait_run')
      : +a.bank_at > Date.now() / 1000 ? `${esc(a.bank_msg || t('bank_queued'))} · <b class="ltr" data-ts="${+a.bank_at}">${fmtLeft(a.bank_at)}</b>` : t('bank_queued');
    return `<div class="bk-item empty" data-key="${a.uid}"><div class="bk-card">${bankCard(a)}</div>
      <div class="bk-foot"><small>${state}</small><button type="button" class="btn sm" data-bank="${a.uid}" ${a.bank_want ? 'disabled' : ''}>${t('bank_get')}</button></div></div>`;
  }).join('') || `<div class="placeholder">${t('auto_none')}</div>`);
}
async function copyText(v){ try { await navigator.clipboard.writeText(v); toast(t('bank_copied')); } catch(e){ toast(v, true); } }
async function askBank(uid){ try { const r = await api('/api/bank', 'POST', uid ? {uid} : {}); toast(tf('bank_started', {n: r.total}), !r.total); } catch(e){ toast(e.message, true); } refresh(); }
$('#ptOn').onchange = async () => { try { await api('/api/points', 'POST', {enabled: $('#ptOn').checked}); toast(t('saved')); } catch(e){ toast(e.message, true); } refresh(); };
$('#ptNow').onclick = async () => { try { const r = await api('/api/points', 'POST', {now: true}); toast(r.total ? tf('candy_queued', {n: r.total}) : t('candy_none'), !r.total); } catch(e){ toast(e.message, true); } };
$('#bkAll').onclick = () => askBank(0);
$('#bkCopy').onclick = () => copyText(accs.filter(a => a.bank_no).map(a => `${a.name || a.uid}: ${a.bank_no}`).join('\n'));
async function bankMoney(data){
  try { const r = await api('/api/bank/money', 'POST', data); settings.bank_dest = r.dest; if (data.op) toast(tf('bank_started', {n: r.total}), !r.total); else toast(t('saved')); }
  catch(e){ toast(e.message, true); return false; }
  refresh(); return true;
}
async function bankAsk(op, uid){
  if (op === 'send' && !await ask({title: t('bank_send_all'), text: tf('bank_send_q', {d: settings.bank_dest}),
      actions: [{label: t('bank_send_yes'), value: true, cls: 'pri'}, {label: t('cancel'), value: null, cls: 'ghost'}]})) return;
  bankMoney(uid ? {op, uid} : {op});
}
$('#bkDest').oninput = e => { e.target.dataset.dirty = '1'; };
$('#bkSave').onclick = async () => { const i = $('#bkDest'); if (await bankMoney({dest: i.value})){ delete i.dataset.dirty; renderBank(); } };
async function bankAuto(data){
  try { await api('/api/bank/money', 'POST', data); toast(t('saved')); } catch(e){ toast(e.message, true); }
  refresh();
}
$('#bkWdOn').onchange = e => bankAuto({wd_on: e.target.checked});
let wdPick = '';                                     /* the chosen time, until the status echoes it */
const two = n => String(n).padStart(2, '0');
for (const [col, list] of [['h', [...Array(24).keys()]], ['m', [...Array(12).keys()].map(i => i * 5)]])
  $(`#popTime [data-col=${col}]`).innerHTML = list.map(n => `<button type="button" data-v="${two(n)}">${two(n)}</button>`).join('');
function showWdTime(v){
  const [h, m] = v.split(':');
  $('#bkWdTime .tp-btn b').textContent = v;
  $$('#popTime .tp-grid button').forEach(b => b.classList.toggle('on', b.dataset.v === (b.parentNode.dataset.col === 'h' ? h : m)));
}
$('#popTime').onclick = e => {
  const b = e.target.closest('button[data-v]'); if (!b) return;
  const [h, m] = (wdPick || settings.bank_wd_time || '00:00').split(':'), col = b.parentNode.dataset.col;
  const v = col === 'h' ? `${b.dataset.v}:${m}` : `${h}:${b.dataset.v}`;
  wdPick = v; showWdTime(v);
  if (col === 'm') $('#popTime').hidden = true;
  bankAuto({wd_time: v});
};
$('#bkDep').onclick = () => bankAsk('dep', 0);
$('#bkSend').onclick = () => bankAsk('send', 0);
$('#bkStop').onclick = () => bankAsk('cancel', 0);
$('#bkBal').onclick = () => bankAsk('bal', 0);
$('#bkList').addEventListener('click', e => {
  const o = e.target.closest('button[data-op]');
  if (o){ if (!o.disabled) bankAsk(o.dataset.op, +o.dataset.uid); return; }
  const c = e.target.closest('button[data-copy]'), b = e.target.closest('button[data-bank]');
  if (c) copyText(c.dataset.copy); else if (b && !b.disabled) askBank(+b.dataset.bank);
});
window.addEventListener('page', () => { renderPoints(); renderBank(); });
setInterval(() => { if (!document.hidden){ renderPoints(); renderBank(); } }, 1000);
