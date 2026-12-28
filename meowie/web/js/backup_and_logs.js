/* ---------- page: backup / restore ---------- */
async function fetchBackup(fmt, uid){
  const r = await fetch('/api/backup?fmt=' + fmt + (uid ? '&uid=' + uid : ''), {credentials:'same-origin', headers:{'X-Panel':'1'}});
  if (r.status === 401){ showLogin(); throw new Error('unauthorized'); }
  if (!r.ok){ let m = t('bk_err'); try { m = (await r.json()).error || m; } catch {} throw new Error(m); }
  const blob = await r.blob();
  return {blob, text: fmt === 'telethon' || fmt === 'pyrogram' ? await blob.text() : '',
    name: (/filename="([^"]+)"/.exec(r.headers.get('Content-Disposition') || '') || [])[1] || 'meowie-backup',
    count: +r.headers.get('X-Backup-Count') || 0, skipped: +r.headers.get('X-Backup-Skipped') || 0};
}
async function downloadBackup(fmt, uid){
  const b = await fetchBackup(fmt, uid);
  const a = document.createElement('a'); a.href = URL.createObjectURL(b.blob); a.download = b.name;
  document.body.appendChild(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 5000);
  toast(b.skipped ? tf('bk_saved_skip', {n: b.count, s: b.skipped}) : tf('bk_saved', {n: b.count}), !!b.skipped);
}
function fillBackup(){
  $('#bkErr').textContent = ''; $('#rsErr').textContent = '';
  $('#tdataHint').textContent = features.tdata ? t('tdata_on') : t('tdata_off');
  if (!$('#rsChat').value) $('#rsChat').value = localStorage.getItem('meowie_chat') || '';
  $('#bkGoT').textContent = accs.length ? tf('bk_go_n', {n: accs.length}) : t('bk_go');
}
$('#eRestore').onclick = () => go('backup');
$('#bkGo').onclick = async () => {
  const fmt = (document.querySelector('input[name=fmt]:checked') || {}).value || 'full';
  $('#bkGo').disabled = true; $('#bkErr').textContent = '';
  try { await downloadBackup(fmt); } catch(e){ $('#bkErr').textContent = e.message; }
  $('#bkGo').disabled = false;
};

