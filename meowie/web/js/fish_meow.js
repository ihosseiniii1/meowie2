/* ---------- pages: fish / meow ---------- */
const AUTO = {
  fish: {count: 'fish_n', fields: [['fish_text','متن دستور'], ['fish_after','فاصله بعد از جواب بات (ثانیه)','number'], ['fish_extra','تأخیر بعد از پایان تایمر (ثانیه)','number'], ['fish_retry','تلاش دوباره اگر جواب نداد (ثانیه)','number'],
    ['fish_where','کجا بنویسد', {main:'گروه اصلی', auto:'گروه باغچه، اگر نبود گروه اصلی', own:'فقط گروه باغچه'}], ['fish_catch','وقتی ماهی گرفت', {none:'دکمه‌ای نزن', sell:'فروش ماهی', feed:'بده پیشی بخوره', fridge:'بندازش تو یخچال'}],
    ['fish_bait','وقتی ماهی‌ها خوابن «استفاده از کرم BAIT» را بزند و بعد از عوض شدن پیام دوباره ماهی بفرستد (حتی برای «ماهی» که خودت دستی بنویسی)','check']]},
  meow: {count: 'meow_n', fields: [['meow_text','متن دستور']]}
};
async function autoSet(data){
  try { await api('/api/auto', 'POST', data); toast('ذخیره شد'); await refresh(); autoRows(); }
  catch(e){ toast(e.message, true); }
}
async function autoFill(k){
  let c; try { c = (await api('/api/auto')).config; } catch(e){ return toast(e.message, true); }
  const box = $(`#${k}Form`);
  box.innerHTML = `<label class="chk"><input type="checkbox" name="${k}_enabled" ${c[k+'_enabled'] ? 'checked' : ''}> فعال برای همه</label>` +
    AUTO[k].fields.map(([n, t, type]) => type === 'check'
      ? `<label class="chk"><input type="checkbox" name="${n}" ${c[n] ? 'checked' : ''}> ${t}</label>`
      : `<label>${t}` + (typeof type === 'object'
        ? `<select name="${n}">${Object.entries(type).map(([v, x]) => `<option value="${v}" ${c[n] === v ? 'selected' : ''}>${x}</option>`).join('')}</select>`
        : `<input name="${n}" type="${type || 'text'}" value="${esc(c[n])}">`) + '</label>').join('') + '<button class="btn pri">ذخیره</button>';
  box.onsubmit = e => { e.preventDefault(); const d = {};
    box.querySelectorAll('[name]').forEach(i => d[i.name] = i.type === 'checkbox' ? i.checked : i.value); autoSet(d); };
  autoRows();
}
function autoRows(){
  const k = page; if (!AUTO[k]) return;
  const box = $(`#${k}Rows`);
  setH(box, accs.map(a => {
    const t = document.createElement('span'); setTimer(t, a, k + '_at');
    const state = t.textContent;
    return `<div class="arow" data-key="${a.uid}"><b>${esc(a.name || a.uid)}</b><span>${state}</span><span>تعداد: ${a[AUTO[k].count] || 0}</span><span>${esc(k === 'fish' ? a.fish_msg || '' : a.meow_bal ? short(a.meow_bal) : '')}</span>
      <label><input type="checkbox" data-uid="${a.uid}" ${a[k+'_on'] === false ? '' : 'checked'}> روشن</label><button class="btn" data-now="${a.uid}">همین الان</button></div>`;
  }).join('') || '<p>هنوز اکانتی اضافه نشده.</p>');
  box.onchange = e => e.target.dataset.uid && autoSet({kind: k, uid: e.target.dataset.uid, on: e.target.checked});
  box.onclick = e => e.target.dataset.now && autoSet({kind: k, uid: e.target.dataset.now, now: true});
}
window.addEventListener('page', () => AUTO[page] && autoFill(page));
setInterval(() => { if (AUTO[page] && !document.hidden) autoRows(); }, 1000);
