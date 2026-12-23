/* ---------- page: settings (each card saves on its own) ---------- */
function fillSettings(){
  $('#setApiId').value = settings.api_id || ''; $('#setApiHash').value = '';
  $('#setApiHash').placeholder = settings.api_ok ? '•••••••• (ذخیره شده)' : 'API HASH';
  $('#setCmd').value = settings.cmd_text || ''; $('#setMeow').value = settings.meow_text || '';
  $('#setSnow').value = settings.snow_fallback || 3600; $('#setInvite').value = settings.invite_link || '';
  ['errApi', 'errCmd', 'errGrp', 'pxErr'].forEach(i => $('#' + i).textContent = '');
  $('#pxCfg').value = ''; $('#pxOn').checked = !!proxy.enabled; renderProxy();
  loadLook(true);
}
/* the endpoint wants all four base fields every time; sections the user is not editing keep their saved value */
const baseSettings = () => ({cmd_text:settings.cmd_text, meow_text:settings.meow_text, snow_fallback:settings.snow_fallback, invite_link:settings.invite_link || ''});
async function saveSettings(patch, errId, okMsg){
  $('#' + errId).textContent = '';
  try { await api('/api/settings', 'POST', Object.assign(baseSettings(), patch)); toast(okMsg || 'ذخیره شد'); await refresh(); return true; }
  catch(e){ $('#' + errId).textContent = e.message; return false; }
}
$('#saveApi').onclick = async () => { if (await saveSettings({api_id:$('#setApiId').value, api_hash:$('#setApiHash').value}, 'errApi')) $('#setApiHash').value = ''; };
$('#saveCmd').onclick = () => saveSettings({cmd_text:$('#setCmd').value, meow_text:$('#setMeow').value, snow_fallback:$('#setSnow').value}, 'errCmd');

/* proxy (xray) */
function renderProxy(){
  const p = proxy || {}, el = $('#pxSt');
  $('#pxCfg').placeholder = p.has_config ? 'کانفیگ ذخیره شده است — برای تغییر، کانفیگ جدید را اینجا بچسبان' : 'vless://uuid@host:443?security=reality&...';
  if (!p.has_config){ el.textContent = 'کانفیگی ذخیره نشده'; return; }
  const state = p.enabled ? (p.running ? '🟢 فعال' : '🔴 فعال ولی xray اجرا نیست') : '⚪ غیرفعال';
  el.textContent = [state, p.proto, p.name, p.server, p.error].filter(Boolean).join(' · ');
}
$('#pxSave').onclick = async () => {
  const b = $('#pxSave'); b.disabled = true; $('#pxErr').textContent = ''; $('#pxSt').textContent = 'در حال اتصال…';
  try {
    const j = await api('/api/proxy', 'POST', {config: $('#pxCfg').value, enabled: $('#pxOn').checked});
    proxy = j.proxy || {}; $('#pxCfg').value = ''; renderProxy();
    if (!proxy.enabled) toast('پروکسی غیرفعال شد');
    else if (j.test && j.test.ok) toast('پروکسی وصل شد · ' + j.test.ms + ' ms');
    else toast('xray بالا آمد ولی تست اتصال موفق نبود', true);
    refresh();
  } catch(e){ $('#pxErr').textContent = e.message; renderProxy(); }
  finally { b.disabled = false; }
};
$('#pxTest').onclick = async () => {
  const b = $('#pxTest'); b.disabled = true; $('#pxErr').textContent = '';
  try {
    const j = await api('/api/proxy/test', 'POST', {});
    proxy = j.proxy || proxy; renderProxy();
    if (j.test && j.test.ok) toast('اتصال سالم است · ' + j.test.ms + ' ms'); else $('#pxErr').textContent = 'تست ناموفق: ' + ((j.test && j.test.error) || '');
  } catch(e){ $('#pxErr').textContent = e.message; }
  finally { b.disabled = false; }
};

