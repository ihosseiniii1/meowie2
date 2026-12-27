/* ---------- sidebar pages: calendar (days 1..15) and «باغچه میویی» ---------- */
let calData = null, calBusy = false;
async function loadCalendar(){
  if (page !== 'calendar' || document.hidden || calBusy) return;
  calBusy = true;
  try { calData = await api('/api/calendar'); renderCalendar(); }
  catch(e){ if (!calData) setH($('#calList'), `<div class="placeholder">${esc(e.message)}</div>`); }
  finally { calBusy = false; }
}
function renderCalendar(){
  if (page !== 'calendar' || !calData) return;
  const list = calData.accounts, total = list.length;
  const days = Array.from({length: total ? calData.days : 0}, (_, i) => {
    const all = list.map(a => a.days[i]), got = all.filter(d => d.claimed), seen = {};
    got.forEach(d => { if (d.text) seen[d.text] = (seen[d.text] || 0) + 1; });
    return {day: i + 1, n: got.length, locked: !got.length && all.every(d => d.locked),
            text: Object.keys(seen).sort((x, y) => seen[y] - seen[x])[0] || ''};
  });
  const sum = days.reduce((n, d) => n + d.n, 0);
  setH($('#calStats'), tile('users', t('cal_s_acc'), total) + tile('check', t('cal_s_got'), sum, 'ok')
    + tile('cal', t('cal_s_left'), total * calData.days - sum, 'gold'));
  setH($('#calList'), total ? `<div class="card sec cal-acc" data-key="all">
    <div class="cal-h"><b></b><button type="button" class="btn sm" data-cal="all">${t('cal_check_all')}</button></div>
    <div class="cal-days">${days.map(d => `<div class="cal-day ${d.n === total ? 'got' : d.locked ? 'locked' : 'open'}" data-key="${d.day}">
      <header><span>${esc(tf('cal_day_n', {d: d.day}))}</span>${d.n === total ? ic('check', 'sm') : d.locked ? ic('lock', 'sm') : ''}</header>
      <p dir="auto">${esc(d.n ? d.text || t('cal_no_text') : d.locked ? t('cal_locked') : t('cal_not_yet'))}</p>
      <small>${esc(tf('cal_of_acc', {n: d.n, total}))}</small></div>`).join('')}</div></div>` : `<div class="placeholder">${t('auto_none')}</div>`);
}
$('#calList').addEventListener('click', async e => {
  const b = e.target.closest('button[data-cal]'); if (!b || b.disabled || !calData) return;
  b.disabled = true;
  const run = calData.accounts.filter(a => a.online && a.running);
  const res = await Promise.allSettled(run.map(a => api(`/api/accounts/${a.uid}/cal-check`, 'POST', {})));
  const ok = res.filter(r => r.status === 'fulfilled').length;
  toast(`${ok}/${run.length}`, ok < run.length);
  b.disabled = false; loadCalendar();
});

function renderGarden(){
  if (page !== 'garden') return;
  setH($('#gdList'), accs.map(a => {
    const state = !a.garden_on ? t('pf_garden_off') : settings.garden_enabled === false ? t('pf_all_off') : !a.running ? t('stopped') : jobWhy(a, 'g_at') || fmtLeft(a.g_at);
    return `<div class="gd-row" data-key="${a.uid}"><div class="gd-who"><b><bdi>${esc(a.name || a.uid)}</bdi></b><small><bdi dir="auto">${esc(state)}</bdi></small></div>
      <label class="sw"><input type="checkbox" data-uid="${a.uid}" data-g="garden" ${a.garden_on ? 'checked' : ''}>${t('gp_garden')}</label>
      <label class="sw"><input type="checkbox" data-uid="${a.uid}" data-g="gprem" ${a.g_premium ? 'checked' : ''}>${t('gp_only')}</label></div>`;
  }).join('') || `<div class="placeholder">${t('auto_none')}</div>`);
}
$('#gdList').addEventListener('change', async e => {
  const i = e.target.closest('input[data-g]'); if (!i) return;
  $('#gdList')._h = null;
  await doAct(+i.dataset.uid, i.dataset.g + (i.checked ? '-on' : '-off'));
  renderGarden();
});
window.addEventListener('page', () => { loadCalendar(); renderGarden(); });
setInterval(loadCalendar, 5000);
setInterval(() => { if (!document.hidden) renderGarden(); }, 1000);
