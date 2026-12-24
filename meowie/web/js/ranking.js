/* ---------- sidebar page: RANKING (the owner account on the «برترین ها» boards) ---------- */
let rkData = null, rkBusy = false;
async function loadRanking(){
  if (page !== 'ranking' || document.hidden || rkBusy) return;
  rkBusy = true;
  try { rkData = await api('/api/ranking'); renderRanking(); }
  catch(e){ if (!rkData) setH($('#rkList'), `<div class="placeholder">${esc(e.message)}</div>`); }
  finally { rkBusy = false; }
}
const rkNum = v => v == null ? '—' : Number(v).toLocaleString('en-US');
function rkDur(sec){
  const d = Math.floor(sec / 86400), h = Math.floor(sec % 86400 / 3600), m = Math.floor(sec % 3600 / 60) || (sec < 3600 ? 1 : 0);
  return [d && tf('rk_d', {n: d}), h && tf('rk_h', {n: h}), !d && m && tf('rk_m', {n: m})].filter(Boolean).join(t('rk_and'));
}
const RK = [['candy', 'candy-bow'], ['snow', 'flake'], ['group', 'tree']];
let rkTab = 'candy';
/* the climb: how far the owner is on the way to the row above, drawn as a candy stick */
function rkGoal(k, s){
  if (!s) return '';
  if (s.why === 'unknown') return `<div class="rk-goal"><p>${t('rk_unknown')}</p></div>`;
  const first = !s.target;
  const pct = first ? 100 : Math.max(2, Math.min(100, Math.floor(s.me / s.target.value * 100)));
  const eta = first ? '' : s.why === 'early' ? tf('rk_early', {t: rkDur(s.wait)}) : s.why === 'never' ? t('rk_never') : tf('rk_eta', {t: rkDur(s.eta)});
  return `<div class="rk-goal">
    <div class="rk-big"><b dir="ltr">${rkNum(first ? s.lead : s.gap)}</b><span>${first ? t('rk_lead') : esc(tf('rk_to', {pos: s.target.pos}))}</span></div>
    <div class="rk-stick" role="progressbar" aria-valuenow="${pct}" aria-valuemin="0" aria-valuemax="100"><i style="width:${pct}%"></i></div>
    <div class="rk-ends"><span>${k === 'group' ? t('rk_my_group') : t('rk_mine')} <bdi dir="ltr">${rkNum(s.me)}</bdi></span>${first ? '' : `<span><bdi>${esc(s.target.name)}</bdi> <bdi dir="ltr">${rkNum(s.target.value)}</bdi></span>`}</div>
    ${eta ? `<p class="rk-eta">${ic('clock', 'sm')}<span>${esc(eta)}</span></p>` : ''}${first ? '' : rkDaily(k, s)}</div>`;
}
function rkDaily(k, s){
  if (!s.daily) return '';
  const rival = s.rival == null ? t('rk_rival_unknown') : tf('rk_rival', {n: rkNum(s.rival)});
  return `<div class="rk-daily"><h3>${esc(tf('rk_daily_' + (k === 'snow' ? 'snow' : 'candy'), {pos: s.target.pos}))}</h3>
    <ul>${s.daily.map(d => `<li><b dir="ltr">${rkNum(d.n)}</b><span>${esc(tf('rk_in', {n: d.days}))}</span></li>`).join('')}</ul>
    <small>${esc(rival)}</small></div>`;
}
function rkRow(k, r, i, s){
  const mine = s && s.me != null && r.value === s.me;
  const goal = !mine && s && s.target && s.target.pos === i + 1;
  return `<li class="${mine ? 'me' : goal ? 'goal' : ''}" data-key="${i}"><span class="rk-pos p${i + 1}">${i + 1}</span>
    <span class="rk-who"><bdi>${esc(r.name)}</bdi>${k === 'group' ? `<small>${esc(tf('rk_gmeta', {level: r.level, n: rkNum(r.members)}))}</small>` : ''}</span>
    <b dir="ltr">${rkNum(r.value)}</b></li>`;
}
function renderRanking(){
  if (page !== 'ranking' || !rkData) return;
  const o = rkData.owner;
  $('#rkNow').disabled = !o || !o.running;
  setH($('#rkInfo'), esc(!o ? t('rk_no_owner') : (o.name || o.uid) + (o.running ? '' : ' (' + t('stopped') + ')')));
  const rkIc = (k, icon) => PACKS[iconPack] ? PACKS[iconPack] + 'rk-' + k : icon;
  setH($('#rkTabs'), RK.map(([k, def]) => [k, rkIc(k, def)]).map(([k, icon]) => `<button type="button" role="tab" data-rk="${k}" data-key="${k}" aria-selected="${k === rkTab}">${ic(icon)}<span>${t('rk_t_' + k)}</span></button>`).join(''));
  setH($('#rkList'), RK.map(([k, def]) => {
    const icon = rkIc(k, def);
    const b = rkData.boards[k], s = b && b.stats;
    const out = b && s && s.me != null && !b.rows.some(r => r.value === s.me);
    const body = b ? rkGoal(k, s) + `<ol class="rk-rows">${b.rows.map((r, i) => rkRow(k, r, i, s)).join('')}
        ${out ? `<li class="me out" data-key="me"><span class="rk-pos">…</span><span class="rk-who">${k === 'group' ? t('rk_my_group') : t('rk_you')}</span><b dir="ltr">${rkNum(s.me)}</b></li>` : ''}</ol>
      <small class="rk-at">${t('rk_at')} <bdi dir="ltr">${new Date(b.t * 1000).toLocaleTimeString('en-GB')}</bdi></small>`
      : `<div class="placeholder">${ic(icon, 'lg')}<div>${t('rk_none')}</div></div>`;
    return `<section class="rk-board ${k === rkTab ? 'on' : ''}" data-key="${k}"><h2>${ic(icon, 'lg')}<span>${t('rk_t_' + k)}</span></h2>${body}</section>`;
  }).join(''));
}
$('#rkTabs').addEventListener('click', e => { const b = e.target.closest('button[data-rk]'); if (b){ rkTab = b.dataset.rk; renderRanking(); } });
$('#rkNow').onclick = async () => { try { await api('/api/ranking', 'POST', {}); toast(t('rk_queued')); } catch(e){ toast(e.message, true); } };
window.addEventListener('page', loadRanking);
setInterval(loadRanking, 5000);
