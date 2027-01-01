/* ---------- «سرقت میویی»: the team list (/heist) and one page per team (/heist/<id>) ---------- */
let heist = null, hsBusy = false, hsLast = 0;
const HS_LOC = {super:'hs_super', bank:'hs_bank', jewel:'hs_jewel'};
const HS_STEPS = ['lobby', 'join', 'safe', 'boxes', 'move', 'drive'];
const hsOnPage = () => page === 'heist' || page === 'team';
async function loadHeist(){
  if (!hsOnPage() || hsBusy || document.hidden) return;
  hsBusy = true; hsLast = Date.now();
  try { heist = await api('/api/heist'); renderHeist(); } catch(e){} finally { hsBusy = false; }
}
const hsNum = v => (+v || 0).toLocaleString('en-US');
const hsClock = s => new Date(s * 1000).toTimeString().slice(0, 8);
const hsBars = n => `<span class="hs-bar">${[0,1,2,3,4].map(k => `<i class="${k < n ? 'f' : ''}"></i>`).join('')}</span>`;
const hsAv = tm => { const h = hue(tm.id); return `<span class="av" style="background:linear-gradient(135deg,hsl(${h} 62% 58%),hsl(${h + 18} 58% 46%))">${esc(tm.name.charAt(0))}</span>`; };
function hsWhen(l){
  if (!l.open) return `<b class="off">${tf('hs_locked', {n: l.need})}</b>`;
  return l.next > nowS() ? `<b class="ltr" data-ts="${l.next}">${fmtLeft(l.next)}</b>` : `<b class="ok">${t('hs_ready_now')}</b>`;
}
/* [pill / dot class, label] */
function hsState(tm){
  if (tm.busy) return ['on', t('hs_busy')];
  if (!tm.ready) return ['', t('hs_setup')];
  if (tm.msg.startsWith('منتظر')) return ['wait', t('hs_waiting')];
  return ['', t('hs_wait')];
}
const hsEvent = (e, who) => `<div class="hs-ev" data-key="${e.t}-${e.uid || ''}"><small class="ltr">${hsClock(e.t)}</small><p>${who ? `<b><bdi>${esc(who)}</bdi></b>` : ''}${esc(e.text)}</p></div>`;

function renderList(){
  $('#hsOn').checked = heist.on; $('#hsRename').checked = heist.rename;
  $('#hsBoxesOn').checked = heist.boxes_on; $('#hsBoxes').disabled = !heist.boxes_on;
  if (document.activeElement !== $('#hsBoxes')) $('#hsBoxes').value = heist.boxes;
  $('#hsCount').textContent = tf('hs_count', {n: heist.teams.length, free: heist.free, ok: heist.eligible});
  const sum = k => heist.teams.reduce((n, x) => n + (+x[k] || 0), 0);
  setH($('#hsKpi'), tile('users', t('hs_k_teams'), heist.teams.length) + tile('play', t('hs_k_run'), heist.teams.filter(x => x.busy).length, 'gold')
    + tile('check', t('hs_k_wins'), sum('wins'), 'ok') + tile('bank', t('hs_k_earned'), hsNum(sum('earned'))));
  const teams = [...heist.teams].sort((a, b) => b.busy - a.busy);
  setH($('#hsList'), teams.length ? teams.map(tm => {
    const [cls, label] = hsState(tm), next = tm.locs.filter(l => l.open).sort((a, b) => a.next - b.next)[0];
    const line = tm.busy && tm.live ? esc(tm.live.feed[0]?.text || t('hs_st_' + tm.live.step))
      : tm.msg ? esc(tm.msg) : next ? `${t(HS_LOC[next.key])} · ${hsWhen(next)}` : '';
    return `<a class="acc hs-team" data-key="${tm.id}" href="/heist/${tm.id}">
      <span class="avw">${hsAv(tm)}<i class="dot ${cls}"></i></span>
      <span class="who"><span class="nm ltr">${esc(tm.name)}</span><small>${line}</small></span>
      <span class="pill ${cls}">${label}</span><i class="go"></i></a>`;
  }).join('') : `<div class="placeholder">${t(heist.on ? 'hs_none' : 'hs_off')}</div>`);
  setH($('#hsEvents'), (heist.events || []).slice(0, 40).map(e => hsEvent(e, e.team)).join('') || `<div class="placeholder">${t('hs_no_events')}</div>`);
}

