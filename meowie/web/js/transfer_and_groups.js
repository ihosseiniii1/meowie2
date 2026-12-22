/* ---------- page: transfer (owner -> accounts) ---------- */
let trId = null, trT = null, trBusy = false;
const TR_ST = {queued:'در صف', running:'در حال ارسال', waiting:'صبر', done:'دریافت شد', error:'خطا', skipped:'رد شد'};
function stopTrPoll(){ clearTimeout(trT); trT = null; }
function trMode(){ const v = $('#trMode').value; return v === 'smart' || v === 'topup' || v === 'collect' ? v : 'each'; }
let trPrev = 'each';
const TR_AMT = {each:'مبلغ برای هر اکانت (مثل 100k یا 1m)', smart:'مبلغ نهایی هر اکانت (مثل 50k)', topup:'حداقل موجودی هر اکانت (مثل 50k)', collect:'مبلغی که برای هر اکانت می‌ماند (مثل 100k)'};
const trDef = () => ({each: settings.owner_amount || '100k', smart: settings.owner_per || '50k', topup: settings.owner_min || '50k', collect: settings.collect_keep || '100k'});
function trApplyMode(){
  const m = trMode();
  $('#trAmtL').textContent = TR_AMT[m];
  $('#trTimesBox').hidden = m !== 'each'; $('#trBudgetBox').hidden = m !== 'topup';
  $('#trHintEach').hidden = m !== 'each'; $('#trHintSmart').hidden = m !== 'smart'; $('#trHintTop').hidden = m !== 'topup';
  $('#trParBox').hidden = m !== 'collect'; $('#trHintCollect').hidden = m !== 'collect';
  $('#trOwnerL').textContent = m === 'collect' ? 'آیدی عددی owner (گیرنده)' : 'آیدی عددی owner (فرستنده)';
}
function fmtEta(s){ s = Math.max(0, +s || 0); return s >= 90 ? Math.round(s / 60) + ' دقیقه' : Math.round(s) + ' ثانیه'; }
function renderTr(j){
  const c = j.counts, sm = j.mode === 'smart', tp = j.mode === 'topup', cl = j.mode === 'collect', pm = sm || tp || cl;
  const rt = j.retry && j.retry.round && !j.done ? ` · تلاش مجدد ${j.retry.round}/${j.retry.rounds}` : '';
  $('#trBar').style.width = Math.round((c.ok + c.error + c.skipped) / Math.max(1, c.total) * 100) + '%';
  const head = sm ? `توزیع هوشمند · هر اکانت ${j.amount} · مجموع ${j.total} · حدود ${fmtEta(j.eta)}`
    : tp ? `تکمیل موجودی · حداقل ${j.thr}${j.budget ? ' · سقف پخش ' + j.budget : ''} · مجموع ${j.total}`
    : cl ? `جمع‌آوری به owner · برای هر اکانت ${j.keep} می‌ماند · ${j.collected} از ${j.total} رسید`
    : `در حال انجام · مبلغ ${j.amount} برای هر اکانت`;
  $('#trDesc').textContent = j.done ? (j.cancelled ? 'انتقال لغو شد.' : (j.fatal ? 'متوقف شد: ' + j.fatal : (cl ? 'جمع‌آوری تمام شد · ' + j.collected + ' به owner رسید.' : 'انتقال تمام شد.'))) : head + rt;
  setH($('#trSum'), `<span>${c.total} اکانت</span>` + (c.ok ? `<span class="s-ok">${c.ok} دریافت شد</span>` : '') + (c.error ? `<span class="s-bad">${c.error} خطا</span>` : '')
    + (c.skipped ? `<span>${c.skipped} رد شد</span>` : '') + (c.left ? `<span>${c.left} در انتظار</span>` : ''));
  setH($('#trList'), j.items.map(i => `<div class="trow ${i.status}"><span>${esc(i.name) || i.uid}</span><span class="s">${TR_ST[i.status] || i.status}${i.done && !pm ? ` · ${i.done}/${j.times}` : ''}${i.msg && (i.status !== 'done' || pm) ? ' · ' + esc(i.msg) : ''}</span></div>`).join(''));
  const plan = sm && j.plan ? j.plan : [];
  $('#trPlan').hidden = $('#trPlanSep').hidden = !plan.length;
  setH($('#trPlan'), plan.map(p => `<div class="trow"><span>${esc(p.from)} ← ${esc(p.to)}</span><span class="s ltr">${esc(p.amount)} · ~${fmtEta(p.at)}</span></div>`).join(''));
  const lo = sm && j.leftover ? j.leftover : [];
  const parts = lo.map(x => `⚠️ ${x.amount} هنوز در «${x.name}» مانده و پخش نشد`);
  const mem = j.memory || [];
  if (mem.length) parts.push((j.done ? '❌ ناموفق بعد از تلاش مجدد: ' : '🧠 در حافظه (آخر کار دوباره تلاش می‌شود): ') + mem.map(x => `${x.name}${x.safe ? '' : ' (دستی چک شود)'}`).join('، '));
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
const GG_ST = {queued:'در صف', running:'در حال ساخت', done:'آماده', partial:'جوین ناقص', small:'کمتر از حداقل عضو', error:'خطا', skipped:'رد شد'};
function stopGG(){ clearTimeout(ggT); ggT = null; }
function renderGG(j){
  const byUid = {}; (j && j.items || []).forEach(i => byUid[i.uid] = i);
  const c = j ? j.counts : null;
  if (j){
    const jn = j.join || {done:0, total:0, incomplete:0, failed:0};
    $('#ggBar').style.width = Math.round((jn.total ? jn.done / jn.total : (c.ok + (c.partial||0) + c.error + c.skipped) / Math.max(1, c.total)) * 100) + '%';
    $('#ggDesc').textContent = j.done ? (j.cancelled ? 'لغو شد.' : `تمام شد · ${j.elapsed} ثانیه`) : `در حال انجام (${j.phase === 'join' ? 'جوین همگانی' : (j.phase === 'bots' ? 'شمارش اعضا و افزودن ربات‌ها' : (j.phase === 'links' ? 'بررسی لینک‌ها' : (j.phase === 'scan' ? 'پیدا کردن گروه‌های موجود' : 'ساخت گروه‌ها')))}) · ${j.elapsed} ثانیه`;
    setH($('#ggSum'), `<span>${c.total} اکانت</span>` + (c.ok ? `<span class="s-ok">${c.ok} آماده</span>` : '') + ((c.small||0) ? `<span class="s-dup">${c.small} گروه زیر حداقل عضو (بدون ربات)</span>` : '') + ((c.partial||0) ? `<span class="s-dup">${c.partial} جوین ناقص</span>` : '') + (c.error ? `<span class="s-bad">${c.error} خطا</span>` : '')
      + (c.skipped ? `<span>${c.skipped} رد شد</span>` : '') + (c.left ? `<span>${c.left} در انتظار</span>` : '')
      + (jn.total ? `<span class="${jn.done >= jn.total ? 's-ok' : 's-dup'}">جوین ${jn.done} از ${jn.total}</span>` : '')
      + (jn.incomplete ? `<span class="s-dup">${jn.incomplete} اکانت ناقص</span>` : '') + (jn.failed ? `<span class="s-bad">${jn.failed} جوین ناموفق</span>` : ''));
    const bad = j.bad || [];
    $('#ggBad').hidden = !bad.length;
    $('#ggBad').textContent = bad.map(b => `⚠️ «${b.name}» نتوانست گروه بسازد (${b.msg}) - گروهش را اکانت دیگری ساخت`).join(' · ');
    $('#ggGo').disabled = !j.done; $('#ggJoins').disabled = !j.done; $('#ggFix').disabled = !j.done; $('#ggCancel').hidden = j.done;
  }
  setH($('#ggList'), accs.map(a => {
    const it = byUid[a.uid] || {};
    const ready = !!a.g_ok, small = !!a.g_small && !ready;
    let st = it.status && !(it.status === 'done' && !ready && !it.link) ? it.status : (ready ? 'done' : 'queued');
    if (small && (st === 'queued' || st === 'done')) st = 'small';
    const link = a.g_link || it.link || '';
    const label = ready ? (it.status === 'partial' ? GG_ST.partial : 'آماده') : (GG_ST[st] || st);
    const mem = it.members != null ? it.members : (a.g_small > 0 ? a.g_small : null);
    const memTxt = mem != null ? ` · ${mem} عضو` : '';
    const jh = it.join_have != null ? it.join_have : a.g_join_n, jd = it.join_need != null ? it.join_need : a.g_join_need;
    const joinTxt = jd ? ` · عضو ${jh}/${jd}` : '';
    const fails = (it.join_fail || []).map(f => `${esc(f.title)}: ${esc(f.reason)}${f.perm ? '' : ' (دوباره تلاش می‌شود)'}`);
    const jmsg = it.join_msg ? `<br><small>${esc(it.join_msg)}</small>` : '';
    const fu = +a.g_flood_until || 0;
    const floodHtml = fu ? `<br><small style="color:var(--warn,#e5a50a)">⏳ FloodWait · ${esc(a.g_flood_kind || '')} · ${fu > nowS() ? 'باقی‌مانده <b class="ltr" data-ts="' + fu + '">' + fmtLeft(fu) + '</b>' : 'تمام شد، در حال ادامه'} · بعد از پایان خودکار ادامه پیدا می‌کند</small>` : '';
    const failHtml = fails.length ? `<br><small style="color:var(--bad)">${fails.join('<br>')}</small>` : '';
    return `<div data-key="${a.uid}" class="trow ${ready ? (it.status === 'partial' ? 'waiting' : 'done') : (st === 'small' ? 'waiting' : st)}"><span>${esc(a.g_title || a.name || a.uid)}${floodHtml}${link ? `<br><a class="ltr" href="${esc(link)}" target="_blank" rel="noopener">${esc(link)}</a>` : ''}${jmsg}${failHtml}</span><span class="s">${label}${memTxt}${joinTxt}${it.msg && !ready ? ' · ' + esc(it.msg) : ''}</span></div>`;
  }).join('') || '<div class="placeholder"><div>اکانتی نیست.</div></div>');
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
  try { const j = await api('/api/ggroups/joins', 'POST', {}); ggJob = j; ggId = j.id; renderGG(j); stopGG(); if (!j.done) pollGG(); else toast('همه‌ی جوین‌ها کامل است'); } catch(err){ $('#ggErr').textContent = err.message; }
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
    toast('ذخیره شد');
  } catch(err){ $('#ggErr').textContent = err.message; }
};
$('#ggCancel').onclick = async () => { try { if (ggId) renderGG(await api(`/api/ggroups/${ggId}/cancel`, 'POST', {})); } catch(err){ $('#ggErr').textContent = err.message; } };
$('#ggCopy').onclick = async () => {
  const t = accs.filter(a => a.g_link).map(a => `${a.g_title || a.name || a.uid}\n${a.g_link}`).join('\n\n');
  if (!t) return toast('هنوز لینکی نیست', true);
  { const k = await copyText(t); toast(k ? 'لینک‌ها کپی شد' : 'کپی ممکن نشد', !k); }
};

