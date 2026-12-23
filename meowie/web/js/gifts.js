/* animated gift icons (Telegram custom emoji) */
/* lists show a small cached PICTURE of each gift (made once per emoji), no live player and no SVG tree per row */
const stills = new Map();
let stillQ = Promise.resolve();
const gIcon = g => {
  if (!g.emoji_kind || !/^\d+$/.test(g.emoji_id)) return '<span class="em"><svg class="ic"><use href="#i-nav-gift"/></svg></span>';
  const u = '/api/emoji/' + g.emoji_id;
  if (g.emoji_kind === 'image') return `<img class="em" src="${u}" loading="lazy" decoding="async" alt="">`;
  return `<span class="em" data-still="${u}" data-kind="${g.emoji_kind}"></span>`;
};
const within = (ms, fn) => new Promise((ok, no) => { const t = setTimeout(no, ms); fn(v => { clearTimeout(t); ok(v); }, no); });
const snap = src => { const c = document.createElement('canvas'); c.width = c.height = 128; c.getContext('2d').drawImage(src, 0, 0, 128, 128); return c.toDataURL('image/webp', .9); };
async function makeStill(u, kind, data){
  if (kind === 'video'){
    const v = Object.assign(document.createElement('video'), {muted: true, preload: 'auto'});
    await within(5000, (ok, no) => { v.onloadeddata = ok; v.onerror = no; v.src = u; });
    const png = snap(v); v.removeAttribute('src'); v.load(); return png;
  }
  if (!data || !window.lottie) throw 0;
  const box = document.body.appendChild(document.createElement('div'));
  box.style.cssText = 'position:fixed;left:-999px;width:128px;height:128px';
  let anim;
  try {
    anim = lottie.loadAnimation({container: box, renderer: 'svg', loop: false, autoplay: false, animationData: data});
    anim.goToAndStop(0, true);
    const svg = box.querySelector('svg');
    svg.setAttribute('width', 128); svg.setAttribute('height', 128);
    const xml = new XMLSerializer().serializeToString(svg);
    const img = new Image();   // data: URL, because the panel's security policy (img-src) blocks blob:
    await within(5000, (ok, no) => { img.onload = ok; img.onerror = no; img.src = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(xml); });
    return snap(img);
  } finally { anim?.destroy(); box.remove(); }
}
/* memory -> browser storage (instant on the next visit) -> draw once */
function still(u, kind){
  if (!stills.has(u)){
    let saved = null;
    try { saved = localStorage.getItem('gst:' + u); } catch {}
    if (saved) stills.set(u, Promise.resolve(saved));
    else {
      const data = kind === 'video' ? null : fetch(u, {credentials: 'same-origin'}).then(r => r.ok ? r.json() : null).catch(() => null);   // downloads run in parallel
      const job = stillQ.then(async () => { await new Promise(requestAnimationFrame); return makeStill(u, kind, await data); });   // drawing: one per frame
      stillQ = job.catch(() => {});
      stills.set(u, job.then(png => { try { localStorage.setItem('gst:' + u, png); } catch {} return png; })
                       .catch(() => { stills.delete(u); return null; }));
    }
  }
  return stills.get(u);
}
const emSeen = new IntersectionObserver(list => list.forEach(async x => {
  if (!x.isIntersecting) return;
  const el = x.target; emSeen.unobserve(el);
  const png = await still(el.dataset.still, el.dataset.kind);
  if (!el.isConnected) return;
  if (png) el.innerHTML = `<img src="${png}" alt="" style="width:100%;height:100%">`; else el.innerHTML = '<svg class="ic"><use href="#i-nav-gift"/></svg>';
}));
morphHooks.before = el => el.querySelectorAll('[data-still]').forEach(n => emSeen.unobserve(n));
morphHooks.after = el => el.querySelectorAll('[data-still]').forEach(n => { if (!n.firstChild) emSeen.observe(n); });

