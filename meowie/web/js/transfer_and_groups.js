/* ---------- page: transfer (owner -> accounts) ---------- */
let trId = null, trT = null, trBusy = false;
const TR_ST = () => ({queued:t('tr_st_queued'), running:t('tr_st_running'), waiting:t('tr_st_waiting'), done:t('tr_st_done'), error:t('tr_st_error'), skipped:t('tr_st_skipped')});
function stopTrPoll(){ clearTimeout(trT); trT = null; }
function trMode(){ const v = $('#trMode').value; return v === 'smart' || v === 'topup' || v === 'collect' ? v : 'each'; }
let trPrev = 'each';
const TR_AMT = () => ({each:t('tr_amt_each'), smart:t('tr_amt_smart'), topup:t('tr_amt_topup'), collect:t('tr_amt_collect')});
const trDef = () => ({each: settings.owner_amount || '100k', smart: settings.owner_per || '50k', topup: settings.owner_min || '50k', collect: settings.collect_keep || '100k'});
function trApplyMode(){
  const m = trMode();
  $('#trAmtL').textContent = TR_AMT()[m];
  $('#trTimesBox').hidden = m !== 'each'; $('#trBudgetBox').hidden = m !== 'topup';
  $('#trHintEach').hidden = m !== 'each'; $('#trHintSmart').hidden = m !== 'smart'; $('#trHintTop').hidden = m !== 'topup';
  $('#trParBox').hidden = m !== 'collect'; $('#trHintCollect').hidden = m !== 'collect';
  $('#trOwnerL').textContent = m === 'collect' ? t('tr_owner_l_recv') : t('tr_owner_l');
}
function fmtEta(s){ s = Math.max(0, +s || 0); return s >= 90 ? Math.round(s / 60) + t('min') : Math.round(s) + t('sec'); }
function renderTr(j){
  const c = j.counts, sm = j.mode === 'smart', tp = j.mode === 'topup', cl = j.mode === 'collect', pm = sm || tp || cl;
  const rt = j.retry && j.retry.round && !j.done ? ' · ' + tf('tr_retry_of', {a: j.retry.round, b: j.retry.rounds}) : '';
  $('#trBar').style.width = Math.round((c.ok + c.error + c.skipped) / Math.max(1, c.total) * 100) + '%';
  const head = sm ? tf('tr_head_smart', {amt: j.amount, total: j.total, eta: fmtEta(j.eta)})
    : tp ? tf('tr_head_top', {thr: j.thr, budget: j.budget ? t('tr_budget_part') + j.budget : '', total: j.total})
    : cl ? tf('tr_head_collect', {keep: j.keep, c: j.collected, total: j.total})
    : tf('tr_head_each', {amt: j.amount});
  $('#trDesc').textContent = j.done ? (j.cancelled ? t('tr_done_cancel') : (j.fatal ? tf('tr_done_fatal', {msg: j.fatal}) : (cl ? tf('tr_done_collect', {n: j.collected}) : t('tr_done')))) : head + rt;
  setH($('#trSum'), `<span>${tf('tr_c_total', {n: c.total})}</span>` + (c.ok ? `<span class="s-ok">${tf('tr_c_ok', {n: c.ok})}</span>` : '') + (c.error ? `<span class="s-bad">${tf('tr_c_err', {n: c.error})}</span>` : '')
    + (c.skipped ? `<span>${tf('tr_c_skip', {n: c.skipped})}</span>` : '') + (c.left ? `<span>${tf('tr_c_left', {n: c.left})}</span>` : ''));
  setH($('#trList'), j.items.map(i => `<div class="trow ${i.status}"><span>${esc(i.name) || i.uid}</span><span class="s">${TR_ST()[i.status] || i.status}${i.done && !pm ? ` · ${i.done}/${j.times}` : ''}${i.msg && (i.status !== 'done' || pm) ? ' · ' + esc(i.msg) : ''}</span></div>`).join(''));
  const plan = sm && j.plan ? j.plan : [];
  $('#trPlan').hidden = $('#trPlanSep').hidden = !plan.length;
  setH($('#trPlan'), plan.map(p => `<div class="trow"><span>${esc(p.from)} ← ${esc(p.to)}</span><span class="s ltr">${esc(p.amount)} · ~${fmtEta(p.at)}</span></div>`).join(''));
  const lo = sm && j.leftover ? j.leftover : [];
  const parts = lo.map(x => tf('tr_leftover', {amount: x.amount, name: x.name}));
  const mem = j.memory || [];
  if (mem.length) parts.push((j.done ? t('tr_mem_done') : t('tr_mem_wait')) + mem.map(x => `${x.name}${x.safe ? '' : ' ' + t('tr_manual_check')}`).join(t('list_sep')));
  $('#trLeft').hidden = !parts.length; $('#trLeft').textContent = parts.join(' · ');
  $('#trGo').disabled = !j.done; $('#trCancel').hidden = j.done;
}
async function pollTr(){
  if (!trId) return;
  try { const j = await api('/api/transfer/' + trId); renderTr(j); if (j.done){ stopTrPoll(); return; } } catch(err){ $('#trErr').textContent = err.message; }
  trT = setTimeout(pollTr, 1500);
}
function fillTransfer(){
  if (!trBusy){
    const md = settings.owner_mode, m2 = md === 'smart' || md === 'topup' || md === 'collect' ? md : 'each';
    $('#trOwner').value = settings.owner_id || ''; $('#trTimes').value = settings.owner_times || 1;
    $('#trMode').value = m2; trPrev = m2;
    $('#trAmt').value = trDef()[m2]; $('#trBudget').value = settings.owner_budget || '';
    $('#trPar').value = settings.collect_par || 5;
    trApplyMode();
  }
  $('#trErr').textContent = '';
  if (status_transfer && !trId){ trId = status_transfer.id; renderTr(status_transfer); stopTrPoll(); pollTr(); }
}
$('#trMode').onchange = () => {
  const d = trDef(), cur = $('#trAmt').value.trim();
  if (!cur || cur === d[trPrev]) $('#trAmt').value = d[trMode()];
  trPrev = trMode(); trApplyMode();
};
$('#trGo').onclick = async () => {
  $('#trErr').textContent = '';
  try {
    const j = await api('/api/transfer', 'POST', {owner_id:$('#trOwner').value, amount:$('#trAmt').value, times:$('#trTimes').value, mode:trMode(), budget:$('#trBudget').value, par:$('#trPar').value});
    trId = j.id; trBusy = true; renderTr(j); stopTrPoll(); pollTr();
  } catch(err){ $('#trErr').textContent = err.message; }
};
$('#trCancel').onclick = async () => { try { if (trId) renderTr(await api(`/api/transfer/${trId}/cancel`, 'POST', {})); } catch(err){ $('#trErr').textContent = err.message; } };