function hsLiveHtml(tm){
  const live = tm.live, name = uid => (tm.members.find(m => m.uid === uid) || {}).name || '';
  if (!live) return `<div class="card pcard" data-key="live"><div class="placeholder">${t('hs_idle')}</div></div>`;
  const running = tm.busy && !live.ended, info = live.info || {};
  const result = live.result === 'win' ? ['on', t('hs_won')] : live.result === 'ok' ? ['on', t('hs_done')] : live.result ? ['bad', t('hs_failed')] : ['on', t('hs_live_on')];
  let steps = '';
  if (live.kind === 'heist'){
    const at = HS_STEPS.indexOf(live.step);
    steps = `<ol class="hs-steps">${HS_STEPS.map((s, i) => `<li class="${live.result === 'win' || i < at ? 'done' : i === at ? (live.result === 'fail' ? 'bad' : 'now') : ''}">${t('hs_st_' + s)}</li>`).join('')}</ol>`;
  }
  const card = (k, icon, value) => `<div class="job" data-key="${k}"><div class="jh">${ic(icon)}<span>${t(k)}</span></div><div class="jv"><b class="ltr">${esc(value)}</b></div></div>`;
  let cards = '';
  if (running){
    if (info.answer) cards += card('hs_answer', 'key', `${info.typed || '—'} / ${info.answer}`);
    if (info.total) cards += card('hs_progress', 'check', `${info.done} / ${info.total}`);
    if ('safe' in info) cards += card('hs_guard', 'shield', t(info.safe ? 'hs_clear' : 'hs_here'));
    if (info.lane) cards += card('hs_lane', 'target', info.lane);
    if (info.police != null) cards += card('hs_police', 'clock', Math.floor(info.police / 60) + ':' + String(info.police % 60).padStart(2, '0'));
  }
  const title = live.kind === 'heist' ? t(HS_LOC[live.loc]) : t('hs_st_' + live.kind);
  return `<div class="card pcard" data-key="live">
      <div class="meta2" style="margin-bottom:12px"><span class="pill ${result[0]}">${result[1]}</span><b>${title}</b>${running ? '' : `<span>${t('hs_last_run')} · <bdi dir="ltr">${hsClock(live.ended || live.started)}</bdi></span>`}</div>
      ${steps}${cards ? `<div class="jobs" style="margin-bottom:10px">${cards}</div>` : ''}
      <div class="hs-feed">${live.feed.map(e => hsEvent(e, name(e.uid))).join('')}</div></div>`;
}

function renderTeam(){
  const box = $('#tm'), tm = heist.teams.find(x => x.id === teamId);
  if (!tm){ setH(box, `<div class="placeholder">${t('hs_notfound')}</div>`); return; }
  const [cls, label] = hsState(tm);
  const events = (heist.events || []).filter(e => e.id ? e.id === tm.id : e.team === tm.name);
  setH(box, `
  <div class="card phero" data-key="hero">
    <div class="avw">${hsAv(tm)}<i class="dot ${cls}"></i></div>
    <div class="who"><h1 class="ltr">${esc(tm.name)}</h1><div class="meta2"><span class="pill ${cls}">${label}</span><span><bdi>${esc(tm.group)}</bdi></span><span>${tf('hs_lvl', {n: tm.level})}</span></div></div>
    <div class="pacts">
      <button type="button" class="btn pri" data-hs="now" ${tm.busy ? 'disabled' : ''}>${ic('zap', 'sm')}${t('hs_now')}</button>
      <button type="button" class="btn bad" data-hs="disband">${ic('trash', 'sm')}${t('hs_disband')}</button>
    </div>
  </div>
  ${tm.msg ? `<div class="hint" data-key="msg">${esc(tm.msg)}</div>` : ''}
  <h2 class="ptitle" data-key="t1">${t('hs_live')}</h2>
  ${hsLiveHtml(tm)}
  <h2 class="ptitle" data-key="t2">${t('hs_members')}</h2>
  <div class="jobs" data-key="members">${tm.members.map(m => `<a class="job ${tm.busy && tm.live?.actor === m.uid ? 'now' : ''}" data-key="${m.uid}" href="/accounts/${m.uid}">
      <div class="jh">${ic('users')}<span>${t('hs_role' + m.role)}${m.host ? ' · THEFT' : ''}</span></div>
      <div class="jv"><b><bdi>${esc(m.name)}</bdi></b></div><small>${tf('hs_lvl', {n: m.level})}</small>${hsBars(m.skill)}</a>`).join('')}</div>
  <h2 class="ptitle" data-key="t3">${t('hs_places')} <small>${tf('hs_stats', {w: tm.wins, f: tm.fails, e: hsNum(tm.earned)})}</small></h2>
  <div class="jobs" data-key="places">${tm.locs.map(l => `<div class="job" data-key="${l.key}"><div class="jh">${ic('clock')}<span>${t(HS_LOC[l.key])}</span></div><div class="jv">${hsWhen(l)}</div></div>`).join('')}</div>
  <h2 class="ptitle" data-key="t4">${t('hs_history')}</h2>
  <div class="card pcard hs-feed" data-key="history">${events.map(e => hsEvent(e)).join('') || `<div class="placeholder">${t('hs_no_events')}</div>`}</div>`);
}
function renderHeist(){
  if (!hsOnPage() || !heist) return;
  if (page === 'team') renderTeam(); else renderList();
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
/* cards are real links (open in a new tab works); a plain click stays inside the panel */
function hsLink(e){
  const a = e.target.closest('a[href]');
  if (!a || e.ctrlKey || e.metaKey || e.shiftKey) return;
  e.preventDefault(); go(a.getAttribute('href').slice(1));
}
$('#hsList').addEventListener('click', hsLink);
$('#tm').addEventListener('click', async e => {
  const b = e.target.closest('button[data-hs]');
  if (!b) return hsLink(e);
  const team = teamId;
  if (b.dataset.hs === 'disband' && !await ask({title: t('hs_disband'), text: t('hs_disband_q'),
      actions: [{label: t('hs_disband'), value: true, cls: 'pri'}, {label: t('cancel'), value: null, cls: 'ghost'}]})) return;
  await hsSet({action: b.dataset.hs, team});
  if (b.dataset.hs === 'disband' && heist && !heist.teams.some(x => x.id === team)) go('heist');
});
$('#tmBack').onclick = () => go('heist');
window.addEventListener('page', () => { renderHeist(); loadHeist(); });
/* every second while a team on screen is working, otherwise every 3 seconds */
setInterval(() => {
  const busy = heist?.teams.some(x => x.busy && (page !== 'team' || x.id === teamId));
  if (Date.now() - hsLast >= (busy ? 900 : 2900)) loadHeist();
}, 1000);