let impPoll = null;
function stopImportPoll(){ clearInterval(impPoll); impPoll = null; }
const drop = $('#drop');
drop.onclick = () => $('#fileIn').click();
drop.onkeydown = e => { if (e.key === 'Enter' || e.key === ' '){ e.preventDefault(); $('#fileIn').click(); } };
$('#pickDir').onclick = () => $('#dirIn').click();
$('#fileIn').onchange = e => { const f = [...e.target.files]; e.target.value = ''; if (f.length) startImport(f.map(x => ({file:x, path:x.name}))); };
$('#dirIn').onchange = e => { const f = [...e.target.files]; e.target.value = ''; if (f.length) startImport(f.map(x => ({file:x, path:x.webkitRelativePath || x.name}))); };
['dragenter', 'dragover'].forEach(ev => drop.addEventListener(ev, e => { e.preventDefault(); drop.classList.add('over'); }));
['dragleave', 'drop'].forEach(ev => drop.addEventListener(ev, e => { e.preventDefault(); drop.classList.remove('over'); }));
drop.addEventListener('drop', async e => {
  const items = [...(e.dataTransfer.items || [])].map(i => i.webkitGetAsEntry && i.webkitGetAsEntry()).filter(Boolean);
  let files = [];
  if (items.length){ for (const en of items) await walkEntry(en, '', files); }
  else files = [...e.dataTransfer.files].map(f => ({file:f, path:f.name}));
  if (files.length) startImport(files); else $('#rsErr').textContent = t('no_file');
});
async function walkEntry(en, base, out){
  if (out.length > 4000) return;
  if (en.isFile){ const f = await new Promise((ok, no) => en.file(ok, no)); out.push({file:f, path: base + en.name}); }
  else if (en.isDirectory){
    const rd = en.createReader(); let batch;
    do { batch = await new Promise((ok, no) => rd.readEntries(ok, no)); for (const c of batch) await walkEntry(c, base + en.name + '/', out); } while (batch.length);
  }
}
$('#pasteGo').onclick = () => {
  const tv = $('#pasteIn').value.trim(); if (!tv) { $('#rsErr').textContent = t('paste_first'); return; }
  const tt = tv;
  startImport([], tt);
  // (moved above: paste text is read into tt)
};
async function startImport(files, text){
  $('#rsErr').textContent = '';
  const fd = new FormData();
  const chat = $('#rsChat').value.trim(); if (chat) try { localStorage.setItem('meowie_chat', chat); } catch {}
  fd.append('chat', chat); fd.append('autostart', $('#rsStart').checked ? '1' : '0'); fd.append('restore_settings', $('#rsCfg').checked ? '1' : '0');
  files.forEach(x => fd.append('files', x.file, encodeURIComponent(x.path)));
  if (text) fd.append('files', new Blob([text], {type:'text/plain'}), 'pasted.txt');
  $('#rsSetup').hidden = true; $('#rsProgress').hidden = false;
  $('#rsList').innerHTML = `<div class="hint" style="text-align:center;padding:18px">${ic('loader')} ${t('imp_upload')}</div>`;
  $('#rsSum').innerHTML = ''; $('#rsBar').style.width = '5%';
  $('#rsSum')._h = $('#rsList')._h = null;
  try {
    const j = await api('/api/import', 'POST', fd, true);
    renderImport(j); stopImportPoll();
    if (!j.done) impPoll = setInterval(async () => {
      try { const k = await api('/api/import/' + j.id); renderImport(k); if (k.done){ stopImportPoll(); refresh(); } }
      catch(e){ stopImportPoll(); toast(e.message, true); }
    }, 900); else refresh();
  } catch(e){
    $('#rsSetup').hidden = false; $('#rsProgress').hidden = true; $('#rsErr').textContent = e.message;
  }
}
const IST = {queued:['clock',''], checking:['loader',''], ok:['check',''], dup:['copy',''], error:['x','']};
function renderImport(j){
  const c = j.counts, done = c.total - c.pending;
  $('#rsBar').style.width = Math.max(5, Math.round(done / Math.max(1, c.total) * 100)) + '%';
  setH($('#rsSum'), `<span>${tf('imp_found', {n: c.total})}</span>` + (c.ok ? `<span class="s-ok">${tf('imp_ok', {n: c.ok})}</span>` : '') + (c.dup ? `<span class="s-dup">${tf('imp_dup', {n: c.dup})}</span>` : '')
    + (c.error ? `<span class="s-bad">${tf('imp_err', {n: c.error})}</span>` : '') + (c.pending ? `<span>${tf('imp_checking', {n: c.pending})}</span>` : '')
    + (j.settings_restored ? `<span class="s-ok">${t('imp_cfg')}</span>` : ''));
  setH($('#rsList'), j.items.map(i => {
    const [icn, cl] = IST[i.status] || IST.error;
    const title = i.uid ? `${esc(i.name) || t('imp_noname')}<span class="ltr" style="color:var(--mut);font-weight:400;margin-inline-start:8px">${i.uid}</span>` : (i.status === 'error' ? t('imp_invalid') : t('imp_checking_one'));
    const src = decodeURIComponent(i.source.replace(/%(?![0-9A-Fa-f]{2})/g, '%25'));
    return `<div class="irow ${i.status}"><div class="st">${ic(icn, cl)}</div><div class="mid"><div class="t">${title}</div>
      <div class="s"><span class="src" title="${esc(src)}">${esc(src)}</span><span class="fb">${esc(i.fmt)}</span></div>${i.msg ? `<div class="m">${esc(i.msg)}</div>` : ''}</div></div>`;
  }).join(''));
  $('#rsMore').hidden = !j.done;
}
$('#rsMore').onclick = () => { stopImportPoll(); $('#rsSetup').hidden = false; $('#rsProgress').hidden = true; $('#pasteIn').value = ''; };

/* ---------- page: logs ---------- */
let lastLog = 0, logLines = [], logErr = 0, logFirst = true;
const box = $('#logbox');
const hh = t => new Date(t * 1000).toLocaleTimeString('en-GB');
function setNavErr(){ for (const n of [$('#nLog'), $('#tbLog')]){ n.hidden = !logErr; n.textContent = logErr > 99 ? '99+' : logErr; } }
function addLogLine(r){
  const stick = $('#logAuto').checked;
  const d = document.createElement('div');
  const acc = r.uid ? (accs.find(a => a.uid === r.uid)?.name || r.uid) : 'system';
  const txt = `${hh(r.t)}  [${acc}]  ${r.msg}`;
  d.className = 'lv-' + r.lvl; d.textContent = txt; box.appendChild(d); logLines.push(txt);
  while (box.childElementCount > 600){ box.firstChild.remove(); logLines.shift(); }
  if (stick) box.scrollTop = box.scrollHeight;
  if (r.lvl === 'E' && page !== 'logs' && !logFirst){ logErr++; setNavErr(); }
}
let logBusy = false;
async function pollLogs(){
  if (logBusy) return;
  logBusy = true;
  try {
    const j = await api(`/api/logs?after=${lastLog}&uid=${$('#logSel').value}`);
    j.logs.forEach(r => { lastLog = Math.max(lastLog, r.id); addLogLine(r); });
    logFirst = false;
  } catch{}
  finally { logBusy = false; }
}
$('#logSel').onchange = () => { box.innerHTML = ''; logLines = []; lastLog = 0; logFirst = true; pollLogs(); };
$('#logClr').onclick = () => { box.innerHTML = ''; logLines = []; };
$('#logCopy').onclick = async () => { const k = await copyText(logLines.join('\n')); toast(k ? t('logs_copied') : t('copy_fail'), !k); };