/* group for everyone: set chat / join by link (same input) */
let joinT = null;
function renderJoin(j){
  const c = j.counts;
  setH($('#joinSum'), `<span>${c.total} اکانت</span>` + (c.joined ? `<span class="s-ok">${c.joined} جوین شد</span>` : '')
    + (c.already ? `<span class="s-dup">${c.already} از قبل عضو بود</span>` : '') + (c.pending ? `<span class="s-dup">${c.pending} در انتظار تأیید</span>` : '')
    + (c.error ? `<span class="s-bad">${c.error} ناموفق</span>` : '') + (c.left ? `<span>${c.left} در حال انجام…</span>` : ''));
  const notes = j.items.filter(i => i.status === 'error' || (i.msg && i.status !== 'queued' && i.status !== 'checking'));
  setH($('#joinErrs'), notes.map(i => `<div>${esc(i.name) || i.uid}: ${esc(i.msg)}</div>`).join(''));
}
$('#joinAll').onclick = async () => {
  const link = $('#setInvite').value.trim();
  if (!link){ $('#errGrp').textContent = 'لینک دعوت را وارد کن'; return; }
  $('#errGrp').textContent = ''; $('#joinAll').disabled = true; clearInterval(joinT);
  try {
    if (link !== (settings.invite_link || '') && !(await saveSettings({invite_link:link}, 'errGrp', 'لینک ذخیره شد'))) { $('#joinAll').disabled = false; return; }
    const j = await api('/api/join', 'POST', {link, set_chat:$('#joinSet').checked, start:$('#joinStart').checked});
    renderJoin(j);
    joinT = setInterval(async () => {
      try { const r = await api('/api/join/' + j.id); renderJoin(r); if (r.done){ clearInterval(joinT); $('#joinAll').disabled = false; refresh(); } }
      catch(e){ clearInterval(joinT); $('#joinAll').disabled = false; $('#errGrp').textContent = e.message; }
    }, 1500);
  } catch(e){ $('#errGrp').textContent = e.message; $('#joinAll').disabled = false; }
};
$('#chatAll').onclick = async () => {
  const chat = $('#setInvite').value.trim();
  if (!chat){ $('#errGrp').textContent = 'گروه را وارد کن'; return; }
  if (!accs.length){ $('#errGrp').textContent = 'اول اکانت اضافه کن'; return; }
  $('#errGrp').textContent = ''; $('#chatAll').disabled = true;
  try {
    if (chat !== (settings.invite_link || '')) await saveSettings({invite_link:chat}, 'errGrp', 'گروه ذخیره شد');
    await bulk('chat', 'تنظیم گروه', {chat, start:$('#joinStart').checked});
  } catch(e){ $('#errGrp').textContent = e.message; }
  $('#chatAll').disabled = false;
};

