/* ---------- COREs page ---------- */
let coreFlow = null, coreBusy = false;
const coreSt = s => t('cx_st_' + s);
const coreDur = s => { const d = Math.floor(s / 86400), h = Math.floor(s % 86400 / 3600), m = Math.floor(s % 3600 / 60); return (d ? d + 'd ' : '') + (h ? h + 'h ' : '') + m + 'm'; };
function coreBody(c){
  const main = c.of === null ? String(c.value) : tf('cx_online_of', {on: c.value, total: c.of});
  const bar = c.of ? `<div class="cbar"><i style="width:${Math.min(100, c.value / c.of * 100)}%"></i></div>` : '';
  return `<div class="cmain"><small>${esc(t('cx_m_' + c.main))}</small><strong>${bdi(main)}</strong>${bar}</div>`
    + `<dl>${c.rows.map(([k, v]) => `<div><dt>${esc(t('cx_r_' + k))}</dt><dd>${bdi(v)}</dd></div>`).join('')}</dl>`
    + (c.note ? `<div class="cnote" dir="auto">${esc(c.note)}</div>` : '')
    + `<small class="cver">${esc(tf('cx_version', {v: c.version}))}</small>`;
}
function coreSummary(state, title, note){
  const s = $('#cxSum');
  s.dataset.s = state;
  s.querySelector('b').textContent = title;
  s.querySelector('span').textContent = note;
}
async function loadCores(){
  if (page !== 'cores' || document.hidden || coreBusy) return;
  coreBusy = true;
  try {
    const {cores: list, flow, uptime} = await api('/api/cores');
    const state = {};
    list.forEach(c => {
      state[c.key] = c.state;
      const node = $('#n-' + c.key);
      node.dataset.s = c.state;
      node.querySelector('.cst').textContent = coreSt(c.state);
      setH(node.querySelector('.core-body'), coreBody(c));
    });
    const bad = list.filter(c => c.state === 'warn' || c.state === 'off');
    coreSummary(bad.some(c => c.state === 'off') ? 'off' : bad.length ? 'warn' : 'ok',
      bad.length ? tf('cx_bad_title', {list: bad.map(c => t('cx_core_' + c.key)).join(t('list_sep'))}) : t('cx_ok_title'),
      tf('cx_updated', {time: new Date().toLocaleTimeString(t('loc_code'))}) + ' · ' + tf('cx_uptime', {t: coreDur(uptime)}));
    for (const [k, a, b] of [['cm','comm','manage'], ['cl','comm','log'], ['ml','manage','log']]){
      const w = $('#w-' + k), s = [state[a], state[b]];
      w.dataset.s = s.includes('off') ? 'off' : s.includes('warn') ? 'warn' : s.includes('idle') ? 'idle' : 'ok';
      w.classList.toggle('flowing', !!coreFlow && flow[k] > coreFlow[k] && w.dataset.s !== 'off');   // dot only on new data
    }
    coreFlow = flow;
  } catch {
    coreSummary('off', t('cx_dead_title'), t('cx_dead_sub'));
    $$('.core, .cflow li').forEach(e => { e.dataset.s = 'off'; e.classList.remove('flowing'); });
    $$('.core .cst').forEach(e => e.textContent = coreSt('off'));
  } finally { coreBusy = false; }
}
$('#cxLogs').onclick = () => go('logs');
setInterval(loadCores, 2000);
