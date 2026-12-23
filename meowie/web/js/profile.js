/* ---------- page: one account (/accounts/<uid>) ---------- */
function renderProfile(){
  if (page !== 'profile') return;
  const box = $('#pf'), a = accs.find(x => x.uid === profileUid);
  if (!a){ setH(box, `<div class="placeholder">${lastRef ? t('pf_notfound') : t('pf_loading')}</div>`); return; }
  const live = a.status === 'online', pill = accPill(a), h = hue(a.uid), num = short;
  const timer = key => { const why = jobWhy(a, key); return why ? `<b class="off">${esc(why)}</b>` : `<b class="ltr" data-ts="${+a[key] || 0}" data-retry="${(a.jobs || {})[key] === 'retry' ? '1' : ''}">${fmtLeft(a[key])}</b>`; };
  const sw = (act, on, label) => `<label class="sw"><input type="checkbox" data-act="${act}" ${on ? 'checked' : ''}>${label}</label>`;
  const job = (icon, title, value, note, ctl = '') => `<div class="job" data-key="${icon}"><div class="jh">${ic(icon)}<span>${title}</span></div><div class="jv">${value}</div>
    <small>${note}</small>${ctl ? `<div class="jc">${ctl}</div>` : ''}</div>`;
  const auto = k => sw(k + '-on', a[k + '_on'] !== false, t('auto_on')) + `<button type="button" class="btn sm" data-act="${k}-now" ${live && a.running ? '' : 'disabled'}>${t('auto_now')}</button>`;
  const everyone = k => settings[k + '_enabled'] === false ? `${t('pf_all_off')}<button type="button" class="linkbtn" data-act="page-${k}">${t('pf_settings')}</button>` : '';
  const gOn = !!a.garden_on && settings.garden_enabled !== false;

  const jobs = [
    job('cal', a.need_level || a.cal_done ? t('pf_cal') : tf('pf_cal_day', {d: esc(a.cal_day ?? '')}),
      a.need_level ? `<b class="off">${t('locked_level')}${+a.need_level}</b>` : a.cal_done ? `<b class="ok">${t('pf_cal_done')}</b>` : timer('cal_at'), t('pf_cal_note'),
      `<button type="button" class="btn sm" data-act="cal1">${t('pf_cal_from1')}</button>${a.need_level ? `<button type="button" class="btn sm" data-act="unlock">${t('pf_unlock')}</button>` : ''}`),
    job('target', t('pf_snow'), timer('snow_at'), tf('pf_snow_note', {ok: num(a.throws_ok), fail: num(a.throws_fail)})),
    job('paw', t('pf_meow'), timer('meow_at'), everyone('meow') || (tf('pf_meow_n', {n: num(a.meow_n)}) + (a.meow_bal ? ' · ' + tf('pf_point', {v: short(a.meow_bal)}) : '')), auto('meow')),
    job('nav-fish', t('pf_fish'), timer('fish_at'), everyone('fish') || (tf('pf_fish_n', {n: num(a.fish_n)}) + (a.fish_msg ? ' · ' + esc(a.fish_msg) : '')), auto('fish')),
    job('leaf', t('pf_garden'), gOn ? timer_(a.g_at) : `<b class="off">${t('pf_garden_off')}</b>`, tf('pf_garden_note', {p: num(a.g_plants), h: num(a.g_harvests), b: num(a.g_buys)}), sw('garden-toggle', !!a.garden_on, t('auto_on')) + sw('gprem-toggle', !!a.g_premium, t('gp_only'))),
    job('tree', t('pf_tree'), `<b>${t('pf_level_s')}${+a.tree_level || '—'}</b>`, tf('pf_tree_note', {n: num(a.tree_n)}) + (a.candy_msg ? ' · ' + esc(a.candy_msg) : ''))];

  const gifts = (gbData.gifts || []).map((g, i) => [g, i]).filter(([g]) => g.uid === a.uid);
  const worth = gifts.reduce((t, [g]) => t + (+g.value || 0), 0);

  setH(box, `
  <div class="card phero">
    <div class="avw"><div class="av" style="background:linear-gradient(135deg,hsl(${h} 62% 58%),hsl(${h + 18} 58% 46%))">${esc((a.name || '?').trim().charAt(0).toUpperCase() || '?')}</div><i class="dot ${pill[1]}"></i></div>
    <div class="who"><h1><bdi>${esc(a.name || '—')}</bdi></h1><div class=\"tel\">${telHtml(a.phone, a.cc)}</div>
      <div class="meta2"><span class="pill ${pill[1]}">${esc(pill[0])}</span><span>${t('pf_level_s')}<b>${esc(a.level || '?')}</b></span><button type="button" class="id ltr" data-act="copyid" title="${esc(t('pf_copy_id'))}">${a.uid}</button></div></div>
    <div class="pacts">
      ${a.running ? `<button type="button" class="btn soft" data-act="stop">${ic('stop', 'sm')}${t('pf_stop')}</button>` : `<button type="button" class="btn pri" data-act="start" ${live ? '' : 'disabled'}>${ic('play', 'sm')}${t('pf_start')}</button>`}
      <button type="button" class="btn" data-act="run-now" ${live && a.running ? '' : 'disabled'}>${ic('zap', 'sm')}${t('pf_runnow')}</button>
    </div>
  </div>
  ${a.gb_full ? `<div class="gfull"><span><svg class="ic"><use href="#i-nav-gift"/></svg> ${t('pf_gfull')}</span><button type="button" class="btn sm" data-act="gift-full-clear">${t('pf_gfull_ok')}</button></div>` : ''}
  <button type="button" class="card chat" data-act="chat" ${live ? '' : 'disabled'}>${ic('target')}<span class="t"><small>${t('pf_main_chat')}</small><code class="${a.chat ? '' : 'none'}">${esc(a.chat || t('pf_no_chat'))}</code></span><em>${a.chat ? t('pf_change') : t('pf_set')}</em></button>
  <h2 class="ptitle">${t('pf_jobs')}</h2>
  <div class="jobs">${jobs.join('')}</div>
  <h2 class="ptitle">${t('pf_gifts')} <small>${gifts.length ? tf('pf_gifts_n', {n: gifts.length, v: num(worth)}) : ''}</small></h2>
  <div class="card pcard">${gifts.length ? `<div class="gifts">${gifts.map(([g, i]) => `<div class="gift" tabindex="0" role="button" data-gift="${i}" data-key="${esc([g.gift, g.gift_id, g.at].join())}"><div class="g">${gIcon(g)}</div><b><bdi>${esc(g.gift)}</bdi></b><div class="val">${num(g.value)}</div></div>`).join('')}</div>` : `<div class="placeholder">${t('pf_none')}</div>`}</div>
  <h2 class="ptitle">${t('pf_last')}</h2>
  <div class="card pcard plast">${esc(a.last || '—')}${a.g_link ? `<a class="ltr" href="${esc(a.g_link)}" target="_blank" rel="noopener">${esc(a.g_title || a.g_link)}</a>` : ''}</div>
  <h2 class="ptitle">${t('pf_sess')}</h2>
  <div class="card pcard pgrid">
    <button type="button" class="btn" data-act="copy">${ic('copy', 'sm')}${t('pf_copy_s')}</button>
    <button type="button" class="btn" data-act="dl-txt">${ic('download', 'sm')}${t('pf_dl_txt')}</button>
    <button type="button" class="btn" data-act="dl-file">${ic('file', 'sm')}${t('pf_dl_file')}</button>
    <button type="button" class="btn bad" data-act="delete">${ic('trash', 'sm')}${t('pf_del')}</button>
  </div>`);
  tick();

  function timer_(ts){ return `<b class="ltr" data-ts="${+ts || 0}">${fmtLeft(ts)}</b>`; }
}
async function profileAct(act){
  const uid = profileUid, a = accs.find(x => x.uid === uid) || {};
  try {
    if (act === 'copyid'){ const k = await copyText(uid); return toast(k ? t('pf_copyid') : t('copy_fail'), !k); }
    if (act === 'chat') return openChat(uid, a.name);
    if (act.startsWith('page-')) return go(act.slice(5));
    if (act === 'delete') return await deleteAcc(uid, a);
    if (act === 'copy'){ const txt = (await fetchBackup('telethon', uid)).text; const k = await copyText(txt.trim()); return toast(k ? t('pf_sess_copied') : t('copy_fail'), !k); }
    if (act === 'dl-txt') return await downloadBackup('telethon', uid);
    if (act === 'dl-file') return await downloadBackup('sessions', uid);
    const m = act.match(/^(meow|fish)-(on|now)$/);
    if (m){
      const d = {kind: m[1], uid};
      if (m[2] === 'now') d.now = true; else d.on = a[m[1] + '_on'] === false;
      await api('/api/auto', 'POST', d); toast(t('done_msg')); return refresh();
    }
    await doAct(uid, act);
  } catch(e){ toast(e.message, true); }
}
$('#pf').addEventListener('click', e => {
  const g = e.target.closest('[data-gift]');
  if (g && gbData.gifts[g.dataset.gift]) return openGift(gbData.gifts[g.dataset.gift]);
  const b = e.target.closest('button[data-act]'); if (b && !b.disabled) profileAct(b.dataset.act);
});
$('#pf').addEventListener('keydown', e => { const g = e.target.closest('[data-gift]'); if (g && (e.key === 'Enter' || e.key === ' ')){ e.preventDefault(); openGift(gbData.gifts[g.dataset.gift]); } });
$('#pf').addEventListener('change', e => { const i = e.target.closest('input[data-act]'); if (i){ $('#pf')._h = null; profileAct(i.dataset.act); } });
$('#pfBack').onclick = () => go('accounts');

/* ---------- phone: the other pages live in a bottom sheet ---------- */
const sheet = $('#sheet');
const closeSheet = () => { sheet.hidden = true; };
$('#navMore').onclick = () => {
  $('#sheetGrid').innerHTML = $$('#nav a:not(.tab)').map(a => `<button type="button" data-p="${a.dataset.p}" class="${a.classList.contains('on') ? 'on' : ''}">${a.querySelector('svg').outerHTML}<span>${a.childNodes[1].textContent}</span></button>`).join('');
  sheet.hidden = false;
};
sheet.onclick = e => { const b = e.target.closest('button[data-p]'); if (b){ closeSheet(); go(b.dataset.p); } else if (e.target === sheet) closeSheet(); };
window.addEventListener('page', () => { closeSheet(); $('#navMore').classList.toggle('on', !!$('#nav a.on:not(.tab)')); });
document.addEventListener('keydown', e => { if (e.key === 'Escape') closeSheet(); });
