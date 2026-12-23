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
  const list = calData.accounts;
  const got = list.reduce((n, a) => n + a.days.filter(d => d.claimed).length, 0);
  setH($('#calStats'), tile('users', t('cal_s_acc'), list.length) + tile('check', t('cal_s_got'), got, 'ok')
    + tile('cal', t('cal_s_left'), list.length * calData.days - got, 'gold'));
  setH($('#calList'), list.map(a => {
    const n = a.days.filter(d => d.claimed).length;
    const note = a.need_level ? t('locked_level') + a.need_level : !a.running ? t('stopped') : '';
    return `<div class="card sec cal-acc" data-key="${a.uid}">
      <div class="cal-h"><b><bdi>${esc(a.name || a.uid)}</bdi></b><span>${esc(tf('cal_count', {n, total: calData.days}))}${note ? ' · ' + esc(note) : ''}</span>
        <button type="button" class="btn sm" data-cal="cal-check" data-uid="${a.uid}" ${a.online && a.running ? '' : 'disabled'}>${t('cal_check')}</button></div>
      <div class="cal-days">${a.days.map(d => `<div class="cal-day ${d.claimed ? 'got' : d.locked ? 'locked' : 'open'}" data-key="${d.day}">
        <header><span>${esc(tf('cal_day_n', {d: d.day}))}</span>${d.claimed ? ic('check', 'sm') : d.locked ? ic('lock', 'sm') : ''}</header>
        <p dir="auto">${esc(d.claimed ? d.text || t('cal_no_text') : d.locked ? t('cal_locked') : t('cal_not_yet'))}</p>
        <small><bdi dir="ltr">${esc(d.at)}</bdi></small></div>`).join('')}</div></div>`;
  }).join('') || `<div class="placeholder">${t('auto_none')}</div>`);
}
$('#calList').addEventListener('click', async e => {
  const b = e.target.closest('button[data-cal]'); if (!b || b.disabled) return;
  await doAct(+b.dataset.uid, b.dataset.cal); loadCalendar();
});

function renderGarden(){
  if (page !== 'garden') return;
  setH($('#gdList'), accs.map(a => {
    const state = !a.garden_on ? t('pf_garden_off') : settings.garden_enabled === false ? t('pf_all_off') : jobWhy(a, 'g_at') || fmtLeft(a.g_at);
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
