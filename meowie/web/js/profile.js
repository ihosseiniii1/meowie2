/* ---------- page: one account (/accounts/<uid>) ---------- */
function renderProfile(){
  if (page !== 'profile') return;
  const box = $('#pf'), a = accs.find(x => x.uid === profileUid);
  if (!a){ setH(box, `<div class="placeholder">${lastRef ? 'این اکانت پیدا نشد.' : 'در حال بارگذاری…'}</div>`); return; }
  const live = a.status === 'online', pill = accPill(a), h = hue(a.uid), num = v => (+v || 0).toLocaleString('en-US');
  const timer = key => { const why = jobWhy(a, key); return why ? `<b class="off">${esc(why)}</b>` : `<b class="ltr" data-ts="${+a[key] || 0}" data-retry="${(a.jobs || {})[key] === 'retry' ? '1' : ''}">${fmtLeft(a[key])}</b>`; };
  const sw = (act, on, label) => `<label class="sw"><input type="checkbox" data-act="${act}" ${on ? 'checked' : ''}>${label}</label>`;
  const job = (icon, title, value, note, ctl = '') => `<div class="job" data-key="${icon}"><div class="jh">${ic(icon)}<span>${title}</span></div><div class="jv">${value}</div>
    <small>${note}</small>${ctl ? `<div class="jc">${ctl}</div>` : ''}</div>`;
  const auto = k => sw(k + '-on', a[k + '_on'] !== false, 'روشن') + `<button type="button" class="btn sm" data-act="${k}-now" ${live && a.running ? '' : 'disabled'}>همین الان</button>`;
  const everyone = k => settings[k + '_enabled'] === false ? `برای همه خاموش است · <button type="button" class="linkbtn" data-act="page-${k}">تنظیمات</button>` : '';
  const gOn = !!a.garden_on && settings.garden_enabled !== false;

  const jobs = [
    job('cal', a.need_level || a.cal_done ? 'تقویم' : `تقویم · روز ${esc(a.cal_day ?? '')}`,
      a.need_level ? `<b class="off">قفل تا سطح ${+a.need_level}</b>` : a.cal_done ? '<b class="ok">تمام شد</b>' : timer('cal_at'), 'باز کردن روزانه‌ی تقویم',
      `<button type="button" class="btn sm" data-act="cal1">از روز ۱</button>${a.need_level ? '<button type="button" class="btn sm" data-act="unlock">رفع قفل</button>' : ''}`),
    job('target', 'گلوله برفی', timer('snow_at'), `پرتاب موفق ${num(a.throws_ok)} · ناموفق ${num(a.throws_fail)}`),
    job('paw', 'میو', timer('meow_at'), everyone('meow') || `${num(a.meow_n)} بار${a.meow_bal ? ' · پوینت ' + esc(a.meow_bal) : ''}`, auto('meow')),
    job('nav-fish', 'ماهی', timer('fish_at'), everyone('fish') || `${num(a.fish_n)} ماهی${a.fish_msg ? ' · ' + esc(a.fish_msg) : ''}`, auto('fish')),
    job('leaf', 'باغچه', gOn ? timer_(a.g_at) : '<b class="off">خاموش</b>', `کاشت ${num(a.g_plants)} · برداشت ${num(a.g_harvests)} · خرید بذر ${num(a.g_buys)}`, sw('garden-toggle', !!a.garden_on, 'روشن')),
    job('tree', 'درخت گروه', `<b>سطح ${+a.tree_level || '—'}</b>`, `آبنبات اهداشده ${num(a.tree_n)}${a.candy_msg ? ' · ' + esc(a.candy_msg) : ''}`)];

  const gifts = (gbData.gifts || []).map((g, i) => [g, i]).filter(([g]) => g.uid === a.uid);
  const worth = gifts.reduce((t, [g]) => t + (+g.value || 0), 0);

  setH(box, `
  <div class="card phero">
    <div class="avw"><div class="av" style="background:linear-gradient(135deg,hsl(${h} 62% 56%),hsl(${(h + 45) % 360} 62% 44%))">${esc((a.name || '?').trim().charAt(0).toUpperCase() || '?')}</div><i class="dot ${pill[1]}"></i></div>
    <div class="who"><h1><bdi>${esc(a.name || '—')}</bdi></h1><div class=\"tel\">${telHtml(a.phone, a.cc)}</div>
      <div class="meta2"><span class="pill ${pill[1]}">${esc(pill[0])}</span><span>سطح <b>${esc(a.level || '?')}</b></span><button type="button" class="id ltr" data-act="copyid" title="کپی آیدی">${a.uid}</button></div></div>
    <div class="pacts">
      ${a.running ? `<button type="button" class="btn soft" data-act="stop">${ic('stop', 'sm')}توقف</button>` : `<button type="button" class="btn pri" data-act="start" ${live ? '' : 'disabled'}>${ic('play', 'sm')}شروع</button>`}
      <button type="button" class="btn" data-act="run-now" ${live && a.running ? '' : 'disabled'}>${ic('zap', 'sm')}اجرای الان</button>
    </div>
  </div>
  ${a.gb_full ? `<div class="gfull"><span><svg class="ic"><use href="#i-nav-gift"/></svg> جای گیفتات پره؛ خالیش کن</span><button type="button" class="btn sm" data-act="gift-full-clear">خالی کردم</button></div>` : ''}
  <button type="button" class="card chat" data-act="chat" ${live ? '' : 'disabled'}>${ic('target')}<span class="t"><small>گروه اصلی</small><code class="${a.chat ? '' : 'none'}">${esc(a.chat || 'گروه تنظیم نشده')}</code></span><em>${a.chat ? 'تغییر' : 'تنظیم'}</em></button>
  <h2 class="ptitle">کارها</h2>
  <div class="jobs">${jobs.join('')}</div>
  <h2 class="ptitle">گیفت‌ها <small>${gifts.length ? `${gifts.length} تا · ارزش ${num(worth)}` : ''}</small></h2>
  <div class="card pcard">${gifts.length ? `<div class="gifts">${gifts.map(([g, i]) => `<div class="gift" tabindex="0" role="button" data-gift="${i}" data-key="${esc([g.gift, g.gift_id, g.at].join())}"><div class="g">${gIcon(g)}</div><b><bdi>${esc(g.gift)}</bdi></b><div class="val">${num(g.value)}</div></div>`).join('')}</div>` : '<div class="placeholder">هنوز گیفتی ندارد.</div>'}</div>
  <h2 class="ptitle">آخرین وضعیت</h2>
  <div class="card pcard plast">${esc(a.last || '—')}${a.g_link ? `<a class="ltr" href="${esc(a.g_link)}" target="_blank" rel="noopener">${esc(a.g_title || a.g_link)}</a>` : ''}</div>
  <h2 class="ptitle">سشن و حساب</h2>
  <div class="card pcard pgrid">
    <button type="button" class="btn" data-act="copy">${ic('copy', 'sm')}کپی سشن</button>
    <button type="button" class="btn" data-act="dl-txt">${ic('download', 'sm')}دانلود TXT</button>
    <button type="button" class="btn" data-act="dl-file">${ic('file', 'sm')}فایل <span class="ltr">.session</span></button>
    <button type="button" class="btn bad" data-act="delete">${ic('trash', 'sm')}حذف اکانت</button>
  </div>`);
  tick();

  function timer_(ts){ return `<b class="ltr" data-ts="${+ts || 0}">${fmtLeft(ts)}</b>`; }
}
async function profileAct(act){
  const uid = profileUid, a = accs.find(x => x.uid === uid) || {};
  try {
    if (act === 'copyid'){ const k = await copyText(uid); return toast(k ? 'آیدی کپی شد' : 'کپی ممکن نشد', !k); }
    if (act === 'chat') return openChat(uid, a.name);
    if (act.startsWith('page-')) return go(act.slice(5));
    if (act === 'delete') return await deleteAcc(uid, a);
    if (act === 'copy'){ const t = (await fetchBackup('telethon', uid)).text; const k = await copyText(t.trim()); return toast(k ? 'سشن کپی شد' : 'کپی ممکن نشد', !k); }
    if (act === 'dl-txt') return await downloadBackup('telethon', uid);
    if (act === 'dl-file') return await downloadBackup('sessions', uid);
    const m = act.match(/^(meow|fish)-(on|now)$/);
    if (m){
      const d = {kind: m[1], uid};
      if (m[2] === 'now') d.now = true; else d.on = a[m[1] + '_on'] === false;
      await api('/api/auto', 'POST', d); toast('انجام شد'); return refresh();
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
