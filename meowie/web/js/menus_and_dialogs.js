/* ---------- live push (SSE): the server pings on every change -> the panel updates within ~100ms ---------- */
let es = null, sseOn = false, pushT = null, lastPush = 0;
function stopLive(){ if (es){ es.close(); es = null; } sseOn = false; clearTimeout(pushT); pushT = null; }
function startLive(){
  stopLive();
  if (!window.EventSource) return;
  try { es = new EventSource('/api/events'); } catch { return; }
  es.onopen = () => { sseOn = true; };
  es.onerror = () => { sseOn = false; };                /* polling below keeps the panel alive while it reconnects */
  es.onmessage = () => {
    if (pushT) return;
    pushT = setTimeout(() => { pushT = null; if (document.hidden) return; lastPush = Date.now(); refresh(); pollLogs(); }, Math.max(0, 250 - (Date.now() - lastPush)));
  };
}

/* ---------- popup menu (card menu + bulk menu share it) ---------- */
const pop = $('#pop');
function closePop(){ pop.hidden = true; pop.innerHTML = ''; pop.onclick = null; }
document.addEventListener('click', e => { if (!pop.hidden && !pop.contains(e.target) && !e.target.closest('#bBulk')) closePop(); });
window.addEventListener('scroll', closePop, true); window.addEventListener('resize', closePop);
function showMenu(btn, html, onPick){
  pop.innerHTML = html; pop.hidden = false;
  const r = btn.getBoundingClientRect(), w = pop.offsetWidth, h = pop.offsetHeight;
  let x = document.dir === 'rtl' || getComputedStyle(document.documentElement).direction === 'rtl' ? r.right - w : r.left;
  if (x + w > innerWidth - 8) x = innerWidth - w - 8; if (x < 8) x = 8;
  let y = r.bottom + 6; if (y + h > innerHeight - 8) y = r.top - h - 6;
  pop.style.left = x + 'px'; pop.style.top = Math.max(8, y) + 'px';
  pop.onclick = e => { const m = e.target.closest('button[data-m]')?.dataset.m; if (!m) return; closePop(); onPick(m); };
}

async function doAct(uid, act, body = {}){
  try { await api(`/api/accounts/${uid}/${act}`, 'POST', body); toast('انجام شد'); }
  catch(err){ toast(err.message, true); }
  refresh();
}
async function deleteAcc(uid, acc){
  const v = await ask({title:`حذف «${acc.name || uid}»؟`, text:'قبل از حذف می‌توانی از سشن بکاپ بگیری (منوی ⋯ › دانلود سشن).',
    actions:[{label:'حذف و خروج کامل از تلگرام (Log out)', value:'term', cls:'bad'}, {label:'فقط حذف از پنل (سشن در تلگرام بماند)', value:'keep'}, {label:'انصراف', value:null, cls:'ghost'}]});
  if (!v) return;
  await doAct(uid, 'delete', {terminate: v === 'term'});
  if (page === 'profile') go('accounts');
}
$('#grid').addEventListener('click', e => {
  const card = e.target.closest('a.acc'); if (!card || e.ctrlKey || e.metaKey || e.shiftKey) return;
  e.preventDefault(); go('accounts/' + card.getAttribute('href').split('/').pop());
});

/* ---------- bulk actions (one menu) ---------- */
async function bulk(action, label, extra = {}){
  if (!accs.length) return toast('اکانتی وجود ندارد', true);
  try {
    const j = await api('/api/bulk', 'POST', Object.assign({action}, extra));
    const bad = Object.keys(j.errors).length;
    toast(bad ? `${label}: ${j.total - bad} موفق، ${bad} خطا` : `${label}: ${j.total} اکانت`, !!bad);
    Object.entries(j.errors).forEach(([u, m]) => addLogLine({t: Date.now() / 1000, lvl:'E', uid:+u, msg: label + ': ' + m}));
    return j;
  } catch(e){ toast(e.message, true); }
  finally { refresh(); }
}
$('#bBulk').onclick = e => {
  if (!pop.hidden) return closePop();
  const gOn = accs.some(a => a.garden_on);
  showMenu($('#bBulk'), `
    <button data-m="start">${ic('play', 'sm')}شروع همه</button>
    <button data-m="stop" class="danger">${ic('stop', 'sm')}توقف همه</button>
    <hr>
    <button data-m="garden">${ic('leaf', 'sm')}${gOn ? 'خاموش کردن باغچه‌ی همه' : 'روشن کردن باغچه‌ی همه'}</button>
    <button data-m="group">${ic('target', 'sm')}گروه و جوین برای همه…</button>`, async m => {
    if (m === 'start') bulk('start', 'شروع');
    else if (m === 'garden') bulk(gOn ? 'garden-off' : 'garden-on', 'باغچه');
    else if (m === 'group') go('settings');
    else if (m === 'stop' && await ask({title:'توقف همه‌ی اکانت‌ها؟', text:'کار همه‌ی اکانت‌های در حال اجرا متوقف می‌شود.', actions:[{label:'بله، متوقف کن', value:true, cls:'bad'}, {label:'انصراف', value:null, cls:'ghost'}]})) bulk('stop', 'توقف');
  });
};

/* ---------- modals ---------- */
const openM = id => { $(id).hidden = false; };
const closeM = el => { el.hidden = true; if (el.id === 'mAdd') cancelAdd(); };
$$('.modal').forEach(m => m.addEventListener('mousedown', e => { if (e.target === m && m.id !== 'mCf') closeM(m); }));
document.addEventListener('click', e => { const c = e.target.closest('[data-close]'); if (c) closeM(c.closest('.modal')); });
document.addEventListener('keydown', e => { if (e.key === 'Escape'){ closePop(); $$('.modal:not([hidden])').forEach(m => { if (m.id !== 'mCf') closeM(m); }); } });

/* group of ONE account */
let chatTarget = null;
function openChat(uid, name){
  chatTarget = uid; $('#chatErr').textContent = '';
  $('#chatTitle').innerHTML = ic('target') + `گروه — ${esc(name || uid)}`;
  $('#chatIn').value = ''; openM('#mChat'); setTimeout(() => $('#chatIn').focus(), 50);
}
$('#chatOk').onclick = async () => {
  const chat = $('#chatIn').value.trim(), start = $('#chatStart').checked;
  if (!chat){ $('#chatErr').textContent = 'گروه را وارد کن'; return; }
  $('#chatOk').disabled = true; $('#chatErr').textContent = '';
  try {
    const j = await api(`/api/accounts/${chatTarget}/chat`, 'POST', {chat, start});
    toast('گروه تنظیم شد: ' + j.title);
    closeM($('#mChat')); refresh();
  } catch(e){ $('#chatErr').textContent = e.message; }
  $('#chatOk').disabled = false;
};
$('#chatIn').addEventListener('keydown', e => { if (e.key === 'Enter') $('#chatOk').click(); });

