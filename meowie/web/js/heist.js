/* ---------- sidebar page «سرقت میویی» ---------- */
let heist = null, hsBusy = false;
const HS_LOC = {super:'hs_super', bank:'hs_bank', jewel:'hs_jewel'};
async function loadHeist(){
  if (page !== 'heist' || hsBusy || document.hidden) return;
  hsBusy = true;
  try { heist = await api('/api/heist'); renderHeist(); } catch(e){} finally { hsBusy = false; }
}
function hsWhen(l){
  if (!l.open) return tf('hs_locked', {n: l.need});
  return l.next > Date.now() / 1000 ? `<b class="ltr" data-ts="${l.next}">${fmtLeft(l.next)}</b>` : t('hs_ready_now');
}
const hsOpen = new Set();
const hsBars = n => `<span class="hs-bar">${[0,1,2,3,4].map(k => `<i class="${k < n ? 'f' : ''}"></i>`).join('')}</span>`;
function hsState(tm){
  if (tm.busy) return ['run', t('hs_busy')];
  if (!tm.ready) return ['idle', t('hs_setup')];
  if (tm.msg.startsWith('منتظر')) return ['wait', t('hs_waiting')];
  return ['ok', t('hs_wait')];
}
function hsRow(tm){
  const [cls, label] = hsState(tm), open = hsOpen.has(tm.id);
  const next = tm.locs.filter(l => l.open).sort((a, b) => a.next - b.next)[0];
  const more = !open ? '' : `<tr class="hs-more" data-key="${tm.id}-more"><td colspan="5">
      <div class="hs-members">${tm.members.map(m => `<div><b class="ltr">${esc(m.name)}</b><small>${t('hs_role' + m.role)}${m.host ? ' · THEFT' : ''} · ${tf('hs_lvl', {n: m.level})}</small></div>`).join('')}</div>
      <div class="hs-locs">${tm.locs.map(l => `<div class="${l.open ? '' : 'off'}"><small>${t(HS_LOC[l.key])}</small>${hsWhen(l)}</div>`).join('')}</div>
      <div class="hint">${tf('hs_stats', {w: tm.wins, f: tm.fails, e: (+tm.earned).toLocaleString('en-US')})}${tm.msg ? '<br>' + esc(tm.msg) : ''}</div>
      <div class="bk-bar"><button type="button" class="btn sm" data-hs="now" data-team="${tm.id}">${t('hs_now')}</button>
        <button type="button" class="btn sm ghost" data-hs="disband" data-team="${tm.id}">${t('hs_disband')}</button></div></td></tr>`;
  return `<tr class="hs-row ${cls}" data-key="${tm.id}" data-open="${tm.id}" tabindex="0" aria-expanded="${open}">
      <td><b class="ltr">${esc(tm.name)}</b></td><td><em>${label}</em></td><td>${next ? hsWhen(next) : '—'}</td>
      <td class="hs-sk">${tm.members.map(m => `<span title="${esc(m.name)}">${hsBars(m.skill)}</span>`).join('')}</td>
      <td class="ltr">${(+tm.earned).toLocaleString('en-US')}</td></tr>${more}`;
}
function renderHeist(){
  if (page !== 'heist' || !heist) return;
  $('#hsOn').checked = heist.on; $('#hsRename').checked = heist.rename;
  $('#hsBoxesOn').checked = heist.boxes_on; $('#hsBoxes').disabled = !heist.boxes_on;
  if (document.activeElement !== $('#hsBoxes')) $('#hsBoxes').value = heist.boxes;
  $('#hsCount').textContent = tf('hs_count', {n: heist.teams.length, free: heist.free, ok: heist.eligible});
  const sum = k => heist.teams.reduce((n, x) => n + (+x[k] || 0), 0);
  setH($('#hsKpi'), [['hs_k_teams', heist.teams.length], ['hs_k_run', heist.teams.filter(x => x.busy).length],
    ['hs_k_wins', sum('wins')], ['hs_k_earned', sum('earned').toLocaleString('en-US')]]
    .map(([k, v]) => `<div><small>${t(k)}</small><b class="ltr">${v}</b></div>`).join(''));
  const order = {run: 0, wait: 1, idle: 2, ok: 3};
  const teams = [...heist.teams].sort((a, b) => order[hsState(a)[0]] - order[hsState(b)[0]]);
  setH($('#hsList'), teams.length ? `<table class="hs-table"><thead><tr>${['hs_c_team', 'hs_c_state', 'hs_c_next', 'hs_c_skills', 'hs_c_earned']
      .map(k => `<th>${t(k)}</th>`).join('')}</tr></thead><tbody>${teams.map(hsRow).join('')}</tbody></table>`
    : `<div class="placeholder">${t(heist.on ? 'hs_none' : 'hs_off')}</div>`);
  setH($('#hsEvents'), (heist.events || []).map(e => `<div class="hs-ev"><small class="ltr">${new Date(e.t * 1000).toTimeString().slice(0, 5)}</small><p><b class="ltr">${esc(e.team)}</b>${esc(e.text)}</p></div>`).join('')
    || `<div class="placeholder">${t('hs_no_events')}</div>`);
}
async function hsSet(data){
  try { heist = await api('/api/heist', 'POST', data); toast(t('saved')); } catch(e){ toast(e.message, true); }
  renderHeist();
}
$('#hsOn').onchange = async e => {
  const on = e.target.checked;
  if (on && !await ask({title: t('hs_on'), text: t('hs_on_q'),
      actions: [{label: t('hs_on_yes'), value: true, cls: 'pri'}, {label: t('cancel'), value: null, cls: 'ghost'}]})){ e.target.checked = false; return; }
  hsSet({on});
};
$('#hsRename').onchange = e => hsSet({rename: e.target.checked});
$('#hsBoxesOn').onchange = e => hsSet({boxes_on: e.target.checked});
$('#hsBoxes').onchange = e => hsSet({boxes: +e.target.value});
$('#hsList').addEventListener('click', async e => {
  const b = e.target.closest('button[data-hs]');
  if (!b){
    const row = e.target.closest('tr[data-open]'); if (!row) return;
    const id = row.dataset.open; hsOpen.has(id) ? hsOpen.delete(id) : hsOpen.add(id); renderHeist(); return;
  }
  if (b.dataset.hs === 'disband' && !await ask({title: t('hs_disband'), text: t('hs_disband_q'),
      actions: [{label: t('hs_disband'), value: true, cls: 'pri'}, {label: t('cancel'), value: null, cls: 'ghost'}]})) return;
  hsSet({action: b.dataset.hs, team: b.dataset.team});
});
$('#hsList').addEventListener('keydown', e => { if (e.key === 'Enter' && e.target.dataset.open) e.target.click(); });
window.addEventListener('page', loadHeist);
setInterval(loadHeist, 3000);