/* ---------- add account (modal: phone / QR) ---------- */
let A = {tab:'phone', id:null, stage:'start', data:null, busy:false, err:''}, aPoll = null;
function openAdd(){ resetAdd(); const last = localStorage.getItem('meowie_chat'); if (last && !$('#addChat').value) $('#addChat').value = last; openM('#mAdd'); }
$('#bAdd').onclick = openAdd; $('#eAdd').onclick = openAdd;
$('#addToSession').onclick = () => { closeM($('#mAdd')); go('backup'); };
$$('#mAdd .tabs button').forEach(b => b.onclick = () => {
  cancelAdd(); A.tab = b.dataset.tab;
  $$('#mAdd .tabs button').forEach(x => x.classList.toggle('on', x === b));
  renderAdd();
});
function resetAdd(){ cancelAdd(); A = {tab: A.tab || 'phone', id:null, stage:'start', data:null, busy:false, err:''}; renderAdd(); }
function cancelAdd(){
  clearInterval(aPoll); aPoll = null;
  if (A.id && A.stage !== 'done') api('/api/login/' + A.id, 'DELETE').catch(() => {});
  A.id = null; A.stage = 'start'; A.err = ''; A.busy = false;
}
function optsBody(extra){
  const chat = $('#addChat').value.trim();
  if (chat) localStorage.setItem('meowie_chat', chat);
  return Object.assign({chat, autostart: $('#addStart').checked}, extra);
}
function renderAdd(){
  const el = $('#addBody'), d = A.data || {}; let h = '';
  const errh = `<div class="err" role="alert">${esc(A.err)}</div>`;
  $('#addOpts').hidden = !(A.stage === 'start'); $('#addAlt').hidden = !(A.stage === 'start');
  $$('#mAdd .tabs button').forEach(x => x.classList.toggle('on', x.dataset.tab === A.tab));
  $('#mAdd .tabs').hidden = !(A.stage === 'start');
  if (A.stage === 'start' && A.tab === 'phone'){
    h = `<label for="fPhone">شماره تلفن</label><input id="fPhone" dir="ltr" placeholder="+989121234567 یا 0912…" inputmode="tel"><div class="tel" id="fCc"></div>${errh}
         <div class="row2"><button class="btn pri" id="fGo">ارسال کد</button></div>`;
  } else if (A.stage === 'start'){
    h = `<div class="hint">QR می‌سازیم؛ در تلگرام گوشی: <b>Settings › Devices › Link Desktop Device</b> و اسکن کن.</div>${errh}
         <div class="row2"><button class="btn pri" id="fGo">ساخت QR</button></div>`;
  } else if (A.stage === 'code'){
    h = `<div class="hint">کد به ${telHtml(d.phone, d.cc)} (داخل تلگرام) ارسال شد.</div>
         <label for="fCode">کد تأیید</label><input id="fCode" dir="ltr" inputmode="numeric" placeholder="1 2 3 4 5">${errh}
         <div class="row2"><button class="btn pri" id="fGo">ورود</button></div>`;
  } else if (A.stage === '2fa'){
    h = `<div class="hint">این اکانت رمز دومرحله‌ای (2FA) دارد.</div>
         <label for="fPass">رمز دومرحله‌ای</label><input type="password" id="fPass" autocomplete="off">${errh}
         <div class="row2"><button class="btn pri" id="fGo">تأیید</button></div>`;
  } else if (A.stage === 'qr'){
    h = `<div class="qr">${d.qr_img ? `<img src="${esc(d.qr_img)}" alt="QR">` : `<div class="ltr hint" style="word-break:break-all">${esc(d.qr_url)}</div>`}
         <div class="hint">با گوشی اسکن کن. QR خودکار تازه می‌شود.<br><svg class="ic sm"><use href="#i-alert"/></svg> این QR را برای کسی نفرست.</div></div>${errh}`;
  } else if (A.stage === 'done'){
    h = `<div class="good" style="font-size:15px;margin:14px 0;display:flex;gap:8px;align-items:center">${ic('check')}<b>${esc(d.name || d.uid)}</b> اضافه شد.</div>
         ${d.warn ? `<div class="warnt">${esc(d.warn)}</div>` : ''}
         <div class="row2"><button class="btn pri" id="fMore">${ic('plus', 'sm')}اکانت بعدی</button><button class="btn" data-close>بستن</button></div>`;
  } else if (A.stage === 'error'){
    h = `<div class="err" style="margin:12px 0">${esc(d.error || A.err)}</div><div class="row2"><button class="btn pri" id="fMore">دوباره</button></div>`;
  }
  el.innerHTML = h;
  const go_ = $('#fGo'); if (go_) go_.onclick = addGo;
  const more = $('#fMore'); if (more) more.onclick = () => resetAdd();
  const inp = el.querySelector('input'); if (inp){ inp.focus(); inp.addEventListener('keydown', e => { if (e.key === 'Enter') addGo(); }); }
}
function applyLogin(j){
  A.data = j; A.id = j.id; A.stage = j.stage; A.err = j.error || '';
  if (j.stage === 'qr') startAddPoll();
  if (j.stage === 'done' || j.stage === 'error'){ clearInterval(aPoll); aPoll = null; if (j.stage === 'done') refresh(); }
  renderAdd();
}
function startAddPoll(){
  if (aPoll) return;
  aPoll = setInterval(async () => {
    if (!A.id) return;
    try {
      const j = await api('/api/login/' + A.id);
      A.data = j; A.stage = j.stage;
      if (j.stage === 'done' || j.stage === 'error' || j.stage === '2fa'){ clearInterval(aPoll); aPoll = null; if (j.stage === 'done') refresh(); renderAdd(); }
      else if (j.stage === 'qr'){ const img = $('#addBody .qr img'); if (img && j.qr_img && img.src !== j.qr_img) img.src = j.qr_img; }
    } catch(e){ clearInterval(aPoll); aPoll = null; A.stage = 'error'; A.data = {error: e.message}; renderAdd(); }
  }, 1500);
}
async function addGo(){
  if (A.busy) return; A.busy = true; A.err = '';
  const g = $('#fGo'); if (g) g.disabled = true;
  try {
    let j;
    if (A.stage === 'start') j = await api('/api/login/start', 'POST', optsBody(A.tab === 'qr' ? {mode:'qr'} : {mode:'phone', phone:$('#fPhone').value}));
    else if (A.stage === 'code') j = await api(`/api/login/${A.id}/code`, 'POST', {code: $('#fCode').value});
    else if (A.stage === '2fa') j = await api(`/api/login/${A.id}/2fa`, 'POST', {password: $('#fPass').value});
    if (j) applyLogin(j);
  } catch(e){ A.err = e.message; renderAdd(); }
  A.busy = false;
}