/* ---------- page: collection (gift boxes) ---------- */
let gbData = {gifts: [], job: null}, gbSel = '', gbTag = '', gbBusy = false;
const GB_ST = {queued:'در صف', run:'در حال انجام…', done:'گرفته شد', skip:'رد شد', error:'خطا'};
async function loadCollection(){
  if (gbBusy) return;
  gbBusy = true;
  try {
    const r = await fetch('/api/collection', {credentials: 'same-origin', cache: 'no-store', headers: {'X-Panel': '1', 'If-None-Match': gbTag}});
    if (r.status === 401) return showLogin();
    if (r.status !== 304){ const j = await r.json(); if (!j.ok) return; gbData = j; gbTag = r.headers.get('ETag') || ''; }
    renderCollection();
  } catch{} finally { gbBusy = false; }
}
function renderCollection(){
  if (page === 'gift' && !isViewer()) renderGbActions();
  if (page === 'collection') renderGbLists();
  renderProfile();
}
function renderGbActions(){
  const sel = $('#gbAcc'), sig = accs.map(a => a.uid + ':' + a.name).join(',');
  if (sel.dataset.sig !== sig){
    const cur = sel.value; sel.dataset.sig = sig;
    sel.innerHTML = '<option value="0">همه‌ی اکانت‌های آنلاین</option>' + accs.map(a => `<option value="${a.uid}">${esc(a.name || a.uid)}</option>`).join('');
    sel.value = [...sel.options].some(o => o.value === cur) ? cur : '0';
  }
  const job = gbData.job, busy = !!job && !job.done;
  $('#gbGo').disabled = busy; $('#gbCheck').disabled = busy; $('#gbCancel').hidden = !busy;
  const nc = +gbData.capped || 0;
  $('#gbCap').hidden = $('#gbCapReset').hidden = !nc;
  $('#gbCap').textContent = `${nc} اکانت به سقف خرید رسیده‌اند و دیگر چک نمی‌شوند.`;
  const JOB_CLS = {done:'done', error:'error', run:'waiting'};
  setH($('#gbJob'), (job ? job.items : []).map(i => `<div data-key="${i.uid}" class="trow ${JOB_CLS[i.status] || ''}"><span><b>${esc(i.name)}</b><div class="hint" style="margin:0">${esc(i.msg)}</div></span><span class="s">${GB_ST[i.status] || esc(i.status)}</span></div>`).join(''));
}
function renderGbLists(){
  $('#gbIcons').textContent = gbData.icons || '';
  const rank = [...gbData.gifts].sort((a, b) => (+b.value || 0) - (+a.value || 0) || (+a.at || 0) - (+b.at || 0));
  const medal = ['🥇', '🥈', '🥉'], sum = rank.reduce((t, g) => t + (+g.value || 0), 0);
  $('#gbLeadSum').textContent = rank.length ? `${rank.length} گیفت · مجموع ارزش ${sum.toLocaleString('en-US')} · از با‌ارزش‌ترین تا کم‌ارزش‌ترین` : '';
  setH($('#gbStats'), tile('folder', 'تعداد گیفت‌ها', rank.length) + tile('zap', 'مجموع ارزش', sum.toLocaleString('en-US'), 'gold')
    + tile('target', 'باارزش‌ترین', (+(rank[0]?.value) || 0).toLocaleString('en-US'), 'ok') + tile('users', 'اکانت‌های دارای گیفت', new Set(rank.map(g => g.uid)).size));
  setH($('#gbLead'), rank.length ? rank.map((g, i) => `<div data-key="${esc([g.uid, g.gift, g.gift_id, g.at].join())}" class="rank ${i < 3 ? 'top3' : ''}" tabindex="0" role="button" data-gift="${gbData.gifts.indexOf(g)}"><span class="no">${medal[i] || i + 1}</span>
      ${gIcon(g)}<div class="mid"><b><bdi>${esc(g.gift)}</bdi> <span class="hint ltr">#${+g.gift_id}</span></b><small><bdi>${esc(g.box)}</bdi> · <bdi>${esc(g.name)}</bdi></small></div>
      <span class="val">${(+g.value || 0).toLocaleString('en-US')}</span></div>`).join('') : '<div class="placeholder">هنوز گیفتی گرفته نشده.</div>');
  const boxes = {};
  gbData.gifts.forEach(g => (boxes[g.box] = boxes[g.box] || []).push(g));
  const names = Object.keys(boxes);
  if (!boxes[gbSel]) gbSel = names[0] || '';
  setH($('#gbBoxes'), names.map(n => `<button type="button" class="btn ${n === gbSel ? 'pri' : ''}" style="flex:0 0 auto" data-box="${esc(n)}"><svg class="ic"><use href="#i-nav-gift"/></svg> <bdi>${esc(n)}</bdi> (${boxes[n].length})</button>`).join(''));
  setH($('#gbList'), gbSel ? boxes[gbSel].map(g => `<div data-key="${esc([g.uid, g.gift, g.gift_id, g.at].join())}" class="gift" tabindex="0" role="button" data-gift="${gbData.gifts.indexOf(g)}"><div class="g">${gIcon(g)}</div><b><bdi>${esc(g.gift)}</bdi></b><small class="ltr">#${+g.gift_id}</small>
      <div class="val">${(+g.value || 0).toLocaleString('en-US')}</div><small>تو ${+g.mine} تا · در کل ${+g.total} تا</small><small><bdi>${esc(g.name)}</bdi></small></div>`).join('') : '<div class="placeholder">هنوز گیفتی گرفته نشده.</div>');
}
/* Telegram-like viewer: the only place where a gift is animated; the player is destroyed on close */
const gbView = document.body.appendChild(Object.assign(document.createElement('dialog'), {id: 'gbView'}));
let gbAnim = null;
gbView.onclose = () => { gbView.classList.remove('out'); gbAnim?.destroy(); gbAnim = null; gbView.innerHTML = ''; };
function closeGift(){
  if (!gbView.open || gbView.classList.contains('out')) return;
  gbView.classList.add('out');
  setTimeout(() => gbView.close(), 180);
}
gbView.oncancel = e => { e.preventDefault(); closeGift(); };
gbView.onclick = e => { if (e.target === gbView || e.target.closest('[data-close]')) closeGift(); };
async function openGift(g){
  const u = '/api/emoji/' + g.emoji_id;
  const icon = g.emoji_kind === 'video' ? `<video class="em" src="${u}" autoplay loop muted playsinline></video>`
    : g.emoji_kind === 'image' ? `<img class="em" src="${u}" alt="">` : `<span class="em">${g.emoji_kind ? '' : '<svg class="ic"><use href="#i-nav-gift"/></svg>'}</span>`;
  gbView.innerHTML = `<div><div class="big">${icon}</div><b><bdi>${esc(g.gift)}</bdi> <span class="ltr">#${+g.gift_id}</span></b>
    <small><bdi>${esc(g.box)}</bdi> · <bdi>${esc(g.name)}</bdi></small><small>ارزش: ${(+g.value || 0).toLocaleString('en-US')}</small>
    <small>تو ${+g.mine} تا · در کل ${+g.total} تا</small><button type="button" class="btn pri" data-close style="margin-top:12px">بستن</button></div>`;
  gbView.showModal();
  if (g.emoji_kind !== 'lottie' || !window.lottie) return;
  const el = gbView.querySelector('span.em');
  try {
    const r = await fetch(u, {credentials: 'same-origin'});
    if (!r.ok) throw 0;
    const data = await r.json();
    if (el.isConnected) gbAnim = lottie.loadAnimation({container: el, renderer: 'svg', loop: true, autoplay: true, animationData: data});
  } catch { if (el.isConnected) el.innerHTML = '<svg class="ic"><use href="#i-nav-gift"/></svg>'; }
}
['#gbLead', '#gbList'].forEach(id => {
  const pick = e => { const t = e.target.closest('[data-gift]'); if (t && gbData.gifts[t.dataset.gift]){ e.preventDefault(); openGift(gbData.gifts[t.dataset.gift]); } };
  $(id).addEventListener('click', pick);
  $(id).addEventListener('keydown', e => { if (e.key === 'Enter' || e.key === ' ') pick(e); });
});
$('#gbBoxes').onclick = e => { const b = e.target.closest('[data-box]'); if (b){ gbSel = b.dataset.box; renderCollection(); } };
$('#gbGo').onclick = async () => {
  $('#gbGo').disabled = true;
  try { await api('/api/giftbox', 'POST', {uid: +$('#gbAcc').value, force: $('#gbForce').checked}); toast('شروع شد'); }
  catch(e){ toast(e.message, true); $('#gbGo').disabled = false; }
  loadCollection();
};
$('#gbCheck').onclick = async () => {
  $('#gbGo').disabled = $('#gbCheck').disabled = true;
  try { await api('/api/giftbox', 'POST', {uid: +$('#gbAcc').value, mode: 'check', full: $('#gbFull').checked}); toast('چک پیوی ربات‌ها شروع شد'); }
  catch(e){ toast(e.message, true); $('#gbGo').disabled = $('#gbCheck').disabled = false; }
  loadCollection();
};
$('#gbCapReset').onclick = async () => {
  const sel = $('#gbAcc'), who = +sel.value ? `«${sel.selectedOptions[0].textContent}»` : 'همه‌ی اکانت‌ها';
  if (!await ask({title:`پاک کردن سقف خرید ${who}؟`, text:'تا بررسی دوباره‌ی فروشگاه از لیست «درخت گروه» بیرون می‌روند. فقط وقتی سقف واقعاً تازه شده (مثلاً رویداد جدید) این کار را بکن.',
    actions:[{label:'بله، پاک کن', value:true, cls:'bad'}, {label:'انصراف', value:null, cls:'ghost'}]})) return;
  try { const r = await api('/api/giftbox/reset-cap', 'POST', {uid: +$('#gbAcc').value}); toast(`${r.reset} اکانت پاک شد`); loadCollection(); }
  catch(e){ toast(e.message, true); }
};
$('#gbCancel').onclick = async () => { try { await api('/api/giftbox/cancel', 'POST'); toast('لغو شد'); } catch(e){ toast(e.message, true); } };

