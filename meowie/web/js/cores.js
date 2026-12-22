/* ---------- COREs page ---------- */
let coreFlow = null;
async function loadCores(){
  if (page !== 'cores' || document.hidden) return;
  const box = $('#coreBox');
  let list, flow;
  try { ({cores: list, flow} = await api('/api/cores')); }
  catch { $$('.core, #coreMap .nd, #coreMap .lnk').forEach(e => { e.dataset.s = 'off'; e.classList.remove('live'); }); return; }
  const state = {};
  list.forEach(c => { state[c.key] = c.state; $('#n-' + c.key).dataset.s = c.state; });
  for (const [k, a, b] of [['cm','comm','manage'], ['cl','comm','log'], ['ml','manage','log']]){
    const w = $('#w-' + k), s = [state[a], state[b]];
    w.dataset.s = s.includes('off') ? 'off' : s.includes('warn') ? 'warn' : 'ok';
    w.classList.toggle('live', !!coreFlow && flow[k] > coreFlow[k] && w.dataset.s !== 'off');   // dots only on new data
  }
  coreFlow = flow;
  box.innerHTML = list.map(c =>
    `<div class="core" data-s="${c.state}"><div><b>${c.title} <small>v${c.version}</small></b>`
    + `<em>${{ok:'وصل', warn:'مشکل دارد', off:'قطع'}[c.state]}</em>${c.lines.map(l => `<span>${l}</span>`).join('')}</div></div>`).join('');
}
setInterval(loadCores, 2000);
