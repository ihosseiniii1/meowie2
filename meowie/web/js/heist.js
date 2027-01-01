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
function renderHeist(){
  if (page !== 'heist' || !heist) return;
  $('#hsOn').checked = heist.on; $('#hsRename').checked = heist.rename;
  $('#hsBoxesOn').checked = heist.boxes_on; $('#hsBoxes').disabled = !heist.boxes_on;
  if (document.activeElement !== $('#hsBoxes')) $('#hsBoxes').value = heist.boxes;
  $('#hsCount').textContent = tf('hs_count', {n: heist.teams.length, free: heist.free, ok: heist.eligible});
  setH($('#hsList'), heist.teams.map(tm => `<div class="hs-team" data-key="${tm.id}">
      <div class="hs-head"><b class="ltr">${esc(tm.group || tm.name)}</b><span class="hs-tag ${tm.busy ? 'on' : ''}">${t(tm.busy ? 'hs_busy' : tm.ready ? 'hs_wait' : 'hs_setup')}</span></div>
      <div class="hs-members">${tm.members.map(m => `<div class="trow"><span><b class="ltr">${esc(m.name)}</b>${m.host ? ' · THEFT' : ''}</span><span class="s">${t('hs_role' + m.role)} · ${tf('hs_lvl', {n: m.level})}</span></div>`).join('')}</div>
      <div class="hs-locs">${tm.locs.map(l => `<div class="hs-loc ${l.open ? '' : 'off'}"><small>${t(HS_LOC[l.key])}</small><span>${hsWhen(l)}</span></div>`).join('')}</div>
      <div class="hint">${tf('hs_stats', {w: tm.wins, f: tm.fails, e: (+tm.earned).toLocaleString('en-US')})}${tm.msg ? '<br>' + esc(tm.msg) : ''}</div>
      <div class="bk-bar"><button type="button" class="btn sm" data-hs="now" data-team="${tm.id}">${t('hs_now')}</button>
        <button type="button" class="btn sm ghost" data-hs="disband" data-team="${tm.id}">${t('hs_disband')}</button></div>
    </div>`).join('') || `<div class="placeholder">${t(heist.on ? 'hs_none' : 'hs_off')}</div>`);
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
  const b = e.target.closest('button[data-hs]'); if (!b) return;
  if (b.dataset.hs === 'disband' && !await ask({title: t('hs_disband'), text: t('hs_disband_q'),
      actions: [{label: t('hs_disband'), value: true, cls: 'pri'}, {label: t('cancel'), value: null, cls: 'ghost'}]})) return;
  hsSet({action: b.dataset.hs, team: b.dataset.team});
});
window.addEventListener('page', loadHeist);
setInterval(loadHeist, 3000);
