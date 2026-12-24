/* ---------- pages: fish / meow (descriptor-driven form) ---------- */
const AUTO = {
  fish: {count: 'fish_n', fields: [
    ['fish_text', 'fish_text_l'],
    ['fish_after', 'fish_after_l', 'number'],
    ['fish_extra', 'fish_extra_l', 'number'],
    ['fish_retry', 'fish_retry_l', 'number'],
    ['fish_where', 'fish_where_l', {main: 'fish_where_main', auto: 'fish_where_auto', own: 'fish_where_own'}],
    ['fish_catch', 'fish_catch_l', {none: 'fish_catch_none', sell: 'fish_catch_sell', feed: 'fish_catch_feed', fridge: 'fish_catch_fridge'}],
    ['fish_bait', 'fish_bait_l', 'check'],
    ['bait_buy', 'bait_buy_l', 'check']]},
  meow: {count: 'meow_n', fields: [['meow_text', 'fish_text_l']]}
};
async function autoSet(data){
  try { await api('/api/auto', 'POST', data); toast(t('saved')); await refresh(); autoRows(); }
  catch(e){ toast(e.message, true); }
}
async function autoFill(k){
  let c; try { c = (await api('/api/auto')).config; } catch(e){ return toast(e.message, true); }
  const box = $(`#${k}Form`);
  box.innerHTML = `<label class="chk"><input type="checkbox" name="${k}_enabled" ${c[k+'_enabled'] ? 'checked' : ''}> ${t('auto_enabled_all')}</label>` +
    AUTO[k].fields.map(([n, tk, type]) => type === 'check'
      ? `<label class="chk"><input type="checkbox" name="${n}" ${c[n] ? 'checked' : ''}> ${t(tk)}</label>`
      : `<label>${t(tk)}` + (typeof type === 'object'
        ? `<select name="${n}">${Object.entries(type).map(([v, xk]) => `<option value="${v}" ${c[n] === v ? 'selected' : ''}>${t(xk)}</option>`).join('')}</select>`
        : `<input name="${n}" type="${type || 'text'}" value="${esc(c[n])}">`) + '</label>').join('') + `<button class="btn pri">${t('auto_save')}</button>`;
  box.onsubmit = e => { e.preventDefault(); const d = {};
    box.querySelectorAll('[name]').forEach(i => d[i.name] = i.type === 'checkbox' ? i.checked : i.value); autoSet(d); };
  autoRows();
}
function autoRows(){
  const k = page; if (!AUTO[k]) return;
  const box = $(`#${k}Rows`);
  setH(box, accs.map(a => {
    const tm = document.createElement('span'); setTimer(tm, a, k + '_at');
    const state = tm.textContent;
    const tail = esc(k === 'fish' ? [a.fish_msg, a.bait_msg].filter(Boolean).join(' · ') : a.meow_bal ? short(a.meow_bal) : '');
    return `<div class="arow" data-key="${a.uid}"><b>${esc(a.name || a.uid)}</b><span>${state}</span><span>${t('auto_count')}${a[AUTO[k].count] || 0}</span><span>${tail}</span>
      <label><input type="checkbox" data-uid="${a.uid}" ${a[k+'_on'] === false ? '' : 'checked'}> ${t('auto_on')}</label><button class="btn" data-now="${a.uid}">${t('auto_now')}</button></div>`;
  }).join('') || `<p>${t('auto_none')}</p>`);
  box.onchange = e => e.target.dataset.uid && autoSet({kind: k, uid: e.target.dataset.uid, on: e.target.checked});
  box.onclick = e => e.target.dataset.now && autoSet({kind: k, uid: e.target.dataset.now, now: true});
}
window.addEventListener('page', () => AUTO[page] && autoFill(page));
setInterval(() => { if (AUTO[page] && !document.hidden) autoRows(); }, 1000);