/* show the country while the number is being typed */
let ccT = 0;
document.addEventListener('input', e => {
  if (e.target.id !== 'fPhone') return;
  clearTimeout(ccT);
  ccT = setTimeout(async () => {
    const v = e.target.value, j = v.trim() ? await api('/api/phone?n=' + encodeURIComponent(v)).catch(() => null) : null;
    const el = $('#fCc');
    if (el && e.target.value === v) el.innerHTML = j && j.cc ? `<span class="flag">${j.cc.flag}</span> ${esc(j.cc.name)}` : '';
  }, 250);
});

/* group look: photo and name of all groups */
let lookT = null;
async function loadLook(fill){
  clearTimeout(lookT);
  let j; try { j = await api('/api/look'); } catch(e){ $('#errLook').textContent = e.message; return; }
  if (fill){
    $('#errLook').textContent = ''; $('#lookMain').value = j.main_title; $('#lookTpl').value = j.garden_tpl;
    ['main', 'garden'].forEach(k => $('#lookImg_' + k).src = `/api/look/photo/${k}?t=${Date.now()}`);
  }
  ['main', 'garden'].forEach(k => $('#lookImg_' + k).classList.toggle('off', j.photo_off[k]));
  const p = j.progress;
  setH($('#lookSum'), `<span>${p.total} گروه</span><span class="s-ok">${p.done} انجام شد</span>`
    + (p.failed ? `<span class="s-bad">${p.failed} ناموفق (دلیل در گزارش‌ها)</span>` : '')
    + (p.waiting ? `<span class="s-dup">${p.waiting} منتظر محدودیت تلگرام</span>` : '')
    + (p.running ? '<span>در حال انجام…</span>' : ''));
  if (page === 'settings') lookT = setTimeout(() => loadLook(false), 4000);
}
async function lookDo(run, okMsg){
  $('#errLook').textContent = '';
  try { await run(); toast(okMsg); await loadLook(false); }
  catch(e){ $('#errLook').textContent = e.message; }
}
$('#lookSave').onclick = () => lookDo(() => api('/api/look', 'POST', {action:'names', main_title:$('#lookMain').value, garden_tpl:$('#lookTpl').value}), 'ذخیره شد؛ در حال اعمال روی گروه‌ها');
$('#lookRestore').onclick = () => lookDo(() => api('/api/look', 'POST', {action:'restore'}), 'عکس‌ها دوباره گذاشته می‌شوند');
$('#lookRemove').onclick = async () => {
  if (!await ask({title:'حذف عکس همه‌ی گروه‌ها؟', text:'عکس گروه اصلی و همه‌ی گروه‌های دیگر برداشته می‌شود و تا وقتی عکس جدید انتخاب نکنی یا «برگرداندن» نزنی، خالی می‌ماند.',
    actions:[{label:'حذف همه', value:true, cls:'pri'}, {label:'انصراف', value:false}]})) return;
  lookDo(() => api('/api/look', 'POST', {action:'remove'}), 'در حال حذف عکس‌ها');
};
$$('[data-look]').forEach(inp => inp.onchange = () => {
  const f = inp.files[0], k = inp.dataset.look; inp.value = '';
  if (f) lookDo(async () => { await api('/api/look/photo/' + k, 'POST', f, true); $('#lookImg_' + k).src = `/api/look/photo/${k}?t=${Date.now()}`; }, 'عکس ذخیره شد؛ در حال اعمال');
});
