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
/* the gold / black bank card (front only) */
const BK_DECO = `<rect width="420" height="240" fill="#141414"/>`
  + `<g fill="none" stroke="#2c2618" stroke-width="1.2">${[50, 72, 94, 116, 138, 160].map(r => `<circle cx="360" cy="215" r="${r}"/>`).join('')}</g>`
  + `<g fill="#2a2416"><ellipse cx="342" cy="150" rx="30" ry="25"/><circle cx="306" cy="122" r="11"/><circle cx="328" cy="101" r="12"/><circle cx="357" cy="101" r="12"/><circle cx="379" cy="122" r="11"/></g>`
  + `<rect x="9" y="9" width="402" height="222" rx="14" fill="none" stroke="#8a6d2a"/><rect x="13" y="13" width="394" height="214" rx="11" fill="none" stroke="#4a3b18" stroke-width=".7"/>`
  + `<g transform="translate(30 26)" fill="#e8c873"><path d="M2 12 0 0l9 6 6-6 6 6 9-6-2 12z"/><rect x="2" y="15" width="26" height="3" rx="1"/></g>`
  + `<text x="390" y="40" fill="#f2d58a" font-size="19" font-weight="600" text-anchor="start" direction="rtl">بانک میویی</text>`
  + `<text x="390" y="57" fill="#a48a4c" font-size="11" text-anchor="end" letter-spacing="3" direction="ltr">MEOWIE BANK</text>`
  + `<rect x="32" y="72" width="52" height="39" rx="7" fill="#d4ae55"/><path d="M32 85h17M32 98h17M67 85h17M67 98h17M49 72v39M67 72v39M49 91.5h18" stroke="#7a5d1c" fill="none"/>`
  + `<g fill="none" stroke="#c9a449" stroke-width="2" stroke-linecap="round"><path d="M100 83q6 9 0 18"/><path d="M108 78q10 14 0 28"/><path d="M116 73q14 19 0 38"/></g>`
  + `<g fill="#8f7a45" font-size="10" direction="ltr"><text x="32" y="188">CARD HOLDER</text><text x="220" y="188">LEVEL</text><text x="286" y="188">TYPE</text></g>`
  + `<g transform="translate(375 204)"><circle r="14" fill="#8a6d2a"/><circle cx="-14" r="14" fill="#e8c873" fill-opacity=".85"/></g>`;
function bankCard(a){
  const no = a.bank_no ? String(a.bank_no).replace(/(.{4})(?=.)/g, '$1 ') : '•••• •••• ••••';
  const name = [...String(a.name || a.uid)], who = name.length > 16 ? name.slice(0, 15).join('') + '…' : name.join('');
  return `<svg viewBox="0 0 420 240" role="img" aria-label="${esc(who + ' ' + (a.bank_no || ''))}">${BK_DECO}`
    + `<text x="210" y="154" fill="#f6e2a6" font-size="${no.length > 16 ? 23 : 29}" text-anchor="middle" font-family="monospace" letter-spacing="3" direction="ltr">${esc(no)}</text>`
    + `<g fill="#f2d58a" font-size="16" font-weight="600" direction="ltr"><text x="32" y="210">${esc(who)}</text><text x="220" y="210">${+a.level || '—'}</text>`
    + `<text x="286" y="210">${esc(a.bank_type || (a.bank_no ? 'عادی' : '—'))}</text></g></svg>`;
}
/* the back of the card (shown on hover): the bank balance at the last look */
function bankBack(a){
  const known = a.bank_bal != null, at = +a.bank_bal_at || 0;
  return `<svg viewBox="0 0 420 240" aria-hidden="true"><rect width="420" height="240" fill="#141414"/>`
    + `<rect x="9" y="9" width="402" height="222" rx="14" fill="none" stroke="#8a6d2a"/><rect y="30" width="420" height="42" fill="#050505"/>`
    + `<text x="210" y="112" fill="#a48a4c" font-size="15" text-anchor="middle" direction="rtl">موجودی حساب</text>`
    + `<text x="210" y="157" fill="#f6e2a6" font-size="36" font-weight="700" text-anchor="middle" font-family="monospace" direction="ltr">${known ? (+a.bank_bal).toLocaleString('en-US') : '—'}</text>`
    + `<text x="210" y="196" fill="#8f7a45" font-size="12" text-anchor="middle" direction="rtl">${known && at ? 'آخرین بررسی: ' + new Date(at * 1000).toLocaleString('fa-IR', {month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit'}) : 'هنوز خوانده نشده'}</text></svg>`;
}
function renderBank(){
  if (page !== 'bank') return;
  const have = accs.filter(a => a.bank_no).length;
  $('#bkCount').textContent = tf('bank_count', {n: have, total: accs.length});
  $('#bkCopy').disabled = !have;
  $('#bkAll').disabled = have === accs.length;
  const dest = settings.bank_dest || '', inp = $('#bkDest');
  if (document.activeElement !== inp && !inp.dataset.dirty) inp.value = dest;
  $('#bkDep').disabled = !have;
  $('#bkSend').disabled = !have || !dest;
  $('#bkStop').disabled = !accs.some(a => a.bank_op);
  $('#bkBal').disabled = !have;
  setH($('#bkList'), accs.map(a => {
    if (a.bank_no){
      const wait = a.bank_op && +a.bank_op_at > Date.now() / 1000 ? ` · <b class="ltr" data-ts="${+a.bank_op_at}">${fmtLeft(a.bank_op_at)}</b>` : '';
      const st = a.bank_op ? (esc(a.bank_op_msg || t('bank_queued')) + wait + (a.running ? '' : ' · ' + t('bank_wait_run'))) : esc(a.bank_op_msg || '');
      const acts = a.bank_op ? `<button type="button" class="btn sm" data-op="cancel" data-uid="${a.uid}">${t('cancel')}</button>`
        : `<button type="button" class="btn sm" data-op="dep" data-uid="${a.uid}">${t('bank_dep')}</button>`
          + `<button type="button" class="btn sm" data-op="send" data-uid="${a.uid}" ${dest && dest !== a.bank_no ? '' : 'disabled'}>${t('bank_send_all')}</button>`;
      const bal = a.bank_bal == null ? '' : `<b>${t('bank_bal')}: <span class="ltr">${(+a.bank_bal).toLocaleString('en-US')}</span></b><br>`;
      return `<div class="bk-item" data-key="${a.uid}"><button type="button" class="bk-card" data-copy="${esc(a.bank_no)}" title="${t('bank_copy')}"><span class="bk-flip">${bankCard(a)}${bankBack(a)}</span></button>
        <div class="bk-foot"><small>${bal}${st}</small>${acts}</div></div>`;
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
