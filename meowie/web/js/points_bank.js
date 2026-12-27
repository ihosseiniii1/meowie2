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
function renderBank(){
  if (page !== 'bank') return;
  $('#bkCopy').disabled = !accs.some(a => a.bank_no);
  setH($('#bkList'), accs.map(a => {
    const run = a.running && a.status === 'online';
    const state = !a.bank_want ? (a.bank_no ? '' : t('bank_none')) : !run ? t('bank_wait_run')
      : +a.bank_at > Date.now() / 1000 ? `${esc(a.bank_msg || t('bank_queued'))} · <b class="ltr" data-ts="${+a.bank_at}">${fmtLeft(a.bank_at)}</b>` : t('bank_queued');
    return `<div class="trow" data-key="${a.uid}"><span><b>${esc(a.name || a.uid)}</b><div class="hint" style="margin:0">${a.bank_no ? `<bdi class="ltr">${esc(a.bank_no)}</bdi> ` : ''}${state}</div></span>
      <span class="s">${a.bank_no ? `<button type="button" class="btn sm" data-copy="${esc(a.bank_no)}">${t('bank_copy')}</button> ` : ''}<button type="button" class="btn sm" data-bank="${a.uid}" ${a.bank_want ? 'disabled' : ''}>${t(a.bank_no ? 'bank_again' : 'bank_on')}</button></span></div>`;
  }).join('') || `<div class="placeholder">${t('auto_none')}</div>`);
}
async function copyText(v){ try { await navigator.clipboard.writeText(v); toast(t('bank_copied')); } catch(e){ toast(v, true); } }
async function askBank(uid){ try { const r = await api('/api/bank', 'POST', uid ? {uid} : {}); toast(tf('bank_started', {n: r.total}), !r.total); } catch(e){ toast(e.message, true); } refresh(); }
$('#ptOn').onchange = async () => { try { await api('/api/points', 'POST', {enabled: $('#ptOn').checked}); toast(t('saved')); } catch(e){ toast(e.message, true); } refresh(); };
$('#ptNow').onclick = async () => { try { const r = await api('/api/points', 'POST', {now: true}); toast(r.total ? tf('candy_queued', {n: r.total}) : t('candy_none'), !r.total); } catch(e){ toast(e.message, true); } };
$('#bkAll').onclick = () => askBank(0);
$('#bkCopy').onclick = () => copyText(accs.filter(a => a.bank_no).map(a => `${a.name || a.uid}: ${a.bank_no}`).join('\n'));
$('#bkList').addEventListener('click', e => {
  const c = e.target.closest('button[data-copy]'), b = e.target.closest('button[data-bank]');
  if (c) copyText(c.dataset.copy); else if (b && !b.disabled) askBank(+b.dataset.bank);
});
window.addEventListener('page', () => { renderPoints(); renderBank(); });
setInterval(() => { if (!document.hidden){ renderPoints(); renderBank(); } }, 1000);