/* ---------- page: garden groups ---------- */
let status_gg = null, ggJob = null, ggId = null, ggT = null;
const GG_ST = () => ({queued:t('gg_st_queued'), running:t('gg_st_running'), done:t('gg_st_done'), partial:t('gg_st_partial'), small:t('gg_st_small'), error:t('gg_st_error'), skipped:t('gg_st_skipped')});
function stopGG(){ clearTimeout(ggT); ggT = null; }
function renderGG(j){
  const byUid = {}; (j && j.items || []).forEach(i => byUid[i.uid] = i);
  const c = j ? j.counts : null;
  if (j){
    const jn = j.join || {done:0, total:0, incomplete:0, failed:0};
    $('#ggBar').style.width = Math.round((jn.total ? jn.done / jn.total : (c.ok + (c.partial||0) + c.error + c.skipped) / Math.max(1, c.total)) * 100) + '%';
    const PHASE = () => j.phase === 'join' ? t('gg_phase_join') : j.phase === 'bots' ? t('gg_phase_bots') : j.phase === 'links' ? t('gg_phase_links') : j.phase === 'scan' ? t('gg_phase_scan') : t('gg_phase_create');
    $('#ggDesc').textContent = j.done ? (j.cancelled ? t('cancelled') : tf('gg_done', {s: j.elapsed})) : tf('gg_running', {phase: PHASE(), s: j.elapsed});
    setH($('#ggSum'), `<span>${tf('gg_c_total', {n: c.total})}</span>` + (c.ok ? `<span class="s-ok">${tf('gg_c_ok', {n: c.ok})}</span>` : '') + ((c.small||0) ? `<span class="s-dup">${tf('gg_c_small', {n: c.small||0})}</span>` : '') + ((c.partial||0) ? `<span class="s-dup">${tf('gg_c_partial', {n: c.partial||0})}</span>` : '') + (c.error ? `<span class="s-bad">${tf('gg_c_err', {n: c.error})}</span>` : '')
      + (c.skipped ? `<span>${tf('gg_c_skip', {n: c.skipped})}</span>` : '') + (c.left ? `<span>${tf('gg_c_left', {n: c.left})}</span>` : '')
      + (jn.total ? `<span class="${jn.done >= jn.total ? 's-ok' : 's-dup'}">${tf('gg_joins_of', {a: jn.done, b: jn.total})}</span>` : '')
      + (jn.incomplete ? `<span class="s-dup">${tf('gg_c_inc', {n: jn.incomplete})}</span>` : '') + (jn.failed ? `<span class="s-bad">${tf('gg_c_jfail', {n: jn.failed})}</span>` : ''));
    const bad = j.bad || [];
    $('#ggBad').hidden = !bad.length;
    $('#ggBad').textContent = bad.map(b => tf('gg_bad_line', {name: b.name, msg: b.msg})).join(' · ');
    $('#ggGo').disabled = !j.done; $('#ggJoins').disabled = !j.done; $('#ggFix').disabled = !j.done; $('#ggCancel').hidden = j.done;
  }
  setH($('#ggList'), accs.map(a => {
    const it = byUid[a.uid] || {};
    const ready = !!a.g_ok, small = !!a.g_small && !ready;
    let st = it.status && !(it.status === 'done' && !ready && !it.link) ? it.status : (ready ? 'done' : 'queued');
    if (small && (st === 'queued' || st === 'done')) st = 'small';
    const link = a.g_link || it.link || '';
    const label = ready ? (it.status === 'partial' ? GG_ST().partial : t('gg_st_done')) : (GG_ST()[st] || st);
    const mem = it.members != null ? it.members : (a.g_small > 0 ? a.g_small : null);
    const memTxt = mem != null ? ' · ' + tf('gg_members', {n: mem}) : '';
    const jh = it.join_have != null ? it.join_have : a.g_join_n, jd = it.join_need != null ? it.join_need : a.g_join_need;
    const joinTxt = jd ? ' · ' + tf('gg_join_prog', {a: jh, b: jd}) : '';
    const fails = (it.join_fail || []).map(f => `${esc(f.title)}: ${esc(f.reason)}${f.perm ? '' : ' ' + t('gg_retry')}`);
    const jmsg = it.join_msg ? `<br><small>${esc(it.join_msg)}</small>` : '';
    const fu = +a.g_flood_until || 0;
    const floodHtml = fu ? `<br><small style="color:var(--warn,#e5a50a)">${tf('gg_flood', {kind: esc(a.g_flood_kind || ''), left: fu > nowS() ? t('gg_flood_left') + '<b class="ltr" data-ts="' + fu + '">' + fmtLeft(fu) + '</b>' : t('gg_flood_done')})}</small>` : '';
    const failHtml = fails.length ? `<br><small style="color:var(--bad)">${fails.join('<br>')}</small>` : '';
    return `<div data-key="${a.uid}" class="trow ${ready ? (it.status === 'partial' ? 'waiting' : 'done') : (st === 'small' ? 'waiting' : st)}"><span>${esc(a.g_title || a.name || a.uid)}${floodHtml}${link ? `<br><a class="ltr" href="${esc(link)}" target="_blank" rel="noopener">${esc(link)}</a>` : ''}${jmsg}${failHtml}</span><span class="s">${label}${memTxt}${joinTxt}${it.msg && !ready ? ' · ' + esc(it.msg) : ''}</span></div>`;
  }).join('') || `<div class="placeholder"><div>${t('gg_none')}</div></div>`);
}
function fillGG(){ $('#ggErr').textContent = ''; $('#ggPar').value = settings.gg_join_group_par || 10; $('#ggAcc').value = settings.gg_join_acc_par || 10; $('#ggMin').value = settings.gg_min_members || 25; $('#ggCr').value = settings.gg_create_par || 3; renderGG(ggJob || status_gg); if (status_gg && !status_gg.done && !ggId){ ggId = status_gg.id; pollGG(); } }
async function pollGG(){
  if (!ggId) return;
  try { const j = await api('/api/ggroups/' + ggId); ggJob = j; renderGG(j); if (j.done){ stopGG(); return; } } catch(err){ $('#ggErr').textContent = err.message; }
  ggT = setTimeout(pollGG, 1000);
}
$('#ggGo').onclick = async () => {
  $('#ggErr').textContent = '';
  try { const j = await api('/api/ggroups', 'POST', {}); ggJob = j; ggId = j.id; renderGG(j); stopGG(); if (!j.done) pollGG(); } catch(err){ $('#ggErr').textContent = err.message; }
};
$('#ggJoins').onclick = async () => {
  $('#ggErr').textContent = '';
  try { const j = await api('/api/ggroups/joins', 'POST', {}); ggJob = j; ggId = j.id; renderGG(j); stopGG(); if (!j.done) pollGG(); else toast(t('joins_all_done')); } catch(err){ $('#ggErr').textContent = err.message; }
};
$('#ggFix').onclick = async () => {
  $('#ggErr').textContent = '';
  try { const j = await api('/api/ggroups/fix', 'POST', {}); ggJob = j; ggId = j.id; renderGG(j); stopGG(); if (!j.done) pollGG(); } catch(err){ $('#ggErr').textContent = err.message; }
};
$('#ggCfg').onclick = async () => {
  $('#ggErr').textContent = '';
  try {
    const r = await api('/api/ggroups/config', 'POST', {gg_join_group_par: +$('#ggPar').value, gg_join_acc_par: +$('#ggAcc').value, gg_min_members: +$('#ggMin').value, gg_create_par: +$('#ggCr').value});
    settings.gg_join_group_par = r.gg_join_group_par; settings.gg_join_acc_par = r.gg_join_acc_par; settings.gg_min_members = r.gg_min_members; settings.gg_create_par = r.gg_create_par;
    toast(t('saved'));
  } catch(err){ $('#ggErr').textContent = err.message; }
};
$('#ggCancel').onclick = async () => { try { if (ggId) renderGG(await api(`/api/ggroups/${ggId}/cancel`, 'POST', {})); } catch(err){ $('#ggErr').textContent = err.message; } };
$('#ggCopy').onclick = async () => {
  const t = accs.filter(a => a.g_link).map(a => `${a.g_title || a.name || a.uid}\n${a.g_link}`).join('\n\n');
  if (!t) return toast(t('gg_no_links'), true);
  { const k = await copyText(t); toast(k ? t('gg_links_copied') : t('copy_fail'), !k); }
};

