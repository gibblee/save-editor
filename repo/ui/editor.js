'use strict';
/* Éditeur de save GTA VI : import PS5, édition sur copie (outils validés), vérification, envoi PS5.
   Méthode de mise en forme : unslop, Damir Sokolovsky (@heydamir), CC BY 4.0. */
(() => {
  const root = document.getElementById('app');
  const S = {ps: null, data: null, dataKey: '', loading: false, tab: 'overview', char: 1, q: '', slotFilter: '', view: 'owned',
             limit: 120, busy: '', toast: '', toastT: 0, deleted: false, consoles: [], searched: false, statQ: '', openSwap: '', offline: false,
             veh: null, gq: '', pend: {}, sg: new Set(), sgEarly: false, sgLm: 4, oview: 'saved', mf: 'all', assets: null,
             wf: 'all', gf: 'all', pf: 'all', cf: 'all', cset: '', modal: '', thumbs: null, xoPack: {}, look: '', swapTo: '', masks: {}};
  const esc = v => String(v ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const fmt = n => Number(n).toLocaleString('en-US');
  const PATH = {
    pair: 'Settings → System → System Software → Data Transfer → “GarlicTransfer Pairing”',
    transfer: 'Settings → System → System Software → Data Transfer → “GTA6 Save Editor” → Start transfer',
    del: 'Settings → Saved Data and Game/App Settings → Saved Data (PS5) → Console Storage → Delete → GTA VI'};
  const STAGES = {starting:'Starting', connecting:'Connecting to the PS5', pair_reading:'Reading pairing', pair_waiting_console:'Waiting for the PS5',
    paired:'PS5 paired', need_power:'Press the power button', reading_list:'Reading the save list', downloading:'Downloading',
    decrypting:'Decrypting', ready:'Save imported', patching:'Preparing the copy', encrypting:'Re-encrypting', importing:'Queueing for upload',
    ready_to_upload:'Ready to send', preparing:'Preparing the upload', waiting_console:'Waiting for the transfer on the PS5', console_connected:'PS5 connected',
    transferring:'Transferring', uploaded:'Save sent'};
  const ERRORS = {busy:'An operation is already running', no_console:'No PS5 selected', console_not_found:'PS5 not found on the network',
    not_paired:'The PS5 is not paired', pair_failed:'Pairing failed', power_timeout:'The PS5 was not put into transfer mode in time',
    download_failed:'The download failed', bad_decrypt:'GarlicSaves returned a damaged copy three times in a row', garlic_unreachable:'GarlicSaves is unreachable',
    upload_failed:'The upload stopped. Start it again, then start the transfer on the PS5', port_in_use:'A network port is already in use', no_session:'No save imported',
    edit_failed:'The check rejected the change', no_change:'No change to prepare', nothing_to_undo:'Nothing to undo', nothing_to_redo:'Nothing to redo',
    wrong_slot:'The file does not match this slot', money_changed:'Money changed: use the Money tab', structure_changed:'The save structure changed',
    bad_json:'The copy cannot be read', nothing_to_upload:'Nothing to send', no_gta_save:'No GTA VI save on the PS5', internal:'Internal error', bad_query:'Invalid search'};
  const TABS = [
    ['console','Import',ico('console')], ['money','Money',ico('wallet')], ['wardrobe','Wardrobe',ico('shirt')], ['outfits','Outfits',ico('layers')], ['body','Hair and body',ico('scissors')],
    ['stats','Levels and stats',ico('activity')], ['ammo','Ammo',ico('crosshair')], ['position','Position',ico('pin')], ['vehicles','Vehicles',ico('car')], ['mega','Mega save',ico('star')],
    ['reports','Reports',ico('file')], ['hex','Hex',ico('hex')], ['send','Send',ico('upload')]];

  function ico(n, size = 16) {
    const p = {
      console:'<rect x="3" y="6" width="18" height="12" rx="3"/><path d="M8 12h2M9 11v2M15 11.5h.01M17 12.5h.01"/>',
      shirt:'<path d="M20.4 3.5 16 2a4 4 0 0 1-8 0L3.6 3.5a2 2 0 0 0-1.3 2.2l.6 3.5a1 1 0 0 0 1 .8H6v10a2 2 0 0 0 2 2h8a2 2 0 0 0 2-2V10h2.1a1 1 0 0 0 1-.8l.6-3.5a2 2 0 0 0-1.3-2.2z"/>',
      layers:'<path d="m12.8 2.2a2 2 0 0 0-1.7 0L2.6 6.1a1 1 0 0 0 0 1.8l8.6 3.9a2 2 0 0 0 1.7 0l8.6-3.9a1 1 0 0 0 0-1.8Z"/><path d="m22 17.6-9.2 4.2a2 2 0 0 1-1.7 0L2 17.6"/><path d="m22 12.6-9.2 4.2a2 2 0 0 1-1.7 0L2 12.6"/>',
      scissors:'<circle cx="6" cy="6" r="3"/><circle cx="6" cy="18" r="3"/><path d="M20 4 8.1 15.9M14.5 14.5 20 20M8.1 8.1 12 12"/>',
      activity:'<path d="M22 12h-4l-3 9L9 3l-3 9H2"/>',
      crosshair:'<circle cx="12" cy="12" r="9"/><path d="M22 12h-4M6 12H2M12 6V2M12 22v-4"/>',
      pin:'<path d="M20 10c0 5-5.5 10.2-7.4 11.8a1 1 0 0 1-1.2 0C9.5 20.2 4 15 4 10a8 8 0 0 1 16 0"/><circle cx="12" cy="10" r="3"/>',
      car:'<path d="M19 17h2a1 1 0 0 0 1-1v-3c0-.9-.7-1.7-1.5-1.9L16 10l-2.2-2.3A2.5 2.5 0 0 0 12 7H5a1.6 1.6 0 0 0-1.4.9l-1.4 2.9A3.7 3.7 0 0 0 2 12v4a1 1 0 0 0 1 1h2"/><circle cx="7" cy="17" r="2"/><path d="M9 17h6"/><circle cx="17" cy="17" r="2"/>',
      file:'<path d="M15 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7Z"/><path d="M14 2v5h5M16 13H8M16 17H8M10 9H8"/>',
      hex:'<path d="M4 7l4-4h8l4 4v10l-4 4H8l-4-4Z"/><path d="M9 10h6M9 14h6"/>',
      upload:'<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4M17 8l-5-5-5 5M12 3v12"/>',
      star:'<path d="M12 2l3.1 6.3 6.9 1-5 4.9 1.2 6.8L12 17.8 5.8 21l1.2-6.8-5-4.9 6.9-1z"/>',
      home:'<path d="M3 10.5 12 3l9 7.5V20a1 1 0 0 1-1 1h-5v-6h-6v6H4a1 1 0 0 1-1-1z"/>',
      history:'<path d="M3 12a9 9 0 1 0 3-6.7L3 8"/><path d="M3 3v5h5M12 7v5l3 2"/>',
      users:'<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M22 21v-2a4 4 0 0 0-3-3.9M16 3.1a4 4 0 0 1 0 7.8"/>',
      zap:'<path d="M13 2 3 14h9l-1 8 10-12h-9z"/>',
      code:'<path d="m16 18 6-6-6-6M8 6l-6 6 6 6"/>',
      building:'<rect x="4" y="2" width="16" height="20" rx="2"/><path d="M9 22v-4h6v4M8 6h.01M12 6h.01M16 6h.01M8 10h.01M12 10h.01M16 10h.01M8 14h.01M12 14h.01M16 14h.01"/>',
      flag:'<path d="M4 22V4a1 1 0 0 1 .4-.8A6 6 0 0 1 8 2c3 0 5 2 8 2a6 6 0 0 0 3.6-1.2 1 1 0 0 1 1.4.9v9.5a1 1 0 0 1-.4.8A6 6 0 0 1 16 15c-3 0-5-2-8-2a6 6 0 0 0-4 1.3"/>',
      gem:'<path d="M6 3h12l4 6-10 13L2 9Z"/><path d="M11 3 8 9l4 13 4-13-3-6M2 9h20"/>',
      trophy:'<path d="M6 9H4.5a2.5 2.5 0 0 1 0-5H6M18 9h1.5a2.5 2.5 0 0 0 0-5H18M4 22h16M10 14.7V17c0 .6-.5 1-1 1.2C7.8 18.8 7 20.2 7 22M14 14.7V17c0 .6.5 1 1 1.2 1.2.5 2 1.9 2 3.8M18 2H6v7a6 6 0 0 0 12 0z"/>',
      globe:'<circle cx="12" cy="12" r="10"/><path d="M12 2a14.5 14.5 0 0 0 0 20 14.5 14.5 0 0 0 0-20M2 12h20"/>',
      shield:'<path d="M20 13c0 5-3.5 7.5-7.7 9a1 1 0 0 1-.7 0C7.5 20.5 4 18 4 13V6a1 1 0 0 1 1-1c2 0 4.5-1.2 6.2-2.7a1.2 1.2 0 0 1 1.5 0C14.5 3.8 17 5 19 5a1 1 0 0 1 1 1z"/><path d="m9 12 2 2 4-4"/>',
      undo:'<path d="M9 14 4 9l5-5"/><path d="M4 9h10.5a5.5 5.5 0 0 1 0 11H11"/>',
      redo:'<path d="m15 14 5-5-5-5"/><path d="M20 9H9.5a5.5 5.5 0 0 0 0 11H13"/>',
      search:'<circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/>',
      info:'<circle cx="12" cy="12" r="10"/><path d="M12 16v-4M12 8h.01"/>',
      rotate:'<path d="M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/><path d="M3 3v5h5"/>',
      folder:'<path d="M20 20a2 2 0 0 0 2-2V8a2 2 0 0 0-2-2h-7.9a2 2 0 0 1-1.7-.9l-.8-1.2A2 2 0 0 0 7.9 3H4a2 2 0 0 0-2 2v13a2 2 0 0 0 2 2Z"/>',
      save:'<path d="M15.2 3a2 2 0 0 1 1.4.6l3.8 3.8a2 2 0 0 1 .6 1.4V19a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2z"/><path d="M17 21v-7a1 1 0 0 0-1-1H8a1 1 0 0 0-1 1v7M7 3v4a1 1 0 0 0 1 1h7"/>',
      box:'<path d="M21 8a2 2 0 0 0-1-1.7l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.7l7 4a2 2 0 0 0 2 0l7-4a2 2 0 0 0 1-1.7Z"/><path d="m3.3 7 8.7 5 8.7-5M12 22V12"/>',
      heart:'<path d="M19 14c1.5-1.5 3-3.2 3-5.5A5.5 5.5 0 0 0 16.5 3c-1.8 0-3 .5-4.5 2-1.5-1.5-2.7-2-4.5-2A5.5 5.5 0 0 0 2 8.5c0 2.3 1.5 4 3 5.5l7 7Z"/>',
      chev:'<path d="m9 18 6-6-6-6"/>',
      copy:'<rect x="8" y="8" width="14" height="14" rx="2"/><path d="M4 16a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2"/>',
      move:'<path d="M5 9l-3 3 3 3M9 5l3-3 3 3M15 19l-3 3-3-3M19 9l3 3-3 3M2 12h20M12 2v20"/>',
      trash:'<path d="M3 6h18M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6M8 6V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/>',
      palette:'<circle cx="13.5" cy="6.5" r="1"/><circle cx="17.5" cy="10.5" r="1"/><circle cx="8.5" cy="7.5" r="1"/><circle cx="6.5" cy="12.5" r="1"/><path d="M12 2a10 10 0 0 0 0 20c.9 0 1.7-.8 1.7-1.7 0-.4-.2-.8-.4-1.1-.3-.3-.4-.7-.4-1.1a1.6 1.6 0 0 1 1.6-1.7h2A5.6 5.6 0 0 0 22 11c0-5-4.5-9-10-9"/>',
      wrench:'<path d="M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.8-3.8a6 6 0 0 1-7.9 7.9l-6.9 6.9a2.1 2.1 0 0 1-3-3l6.9-6.9a6 6 0 0 1 7.9-7.9z"/>',
      wallet:'<path d="M19 7V4a1 1 0 0 0-1-1H5a2 2 0 0 0 0 4h15a1 1 0 0 1 1 1v4h-3a2 2 0 0 0 0 4h3a1 1 0 0 0 1-1v-2a1 1 0 0 0-1-1"/><path d="M3 5v14a2 2 0 0 0 2 2h15a1 1 0 0 0 1-1v-4"/>'}[n];
    return `<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${p}</svg>`;
  }
  const hang = h => `<span class="hang" title="Item code">${esc(h)}</span>`;
  const running = () => S.ps?.job?.status === 'running';
  const locked = () => !!S.busy || running() || S.offline || !!(S.ps?.preview && !S.ps?.hasSession);
  const slots = () => S.ps?.slots || [];
  const curSlot = () => slots().find(s => s.file === S.slot) || null;
  const chars = () => S.data?.chars || [];
  const ch = () => chars()[S.char] || chars()[0];
  const btn = (label, action, cls = '', extra = '', disabled = false) =>
    `<button type="button" class="vbtn ${cls.replace('small', 'sm')}" data-a="${action}" ${extra} ${disabled || locked() ? 'disabled' : ''}>${esc(label)}</button>`;

  // ---------- transport ----------
  async function post(path, body = {}) {
    const r = await fetch('/api/' + path, {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(body), signal:AbortSignal.timeout(660000)});
    let j = {}; try { j = await r.json(); } catch { /* corps vide */ }
    if (!r.ok) throw {code:j.error || 'internal', detail:j.detail || ('HTTP ' + r.status)};
    return j;
  }
  async function readState() {
    try {
      const r = await fetch('/api/state', {cache:'no-store', signal:AbortSignal.timeout(5000)});
      const next = await r.json();
      const changed = JSON.stringify(next) !== JSON.stringify(S.ps);
      S.ps = next; S.offline = false;
      if (S.ps.preview && !S.ps.hasSession) { S.slot = 'preview'; if (!running()) void loadData(); }   // 03/12 : apercu en lecture seule
      else {
        if (!S.slot || S.slot === 'preview' || !slots().some(s => s.file === S.slot)) S.slot = pickLatest();
        if (S.ps.hasSession && S.slot && !running()) void loadData();
      }
      if (S.ps.assets && S.assets === null) { S.assets = []; fetch('/api/assets', {cache:'no-store'}).then(r => r.json()).then(j => { S.assets = j.files || []; render(); }).catch(() => {}); }
      if (S.thumbs === null && S.data) { S.thumbs = {}; fetch('/api/thumbs').then(r => r.ok ? r.json() : null).then(j => { if (j) { S.thumbs = {lucia:new Set(j.lucia), jason:new Set(j.jason)}; render(); } }).catch(() => {}); }   // 12/12 : vignettes des vetements
      if (changed) render();
    } catch { if (!S.offline) { S.offline = true; render(); } }
  }
  function pickLatest() {
    const list = slots().filter(s => s.file !== 'sdimg_sce_sdmemory');
    return (list.find(s => /SARC0014$/.test(s.file)) || list[list.length - 1] || {}).file || '';
  }
  async function loadData(force = false) {
    const key = [S.ps?.job?.id, S.slot, S.ps?.readyToUpload].join('|');
    if (S.loading || (!force && key === S.dataKey)) return;
    S.loading = true; render();
    try {
      const r = await fetch('/api/editor/data?slot=' + encodeURIComponent(S.slot), {cache:'no-store'});
      const j = await r.json();
      if (!r.ok) throw {code:j.error, detail:j.detail};
      S.data = j; S.dataKey = key;
    } catch (e) { toast(ERRORS[e.code] || 'Cannot read the save', e.detail); }
    finally { S.loading = false; render(); }
  }
  function toast(msg, detail = '') { S.toast = msg + (detail ? ' · ' + detail : ''); clearTimeout(S.toastT); S.toastT = setTimeout(() => { S.toast = ''; render(); }, 6000); render(); }

  async function apply(op, args, label) {
    if (locked()) return;
    S.busy = label || 'Applying change'; render();
    try {
      const r = await post('editor/apply', {slot:S.slot, op, args});
      toast(r.label + ' · checked on the copy');
      await loadData(true);
    } catch (e) { toast(ERRORS[e.code] || 'Rejected', e.detail); }
    finally { S.busy = ''; render(); }
  }
  async function act(action, body = {}) {
    if (locked() && action !== 'cancel') return;
    S.busy = 'Sending command'; render();
    try {
      const r = await post(action, body);
      if (action === 'discover') { S.consoles = r.consoles || []; S.searched = true; }
      await readState();
    } catch (e) { toast(ERRORS[e.code] || 'Failed', e.detail); }
    finally { S.busy = ''; render(); }
  }

  // ---------- cadre (03/12 : mise en page reprise du « Vice Save Editor » d'OpenVI-CE, a l'identique, sur notre moteur) ----------
  const PAGES = [
    ['Profile', [['overview','Overview','home','t-blue'], ['changes','Changes','history','t-slate']]],
    ['Characters', [['people','Lucia and Jason','users','t-pink'], ['stats','Stats and skills','activity','t-indigo'], ['abilities','Abilities','zap','t-orange'], ['cheats','Cheats','code','t-green']]],
    ['Inventory', [['money','Money','wallet','t-emerald'], ['weapons','Weapons','crosshair','t-red'], ['garage','Garage','car','t-blue'], ['properties','Properties','building','t-yellow'], ['outfits','Outfits','shirt','t-rose']]],
    ['Progress', [['missions','Missions','flag','t-indigo'], ['collectibles','Collectibles','gem','t-teal'], ['trophies','Trophies','trophy','t-yellow']]],
    ['World', [['world','World and time','globe','t-teal']]],
    ['Everything', [['sg','Save Garage','wrench','t-pink']]],     // 12/12 : toute l'interface de Save Garage (sgframe.js)
    ['PS5', [['console','Import from PS5','console','t-gray'], ['mega','Mega save','star','t-pink'], ['send','Send to PS5','upload','t-green'], ['hex','Hex','hex','t-gray']]]];
  const ALIAS = {wardrobe:'outfits', body:'people', position:'world', ammo:'weapons', vehicles:'garage', reports:'missions'};
  const pageOf = id => { for (const [, items] of PAGES) { const p = items.find(x => x[0] === id); if (p) return p; } return null; };
  const ibox = (icon, tint) => `<span class="ib ${tint}">${ico(icon)}</span>`;
  const preview = () => !!(S.ps?.preview && !S.ps?.hasSession);
  const hasSave = () => !!(S.ps?.hasSession || preview());
  const ava = c => { const nm = (c?.name || '').toLowerCase(), img = nm && assetFind('avatar_' + nm);   // portrait Vice si present dans le dossier du joueur
    return `<span class="ava ${esc(nm)}"${img ? ` style="background-image:url('${img}')"` : ''}>${img ? '' : esc((c?.name || '?')[0])}</span>`; };
  const pips = (v, max = 10) => `<div class="pips">${Array.from({length:max}, (_, i) => `<i class="${i < v ? 'on' : ''}"></i>`).join('')}</div>`;
  const plate = (txt, sm) => `<span class="plate${sm ? ' sm' : ''}" title="Plate"><span class="st">LEONIDA</span><span class="no">${esc(String(txt || '').trimEnd() || '········')}</span></span>`;

  function assetFind(name, exts = /\.(png|jpe?g|webp)$/i) {   // images et modeles lus dans le dossier du joueur, jamais fournis avec l'app
    if (!S.assets || !name) return null;
    const n = String(name).toLowerCase();
    const f = S.assets.find(p => { const b = p.split('/').pop().toLowerCase(); return exts.test(b) && (b.replace(exts, '') === n || b.startsWith(n + '.') || b.startsWith(n + '_')); });
    return f ? '/asset/' + f.split('/').map(encodeURIComponent).join('/') : null;
  }

  function pageCount(id) {
    const d = S.data; if (!d) return '';
    const r = d.reports || {}, m = r.missions;
    switch (id) {
      case 'changes': return d.edits?.length || '';
      case 'cheats': return r.cheats?.[1] ?? '';
      case 'weapons': return guns(ch()).length || '';
      case 'garage': return d.vehicles?.length || '';
      case 'outfits': return ch()?.outfits?.filter(o => o.saved).length || '';
      case 'missions': return m ? m.total : '';
      case 'collectibles': return (r.collectibles || []).reduce((a, c) => a + c[2], 0) || '';
      case 'trophies': return (r.challenges || []).reduce((a, c) => a + c.total, 0) || '';
    }
    return '';
  }

  function side() {
    const nav = PAGES.map(([group, items]) => `<div class="vgroup">${esc(group)}</div>` + items.map(([id, label, icon, tint]) => {
      const off = (!['console', 'overview'].includes(id) && !hasSave()) || (preview() && ['hex', 'send'].includes(id));
      const n = pageCount(id), cur = S.tab === id || ALIAS[S.tab] === id;
      return `<button type="button" class="vnav" data-tab="${id}" ${cur ? 'aria-current="page"' : ''} ${off ? 'disabled' : ''}>${ibox(icon, tint)}<span>${esc(label)}</span>${n !== '' ? `<span class="cnt">${esc(fmt(n))}</span>` : ''}</button>`;
    }).join('')).join('');
    return `<aside class="vside"><div class="vbrand"><svg class="mk" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 4l8 16 8-16"/><path d="M8 4h8"/></svg><span>Save Editor</span></div>${nav}
      <div class="vgroup" style="margin-top:12px">${esc(S.ps?.console?.name || 'No PS5')} · <span class="mono">${esc(S.ps?.console?.host || '—')}</span></div>
      <button type="button" class="vnav" data-a="quit">${ibox('console', 't-gray')}<span>Quit the editor</span></button></aside>`;
  }

  function searchResults() {
    const q = S.gq.trim().toLowerCase(); if (q.length < 2) return '';
    const hits = [];
    for (const [, items] of PAGES) for (const p of items) if (p[1].toLowerCase().includes(q)) hits.push([p[1], 'Section', `data-a="goto" data-page="${p[0]}"`]);
    (S.data?.vehicles || []).forEach((v, i) => { if ((v.title + ' ' + (v.model || '')).toLowerCase().includes(q)) hits.push([v.title, 'Garage', `data-a="veh" data-i="${i}"`]); });
    chars().forEach((c, ci) => { for (const it of c.wardrobe) if (hits.length < 30 && (it.title + ' ' + it.name).toLowerCase().includes(q)) hits.push([it.title, c.name + ' · wardrobe', `data-a="goto" data-page="outfits" data-oview="owned" data-ci="${ci}" data-q="${esc(it.title)}"`]); });
    for (const r of (S.data?.stats || [])) { if (hits.length >= 40) break; if (r[0].toLowerCase().includes(q)) hits.push([r[0], 'Stat · ' + r[2], `data-a="goto" data-page="stats" data-sq="${esc(r[0])}"`]); }
    return `<div class="sres" role="listbox">${hits.length ? hits.slice(0, 14).map(([t, k, attr]) => `<button type="button" class="sri" ${attr}><span>${esc(t)}</span><span class="k">${esc(k)}</span></button>`).join('') : '<div class="sri none">Nothing found</div>'}</div>`;
  }

  function topbar() {
    const cs = chars(), edits = S.data?.edits?.length || 0;
    const seg = cs.length ? `<span class="lbl">Character</span><div class="vchar" role="group" aria-label="Character">${cs.map((c, i) => `<button type="button" data-char="${i}" aria-pressed="${i === S.char}">${ava(c)}${esc(c.name)}</button>`).join('')}</div>` : '';
    const pill = preview() ? '<span class="pill info">Preview · read only</span>' : !S.ps?.hasSession ? '<span class="pill">No save open</span>'
      : S.ps.readyToUpload ? '<span class="pill good">Ready to send</span>' : edits ? `<span class="pill pink">${edits} edit${edits > 1 ? 's' : ''}</span>` : '<span class="pill good">No edits</span>';
    return `<header class="vtop">${seg}
      <div class="vsearch">${ico('search')}<input id="gq" placeholder="Search everything" value="${esc(S.gq)}" autocomplete="off" aria-label="Search everything"><span class="kbd">Ctrl+K</span>${searchResults()}</div>
      ${S.ps?.previewAvailable ? `<button type="button" class="vbtn ${preview() ? 'primary' : ''}" data-a="previewtog" title="${preview() ? 'Leave the preview' : 'Try the editor on a sample save, read only'}">${ico(preview() ? 'rotate' : 'star')}${preview() ? 'Exit preview' : 'Preview'}</button>` : ''}
      <button type="button" class="vicon" data-a="undo" title="Undo (Ctrl+Z)" ${!edits || locked() ? 'disabled' : ''}>${ico('undo')}</button>
      <button type="button" class="vicon" data-a="redo" title="Redo (Ctrl+Y)${S.data?.redo?.length ? ': ' + esc(S.data.redo[S.data.redo.length - 1]) : ''}" ${!S.data?.redo?.length || locked() ? 'disabled' : ''}>${ico('redo')}</button>
      ${pill}
      <button type="button" class="vbtn" data-tab="console">${ico('folder')}Open save…</button>
      <button type="button" class="vbtn primary" data-tab="send" ${!S.ps?.hasSession ? 'disabled' : ''}>${ico('save')}Save</button></header>`;
  }

  function banner() {
    const i = `<span class="i">${ico('info')}</span>`;
    if (preview()) return `<div class="vbanner">${i}<span><b>Preview of a save kept on the PC.</b> Read only: open your save from the PS5 to edit it.</span><div class="right"><button type="button" class="vbtn sm" data-tab="console">Open save…</button></div></div>`;
    if (!S.ps?.hasSession) return `<div class="vbanner">${i}<span><b>No save open.</b> Import your save from the PS5 to start. The original stays on the PC.</span></div>`;
    const s = curSlot();
    return `<div class="vbanner">${i}<span><b>Editing a copy of “${esc(s?.subtitle || S.slot)}”.</b> Each change is checked, and nothing reaches the PS5 until you send it. Test on your console first.</span>
      <div class="right"><label class="sr" for="slot">Slot</label><select class="vinput" id="slot" ${locked() ? 'disabled' : ''}>${slots().map(x => `<option value="${esc(x.file)}" ${x.file === S.slot ? 'selected' : ''}>${esc(x.subtitle || x.file)}</option>`).join('')}</select>
      <button type="button" class="vicon" data-a="reset" title="Clear all changes on this copy" ${!(S.data?.edits?.length) || locked() ? 'disabled' : ''}>${ico('rotate')}</button></div></div>`;
  }

  function bottombar() {
    const n = S.data?.edits?.length || 0;
    const msg = preview() ? 'Preview: nothing can change here' : !S.ps?.hasSession ? 'No save open' : n ? `${n} change${n > 1 ? 's' : ''} on the copy, each one checked` : 'No edits. The original is backed up on the PC';
    return `<footer class="vbottom"><span class="shield">${ico('shield')}</span><span>${esc(msg)}</span><span class="pill">Ctrl+Z · Ctrl+Y</span>
      <div class="right"><button type="button" class="link" data-a="restorepts" ${!S.data?.edits?.length || locked() ? 'disabled' : ''}>${ico('history')}Restore points…</button>
      <button type="button" class="vbtn" data-tab="changes" ${!hasSave() ? 'disabled' : ''}>Review changes${n ? ` <span class="pill pink">${n}</span>` : ''}</button></div></footer>`;
  }

  function hero(kicker, title, sub, tools = '') { return head(title, sub, tools); }
  function head(title, sub, tools = '') {
    const p = pageOf(ALIAS[S.tab] || S.tab);
    return `<header class="ph">${p ? ibox(p[2], p[3]) : ''}<div><h1>${esc(title)}</h1>${sub ? `<p>${esc(sub)}</p>` : ''}</div>${tools ? `<div class="tools">${tools}</div>` : ''}</header>`;
  }
  function charSeg() { return ''; }   // le choix du personnage est dans la barre du haut

  // ---------- vues ----------
  function jobPanel() {
    const j = S.ps?.job;
    if (!j) return '';
    if (j.status === 'running') {
      const p = j.progress, pct = p && p.total ? Math.round(p.files / p.total * 100) : null;
      return `<div class="panel fade"><div class="job"><span class="spinner"></span><div><strong>${esc(STAGES[j.stage] || 'Running')}</strong>
        ${p ? `<div class="sub num">${p.files}${p.total ? ' / ' + p.total : ''} files</div>` : ''}</div>
        ${['console_connected','transferring'].includes(j.stage) ? '' : `<span style="margin-left:auto">${btn('Cancel','cancel','ghost small','',false)}</span>`}</div>
        ${pct !== null ? `<div class="progress"><i style="transform:scaleX(${pct / 100})"></i></div>` : ''}
        ${j.kind === 'pair' ? `<p class="route">On the PS5: ${esc(PATH.pair)}</p>` : ''}
        ${j.kind === 'upload' && ['preparing','waiting_console'].includes(j.stage) ? `<p class="route">On the PS5: ${esc(PATH.transfer)}</p>` : ''}</div>`;
    }
    if (j.status === 'error') return `<div class="alert"><span>${esc(ERRORS[j.error?.code] || ERRORS.internal)}${j.error?.detail ? ` <span class="mono muted">${esc(j.error.detail)}</span>` : ''}</span></div>`;
    return '';
  }
  function power() {
    const j = S.ps?.job;
    if (!(running() && j.needPower)) return '';
    return `<div class="power" role="dialog" aria-modal="true" aria-labelledby="pw"><div class="power-card"><h2 id="pw">Press the PS5 power button once</h2>
      <p class="sub">Release at the first beep. Not the PS button on the controller. The console enters transfer mode and restarts once after the download.</p>
      <div style="margin-top:24px">${btn('Cancel','cancel','ghost')}</div></div></div>`;
  }

  function viewConsole() {
    const ps = S.ps || {};
    let body = '';
    if (ps.network && ps.network.ok !== true) body += `<div class="alert info"><span>GarlicSaves has not been reached yet</span>${btn('Check','network','small')}</div>`;
    if (!ps.console) {
      body += `<div class="panel"><div class="panel-head"><h2>Find your PS5</h2>${btn(S.searched ? 'Search again' : 'Search', 'discover', 'primary')}</div>
        ${S.consoles.length ? `<div class="rows">${S.consoles.map((c, i) => `<div class="row"><span>${esc(c.name)} <span class="muted mono">${esc(c.host)}</span></span><span></span>${btn('Choose','console','small',`data-i="${i}"`)}</div>`).join('')}</div>` : `<p class="sub">${S.searched ? 'No PS5 found. Turn it on on the same network, or enter its address' : 'The PS5 must be on, on the same network'}</p>`}
        <form id="ip" class="toolbar" style="margin-top:16px"><label class="sr" for="ipv">IP address</label><input class="input mono" id="ipv" placeholder="192.168.1.29" inputmode="decimal" autocomplete="off"><button class="btn" type="submit" ${locked() ? 'disabled' : ''}>Use this address</button></form></div>`;
    } else if (!ps.paired) {
      body += `<div class="panel"><div class="panel-head"><h2>Pair the PS5</h2>${btn('Pair','pair','primary')}</div><ol class="steps"><li><span>Start pairing here<span class="route">Once per console</span></span></li><li><span>On the PS5<span class="route">${esc(PATH.pair)}</span></span></li></ol></div>`;
    } else {
      const done = ps.job?.stage === 'uploaded' && ps.job.status === 'done';
      body += `<div class="grid-2"><div class="panel"><div class="panel-head"><h2>Import the save from the PS5</h2>${btn(ps.hasSession ? 'Import again' : 'Import', 'download', ps.hasSession ? '' : 'primary')}</div>
        <ol class="steps"><li><span>Quit GTA VI, after saving in game if needed</span></li><li><span>Click Import, then press the PS5 power button once when the editor asks<span class="route">The console restarts once after the download</span></span></li><li><span>The save is decrypted and the original is kept on the PC</span></li></ol>
        ${done ? `<p class="note" style="margin-top:16px">Save sent. Load it in game with “Load”, not “Continue”. Before new changes, import again if you have played since</p>` : ''}</div>
        <div class="panel"><h2>Imported save</h2>${ps.hasSession ? `<div class="rows" style="margin-top:12px">${slots().map(s => `<div class="row"><span class="row-title">${esc(s.subtitle || s.file)}</span><span class="muted mono">${esc(s.file.replace('sdimg_SAVEDATA','').replace('sdimg_',''))}</span><span>${s.modified ? '<span class="worn">modified</span>' : ''}</span></div>`).join('')}</div>
          <div class="toolbar" style="margin-top:16px">${btn('Restore the original','restore','ghost small')}</div>` : '<p class="sub" style="margin-top:8px">No save imported yet</p>'}</div></div>`;
    }
    return hero('Console · PS5 ' + (ps.console?.host || ''), 'Your save, from Leonida to the PC and back', 'Import from the PS5, edit a copy, send it back') + jobPanel() + body;
  }

  function filteredWardrobe(list) {
    const q = S.q.trim().toLowerCase();
    return list.filter(i => (!S.slotFilter || S.view !== 'owned' || i.slotName === S.slotFilter) && (!q || (i.title + ' ' + i.name + ' ' + i.hex).toLowerCase().includes(q)));
  }
  // 12/12 : vignette d'un vetement (hash), icone si Save Garage n'en a pas ; tenue en 3D + liste des pieces
  const whoOf = c => c.id.replace('char', '');
  const thumb = (who, hex, cls = '') => { const h = String(hex).replace('0x', '');
    return `<span class="th-g ${cls}">${S.thumbs?.[who]?.has?.(h) ? `<img src="/sg3d/thumbs/${who}/${h}.webp" alt="" width="256" height="256" loading="lazy" decoding="async">` : ico('shirt')}</span>`; };
  const look3d = (who, hexes) => `<div data-look3d data-who="${who}" data-ids="${esc(hexes.map(h => String(h).replace('0x', '')).join(','))}"></div>`;
  function packPreview(who, pk) {
    const o = pk.find(x => x.slot === S.xoPack[who]) || pk[0]; if (!o) return '';
    return `<div class="lk">${look3d(who, o.items.map(i => i.hex))}<div class="lk-pieces" aria-label="Pieces of ${esc(o.title)}">${o.items.map(i => `<div class="lk-p">${thumb(who, i.hex)}<div><b>${esc(i.title)}</b><small>${esc(i.name || i.hex)}</small></div></div>`).join('')}</div></div>`;
  }
  const packOptions = (who, pk) => [[undefined, 'Xeno pack'], ['costume', 'Costumes and masks (not tested on PS5)'], ['look', 'Masked and tryhard looks']].map(([g, t]) => { const l = pk.filter(o => o.sg === g);
    return l.length ? `<optgroup label="${t}">${l.map(o => `<option value="${esc(o.slot)}" ${o.slot === S.xoPack[who] ? 'selected' : ''}>${esc(o.title)} · ${o.n} pieces${o.naked ? ' · naked' : ''}</option>`).join('')}</optgroup>` : ''; }).join('');
  const fillBtn = (who, tg) => { const n = tg.filter(t => t.empty).length;
    return `<div class="row"><span class="row-title">Fill every free slot<div class="row-sub" style="white-space:normal">${n ? n + ' free: one costume in each, your own outfits stay' : 'No free slot: every outfit is kept'}</div></span><span></span>${btn('Fill with costumes','sgfill','small',`data-who="${who}"`, !n)}</div>
      <div class="row"><span class="row-title">Special masks<div class="row-sub" style="white-space:normal">The game takes masks off saved outfits. Pick up to 3 for the equipment wheel and wear them over any outfit</div></span><span></span><button type="button" class="btn small" data-a="goto" data-page="outfits" data-oview="masks">Choose masks</button></div>`; };
  // 12/12 : possedes + jamais possedes du catalogue du jeu = total de vetements qui existent pour ce perso
  const clothesTotal = c => c.wardrobe.length + (c.gameCatalog || []).filter(i => i.state === 'new').length;
  const clothesOf = c => `${fmt(c.wardrobe.length)} of ${fmt(clothesTotal(c))} clothes`;
  function viewWardrobe() {
    const c = ch(); if (!c) return loadingView();
    const slotsList = [...new Map(c.wardrobe.map(i => [i.slotName, i.slotTitle]))].filter(([k]) => k).sort((a, b) => a[1].localeCompare(b[1]));
    const tools = charSeg();
    const filters = `<div class="toolbar" style="margin-bottom:16px"><label class="sr" for="q">Search</label><input class="input" id="q" placeholder="Search" value="${esc(S.q)}" style="width:240px">
      ${S.view === 'owned' ? `<label class="sr" for="sf">Slot</label><select class="select" id="sf"><option value="">All slots</option>${slotsList.map(([k, t]) => `<option value="${esc(k)}" ${k === S.slotFilter ? 'selected' : ''}>${esc(t)}</option>`).join('')}</select>` : ''}</div>`;
    if (S.view === 'game') {   // 02/12 : catalogue du jeu (export OpenVI-CE) : caches (drapeau 0) et jamais possedes
      const all = c.gameCatalog || [], list = filteredWardrobe(all), hidden = all.filter(i => i.state === 'hidden').length;
      const who = c.id.replace('char', '');
      return head(c.name + '’s wardrobe', 'Every ' + c.name + ' item the game has that you can’t see yet. Hidden: in your wardrobe but locked. New: never owned', tools + btn('Unlock all hidden (' + hidden + ')','unlock_all','small primary',`data-who="${who}"`, !hidden)) + filters +
        `<div class="panel">${list.length ? `<div class="rows">${list.slice(0, S.limit).map(i => `<div class="row has-th">${thumb(who, i.hex)}<span class="row-title">${esc(i.title)}<div class="row-sub mono">${esc(i.name)}</div></span><span class="${i.state === 'hidden' ? 'worn' : 'tag'}">${i.state}</span>${btn(i.state === 'hidden' ? 'Unlock' : 'Add','give','small',`data-who="${who}" data-item="${i.hex}" data-title="${esc(i.title)}"`)}</div>`).join('')}</div>${more(list)}` : '<p class="empty">Nothing missing: ' + esc(c.name) + ' has every item of the game</p>'}</div>`;
    }
    if (S.view === 'add') {
      const list = filteredWardrobe(c.addable);
      return head(c.name + '’s wardrobe', 'Clothes ' + c.name + ' had in one of your saves and no longer has in this one. Validated in game on 28/11', tools) + filters +
        `<div class="panel">${list.length ? `<div class="rows">${list.slice(0, S.limit).map(i => `<div class="row has-th">${thumb(whoOf(c), i.hex)}<span class="row-title">${esc(i.title)}<div class="row-sub mono">${esc(i.name || 'unknown name')}</div></span>${hang(i.hex)}${btn('Restore','add','small',`data-item="${i.id}" data-title="${esc(i.title)}"`)}</div>`).join('')}</div>${more(list)}` : '<p class="empty">Nothing to restore: everything ' + esc(c.name) + ' had is still there</p>'}</div>`;
    }
    const list = filteredWardrobe(c.wardrobe);
    return head(c.name + '’s wardrobe', clothesOf(c) + ' owned in this save, ' + c.wardrobe.filter(i => i.worn).length + ' worn right now', tools) + filters +
      `<div class="cards">${list.slice(0, S.limit).map(i => `<div class="item">${thumb(whoOf(c), i.hex, 'lg')}<span class="item-title" title="${esc(i.name)}">${esc(i.title)}</span><span class="row-sub">${esc(i.slotTitle)}</span><div class="item-foot">${hang(i.hex)}${i.worn ? '<span class="worn">worn</span>' : ''}</div></div>`).join('')}</div>${more(list)}`;
  }
  const more = list => list.length > S.limit ? `<div class="more">${btn('Show ' + Math.min(120, list.length - S.limit) + ' more', 'more', 'ghost')}</div>` : '';

  function viewOutfits() {
    const c = ch(); if (!c) return loadingView();
    const bySlot = {};
    for (const i of c.wardrobe) (bySlot[i.slotName] ||= []).push(i);
    const shown = S.outAll ? c.outfits : c.outfits.filter(o => o.saved);
    const panels = shown.map(o => `<div class="panel"><div class="panel-head"><h2>${o.name ? esc(o.name) + ' ' : (o.saved ? 'Outfit ' + ((o.num ?? 0) + 1) + ' ' : 'Old version ')}${S.outAll ? hang(o.key.replace('0x','')) : ''}</h2><span class="toolbar"><span class="muted num">${o.parts.length} pieces</span><button type="button" class="vbtn sm" data-a="look" data-k="${o.key}" aria-pressed="${S.look === o.key}">${S.look === o.key ? 'Hide 3D' : 'View in 3D'}</button></span></div>${S.look === o.key ? `<div style="margin-bottom:12px">${look3d(whoOf(c), o.parts.map(p => S.openSwap === o.key + ':' + p.hex && S.swapTo ? S.swapTo : p.hex))}</div>` : ''}<div class="rows">${o.parts.map(p => {
      const id = o.key + ':' + p.hex, alts = p.owned && p.slotName ? (bySlot[p.slotName] || []).filter(x => x.hex !== p.hex) : [];
      const open = S.openSwap === id;
      return `<div class="row has-th">${thumb(whoOf(c), p.hex)}<span class="row-title">${esc(p.title)}<div class="row-sub">${esc(p.slotTitle)}</div></span>${S.outAll ? hang(p.hex) : "<span></span>"}<span class="toolbar">
        ${open ? `${btn('Apply','swap','small primary',`data-outfit="${o.key}" data-from="${p.hex}"`, !S.swapTo)}${btn('Close','close','small ghost')}`
          : `${btn('Replace','open','small',`data-id="${esc(id)}"`, !alts.length)}${btn('Remove','strip','small ghost',`data-outfit="${o.key}" data-from="${p.hex}"`, o.parts.length < 2)}`}</span></div>${open ? `<div class="swg" role="group" aria-label="Replace ${esc(p.title)}">${alts.map(a => `<button type="button" data-a="swpick" data-k="${a.hex}" aria-pressed="${S.swapTo === a.hex}" title="${esc(a.name || a.hex)}">${thumb(whoOf(c), a.hex)}${esc(a.title)}</button>`).join('')}</div>` : ''}`;
    }).join('')}
      ${S.outAll ? `<div class="row"><span class="row-title">Inject a code<div class="row-sub">Hex or internal name, comma separated. Item outside the wardrobe: experimental</div></span>
        <input class="input mono" id="inj-${o.key}" placeholder="696f8cd4, garment_s01_…" aria-label="Codes to inject" style="width:240px">
        <span class="toolbar">${btn('Inject','inject','small',`data-outfit="${o.key}"`)}</span></div>` : ''}</div></div>`).join('');
    const all = S.data.position?.known || [], same = all.filter(k => String(S.slot).includes(k.slot)), backs = [...(same.length ? same : all)].sort((a, b) => b.group.localeCompare(a.group));   // t4_… (la plus récente) en premier
    const restore = `<div class="panel" style="margin-bottom:16px"><div class="panel-head"><h2>Restore my outfits</h2><span class="muted">from a save kept on the PC</span></div>
      <p class="sub" style="margin:8px 0 12px">Every outfit that exists in the backup gets its original pieces back. Outfits created since are left alone</p>
      <div class="toolbar"><select class="select" id="rs-from">${backs.map(k => `<option value="${esc(k.from)}">${esc(k.group)} · ${esc(k.slot)}</option>`).join('')}</select>
      ${btn('Restore ' + esc(c.name) + '’s outfits','restore_outfits','small','', !backs.length)}</div></div>`;
    return head(c.name + '’s outfits', 'Your saved outfits. Replace a piece with one you own, or remove it', charSeg() + `<label class="check" style="margin-left:8px"><input type="checkbox" id="outall" ${S.outAll ? 'checked' : ''}><span class="sub">Show advanced</span></label>`) +
      (S.outAll ? restore + `<p class="note" style="margin-bottom:16px">Advanced: old outfit versions the game no longer shows, codes and code injection. Identical outfits are edited together</p>` : '') + (panels || '<p class="empty">No saved outfit</p>');
  }

  function viewBody(noHead = false) {
    const c = ch(); if (!c) return loadingView();
    const kits = c.bodyKits.map(k => `<div class="panel"><div class="panel-head"><h2>Body kit ${hang(k.key.replace('0x',''))}</h2><span class="muted num">${k.size} pieces</span></div>
      <div class="rows">${k.current.map(p => {
        const opts = [...k.alternatives].sort((a, b) => (b.title !== 'Unknown item') - (a.title !== 'Unknown item'));
        return `<div class="row"><span class="row-title">${esc(p.title)}<div class="row-sub">piece that already changed in your saves</div></span>${hang(p.hex)}<span class="toolbar">
          <select class="select" id="kit-${k.key}-${p.hex}">${opts.map(a => `<option value="${a.hex}">${esc(a.title)} · ${a.hex}</option>`).join('')}</select>${btn('Replace','kit','small',`data-outfit="${k.key}" data-from="${p.hex}" data-sel="kit-${k.key}-${p.hex}"`, !opts.length)}</span></div>`;
      }).join('')}</div></div>`).join('');
    return (noHead ? '' : head(c.name + '’s hair and body', 'Only items seen in your own saves are offered. Jason’s haircut validated in game on 28/11', charSeg())) +
      `<p class="note" style="margin-bottom:16px">Unnamed items are often hair, beard or body hair. Names come from your tests and answers</p>${kits || '<p class="empty">No variable item found</p>'}`;
  }

  function viewAmmo() {
    const c = ch(); if (!c) return loadingView();
    return head(c.name + '’s ammo', 'The game caps everything at the full maximum. Not tested in game yet', charSeg()) +
      `<div class="panel"><table class="table"><thead><tr><th>Ammo</th><th class="r">Quantity</th><th></th></tr></thead><tbody>${c.ammo.map((a, i) =>
        `<tr><td>${esc(a.title)}</td><td class="r"><input class="input num" id="am-${i}" type="number" min="0" max="9999" value="${a.qty}" aria-label="Quantity"></td><td>${btn('Apply','ammo','small',`data-i="${i}" data-ammo="${esc(a.name)}"`)}</td></tr>`).join('')}</tbody></table></div>`;
  }

  function viewPosition() {
    const p = S.data?.position; if (!p) return loadingView();
    const seen = new Set(), known = p.known.filter(k => { const key = [k.x, k.y].map(v => Math.round(v)).join(','); if (seen.has(key)) return false; seen.add(key); return true; });
    return head('Position', 'Changes the player position and the respawn point together. Not tested in game yet') +
      `<div class="stats" style="grid-template-columns:repeat(3,minmax(0,1fr))">${['x','y','z'].map(a => `<div class="stat"><span class="label">${a.toUpperCase()}</span><span class="figure">${fmt(Math.round(p[a] * 10) / 10)}</span></div>`).join('')}</div>
      <div class="grid-2"><div class="panel"><div class="panel-head"><h2>Places where you saved before</h2><span class="muted num">${known.length}</span></div><div class="rows">${known.map(k =>
        `<div class="row"><span class="row-title">${esc(k.group)} · ${esc(k.slot)}<div class="row-sub mono">${fmt(Math.round(k.x))}, ${fmt(Math.round(k.y))}, ${fmt(Math.round(k.z))}</div></span><span></span>${btn('Go here','tp','small',`data-from="${esc(k.from)}"`)}</div>`).join('')}</div></div>
      <div class="panel"><h2>Exact coordinates</h2><p class="sub" style="margin:8px 0 12px">Z must be at ground level, or the character falls or ends up under the map</p>
        <div class="toolbar">${['x','y','z'].map(a => `<input class="input num" id="tp-${a}" placeholder="${a.toUpperCase()}" aria-label="${a.toUpperCase()}" style="width:110px">`).join('')}</div>
        <div style="margin-top:12px">${btn('Go to these coordinates','tpxyz')}</div></div></div>`;
  }

  function viewVehicles() {
    const v = S.data?.vehicles; if (!v) return loadingView();
    return head('Vehicles', 'Swap a part for another of the same type. The vehicle checksum is recalculated. Not tested in game yet') +
      v.map((x, n) => `<div class="panel"><div class="panel-head"><h2 style="display:flex;align-items:center;gap:12px">${plate(x.plate, true)}${esc(x.title)} ${x.active ? '<span class="worn">active</span>' : ''}</h2><span class="muted">${esc(x.state)}${x.provenance ? ' · ' + esc(x.provenance) : ''}</span></div>
        ${x.plate ? `<div class="row"><span class="row-title">Plate<div class="row-sub">8 characters max: letters, digits, spaces</div></span>
          <input class="input mono" id="pl-${n}" value="${esc(x.plate.trimEnd())}" maxlength="8" aria-label="Plate" style="width:120px">${btn('Change','plate','small',`data-model="${esc(x.model)}" data-i="${n}"`, !x.model)}</div>` : ''}
        ${(x.condition || []).length || (x.detached || []).length || x.origin ? `<div class="row"><span class="row-title">Condition<div class="row-sub">${x.origin ? 'obtained: ' + esc(x.origin) + ' · ' : ''}${(x.detached || []).length ? 'detached parts: ' + esc(x.detached.join(', ')) + ' · ' : ''}${(x.condition || []).length ? 'damaged parts: ' + esc(x.condition.map(c => c[0] + ' ' + c[1]).join(', ')) : 'no damaged part'}</div></span><span></span><span class="muted">read only</span></div>` : ''}
        ${x.parts.length ? `<div class="rows">${x.parts.map((p, i) => `<div class="row"><span class="row-title">${esc(p.title || p.name)}${p.title ? `<div class="row-sub mono">${esc(p.name)}</div>` : ''}</span><span>${p.alternatives.length ? `<select class="select" id="vp-${n}-${i}">${p.alternatives.map((a, k) => `<option value="${esc(a)}">${esc((p.altTitles || [])[k] ? p.altTitles[k] + ' · ' + a : a)}</option>`).join('')}</select>` : '<span class="muted">no known variant</span>'}</span>
          ${btn('Change','vehpart','small',`data-model="${esc(x.model)}" data-from="${esc(p.name)}" data-sel="vp-${n}-${i}"`, !p.alternatives.length || !x.model)}</div>`).join('')}</div>` : `<p class="sub">${x.state === 'pending' ? 'To collect in game' : 'No recognised part'}</p>`}
        ${(x.gameParts || []).length ? `<div class="panel-head" style="margin-top:12px"><h3>Fitted mods</h3><span class="muted">game names · test one change in game first</span></div><div class="rows">${x.gameParts.map((p, i) => `<div class="row"><span class="row-title">${esc(p.title || p.name)}<div class="row-sub mono">${esc(p.name)}</div></span><span>${p.alternatives.length ? `<select class="select" id="gp-${n}-${i}">${p.alternatives.map(a => `<option value="${esc(a.name)}">${esc(a.title ? a.title + ' · ' + a.name : a.name)}</option>`).join('')}</select>` : '<span class="muted">no other choice</span>'}</span>
          ${btn('Change','vehpart','small',`data-model="${esc(x.model)}" data-from="${esc(p.name)}" data-sel="gp-${n}-${i}"`, !p.alternatives.length || !x.model)}</div>`).join('')}</div>` : ''}</div>`).join('');
  }

  function viewReports() {
    const r = S.data?.reports; if (!r) return loadingView();
    const robbed = (r.gangs || []).filter(g => g.robbed).length, coll = r.collectibles || [];
    const best = Math.max(...coll.map(c => c[1] / c[2]));
    return head('Reports', 'Read only') +
      `<div class="stats"><div class="stat"><span class="label">Map revealed</span><span class="figure">${r.map?.[0] ?? '—'} / ${r.map?.[1] ?? '—'}</span></div>
       <div class="stat"><span class="label">Cheat codes unlocked</span><span class="figure">${r.cheats?.[0] ?? '—'} / ${r.cheats?.[1] ?? '—'}</span></div>
       <div class="stat"><span class="label">Gang sites robbed</span><span class="figure">${robbed} / ${(r.gangs || []).length}</span></div>
       <div class="stat"><span class="label">Collectibles found</span><span class="figure">${fmt(coll.reduce((a, c) => a + c[1], 0))}</span></div></div>
      <div class="grid-2"><div class="panel"><h2>Collectibles by category</h2><table class="table" style="margin-top:12px"><thead><tr><th>Category</th><th class="r">Found</th><th></th></tr></thead><tbody>${coll.map(c =>
        `<tr><td>${esc(c[0])}</td><td class="r num">${c[1]} / ${c[2]}</td><td><div class="bar ${c[1] / c[2] === best && best > 0 ? 'lead' : ''}"><i style="width:${Math.round(c[1] / c[2] * 100)}%"></i></div></td></tr>`).join('')}</tbody></table></div>
      <div class="panel"><h2>Gang operations</h2><div class="rows" style="margin-top:8px">${(r.gangs || []).map(g => `<div class="row"><span class="row-title">${esc(g.place)}<div class="row-sub">${esc(g.gang)}</div></span><span></span><span class="${g.robbed ? 'muted' : 'worn'}">${g.robbed ? 'robbed' : 'to do'}</span></div>`).join('')}</div></div></div>` + reportsMore(r);
  }

  function reportsMore(r) {
    const m = r.missions, ch = r.challenges || [], looks = r.looks || [];
    if (!m) return '';
    const byKind = k => m.done.filter(x => x.kind === k);
    const list = xs => xs.filter(x => x.name).map(x => `<span title="${x.hex}">${esc(x.name)}</span>`).join(', ');
    const unnamed = xs => xs.filter(x => !x.name).length;
    return `<div class="grid-2" style="margin-top:16px">
      <div class="panel"><div class="panel-head"><h2>Completed missions</h2><span class="muted num">${m.done.length}</span></div>
        ${['story','side','other'].map(k => { const xs = byKind(k); return xs.length ? `<p class="sub" style="margin-top:12px"><b>${k}</b> · ${xs.length}${unnamed(xs) ? ', ' + unnamed(xs) + ' unnamed' : ''}</p><p class="row-sub" style="margin-top:4px">${list(xs)}</p>` : ''; }).join('')}
        <p class="note" style="margin-top:12px">Internal game names when the title is unknown. ${m.named} / ${m.total} named</p></div>
      <div class="panel"><div class="panel-head"><h2>Discovered, not done yet</h2><span class="muted num">${m.pending.length}</span></div>
        <p class="row-sub" style="margin-top:12px">${list(m.pending)}</p>${unnamed(m.pending) ? `<p class="note" style="margin-top:8px">${unnamed(m.pending)} unnamed</p>` : ''}</div></div>
      <div class="grid-2" style="margin-top:16px">
      <div class="panel"><h2>Challenge categories</h2><p class="sub" style="margin:8px 0">A locked cheat code seems to need the whole category (10 / 10)</p>
        <table class="table"><thead><tr><th>Category</th><th class="r">Challenges done</th><th class="r">Cheat codes waiting</th></tr></thead><tbody>${ch.map(c =>
          `<tr><td>${c.theme ? esc(c.theme) : `<span class="mono">${c.hex}</span>`}</td><td class="r num">${c.done} / ${c.total}</td><td class="r num">${c.cheats || '—'}</td></tr>`).join('')}</tbody></table></div>
      <div class="panel"><h2>Unique looks</h2><p class="sub" style="margin:8px 0">Stored with the collectibles. Unlocking a look is not tested yet</p>
        <table class="table"><tbody>${looks.map(l => `<tr><td>${esc(l[0])}</td><td class="r num">${l[1]} / ${l[2]}</td></tr>`).join('')}</tbody></table>
        <div class="toolbar" style="margin-top:12px"><select class="select" id="look-sel">${(r.lookItems || []).filter(x => !x.got).map(x => `<option value="${esc(x.name)}">${esc(x.type)} · ${esc(x.name.replace('uniquelook', ''))}</option>`).join('')}</select>
        ${btn('Unlock this look', 'look', 'small', '', !(r.lookItems || []).some(x => !x.got))}</div></div></div>`;
  }

  function viewSend() {
    const d = S.data, ps = S.ps || {}, s = curSlot(), edits = d?.edits || [];
    const ready = ps.readyToUpload && edits.length > 0, canSend = !!ps.readyToUpload, uploaded = ps.job?.stage === 'uploaded' && ps.job.status === 'done';
    const ticket = `<div class="ticket"><h3>Check sheet</h3><div class="t-sub">${esc(s?.subtitle || S.slot)} · ${new Date().toLocaleDateString('en-GB')}</div>
      <div class="t-line"><span>Original backed up on the PC</span><span class="t-ok">yes</span></div>
      <div class="t-line"><span>Changes checked on the copy</span><span>${edits.length}</span></div>
      <div class="t-line"><span>Re-encrypted and ready</span><span class="${ready ? 't-ok' : 't-wait'}">${ready ? 'yes' : 'not yet'}</span></div>
      <div class="t-line"><span>Sent to the PS5</span><span class="${uploaded ? 't-ok' : 't-wait'}">${uploaded ? 'yes' : 'no'}</span></div>
      ${edits.length ? `<ol class="t-list">${edits.map(e => `<li>${esc(e.label)}</li>`).join('')}</ol>` : ''}</div>`;
    const steps = `<div class="panel"><h2>Send to the PS5</h2><ol class="steps" style="margin-top:16px">
      <li><span>Prepare the copy<span class="route">Checks, GarlicSaves re-encryption, upload queue</span><div style="margin-top:8px">${btn(ready ? 'Prepare again' : 'Prepare upload','prepare', ready ? '' : 'primary','', !edits.length)}</div></span></li>
      <li><span><label class="check"><input type="checkbox" id="deleted" ${S.deleted ? 'checked' : ''} ${!canSend ? 'disabled' : ''}><span>I quit GTA VI and deleted its save on the PS5</span></label><span class="route">${esc(PATH.del)}</span></span></li>
      <li><span>Send, then start the transfer on the PS5<span class="route">${esc(PATH.transfer)}</span><div style="margin-top:8px">${btn('Send to the PS5','upload','primary','', !canSend || !S.deleted)}</div></span></li>
      <li><span>In game: “Load” → ${esc(s?.subtitle || 'your save')}<span class="route">Not “Continue”, which loads the autosave</span></span></li></ol></div>`;
    const tools = `${btn('Undo last change','undo','ghost','', edits.length < 1)}${btn('Clear all','reset','ghost','', edits.length < 1)}`;
    return head('Send', 'Nothing goes to the PS5 without your click on “Send”', tools) + jobPanel() + `<div class="grid-2">${steps}${ticket}</div>`;
  }

  async function hexLoad(body) {
    try { S.hex = await post('editor/hex', Object.assign({slot:S.slot, length:512}, body)); S.hexQuery = body.find ?? S.hexQuery; render(); }
    catch (err) { toast(ERRORS[err.code] || 'Cannot read', err.detail); }
  }
  // 12/12 : Save Garage complet, pose par-dessus cet emplacement par sgframe.js
  function viewSg() { return `<div class="sg-host" data-sg><p class="sg-note" role="status">Starting Save Garage…</p></div>`; }
  function viewMega() {
    const m = S.data?.mega; if (!m) return loadingView();
    const sg = `<div class="panel"><div class="panel-head"><h2>Max out</h2><span class="tag ok">tested on PS5 by Save Garage</span></div>
      ${SGP.map(([k, t, d]) => `<label class="optrow"><input type="checkbox" id="sg-${k}" checked><span><b>${esc(t)}</b><div class="row-sub">${esc(d)}</div></span></label>`).join('')}
      <label class="optrow"><input type="checkbox" id="sg-early"><span><b>Cheats usable before the end of the story</b><div class="row-sub">For a save that hasn’t finished the story</div></span></label>
      <div class="row"><span class="row-title">Lucia’s strength<div class="row-sub">Character and world sets it; 4 is the most</div></span><select class="input" id="sg-lmuscle" aria-label="Lucia strength">${[4,3,2,1,0].map(v => `<option value="${v}">${v}</option>`).join('')}</select><span></span></div>
      <div class="toolbar" style="margin-top:16px;justify-content:flex-end">${btn('Apply to the copy','sgmax','primary')}</div></div>`;
    const left = chars().reduce((n, c) => n + (c.gameCatalog || []).length, 0);
    const cosmo = `<div class="panel"><div class="panel-head"><h2>Every cosmetic item</h2><span class="tag ok">wardrobe method tested on PS5</span></div>
      <p class="sub">Every garment, mask, piercing and phone case the game has for Lucia and Jason, hidden ones included. ${left ? fmt(left) + ' clothes missing or hidden in this save' : 'No clothes missing in this save'}</p>
      <label class="optrow"><input type="checkbox" id="co-story"><span><b>Story items too</b><div class="row-sub">Only once the story is finished: owning them early can block a mission (Thrillbillies, Credit Check, Bird in the Hand) or a hideout watch</div></span></label>
      <label class="optrow"><input type="checkbox" id="co-shops"><span><b>Hair, make-up, nails, grillz and tattoos too</b><div class="row-sub">Stops the barber, salon and tattoo shops from working. They sell all of it anyway</div></span></label>
      <div class="toolbar" style="margin-top:16px;justify-content:flex-end">${btn('Add everything','cosmo','small primary')}</div>
      <div class="row"><span class="row-title">Thrillbillies not done yet?<div class="row-sub" style="white-space:normal">This Chapter 2 mission has you buy an outfit at the Mud Club stall. Takes the stall’s clothes out of both wardrobes so there is something left to buy. Pieces you wear or keep in an outfit stay</div></span><span></span>${btn('Free the stall','stall','small')}</div></div>`;
    const who = S.char === 0 ? 'lucia' : 'jason', pk = m.pack[who] || [], tg = m.targets[who] || [];
    const out = `<div class="panel"><div class="panel-head"><h2>Modded outfits</h2>${charSeg()}</div>
      <p class="sub" style="margin-bottom:12px">Xeno pack (confirmed on PS5 by them), costumes, masks and Save Garage looks. Written into a free outfit slot or over an outfit already modded, never over your own. If a mask comes off, put the outfit in your car trunk and wear it from there</p>
      ${tg.length ? `<div class="row"><span class="row-title">Outfit</span><select class="input" id="xo-pack" aria-label="Pack outfit">${packOptions(who, pk)}</select><span></span></div>${packPreview(who, pk)}
      <div class="row"><span class="row-title">Into</span><select class="input" id="xo-target" aria-label="Target slot">${tg.map(t => `<option value="${esc(t.key)}">${t.empty ? 'Free slot (new outfit)' : t.title ? esc(t.title) + ' (already modded)' : 'Outfit ' + ((t.num ?? 0) + 1)} · ${esc(t.key)}</option>`).join('')}</select>${btn('Write','xeno','small primary')}</div>${fillBtn(who, tg)}`
      : '<p class="note">No free slot: every outfit is one of yours. Delete one in game to make room</p>'}</div>`;
    const opts = m.presets.filter(p => !p.owned).map(p => `<option value="${esc(p.name)}">${esc(p.name)}${p.cat ? ' · ' + esc(p.cat) : ''}${p.tested ? ' · tested on PS5' : ''}</option>`).join('');
    const owned = (S.data.vehicles || []).map(v => `<div class="bay"><div class="bay-top"><div><div class="bay-name">${esc(v.title)}</div><div class="bay-meta">${esc(v.state)}${v.provenance ? ' · ' + esc(v.provenance) : ''}</div></div>${plate(v.plate, true)}</div></div>`).join('');
    const free = m.garages.map(g => g.state !== 'free' ? '' : `<div class="bay free"><div class="bay-top"><div><div class="bay-name">Empty garage</div><div class="bay-meta">${esc(g.id)}${g.native ? ' · native: ' + esc(g.native) : ''}</div></div>${plate('', true)}</div>
        <select class="input" id="va-${g.id}" aria-label="Vehicle">${opts}</select>
        <div class="toolbar"><input class="input mono" id="vp-${g.id}" maxlength="8" placeholder="Plate" aria-label="Plate" style="width:120px">${btn('Park it here','vehadd','small primary',`data-g="${g.id}"`)}</div></div>`).join('');
    const gar = `<div class="panel" style="margin-top:16px"><div class="panel-head"><h2>Garage</h2><span class="tag warn">Xeno recipe · one vehicle per empty garage</span></div>
      <div class="bays">${owned}${free}</div>${m.garages.some(g => g.state === 'free') ? '' : '<p class="note" style="margin-top:12px">No empty garage with a known profile left in this save</p>'}</div>`;
    // 09/12 : l'inverse de la mega save : tout au minimum (tools/worst_save.py)
    const worst = `<div class="panel" style="margin-top:16px"><div class="panel-head"><h2>Worst save</h2><span class="tag warn">Not tested in game · try it on a save you don’t care about</span></div>
      <p class="sub" style="margin-bottom:12px">Lucia and Jason at the bottom: criminal profile −100, skills 1, special meter empty, strength, cardio and focus levels 0, capacity bars 0, health 1, ammo 1, money in the red, every car removed. Weapons, consumables and clothes stay: the engine can’t take them out</p>
      <div class="row"><span class="row-title">Pocket cash<div class="row-sub">Each character, negative allowed</div></span><input class="input num" id="ws-cash" value="-20000" inputmode="numeric" aria-label="Pocket cash" style="width:140px"><span></span></div>
      <div class="row"><span class="row-title">BuckMe and savings<div class="row-sub">Negative allowed</div></span><input class="input num" id="ws-bank" value="-1000000" inputmode="numeric" aria-label="Bank" style="width:140px"><span></span></div>
      <label class="optrow"><input type="checkbox" id="ws-keep"><span><b>Keep the cars</b><div class="row-sub">Otherwise every vehicle with a record is removed</div></span></label>
      <div class="toolbar" style="margin-top:12px">${btn('Make it the worst save', 'worst', 'primary')}</div></div>`;
    return hero('Mega save · ' + (curSlot()?.subtitle || ''), 'The best save in Leonida', 'Completion, cheats, guns, clothes, cars and modded outfits, applied to a copy, then checked before sending') +
      `<div class="mega-grid"><div>${sg}</div><div class="stack">${cosmo}${out}</div></div>` + gar + worst;
  }
  function viewHex() {
    const h = S.hex;
    if (!h) { void hexLoad({offset:0}); return loadingView(); }
    const hx = n => '0x' + n.toString(16).toUpperCase().padStart(8, '0');
    const hits = h.hits;
    const rows = h.rows.map(([o, bytes, txt]) => {
      const cells = (bytes.match(/../g) || []).map((x, i) => `<span class="${hits && hits.some(t => o + i >= t && o + i < t + (S.hexLen || 0)) ? 'hexhit' : ''}">${x.toUpperCase()}</span>`).join(' ');
      return `<tr><td class="mono muted">${hx(o)}</td><td class="mono">${cells}</td><td class="mono">${esc(txt)}</td></tr>`; }).join('');
    return head('Hex', 'The bytes of the working copy, like a hex editor. Overwrite mode only: the size never changes') +
      `<div class="grid-2"><div class="panel"><h2>Go to / search</h2>
        <div class="toolbar" style="margin-top:12px"><input class="input mono" id="hx-off" placeholder="0x138A28" style="width:130px" aria-label="Offset">${btn('Go','hexgo','small')}
        <input class="input mono" id="hx-q" placeholder="text, or hex:ac5c6ab0" value="${esc(S.hexQuery || '')}" style="width:220px" aria-label="Search">${btn('Search','hexfind','small')}${hits && hits.length ? btn('Next','hexnext','small ghost') : ''}</div>
        <p class="sub" style="margin-top:10px">${hits ? (hits.length ? hits.length + (hits.length >= 200 ? '+' : '') + ' result(s) · first at ' + hx(hits[0]) : 'no result') : ''}</p>
        <p class="note" style="margin-top:8px">File ${fmt(h.size)} bytes · area shown: section ${esc(h.section)}</p></div>
      <div class="panel"><h2>Overwrite bytes</h2><p class="sub" style="margin:8px 0">Same number of bytes. Refused in the header, the section table and vehicle blocks. Checked before it is kept</p>
        <div class="toolbar"><input class="input mono" id="hx-woff" placeholder="offset 0x…" style="width:130px" aria-label="Offset to write">
        <input class="input mono" id="hx-wtxt" placeholder="text (e.g. ac5c6ab0)" style="width:180px" aria-label="Text to write">${btn('Write','hexwrite','small primary')}</div></div></div>
      <div class="panel" style="margin-top:16px;overflow:auto"><div class="toolbar" style="margin-bottom:8px">${btn('◀ Previous','hexprev','small ghost','', h.offset <= 0)}${btn('Next ▶','hexnextpage','small ghost')}</div>
        <table class="table hex"><thead><tr><th>Offset</th><th>00 01 02 03 04 05 06 07 08 09 0A 0B 0C 0D 0E 0F</th><th>Text</th></tr></thead><tbody>${rows}</tbody></table></div>`;
  }

  const SGP = [['completion','100% completion','Stunts, challenges, gyms, map discoveries, robberies, fencing, hoops, compendium, collectibles, activities. About 90%: missions, tasks and gangs still have to be played'],
      ['cheats','61 cheats','Unlocked the way the game does'], ['guns','All guns','Every gun offered, for Lucia and Jason, as if bought'],
      ['ammo','Full ammo','Every carried ammo type at the game’s full load'], ['world','Character and world','Health 250, full armour, map revealed, special meter, skills 99, vest, strength, cardio and focus max, bars at 100'],
      ['garages','Garages','Gives every garage the game sells, so cars can be parked even early in the story'],
      ['clothing','Clothing (Save Garage catalogue)','Every garment for both characters except story items, the way Save Garage adds them (PS5-tested)'],
      ['consumables','Consumables','Adrenaline, Zombix, cigarettes and cigars filled for both'], ['awards','54 profile awards','Marked done, as in a 100% save']];
  // ---------- pages du cadre Vice (03/12) ----------
  const cashOf = inv => (S.data?.money?.items || []).find(i => i.kind === 'cash' && i.inv === inv);
  const bankOf = () => (S.data?.money?.items || []).find(i => i.kind === 'bank');
  const levelOf = (owner, what) => { const l = (S.data?.levels || []).find(x => x.owner === owner && x.what === what); const n = Number(l?.value); return l && Number.isFinite(n) ? n : null; };
  const LEVELS = [['cardio','Cardio','heart','t-red'], ['focus','Focus','crosshair','t-blue'], ['muscle','Strength','zap','t-orange']];
  const PLAYER_GUNS = new Set(['autorifle','heavy','launched','melee','pistol','revolver','shotgun','smg','sniper','special','sports','tacrifle','thrown','tool','unarmed']);
  const guns = c => (c?.weapons || []).filter(w => PLAYER_GUNS.has(w.group));
  const badge = k => ({obs:'<span class="badge obs">Observed</span>', named:'<span class="badge ok">Named</span>', unk:'<span class="badge no">Unknown</span>', test:'<span class="badge test">Test on your console first</span>'}[k]);
  const store = {get:(k, d) => { try { return JSON.parse(localStorage.getItem('gse.' + k)) ?? d; } catch { return d; } }, set:(k, v) => localStorage.setItem('gse.' + k, JSON.stringify(v))};
  const garageName = hex => { if (!hex || /^0+$/.test(hex)) return 'Out on the street'; const p = (S.data?.properties || []).find(x => x.hex === hex); return p ? p.title : 'Garage ' + hex; };
  const vehKind = v => v.kind === 'Bikes' ? 'bike' : ['Aircraft', 'Watercraft'].includes(v.kind) ? 'other' : 'car';

  function viewOverview() {
    if (!hasSave()) return head('Overview', 'No save open') + `<div class="prof"><div class="txt"><h2>Open a save to begin</h2><p>Import your GTA VI save from the PS5. The original stays on the PC, every change is made on a copy and checked before you send it.</p><button type="button" class="vbtn primary" data-tab="console">${ico('folder')}Open save…</button></div></div>`;
    const d = S.data; if (!d) return loadingView();
    const r = d.reports || {}, m = r.missions, coll = r.collectibles || [], s = curSlot(), veh = d.vehicles || [], chl = r.challenges || [];
    const money = v => v == null ? '—' : '$' + fmt(v);
    const kpi = (icon, tint, k, n, sub, cls = '', tab = '') => `<${tab ? `button type="button" data-tab="${tab}"` : 'div'} class="kpi">${''}<div class="k">${ibox(icon, tint)}${esc(k)}</div><div class="n ${cls}">${n}</div><div class="s">${esc(sub)}</div></${tab ? 'button' : 'div'}>`;
    const found = coll.reduce((a, c) => a + c[1], 0), total = coll.reduce((a, c) => a + c[2], 0);
    const kpis = [kpi('wallet', 't-emerald', 'Pocket cash', money((cashOf(0)?.value || 0) + (cashOf(1)?.value || 0)), 'Lucia ' + money(cashOf(0)?.value) + ' · Jason ' + money(cashOf(1)?.value), 'cash', 'money'),
      kpi('wallet', 't-indigo', 'Bank', money(d.money?.ledger?.balance ?? bankOf()?.value), 'BuckMe, shared', 'bank', 'money'),
      kpi('trophy', 't-yellow', 'Challenges', fmt(chl.reduce((a, c) => a + c.done, 0)), 'of ' + fmt(chl.reduce((a, c) => a + c.total, 0)), '', 'trophies'),
      kpi('car', 't-blue', 'Vehicles', fmt(veh.length), 'in the garage', '', 'garage'),
      kpi('gem', 't-teal', 'Collectibles', fmt(found), 'of ' + fmt(total), '', 'collectibles'),
      (tm => kpi('history', 't-indigo', 'In-game time', tm ? p2(tm.hour) + ':' + p2(tm.minute) : '—', tm ? p2(tm.day) + '/' + p2(tm.month) + '/' + tm.year + (tm.season ? ' · ' + tm.season : '') : 'not read', '', 'world'))(d.time)].join('');
    const JUMP = [['garage', 'Garage', 'car'], ['weapons', 'Weapons', 'crosshair'], ['missions', 'Missions', 'flag'], ['collectibles', 'Collectibles', 'gem'], ['trophies', 'Trophies', 'trophy'], ['people', 'Lucia and Jason', 'users']];   // memes tuiles que Vice
    const tiles = JUMP.map(([id, t, icon]) => { const img = assetFind('tile_' + id);
      return `<button type="button" class="tile" data-tab="${id}">${img ? `<span class="img" style="background-image:url('${img}')"></span>` : `<span class="img" style="background:linear-gradient(160deg,#3a2433,#1d1b22)"></span><span class="glyph">${ico(icon, 72)}</span>`}<span class="cap">${ico(icon)}${esc(t)}</span></button>`; }).join('');
    const edits = d.edits?.length || 0;
    return head('Overview', 'Your save at a glance') +
      `<div class="prof">${chars().map((c, i) => `<button type="button" class="pcard ${i === S.char ? 'on' : ''}" data-char="${i}">${ava(c)}<b>${esc(c.name)}</b><span>${clothesOf(c)}</span></button>`).join('')}
        <div class="txt"><h2>${esc(preview() ? 'Preview save' : (s?.subtitle || 'Your save'))}</h2><p>Lucia and Jason, ${fmt(veh.length)} vehicles, ${m ? fmt(m.done.length) + ' missions done' : 'missions not read'}${r.map ? ', ' + r.map[0] + ' / ' + r.map[1] + ' map areas revealed' : ''}. ${edits ? edits + ' change' + (edits > 1 ? 's' : '') + ' waiting on the copy.' : 'No change yet.'}</p>
        <div style="display:flex;gap:8px"><button type="button" class="vbtn primary" data-tab="changes">Review changes</button><button type="button" class="vbtn" data-tab="garage">${ico('car')}Open garage</button></div></div></div>
      <div class="kpis">${kpis}</div><h2 class="sec">Jump to</h2><p class="sec">Every section of the save</p><div class="jump">${tiles}</div>`;
  }

  function viewChanges() {
    const e = S.data?.edits || [], redo = S.data?.redo || [];
    return head('Changes', 'Every change made to the copy, in order. Each one was checked before it was kept',
      `${btn('Undo last', 'undo', 'ghost', '', !e.length)}${btn('Redo', 'redo', 'ghost', '', !redo.length)}${btn('Restore points…', 'restorepts', 'ghost', '', !e.length)}${btn('Clear all', 'reset', 'ghost', '', !e.length)}<button type="button" class="vbtn primary" data-tab="send" ${!e.length ? 'disabled' : ''}>${ico('upload')}Prepare and send</button>`) +
      (e.length ? `<div class="lst">${e.map((x, i) => `<div class="li">${ibox('history', 't-slate')}<div><div class="t">${esc(x.label)}</div><div class="d">Change ${i + 1}${x.t ? ' · ' + new Date(x.t * 1000).toLocaleTimeString() : ''} · checked on the copy</div></div><span class="badge ok">Checked</span><span></span></div>`).join('')}</div>`
        : `<div class="box pad"><b>No changes yet</b><p class="sub" style="margin-top:6px">${preview() ? 'This is a read-only preview.' : 'Edit something in any section: it shows up here.'}</p></div>`) +
      (redo.length ? `<h2 class="sec">Undone</h2><p class="sec">Redo brings them back (Ctrl+Y). A new change clears this list</p><div class="lst">${[...redo].reverse().map(l => `<div class="li noicon"><div class="t" style="color:var(--muted)">${esc(l)}</div><span class="badge no">Undone</span><span></span></div>`).join('')}</div>` : '');
  }

  function viewPeople() {
    const c = ch(); if (!c) return loadingView();
    const worn = c.wardrobe.filter(i => i.worn), saved = c.outfits.filter(o => o.saved).length;
    return head('Lucia and Jason', 'Who they are in this save: look, levels, hair and body') +
      `<div class="prof">${chars().map((x, i) => `<button type="button" class="pcard ${i === S.char ? 'on' : ''}" data-char="${i}">${ava(x)}<b>${esc(x.name)}</b><span>${clothesOf(x)}</span></button>`).join('')}
        <div class="txt"><h2>${esc(c.name)}</h2><p>Wearing ${worn.length ? esc(worn.slice(0, 6).map(i => i.title).join(', ')) + (worn.length > 6 ? '…' : '') : 'nothing recorded'}.</p>
        <div style="display:flex;gap:8px"><button type="button" class="vbtn" data-a="goto" data-page="outfits" data-oview="saved">${ico('shirt')}${saved} saved outfits</button><button type="button" class="vbtn" data-tab="stats">${ico('activity')}Levels</button><button type="button" class="vbtn" data-tab="world">${ico('pin')}Position</button></div></div></div>
      <div class="kpis" style="grid-template-columns:repeat(5,minmax(0,1fr))">${LEVELS.map(([w, t, icon, tint]) => { const v = levelOf(c.id, w); return `<div class="kpi"><div class="k">${ibox(icon, tint)}${t}</div><div class="n">${v ?? '—'}</div>${v != null ? pips(v) : '<div class="s">Not in the save</div>'}</div>`; }).join('')}
        <div class="kpi"><div class="k">${ibox('shirt', 't-rose')}Wardrobe</div><div class="n">${fmt(c.wardrobe.length)}</div><div class="s">of ${fmt(clothesTotal(c))} clothes</div></div>
        <div class="kpi"><div class="k">${ibox('crosshair', 't-red')}Weapons</div><div class="n">${guns(c).filter(w => w.owned).length}</div><div class="s">of ${guns(c).length}</div></div></div>
      <h2 class="sec">Hair and body</h2><p class="sec">Only items seen in your own saves are offered. Jason’s haircut validated in game on 28/11</p>` + viewBody(true);
  }

  function viewStats() {
    const d = S.data; if (!d) return loadingView();
    const pend = Object.keys(S.pend).length;
    const blocks = chars().map(c => `<h2 class="sec">${esc(c.name)}</h2><p class="sec">A level changes the stat and the physique together. Not tested in game yet</p><div class="lst">${LEVELS.map(([w, t, icon, tint]) => {
      const k = c.id + ':' + w, v0 = levelOf(c.id, w), v = S.pend[k] ?? v0, has = v0 !== null;
      return `<div class="li">${ibox(icon, tint)}<div><div class="t">${t}</div>${has ? pips(v) : '<div class="d">Not in the save</div>'}</div>
        <span>${S.pend[k] !== undefined ? '<span class="badge test">Changed</span>' : has ? badge('obs') : badge('unk')}</span>
        <div class="step"><button type="button" data-a="lvstep" data-k="${k}" data-d="-1" aria-label="Lower" ${!has || v <= 0 || locked() ? 'disabled' : ''}>−</button><span class="val">${has ? v + ' / 10' : '—'}</span><button type="button" data-a="lvstep" data-k="${k}" data-d="1" aria-label="Raise" ${!has || v >= 10 || locked() ? 'disabled' : ''}>+</button></div></div>`;
    }).join('')}</div>`).join('');
    const q = S.statQ.trim().toLowerCase();
    const rows = q.length < 2 ? [] : d.stats.filter(r => (r[0] + ' ' + r[1] + ' ' + r[2] + ' ' + r[5]).toLowerCase().includes(q)).slice(0, 60);
    return head('Stats and skills', 'Skill levels for both characters, and every career stat the save keeps',
      btn('All to max', 'lvmax', 'ghost') + btn(pend ? 'Apply ' + pend + ' change' + (pend > 1 ? 's' : '') : 'Apply', 'lvapply', 'primary', '', !pend)) + blocks +
      `<h2 class="sec">Career stats</h2><p class="sec">${fmt(d.stats.length)} named stats</p><div class="box pad">
      <input class="vinput" id="sq" placeholder="Search a stat, e.g. lifetimemoneyearned" value="${esc(S.statQ)}" style="width:100%;margin-bottom:12px">
      ${rows.length ? `<table class="table"><thead><tr><th>Stat</th><th>Item</th><th>Owner</th><th class="r">Value</th><th></th></tr></thead><tbody>${rows.map((r, i) => `<tr><td class="mono">${esc(r[0])}</td><td>${esc(r[5] || r[1])}</td><td class="muted">${esc(r[2])}</td>
        <td class="r"><input class="vinput num" id="st-${i}" value="${esc(r[4])}" style="width:140px" aria-label="Value"></td><td>${btn('Apply', 'stat', 'small', `data-i="${i}" data-stat="${esc(r[0])}" data-item="${esc(r[1])}" data-owner="${esc(r[2])}"`)}</td></tr>`).join('')}</tbody></table>`
        : `<p class="sub">${q.length < 2 ? 'Type at least 2 letters' : 'No stat found'}</p>`}</div>`;
  }

  function viewAbilities() {
    const c = ch(); if (!c) return loadingView();
    const rows = LEVELS.map(([w, t, icon, tint]) => { const v = levelOf(c.id, w), has = v !== null;
      return `<div class="li">${ibox(icon, tint)}<div><div class="t">Max ${t.toLowerCase()}</div>${has ? pips(v) : '<div class="d">Not in the save</div>'}</div><span class="v num">${has ? v + ' / 10' : '—'}</span>
        <button type="button" class="tog" role="switch" aria-checked="${has && v >= 10}" aria-label="${t} at max" title="Set to max" data-a="abimax" data-k="${c.id}:${w}" ${!has || v >= 10 || locked() ? 'disabled' : ''}></button></div>`; }).join('');
    const NOT = [['Infinite sprint', 'zap'], ['Super jump', 'zap'], ['Character size', 'users'], ['Parts from other vehicles', 'wrench'], ['Driving, flying and shooting skills one by one', 'activity']];
    return head(c.name + '’s abilities', 'Turn a switch on to set the ability to its max. ' + 'Not tested in game yet') +
      `<div class="lst">${rows}</div>
      <h2 class="sec">Everything at once</h2><p class="sec">Save Garage preset, tested on PS5 by them</p>
      <div class="preset"><div class="top">${ibox('heart', 't-pink')}<div style="flex:1"><b>Max health, armour and abilities</b><div class="sub" style="font-size:12px;margin-top:4px">${esc(SGP.find(x => x[0] === 'world')[2])}</div></div>${btn('Apply', 'sgpart', 'primary', 'data-parts="world"')}</div></div>
      <h2 class="sec">Not in the save</h2><p class="sec">These live in the game’s code or in mods, not in a save file</p>
      <div class="lst">${NOT.map(([t, icon]) => `<div class="li">${ibox(icon, 't-gray')}<div><div class="t">${t}</div><div class="d">A save editor can’t change this</div></div>${badge('unk')}<span></span></div>`).join('')}</div>`;
  }

  const EXTRA = [['wallet', 'Full wallet', 'Pocket cash of Lucia and Jason to the game’s maximum (20,000 $ each)', 'wallet', 't-emerald', 'Uses the money editor']];
  function viewCheats() {
    const r = S.data?.reports || {}, n = S.sg.size, mine = store.get('preset', null);
    const ICON = {completion:['trophy','t-yellow'], cheats:['code','t-green'], guns:['crosshair','t-red'], ammo:['box','t-orange'], world:['heart','t-pink'], garages:['building','t-blue'], clothing:['shirt','t-rose'], consumables:['zap','t-teal'], awards:['star','t-indigo']};
    const LABEL = {cheats:'Unlock game cheats', consumables:'Stock up pockets', world:'Max upgrades (character and world)'};
    const card = (k, t, d, icon, tint, tag) => { const on = S.sg.has(k);
      return `<div class="preset"><div class="top">${ibox(icon, tint)}<div style="flex:1"><b>${esc(t)}</b><div class="sub" style="font-size:12px;margin-top:4px">${esc(d)}</div></div><button type="button" class="tog" role="switch" aria-checked="${on}" aria-label="${esc(t)}" data-a="sgtog" data-k="${k}" ${locked() ? 'disabled' : ''}></button></div><div class="acts">${tag}</div></div>`; };
    const cards = SGP.map(([k, t, d]) => card(k, LABEL[k] || t, d, ...ICON[k], '<span class="badge ok">Tested on PS5 by Save Garage</span>')).join('') +
      EXTRA.map(([k, t, d, icon, tint, tag]) => card(k, t, d, icon, tint, `<span class="badge obs">${esc(tag)}</span>`)).join('');
    return head('Cheats', (r.cheats ? r.cheats[0] + ' / ' + r.cheats[1] + ' cheat codes unlocked in this save. ' : '') + 'Pick presets, then apply them to the copy',
      btn('Select all', 'sgall', 'ghost') + btn('Save as my preset', 'sgsave', 'ghost', '', !n) + btn(mine ? 'My preset (' + mine.length + ')' : 'My preset', 'sgload', 'ghost', '', !mine) +
      btn(n ? 'Apply ' + n + ' preset' + (n > 1 ? 's' : '') : 'Apply', 'sgapply', 'primary', '', !n)) +
      `<div class="presets">${cards}</div><div class="lst" style="margin-top:12px">
      <div class="li">${ibox('code', 't-green')}<div><div class="t">Cheats usable before the end of the story</div><div class="d">For a save that hasn’t finished the story</div></div><span></span><button type="button" class="tog" role="switch" aria-checked="${S.sgEarly}" aria-label="Cheats before the end" data-a="sgearly" ${locked() ? 'disabled' : ''}></button></div>
      <div class="li">${ibox('zap', 't-orange')}<div><div class="t">Lucia’s strength</div><div class="d">Used by Max upgrades; 4 is the most</div></div><span></span><select class="vinput" id="sg-lm" aria-label="Lucia strength">${[4, 3, 2, 1, 0].map(v => `<option value="${v}" ${v === S.sgLm ? 'selected' : ''}>${v}</option>`).join('')}</select></div></div>`;
  }

  function viewMoney() {
    const m = S.data?.money; if (!m) return loadingView();
    const idx = (kind, inv) => m.items.findIndex(i => i.kind === kind && (inv === undefined || i.inv === inv));
    const dis = locked() ? 'disabled' : '';
    const field = (n, title) => {
      if (n < 0) return `<div class="mrow"><div class="who">${esc(title)}</div><p class="sub" style="font-size:12px">At 0 in this save: the game does not store it, so it can’t be edited. Get a little money in game first</p></div>`;
      const i = m.items[n];
      return `<div class="mrow"><div class="who">${esc(title)} ${badge('obs')}</div><div class="mline"><input class="vinput num" id="mo-${n}" value="${i.value}" inputmode="numeric" aria-label="${esc(title)}" ${dis}><button type="button" class="vicon" data-a="moset" data-i="${n}" data-v="${i.value}" title="Back to ${fmt(i.value)} $" ${dis}>${ico('rotate')}</button></div>
        <div class="quick">${[1000, 2500].map(v => `<button type="button" data-a="moadd" data-i="${n}" data-v="${v}" ${dis}>+${fmt(v)}</button>`).join('')}<button type="button" data-a="moset" data-i="${n}" data-v="${i.max || 8000000}" ${dis}>Fill</button><span class="lim">max ${fmt(i.max || 8000000)} $</span></div></div>`;
    };
    return head('Money', 'Type the new amounts, then apply. Changes go to the copy only') +
      `<div class="money"><div class="mcard cash"><div class="hd"><span class="ib">${ico('wallet')}</span><div><b>Pocket cash</b><p>Carried by each character. The game caps it at 20,000 $</p></div></div>${field(idx('cash', 0), 'Lucia')}${field(idx('cash', 1), 'Jason')}</div>
        <div class="mcard bank"><div class="hd"><span class="ib">${ico('wallet')}</span><div><b>BuckMe</b><p>Shared bank account and family savings</p></div></div>
          <div class="bankv"><div class="l">Balance shown in game</div><div class="a">$${fmt(m.ledger?.balance ?? bankOf()?.value ?? 0)}</div></div>${field(idx('bank'), 'Checking')}${field(idx('savings'), 'Savings')}</div></div>
      <h2 class="sec">Other cash in this save</h2><p class="sec">Cash kept in the properties’ cash storages, names from OpenVI-CE. An empty storage can’t be edited: the game keeps no amount at 0, so put a little cash in it in game first. Not tested in game yet</p>${(() => {
        const st = m.items.map((i, n) => [i, n]).filter(([i]) => i.stash), em = m.emptyStash || [];
        const empties = em.length ? `<div class="lst" style="margin-top:12px">${em.map(e => `<div class="li">${ibox('box', 't-gray')}<div><div class="t">${esc(e.label)}</div><div class="d">Empty</div></div>${badge('obs')}<span class="v num">$0</span></div>`).join('')}</div>` : '';
        if (!st.length) return empties || `<div class="lst"><div class="li">${ibox('box', 't-gray')}<div><div class="t">Stash</div><div class="d">No cash storage in this save</div></div>${badge('unk')}<span></span></div></div>`;
        return `<div class="mcard cash">${st.map(([i, n]) => `<div class="mrow"><div class="who">${esc(i.label)} ${badge('obs')}</div><div class="mline"><input class="vinput num" id="mo-${n}" value="${i.value}" inputmode="numeric" aria-label="Stash" ${dis}><button type="button" class="vicon" data-a="moset" data-i="${n}" data-v="${i.value}" title="Back to ${fmt(i.value)} $" ${dis}>${ico('rotate')}</button></div>
          <div class="quick">${[10000, 100000].map(v => `<button type="button" data-a="moadd" data-i="${n}" data-v="${v}" ${dis}>+${fmt(v)}</button>`).join('')}<button type="button" data-a="moset" data-i="${n}" data-v="${i.max}" ${dis}>Set to the limit</button><span class="lim">0 to ${fmt(i.max)} $</span></div></div>`).join('')}</div>` + empties;
      })()}
      <div style="display:flex;justify-content:flex-end;margin-top:16px">${btn('Apply amounts', 'money', 'primary')}</div>`;
  }

  function viewWeapons() {
    const c = ch(); if (!c) return loadingView();
    const all = guns(c), groups = [...new Set(all.map(w => w.group))], f = S.wf;
    const list = all.filter(w => f === 'all' || (f === 'owned' ? w.owned : f === 'missing' ? !w.owned : f === 'kits' ? w.kit : f === 'base' ? !w.kit : w.group === f));
    const chips = [['all', 'All ' + all.length], ['owned', 'Owned ' + all.filter(w => w.owned).length], ['missing', 'Missing ' + all.filter(w => !w.owned).length],
      ['base', 'Base weapons ' + all.filter(w => !w.kit).length], ['kits', 'Variants ' + all.filter(w => w.kit).length], ...groups.map(g => [g, g])];
    return head(c.name + '’s weapons', all.filter(w => w.owned).length + ' of ' + all.length + ' weapons owned. Guns are given to both characters, the way Save Garage does',
      btn('Give all guns', 'sgpart', 'ghost', 'data-parts="guns"') + btn('Full ammo', 'sgpart', 'primary', 'data-parts="ammo"')) +
      `<div class="filters">${chips.map(([k, t]) => `<button type="button" class="fchip" data-a="wf" data-k="${esc(k)}" aria-pressed="${f === k}">${esc(t)}</button>`).join('')}</div>
      <div class="grid">${list.map(w => { const img = assetFind(w.name) || (w.base ? assetFind(w.base) : null);
        return `<div class="gc"><div class="pic dark" ${img ? `style="background-image:url('${img}')"` : ''}>${img ? '' : ico('crosshair', 40)}</div><div class="body"><div class="nm">${esc(w.title)}</div><div class="sb">${w.kit ? 'Variant of ' + esc(w.baseTitle || w.group) : esc(w.group)}</div></div>
        <div class="ft">${w.owned ? '<span class="badge ok">Owned</span>' : '<span class="badge no">Not owned</span>'}<span class="sb mono" style="font-size:11px">${w.hex}</span></div></div>`; }).join('')}</div>
      <h2 class="sec">Ammo</h2><p class="sec">Carried by ${esc(c.name)}. Not tested in game yet</p>
      <div class="lst">${c.ammo.map((a, i) => `<div class="li">${ibox('box', 't-orange')}<div><div class="t">${esc(a.title)}</div><div class="d mono">${esc(a.name)}</div></div><input class="vinput num" id="am-${i}" type="number" min="0" max="9999" value="${a.qty}" aria-label="Quantity of ${esc(a.title)}" style="width:96px">${btn('Apply', 'ammo', 'small', `data-i="${i}" data-ammo="${esc(a.name)}"`)}</div>`).join('')}</div>`;
  }

  function viewGarage() {
    const v = S.data?.vehicles; if (!v) return loadingView();
    if (S.veh !== null && v[S.veh]) return viewVehicle(v[S.veh], S.veh);
    const mg = S.data.mega || {}, free = (mg.garages || []).filter(g => g.state === 'free'), f = S.gf;
    const opts = (mg.presets || []).filter(p => !p.owned).map(p => `<option value="${esc(p.name)}">${esc(p.name)}${p.cat ? ' · ' + esc(p.cat) : ''}${p.tested ? ' · tested on PS5' : ''}</option>`).join('');
    const shown = v.map((x, n) => [x, n]).filter(([x]) => f === 'all' || vehKind(x) === f);
    const card = ([x, n]) => { const img = assetFind(x.model);
      return `<div class="gc click" data-a="veh" data-i="${n}" role="button" tabindex="0" aria-label="Open ${esc(x.title)}"><div class="pic" ${img ? `style="background-image:url('${img}')"` : ''}>${img ? '' : ico('car', 48)}</div>
        <div class="body"><div class="nm">${esc(x.title)}</div><div class="sb">${esc(x.kind || x.state)}${x.provenance ? ' · ' + esc(x.provenance) : ''}</div></div>
        <div class="ft">${plate(x.plate, true)}${x.active ? '<span class="badge ok">Active</span>' : `<span class="badge">${(x.gameParts || []).length} mods</span>`}</div></div>`; };
    const groups = {};
    for (const it of shown) (groups[it[0].garage || ''] ||= []).push(it);
    const order = Object.keys(groups).sort((a, b) => (/^0*$/.test(a)) - (/^0*$/.test(b)) || garageName(a).localeCompare(garageName(b)));
    const add = free.map(g => `<div class="gc empty"><span class="plus">+</span><b>Add custom car</b><span class="sb">${esc(garageName(g.id))}${g.native ? ' · native: ' + esc(g.native) : ''}</span>
      <select class="vinput" id="va-${g.id}" aria-label="Vehicle" style="width:100%">${opts}</select>
      <div style="display:flex;gap:8px;width:100%"><input class="vinput mono" id="vp-${g.id}" maxlength="8" placeholder="Plate" aria-label="Plate" style="flex:1;min-width:0">${btn('Park it here', 'vehadd', 'small primary', `data-g="${g.id}"`)}</div></div>`).join('');
    const FIL = [['all', 'All'], ['car', 'Cars'], ['bike', 'Motorbikes'], ['other', 'Boats and aircraft']];
    return head('Garage', fmt(v.length) + ' vehicles · ' + free.length + ' empty garage' + (free.length === 1 ? '' : 's') + '. Open a vehicle to change its mods, plate and garage',
        `<button type="button" class="vbtn primary" data-a="caredit">${ico('wrench')}Car editor</button>`) +
      `<div class="filters">${FIL.map(([k, t]) => `<button type="button" class="fchip" data-a="gf" data-k="${k}" aria-pressed="${f === k}">${t} ${k === 'all' ? v.length : v.filter(x => vehKind(x) === k).length}</button>`).join('')}</div>` +
      order.map(g => `<div class="ghead">${ibox('building', 't-yellow')}${esc(garageName(g))}<span class="m">${groups[g].length} vehicle${groups[g].length > 1 ? 's' : ''}</span></div><div class="grid wide">${groups[g].map(card).join('')}</div>`).join('') +
      (add ? `<div class="ghead">${ibox('building', 't-gray')}Empty garages<span class="m">${free.length}</span><span class="r">Xeno recipe · one vehicle per empty garage</span></div><div class="grid wide">${add}</div>` : '');
  }

  const PAINT = [['body', 'Body colour'], ['finish', 'Finish'], ['wheel', 'Wheels'], ['interior', 'Interior'], ['stitching', 'Stitching']];
  function viewVehicle(x, n) {
    const img = assetFind(x.model), glb = assetFind(x.model, /\.glb$/i), canEdit = !!x.model;
    const free = (S.data.mega?.garages || []).filter(g => g.state === 'free');
    const sel = (id, label, opts) => `<select class="vinput" id="${id}" aria-label="${esc(label)}"><option value="">${esc(label)} (fitted)</option>${opts}</select>`;
    const mods = (x.gameParts || []).map((p, i) => `<div class="mod"><span class="n" title="${esc(p.name)}">${esc(p.title || p.name)}</span>
      ${p.alternatives.length ? sel(`gp-${n}-${i}`, p.title || p.name, p.alternatives.map(a => `<option value="${esc(a.name)}">${esc(a.title || a.name)}</option>`).join('')) : '<span class="n">no other choice</span>'}
      ${btn('Change', 'vehpart', 'small', `data-model="${esc(x.model)}" data-from="${esc(p.name)}" data-sel="gp-${n}-${i}"`, !p.alternatives.length || !canEdit)}</div>`).join('');
    const parts = (x.parts || []).map((p, i) => `<div class="mod"><span class="n" title="${esc(p.name)}">${esc(p.title || p.name)}</span>
      ${p.alternatives.length ? sel(`vp-${n}-${i}`, p.title || p.name, p.alternatives.map((a, k) => `<option value="${esc(a)}">${esc((p.altTitles || [])[k] || a)}</option>`).join('')) : '<span class="n">no known variant</span>'}
      ${btn('Change', 'vehpart', 'small', `data-model="${esc(x.model)}" data-from="${esc(p.name)}" data-sel="vp-${n}-${i}"`, !p.alternatives.length || !canEdit)}</div>`).join('');
    const cond = [x.origin ? 'Obtained: ' + x.origin : '', (x.detached || []).length ? 'Detached parts: ' + x.detached.join(', ') : '',
      (x.condition || []).length ? 'Damaged parts: ' + x.condition.map(c => c[0] + ' ' + c[1]).join(', ') : 'No damaged part'].filter(Boolean);
    const line = t => `<div class="mod"><span class="n" style="grid-column:1/-1;white-space:normal">${esc(t)}</span></div>`;
    const notes = store.get('notes', {})[x.vid || x.model] || '';
    const fitted = (x.gameParts || []).length, slots = (x.gameParts || []).length + (x.parts || []).length;
    return `<div class="crumb"><button type="button" data-a="garage">Garage</button>${ico('chev')}<span>${esc(garageName(x.garage))}</span>${ico('chev')}<span>${esc(x.title)}</span></div>
      <div class="vdet"><div><div class="stage" ${img ? `style="background:url('${img}') center/cover"` : ''}>${glb ? `<canvas id="vstage3d" class="st3d" data-src="${glb}" title="Drag to turn, wheel to zoom"></canvas>` : img ? '' : ico('car', 120)}
          <div class="stbtns"><button type="button" class="viewbtn" data-a="caredit" data-i="${n}" ${x.model ? '' : 'disabled'}>${ico('wrench')}Car editor</button>
          <button type="button" class="viewbtn" ${glb ? `data-a="view3d" data-src="${glb}" data-title="${esc(x.title)}"` : 'disabled title="Export this model from OpenVI-CE into Documents\\GTA 6 Data to see it in 3D"'}>${ico('box')}Full screen</button></div></div>
        <div class="sect"><div class="sh">${ibox('file', 't-slate')}Plate<span class="m">8 characters max: letters, digits, spaces</span></div>
          <div class="mod">${plate(x.plate)}<input class="vinput mono" id="pl-${n}" value="${esc((x.plate || '').trimEnd())}" maxlength="8" aria-label="Plate">${btn('Change', 'plate', 'small', `data-model="${esc(x.model)}" data-i="${n}"`, !canEdit)}</div></div>
        <div class="sect"><div class="sh">${ibox('wrench', 't-orange')}Condition<span class="r">read only</span></div>${cond.map(line).join('')}</div>
        <div class="sect"><div class="sh">${ibox('file', 't-gray')}Notes<span class="m">kept on this PC only, never in the save</span></div><div style="padding:10px 16px"><textarea class="vinput" id="vnote" data-key="${esc(x.vid || x.model)}" rows="3" style="width:100%;height:auto;padding:8px 12px;resize:vertical" placeholder="Your notes about this vehicle">${esc(notes)}</textarea></div></div></div>
      <div><h1>${esc(x.title)}</h1><div class="meta">${esc(x.model || 'unknown model')}${x.kind ? ' · ' + esc(x.kind) : ''} · ${esc(x.state)}${x.provenance ? ' · ' + esc(x.provenance) : ''} ${x.active ? '<span class="badge ok">Active</span>' : ''}</div>
        <div class="sect"><div class="sh">${ibox('palette', 't-pink')}Colours<span class="m">${Object.keys(x.paint || {}).length} paint slots · names from OpenVI-CE</span><span class="r">not tested in game</span></div>${PAINT.filter(([k]) => x.paint?.[k]).map(([k, t]) => { const cur = x.paint[k], cat = S.data.paintCatalog?.[k] || [];
          return `<div class="mod"><span class="n">${t}</span><select class="vinput" id="pt-${n}-${k}" aria-label="${t}">${cat.map(([h, nm]) => `<option value="${h}" ${h === cur.hex ? 'selected' : ''}>${esc(nm)}</option>`).join('')}</select>
          ${btn('Change', 'vehpaint', 'small', `data-vid="${esc(x.vid)}" data-title="${esc(x.title)}" data-part="${k}" data-cur="${cur.hex}" data-sel="pt-${n}-${k}"`, !x.vid)}</div>`; }).join('') || line('No colour item under this vehicle')}</div>
        <div class="sect"><div class="sh">${ibox('wrench', 't-blue')}Mods<span class="m">${fitted} / ${slots} slots · game names</span><span class="r">Test one change in game first</span></div>${mods || line(x.state === 'pending' ? 'To collect in game' : 'No recognised mod')}</div>
        ${parts ? `<div class="sect"><div class="sh">${ibox('box', 't-slate')}Other parts<span class="m">${x.parts.length}</span></div>${parts}</div>` : ''}
        <div class="sect"><div class="sh">${ibox('move', 't-yellow')}Move to another garage<span class="r">not tested in game</span></div>
          <div class="mod"><span class="n">Now: ${esc(garageName(x.garage))}</span>${free.length ? `<select class="vinput" id="mv-${n}" aria-label="Target garage">${free.map(g => `<option value="${g.id}">${esc(garageName(g.id))}</option>`).join('')}</select>` : '<span class="n">no empty garage with a known profile</span>'}
          ${btn('Move', 'vehmove', 'small', `data-vid="${esc(x.vid)}" data-title="${esc(x.title)}" data-sel="mv-${n}"`, !free.length || !x.vid)}</div></div>
        <div class="vacts"><button type="button" class="vbtn" disabled title="The game keeps one vehicle per model (rule checked by the add tool): a copy would be refused">${ico('copy')}Duplicate</button>
          ${btn('Remove', 'vehremove', 'danger', `data-vid="${esc(x.vid)}" data-title="${esc(x.title)}" title="Not tested in game. The active vehicle can't be removed"`, !x.vid || x.active)}</div></div></div>`;
  }

  function viewProperties() {
    const p = S.data?.properties || [], g = S.data?.reports?.gangs || [], f = S.pf;
    const list = p.filter(x => f === 'all' || (f === 'owned' ? x.owned : !x.owned));
    return head('Properties', p.filter(x => x.owned).length + ' of ' + p.length + ' properties owned, and gang sites. Read only') +
      `<div class="filters">${[['all', 'All'], ['owned', 'Owned'], ['missing', 'Not owned']].map(([k, t]) => `<button type="button" class="fchip" data-a="pf" data-k="${k}" aria-pressed="${f === k}">${t}</button>`).join('')}</div>
      <div class="grid wide">${list.map(x => { const img = assetFind(x.name);
        return `<div class="gc"><div class="pic dark" ${img ? `style="background-image:url('${img}')"` : ''}>${img ? '' : ico('building', 40)}</div><div class="body"><div class="nm">${esc(x.title)}</div><div class="sb mono">${esc(x.name)}</div></div>
        <div class="ft">${x.owned ? '<span class="badge ok">Owned</span>' : '<span class="badge no">Not owned</span>'}${x.kind ? `<span class="badge">${esc(x.kind)}</span>` : badge(x.title && !x.title.startsWith('Impound') ? 'named' : 'unk')}</div></div>`; }).join('')}</div>
      <h2 class="sec">Gang sites</h2><p class="sec">${g.filter(x => x.robbed).length} / ${g.length} robbed</p><div class="lst">${g.map(x => `<div class="li">${ibox('flag', 't-red')}<div><div class="t">${esc(x.place)}</div><div class="d">${esc(x.gang)}</div></div><span class="badge ${x.robbed ? 'ok' : 'test'}">${x.robbed ? 'Robbed' : 'To do'}</span><span></span></div>`).join('')}</div>`;
  }

  const OVIEWS = [['saved', 'Saved outfits'], ['owned', 'Wardrobe'], ['add', 'To restore'], ['game', 'Game catalog'], ['xeno', 'Modded outfits'], ['masks', 'Special masks']];
  function xenoPanel() {
    const m = S.data?.mega; if (!m) return '';
    const who = S.char === 0 ? 'lucia' : 'jason', pk = m.pack[who] || [], tg = m.targets[who] || [];
    return `<div class="box pad"><p class="sub" style="margin-bottom:12px">Xeno pack (confirmed on PS5 by them), costumes, masks and Save Garage looks. Written into a free outfit slot or over an outfit already modded, never over your own. If a mask comes off, put the outfit in your car trunk and wear it from there</p>
      ${tg.length ? `<div class="mod" style="padding:8px 0"><span class="n">Outfit</span><select class="vinput" id="xo-pack" aria-label="Pack outfit">${packOptions(who, pk)}</select><span></span></div>${packPreview(who, pk)}
      <div class="mod" style="padding:8px 0"><span class="n">Into</span><select class="vinput" id="xo-target" aria-label="Target slot">${tg.map(t => `<option value="${esc(t.key)}">${t.empty ? 'Free slot (new outfit)' : t.title ? esc(t.title) + ' (already modded)' : 'Outfit ' + ((t.num ?? 0) + 1)} · ${esc(t.key)}</option>`).join('')}</select>${btn('Write', 'xeno', 'small primary')}</div>${fillBtn(who, tg)}`
      : '<p class="note">No free slot: every outfit is one of yours. Delete one in game to make room</p>'}</div>`;
  }
  // 13/12 : masques qui ne sont pas des objets, 3 au plus sur la roue d'equipement de chaque perso (mask_wheel.py)
  const MASKS0 = {jason:['6fa0a94b','c0de3d00','b6f2da7a'], lucia:['796bab68','7f442986']};
  const masksOf = who => S.masks[who] || (S.masks[who] = [...MASKS0[who]]);
  function viewMasks(c) {
    const who = whoOf(c), all = S.data?.mega?.masks?.[who] || [], on = masksOf(who), q = S.q.trim().toLowerCase();
    const list = all.filter(m => !q || (m.title + ' ' + m.model + ' ' + m.hex).toLowerCase().includes(q));
    return head(c.name + '’s special masks', 'Masks the wardrobe can’t list. Put up to 3 on the equipment wheel, then wear them over any outfit. They take the place of the masks on the wheel now: your own stay in the wardrobe', charSeg()) +
      `<div class="toolbar" style="margin-bottom:12px"><label class="sr" for="q">Search</label><input class="input" id="q" placeholder="Search" value="${esc(S.q)}" style="width:240px"><span class="muted">${on.length} of 3 picked</span>${btn('Put on the wheel', 'wheel', 'small primary', `data-who="${who}"`, !on.length)}</div>
      <p class="note" style="margin-bottom:12px">Seen working this way on a PS5: the black surgical mask and the black 3-hole ski mask. The werewolf only hides the hair</p>
      <div class="swg" style="max-height:none" role="group" aria-label="Masks">${list.map(m => `<button type="button" data-a="mpick" data-who="${who}" data-k="${m.hex}" aria-pressed="${on.includes(m.hex)}">${thumb(who, m.hex)}<span>${esc(m.title)}</span></button>`).join('') || '<p class="empty">No mask found</p>'}</div>`;
  }
  function viewOutfitsPage() {
    const c = ch(); if (!c) return loadingView();
    const seg = `<div class="filters" role="group" aria-label="Outfits view">${OVIEWS.map(([k, t]) => `<button type="button" class="fchip" data-a="oview" data-k="${k}" aria-pressed="${S.oview === k}">${esc(t)}</button>`).join('')}</div>`;
    let body;
    if (S.oview === 'saved') body = viewOutfits();
    else if (S.oview === 'xeno') body = head(c.name + '’s modded outfits', 'Costumes, masks and modded outfits') + xenoPanel();
    else if (S.oview === 'masks') body = viewMasks(c);
    else { S.view = S.oview; body = viewWardrobe(); }
    return body.replace('</header>', '</header>' + seg);
  }

  function viewMissions() {
    const m = S.data?.reports?.missions; if (!m) return head('Missions', 'Not read in this save');
    const f = S.mf;
    const card = (x, done) => { const img = assetFind('mission_' + x.hex) || (x.name ? assetFind(x.name) : null);
      return `<div class="gc"><div class="pic dark" ${img ? `style="background-image:url('${img}')"` : ''}>${img ? '' : ico('flag', 40)}</div><div class="body"><div class="nm">${esc(x.name || 'Unnamed mission')}</div><div class="sb mono">${esc(x.hex)}</div></div>
        <div class="ft">${done ? '<span class="badge ok">Done</span>' : '<span class="badge test">Discovered</span>'}${badge(x.name ? 'named' : 'unk')}</div></div>`; };
    const KIND = [['story', 'Story'], ['side', 'Side'], ['other', 'Other']];
    const sect = (t, items) => items.length ? `<div class="ghead">${ibox('flag', 't-indigo')}${esc(t)}<span class="m">${items.length}</span></div><div class="grid">${items.join('')}</div>` : '';
    let body = '';
    if (f !== 'pending') for (const [k, t] of KIND) if (f === 'all' || f === k) body += sect(t + ' · done', m.done.filter(x => x.kind === k).map(x => card(x, true)));
    if (f === 'all' || f === 'pending') body += sect('Discovered, not done yet', m.pending.map(x => card(x, false)));
    const FIL = [['all', 'All'], ['story', 'Story'], ['side', 'Side'], ['other', 'Other'], ['pending', 'Not done']];
    const pct = m.total ? Math.round(m.done.length / m.total * 100) : 0;
    return head('Missions', fmt(m.done.length) + ' done · ' + fmt(m.pending.length) + ' discovered, not done · ' + m.named + ' / ' + m.total + ' named. Read only') +
      `<div class="filters">${FIL.map(([k, t]) => `<button type="button" class="fchip" data-a="mf" data-k="${k}" aria-pressed="${f === k}">${t}</button>`).join('')}</div>
      <div class="progress-line"><i style="width:${pct}%"></i></div>${body || '<div class="box pad"><p class="sub">Nothing here</p></div>'}`;
  }

  function viewCollectibles() {
    const r = S.data?.reports || {}, coll = r.collectibles || [], looks = r.looks || [], items = r.collectItems || {};
    const found = coll.reduce((a, c) => a + c[1], 0), total = coll.reduce((a, c) => a + c[2], 0);
    const todo = (r.lookItems || []).filter(x => !x.got);
    if (S.cset && items[S.cset]) {
      const c = coll.find(x => x[0] === S.cset) || [S.cset, 0, 0], list = items[S.cset].filter(([, f]) => S.cf === 'all' || (S.cf === 'found') === f);
      return `<div class="crumb"><button type="button" data-a="cset" data-k="">Collectibles</button>${ico('chev')}<span>${esc(S.cset)}</span></div>` +
        head(S.cset, c[1] + ' / ' + c[2] + ' found. Stat counters are not changed: test on your console first', btn('Mark all found', 'collset', 'primary', `data-k="${esc(S.cset)}"`, c[1] >= c[2])) +
        `<div class="progress-line"><i style="width:${c[2] ? Math.round(c[1] / c[2] * 100) : 0}%"></i></div>
        <div class="filters">${[['all', 'All'], ['found', 'Found'], ['missing', 'Not found']].map(([k, t]) => `<button type="button" class="fchip" data-a="cf" data-k="${k}" aria-pressed="${S.cf === k}">${t}</button>`).join('')}</div>
        <div class="lst">${list.slice(0, S.limit).map(([name, f]) => `<div class="li">${ibox('gem', f ? 't-teal' : 't-gray')}<div><div class="t mono">${esc(name)}</div></div><span class="badge ${f ? 'ok' : 'no'}">${f ? 'Found' : 'Not found'}</span>${btn(f ? 'Mark not found' : 'Mark found', 'coll1', 'small', `data-k="${esc(name)}" data-f="${f ? 0 : 1}"`)}</div>`).join('')}</div>${more(list)}`;
    }
    return head('Collectibles', fmt(found) + ' / ' + fmt(total) + ' found. Open a set to mark items found', btn('Complete all (100% preset)', 'sgpart', 'primary', 'data-parts="completion"')) +
      `<div class="progress-line"><i style="width:${total ? Math.round(found / total * 100) : 0}%"></i></div>
      <div class="grid">${coll.map(c => { const img = assetFind('set_' + c[0].replace(/\W+/g, '_').toLowerCase());
        return `<div class="gc click" data-a="cset" data-k="${esc(c[0])}" role="button" tabindex="0"><div class="pic dark" ${img ? `style="background-image:url('${img}')"` : ''}>${img ? '' : ico('gem', 40)}</div><div class="body"><div class="nm">${esc(c[0])}</div><div class="sb">${c[1]} / ${c[2]} found</div><div class="progress-line" style="margin:8px 0 0"><i style="width:${c[2] ? Math.round(c[1] / c[2] * 100) : 0}%"></i></div></div></div>`; }).join('')}</div>
      <h2 class="sec">Unique looks</h2><p class="sec">Stored with the collectibles. Unlocking a look is not tested yet</p>
      <div class="lst">${looks.map(l => `<div class="li noicon"><div class="t">${esc(l[0])}</div><span class="v num">${l[1]} / ${l[2]}</span><span></span></div>`).join('')}</div>
      <div style="display:flex;gap:8px;margin-top:12px"><select class="vinput" id="look-sel" aria-label="Look">${todo.map(x => `<option value="${esc(x.name)}">${esc(x.type)} · ${esc(x.name.replace('uniquelook', ''))}</option>`).join('')}</select>${btn('Unlock this look', 'look', 'small', '', !todo.length)}</div>`;
  }

  function viewTrophies() {
    const list = S.data?.reports?.challenges || [];
    const done = list.reduce((a, c) => a + c.done, 0), total = list.reduce((a, c) => a + c.total, 0);
    return head('Trophies', done + ' / ' + total + ' challenges done. A locked cheat code seems to need the whole category (10 / 10)', btn('Mark the 54 profile awards done', 'sgpart', 'primary', 'data-parts="awards"')) +
      `<div class="progress-line"><i style="width:${total ? Math.round(done / total * 100) : 0}%"></i></div>
      <div class="lst">${list.map(c => `<div class="li">${ibox('trophy', c.done === c.total ? 't-yellow' : 't-gray')}<div><div class="t">${c.theme ? esc(c.theme) : `<span class="mono">${esc(c.hex)}</span>`}</div>${pips(c.done, c.total)}</div><span class="v">${c.cheats ? c.cheats + ' cheat code' + (c.cheats > 1 ? 's' : '') + ' waiting' : ''}</span><span class="v num">${c.done} / ${c.total}</span></div>`).join('')}</div>`;
  }

  function viewWorld() {
    const r = S.data?.reports || {};
    const pos = viewPosition().replace(/^<header class="ph">[\s\S]*?<\/header>/, '');
    const li = (icon, tint, t, d, b, v) => `<div class="li">${ibox(icon, tint)}<div><div class="t">${t}</div><div class="d">${d}</div></div>${b}<span class="v num">${v}</span></div>`;
    return head('World and time', 'Map, time and where the characters stand') +
      `<div class="lst">${li('globe', 't-teal', 'Map revealed', 'Areas discovered', badge('obs'), r.map ? r.map[0] + ' / ' + r.map[1] : '—')}
        ${li('globe', 't-gray', 'Weather', 'Not found in the save yet', badge('unk'), '—')}</div>` + timePanel() + `
      <h2 class="sec">Position</h2><p class="sec">Changes the player position and the respawn point together. Not tested in game yet</p>` + pos;
  }

  // 03/12 : date, heure et saison (tools/time_set.py). Les deux copies de la date sont changees ensemble
  const p2 = n => String(n).padStart(2, '0');
  const TF = [['hour', 'Hour', 0, 23], ['minute', 'Minute', 0, 59], ['second', 'Second', 0, 59], ['day', 'Day', 1, 31], ['month', 'Month', 1, 12], ['year', 'Year', 1970, 2100]];
  const daysIn = (m, y) => new Date(y, m, 0).getDate();
  function timeCur() { const t = S.data?.time; return t ? {...t, ...(S.tp || {})} : null; }
  function timePanel() {
    const t0 = S.data?.time, t = timeCur();
    if (!t0) return `<h2 class="sec">Date and time</h2><p class="sec">Not read from this save</p>`;
    const ch = TF.some(([k]) => t[k] !== t0[k]) || t.season !== t0.season;
    const MON = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
    const row = ([k, lab, lo, hi]) => { const max = k === 'day' ? daysIn(t.month, t.year) : hi, v = t[k];
      return `<div class="li">${ibox(k === 'year' || k === 'month' || k === 'day' ? 'history' : 'history', t[k] !== t0[k] ? 't-indigo' : 't-gray')}<div><div class="t">${lab}</div><div class="d">${lo} to ${max}</div></div>
        <span>${t[k] !== t0[k] ? '<span class="badge test">Changed</span>' : badge('obs')}</span>
        <div class="step"><button type="button" data-a="tstep" data-k="${k}" data-d="-1" aria-label="Lower ${lab}" ${locked() ? 'disabled' : ''}>−</button><span class="val">${k === 'month' ? MON[v - 1] : k === 'year' ? v : p2(v)}</span><button type="button" data-a="tstep" data-k="${k}" data-d="1" aria-label="Raise ${lab}" ${locked() ? 'disabled' : ''}>+</button></div></div>`; };
    const PRE = [['Morning', 8], ['Noon', 12], ['Evening', 18], ['Night', 0]];
    return `<h2 class="sec">Date and time</h2><p class="sec">Now ${p2(t0.day)}/${p2(t0.month)}/${t0.year} ${p2(t0.hour)}:${p2(t0.minute)}:${p2(t0.second)}. Both copies of the date in the save change together. Not tested in game yet</p>
      <div style="display:flex;flex-wrap:wrap;gap:8px;margin-bottom:12px">${PRE.map(([l, h]) => `<button type="button" class="vbtn ghost sm" data-a="tpre" data-h="${h}" ${locked() ? 'disabled' : ''}>${l} · ${p2(h)}:00</button>`).join('')}</div>
      <div class="lst">${TF.map(row).join('')}
        <div class="li">${ibox('globe', t.season !== t0.season ? 't-indigo' : 't-teal')}<div><div class="t">Season</div><div class="d">Only the two values seen in saves. It does not follow the month</div></div>
          <span>${t.season !== t0.season ? '<span class="badge test">Changed</span>' : badge('obs')}</span>
          <div class="vseg">${['autumn', 'winter'].map(x => `<button type="button" data-a="tseason" data-k="${x}" class="${t.season === x ? 'on' : ''}" aria-pressed="${t.season === x}" ${locked() ? 'disabled' : ''}>${x[0].toUpperCase() + x.slice(1)}</button>`).join('')}</div></div></div>
      <div style="display:flex;gap:8px;justify-content:flex-end;margin-top:12px">${btn('Cancel', 'treset', 'ghost', '', !ch)}${btn('Apply', 'tapply', 'primary', '', !ch || locked())}</div>`;
  }

  function modal() {
    if (S.modal === 'restore') {
      const e = S.data?.edits || [];
      return `<div class="power" role="dialog" aria-modal="true" aria-labelledby="rp"><div class="power-card" style="text-align:left;max-width:640px;width:100%">
        <h2 id="rp">Restore points</h2><p class="sub" style="margin:6px 0 16px">Go back to any point. Undone changes can be redone until you make a new one</p>
        <div class="lst" style="max-height:50vh;overflow:auto">${[...e.map((x, i) => [i + 1, x.label]).reverse(), [0, 'Your save as imported, no change']].map(([k, l]) => `<div class="li">${ibox(k ? 'history' : 'save', k ? 't-slate' : 't-green')}<div><div class="t">${esc(l)}</div><div class="d">${k ? 'After change ' + k : 'Start'}</div></div><span></span>${k === e.length ? '<span class="badge ok">Now</span>' : btn('Go back here', 'rpgo', 'small', `data-n="${e.length - k}"`)}</div>`).join('')}</div>
        <div style="display:flex;gap:8px;justify-content:flex-end;margin-top:16px">${btn('Close', 'modalx', 'ghost')}</div></div></div>`;
    }
    if (S.modal === '3d') return `<div class="power" role="dialog" aria-modal="true" aria-labelledby="v3"><div class="power-card" style="text-align:left;max-width:1000px;width:100%">
      <div style="display:flex;align-items:center;gap:12px"><h2 id="v3">${esc(S.m3d?.title || 'Model')}</h2><span class="sub" id="v3info">${esc(S.m3d?.info || 'Loading…')}</span><span style="margin-left:auto">${btn('Close', 'modalx', 'ghost')}</span></div>
      <canvas id="v3c" style="width:100%;height:60vh;margin-top:12px;border-radius:8px;cursor:grab;display:block"></canvas><p class="sub" style="margin-top:8px;font-size:12px">Drag to turn, wheel to zoom. Colours only, no textures</p></div></div>`;
    return '';
  }

  function loadingView() { return `<div class="empty"><span class="spinner" style="display:inline-block"></span><p style="margin-top:12px">Reading the save</p></div>`; }

  // 03/12 : 3D dans la fiche du vehicule. Le canvas WebGL est garde d'un rendu a l'autre (sinon le modele se rechargerait a chaque rafraichissement).
  const st3d = {src:null, cv:null, stop:null};
  function mountStage3d() {
    const ph = root.querySelector('#vstage3d');
    if (!ph) { if (st3d.cv) { st3d.stop?.(); Object.assign(st3d, {src:null, cv:null, stop:null}); } return; }
    if (st3d.cv && st3d.src === ph.dataset.src) { ph.replaceWith(st3d.cv); return; }
    st3d.stop?.();
    const cv = ph; Object.assign(st3d, {src:ph.dataset.src, cv, stop:null});
    window.GLBView?.(cv, cv.dataset.src).then(s => { if (st3d.cv === cv) st3d.stop = s; else s(); }).catch(() => { cv.remove(); });
  }
  function openCarEditor(n) {
    const v = n === undefined ? null : S.data?.vehicles?.[n];
    window.CarEditor?.open({model:v?.model || '', title:v?.title || '', vehicle:v, readOnly:preview(), vehicles:S.data?.vehicles || [], assets:S.assets || [],
      apply:(op, args, label) => apply(op, args, label), toast:msg => toast(msg),
      refresh:async m => (S.data?.vehicles || []).find(x => x.model === m) || null});
  }
  function render() {
    const focus = document.activeElement, fid = focus?.id, sel = focus && 'selectionStart' in focus ? [focus.selectionStart, focus.selectionEnd] : null;
    const oldMain = root.querySelector('.vmain'), keep = oldMain && S.lastView === S.tab + '|' + S.veh ? oldMain.scrollTop : 0;
    if (S.offline) { root.innerHTML = `<div class="empty"><h1 style="font-size:20px;font-weight:500">The editor is not responding</h1><p class="sub" style="margin-top:8px">Restart it on the PC, then reload this page</p></div>`; return; }
    if (!S.ps) { root.innerHTML = loadingView(); return; }
    const views = {overview:viewOverview, changes:viewChanges, people:viewPeople, stats:viewStats, abilities:viewAbilities, cheats:viewCheats, money:viewMoney, weapons:viewWeapons,
      garage:viewGarage, properties:viewProperties, outfits:viewOutfitsPage, missions:viewMissions, collectibles:viewCollectibles, trophies:viewTrophies, world:viewWorld,
      console:viewConsole, sg:viewSg, mega:viewMega, send:viewSend, hex:viewHex, wardrobe:viewWardrobe, body:viewBody, position:viewPosition, ammo:viewAmmo, vehicles:viewVehicles, reports:viewReports};
    const needData = !['console', 'overview'].includes(S.tab) && !S.data;
    root.innerHTML = `<div class="vshell">${topbar()}${banner()}<div class="vbody">${side()}<main class="vmain" aria-busy="${!!S.busy || S.loading}">${S.busy ? `<div class="vbusy" role="status"><span class="spinner"></span>${esc(S.busy)}</div>` : ''}${needData ? loadingView() : (views[S.tab] || viewOverview)()}
      ${S.data?.errors?.length ? `<p class="untested" style="margin-top:24px">Unread parts: ${esc(S.data.errors.join(' · '))}</p>` : ''}</main></div>${bottombar()}</div>${power()}${modal()}${S.toast ? `<div class="vtoast" role="status">${esc(S.toast)}</div>` : ''}`;
    S.lastView = S.tab + '|' + S.veh;
    mountStage3d();
    window.LookPreview?.place(root);
    window.SGFrame?.place(root, preview() ? 'preview' : S.slot, {toast, pulled:label => { toast(label + ' · added to the copy'); void loadData(true); }});
    if (keep) root.querySelector('.vmain').scrollTop = keep;
    if (fid) { const el = document.getElementById(fid); if (el) { el.focus({preventScroll:true}); if (sel && el.setSelectionRange) try { el.setSelectionRange(...sel); } catch { /* type number */ } } }
  }

  // ---------- événements ----------
  root.addEventListener('click', e => {
    const t = e.target.closest('[data-tab],[data-char],[data-view],[data-a]');
    if (!t || t.disabled) return;
    if (t.dataset.tab) { if (t.dataset.tab === 'sg' && S.tab !== 'sg') window.SGFrame?.enter(preview() ? 'preview' : S.slot); S.tab = t.dataset.tab; S.veh = null; S.gq = ''; S.limit = 120; S.openSwap = ''; render(); return; }
    if (t.dataset.char) { S.char = Number(t.dataset.char); S.slotFilter = ''; S.limit = 120; render(); return; }
    if (t.dataset.view) { S.view = t.dataset.view; S.limit = 120; render(); return; }
    const a = t.dataset.a, c = ch(), val = id => document.getElementById(id)?.value;
    if (a === 'adv') { S.adv = !S.adv; render(); return; }
    // 03/12 : cadre Vice
    if (a === 'goto') {
      S.tab = t.dataset.page; S.veh = null; S.gq = ''; S.limit = 120;
      if (t.dataset.oview) S.oview = t.dataset.oview;
      if (t.dataset.ci) S.char = Number(t.dataset.ci);
      if (t.dataset.q !== undefined) { S.q = t.dataset.q; S.slotFilter = ''; }
      if (t.dataset.sq) S.statQ = t.dataset.sq;
      render(); return;
    }
    if (a === 'veh') { S.tab = 'garage'; S.veh = Number(t.dataset.i); S.gq = ''; render(); return; }
    if (a === 'garage') { S.veh = null; render(); return; }
    if (a === 'oview') { S.oview = t.dataset.k; S.q = ''; S.slotFilter = ''; S.limit = 120; render(); return; }
    if (a === 'mf') { S.mf = t.dataset.k; render(); return; }
    if (a === 'lvstep' || a === 'lvmax') {
      const keys = a === 'lvmax' ? chars().flatMap(x => LEVELS.map(([w]) => x.id + ':' + w)) : [t.dataset.k];
      for (const k of keys) {
        const i = k.lastIndexOf(':'), cur = levelOf(k.slice(0, i), k.slice(i + 1));
        if (cur === null) continue;
        const v = a === 'lvmax' ? 10 : Math.max(0, Math.min(10, (S.pend[k] ?? cur) + Number(t.dataset.d)));
        if (v === cur) delete S.pend[k]; else S.pend[k] = v;
      }
      render(); return;
    }
    if (a === 'lvapply') {
      void (async () => {
        for (const [k, v] of Object.entries(S.pend)) { const i = k.lastIndexOf(':'); await apply('level', {owner:k.slice(0, i), what:k.slice(i + 1), value:v}, 'Changing levels'); }
        S.pend = {}; render();
      })(); return;
    }
    if (a === 'tstep' || a === 'tpre') {
      const tm = timeCur(); if (!tm) return;
      if (a === 'tpre') Object.assign(tm, {hour:Number(t.dataset.h), minute:0, second:0});
      else {
        const [k, , lo, hi0] = TF.find(f => f[0] === t.dataset.k), hi = k === 'day' ? daysIn(tm.month, tm.year) : hi0;
        const v = tm[k] + Number(t.dataset.d);
        tm[k] = v > hi ? lo : v < lo ? hi : v;
      }
      tm.day = Math.min(tm.day, daysIn(tm.month, tm.year));
      S.tp = Object.fromEntries([...TF.map(f => f[0]), 'season'].filter(k => tm[k] !== S.data.time[k]).map(k => [k, tm[k]]));
      render(); return;
    }
    if (a === 'tseason') { S.tp = {...(S.tp || {}), season:t.dataset.k}; if (S.tp.season === S.data?.time?.season) delete S.tp.season; render(); return; }
    if (a === 'treset') { S.tp = null; render(); return; }
    if (a === 'tapply') {
      const tm = timeCur(); if (!tm) return;
      const args = Object.fromEntries(TF.map(f => [f[0], tm[f[0]]]));
      if (tm.season !== S.data.time.season) args.season = tm.season;
      void apply('time_set', args, 'Changing the in-game time').then(() => { S.tp = null; render(); }); return;
    }
    if (a === 'abimax') { const k = t.dataset.k, i = k.lastIndexOf(':'); void apply('level', {owner:k.slice(0, i), what:k.slice(i + 1), value:10}, 'Setting to max'); return; }
    if (a === 'sgtog') { const k = t.dataset.k; if (S.sg.has(k)) S.sg.delete(k); else S.sg.add(k); render(); return; }
    if (a === 'sgall') { SGP.forEach(([k]) => S.sg.add(k)); render(); return; }
    if (a === 'sgearly') { S.sgEarly = !S.sgEarly; render(); return; }
    if (a === 'sgapply') {
      const parts = [...S.sg].filter(k => k !== 'wallet');
      void (async () => {
        if (parts.length) await apply('sg_max', {parts, cheatsEarly:S.sgEarly, luciaMuscle:S.sg.has('world') ? S.sgLm : undefined}, 'Applying presets');
        if (S.sg.has('wallet')) {
          const changes = (S.data?.money?.items || []).filter(i => i.kind === 'cash' && i.max && i.value !== i.max)
            .map(i => ({src:i.src, inv:i.inv, idx:i.idx, value:i.value, newValue:i.max, label:i.owner + ' ' + i.label}));
          if (changes.length) await apply('money', {changes}, 'Filling the wallets'); else toast('Wallets already full');
        }
      })(); return;
    }
    if (a === 'sgpart') { void apply('sg_max', {parts:t.dataset.parts.split(',')}, 'Applying'); return; }
    if (a === 'moset' || a === 'moadd') {
      const el = document.getElementById('mo-' + t.dataset.i), it = S.data?.money?.items?.[Number(t.dataset.i)];
      if (!el || !it) return;
      const cap = it.max || 8000000, cur = Number(String(el.value).replace(/[\s ,]/g, '')) || 0;
      el.value = String(Math.min(cap, a === 'moset' ? Number(t.dataset.v) : cur + Number(t.dataset.v))); return;
    }
    if (a === 'view3d') { open3d(t.dataset.src, t.dataset.title); return; }
    if (a === 'previewtog') {
      void (async () => { try { S.ps = await post('preview', {on:!preview()}); S.data = null; S.dataKey = ''; S.slot = preview() ? 'preview' : ''; if (preview()) await loadData(true); } catch (err) { toast('Preview failed', err.detail); } render(); })(); return;
    }
    if (a === 'caredit') { openCarEditor(t.dataset.i === undefined ? undefined : Number(t.dataset.i)); return; }
    if (a === 'restorepts') { S.modal = 'restore'; render(); return; }
    if (a === 'modalx') { S.modal = ''; render(); return; }
    if (a === 'rpgo') {
      const n = Number(t.dataset.n); S.modal = '';
      void (async () => {
        S.busy = 'Going back ' + n + ' change' + (n > 1 ? 's' : ''); render();
        try { for (let k = 0; k < n; k++) await post('editor/undo', {slot:S.slot}); toast('Back to the restore point'); }
        catch (err) { toast(ERRORS[err.code] || 'Failed', err.detail); }
        finally { S.busy = ''; await loadData(true); }
      })(); return;
    }
    if (['wf', 'gf', 'pf', 'cf'].includes(a)) { S[a] = t.dataset.k; S.limit = 120; render(); return; }
    if (a === 'cset') { S.cset = t.dataset.k; S.cf = 'all'; S.limit = 120; render(); return; }
    if (a === 'collset') { void apply('collect_set', {category:t.dataset.k}, 'Marking the set found'); return; }
    if (a === 'coll1') { void apply('collect', {name:t.dataset.k, found:t.dataset.f === '1'}, 'Changing a collectible'); return; }
    if (a === 'vehmove') { void apply('veh_move', {vid:t.dataset.vid, garage:val(t.dataset.sel), title:t.dataset.title}, 'Moving the vehicle'); return; }
    if (a === 'vehpaint') {
      const sel = document.getElementById(t.dataset.sel), to = sel?.value;
      if (!to || to === t.dataset.cur) { toast('Pick another colour first'); return; }
      void apply('veh_paint', {vid:t.dataset.vid, part:t.dataset.part, to, title:t.dataset.title, colour:sel.options[sel.selectedIndex].text}, 'Changing the colour'); return;
    }
    if (a === 'vehremove') {
      if (!confirm('Remove ' + t.dataset.title + ' from the copy?\nThe original save stays on the PC, and Undo brings it back. Not tested in game.')) return;
      void apply('veh_remove', {vid:t.dataset.vid, title:t.dataset.title}, 'Removing the vehicle').then(() => { S.veh = null; render(); }); return;
    }
    if (a === 'sgsave') { store.set('preset', [...S.sg]); toast('Preset saved on this PC'); return; }
    if (a === 'sgload') { S.sg = new Set(store.get('preset', [])); render(); return; }
    if (a === 'more') { S.limit += 120; render(); return; }
    if (a === 'open') { S.openSwap = t.dataset.id; S.swapTo = ''; render(); return; }
    if (a === 'close') { S.openSwap = S.swapTo = ''; render(); return; }
    if (a === 'look') { S.look = S.look === t.dataset.k ? '' : t.dataset.k; render(); return; }
    if (a === 'swpick') { const g = t.closest('.swg'), y = g?.scrollTop || 0; S.swapTo = S.swapTo === t.dataset.k ? '' : t.dataset.k; render(); const n = root.querySelector('.swg'); if (n) n.scrollTop = y; return; }
    if (a === 'quit') { if (confirm('Quit the editor?')) void post('quit').then(() => { S.offline = true; render(); }).catch(() => {}); return; }
    if (['discover','pair','download','network','restore','cancel'].includes(a)) { void act(a); return; }
    if (a === 'console') { void act('console', {host:S.consoles[Number(t.dataset.i)].host}); return; }
    if (a === 'upload') { if (S.deleted) void act('upload'); return; }
    if (a === 'give') { void apply('give_item', {who:t.dataset.who, item:t.dataset.item, title:t.dataset.title}, 'Adding ' + t.dataset.title); return; }
    if (a === 'unlock_all') { void apply('unlock_all', {who:[t.dataset.who]}, 'Unlocking hidden clothing'); return; }
    if (a === 'add') { void apply('add_garment', {inv:c.inv, item:Number(t.dataset.item), title:t.dataset.title}, 'Adding to the wardrobe'); return; }
    if (a === 'swap') { void apply('outfit_swap', {owner:c.id, outfit:t.dataset.outfit, from:t.dataset.from, to:S.swapTo}, 'Replacing in the outfit'); S.openSwap = S.swapTo = ''; return; }
    if (a === 'strip') {
      const o = c.outfits.find(x => x.key === t.dataset.outfit);
      void apply('outfit_strip', {owner:c.id, outfit:o.key, keep:o.parts.filter(p => p.hex !== t.dataset.from).map(p => p.hex)}, 'Removing a piece'); return;
    }
    if (a === 'inject') {
      const codes = String(val('inj-' + t.dataset.outfit) || '').split(',').map(s => s.trim()).filter(Boolean);
      if (!codes.length) { toast('Enter at least one code'); return; }
      void apply('outfit_inject', {owner:c.id, outfit:t.dataset.outfit, add:codes}, 'Injecting into the outfit'); return;
    }
    const pOff = v => { const t = String(v || '').trim(); const n = /^0x/i.test(t) ? parseInt(t, 16) : parseInt(t, 10); return Number.isFinite(n) && n >= 0 ? n : null; };
    if (a === 'hexgo') { const o = pOff(val('hx-off')); if (o === null) { toast('Invalid offset'); return; } S.hexLen = 0; void hexLoad({offset:o}); return; }
    if (a === 'hexfind' || a === 'hexnext') {
      const q = String(val('hx-q') || ''); if (!q) { toast('Enter some text'); return; }
      S.hexLen = q.startsWith('hex:') ? q.slice(4).replace(/\s/g, '').length / 2 : new TextEncoder().encode(q).length;
      void hexLoad({find:q, after: a === 'hexnext' && S.hex?.hits?.length ? S.hex.hits[0] : -1}); return;
    }
    if (a === 'hexprev') { void hexLoad({offset:Math.max(0, S.hex.offset - 512)}); return; }
    if (a === 'hexnextpage') { void hexLoad({offset:S.hex.offset + 512}); return; }
    if (a === 'hexwrite') {
      const o = pOff(val('hx-woff')), t = String(val('hx-wtxt') || '');
      if (o === null || !t || !/^[ -~]+$/.test(t)) { toast('Invalid offset or text (plain characters only)'); return; }
      const hexs = [...new TextEncoder().encode(t)].map(x => x.toString(16).padStart(2, '0')).join('');
      void apply('hexwrite', {offset:o, hex:hexs}, 'Hex write').then(() => hexLoad({offset:o})); return;
    }
    if (a === 'plate') {
      const p = String(val('pl-' + t.dataset.i) || '').toUpperCase();
      if (!/^[A-Z0-9 ]{1,8}$/.test(p)) { toast('Plate: 1 to 8 characters, letters, digits or spaces'); return; }
      void apply('vehplate', {model:t.dataset.model, plate:p}, 'Changing the plate'); return;
    }
    if (a === 'look') { void apply('collect', {name:val('look-sel')}, 'Unlocking the look'); return; }
    if (a === 'restore_outfits') { void apply('outfit_restore', {owner:c.id, from:val('rs-from')}, 'Restoring outfits'); return; }
    if (a === 'kit') { void apply('kit_swap', {owner:c.id, outfit:t.dataset.outfit, from:t.dataset.from, to:val(t.dataset.sel)}, 'Changing the body kit'); return; }
    if (a === 'level') { void apply('level', {owner:t.dataset.owner, what:t.dataset.what, value:Number(val(`lv-${t.dataset.owner}-${t.dataset.what}`))}, 'Changing the level'); return; }
    if (a === 'stat') { void apply('stat', {stat:t.dataset.stat, item:t.dataset.item, owner:t.dataset.owner, value:val('st-' + t.dataset.i)}, 'Changing the stat'); return; }
    if (a === 'ammo') { void apply('ammo', {inv:c.inv, ammo:t.dataset.ammo, qty:Number(val('am-' + t.dataset.i))}, 'Changing ammo'); return; }
    if (a === 'tp') { void apply('teleport', {from:t.dataset.from}, 'Changing position'); return; }
    if (a === 'tpxyz') {
      const [x, y, z] = ['x','y','z'].map(k => Number(val('tp-' + k)));
      if ([x, y, z].some(v => !Number.isFinite(v))) { toast('Enter three numbers'); return; }
      void apply('teleport', {x, y, z}, 'Changing position'); return;
    }
    if (a === 'momax') { const el = document.getElementById('mo-' + t.dataset.i); if (el) el.value = t.dataset.max; return; }
    if (a === 'money') {
      const items = S.data.money.items, changes = [];
      for (let n = 0; n < items.length; n++) {
        if (!document.getElementById('mo-' + n)) continue;
        const raw = String(val('mo-' + n) || '').replace(/[\s ,]/g, '');
        if (!/^-?\d+$/.test(raw) || Math.abs(Number(raw)) > 8000000) { toast('Invalid amount: whole number from -8,000,000 to 8,000,000'); return; }   // 09/12 : negatif permis
        if (Number(raw) !== items[n].value) changes.push({src:items[n].src, inv:items[n].inv, idx:items[n].idx, value:items[n].value, newValue:Number(raw), label:items[n].owner + ' ' + items[n].label});
      }
      if (!changes.length) { toast('No amount changed'); return; }
      void apply('money', {changes}, 'Changing money'); return;
    }
    if (a === 'sgmax') {
      const parts = ['completion','cheats','guns','ammo','world','garages','clothing','consumables','awards'].filter(k => document.getElementById('sg-' + k)?.checked);
      if (!parts.length) { toast('Pick at least one part'); return; }
      void apply('sg_max', {parts, cheatsEarly: !!document.getElementById('sg-early')?.checked, luciaMuscle: Number(val('sg-lmuscle'))}, 'Save Garage: applying'); return;
    }
    if (a === 'cosmo') { void apply('all_cosmetics', {story:!!document.getElementById('co-story')?.checked, shops:!!document.getElementById('co-shops')?.checked}, 'Adding every cosmetic item'); return; }
    if (a === 'stall') { void apply('free_stall', {}, 'Taking the stall clothes out'); return; }
    if (a === 'wheel') { void apply('mask_wheel', {who:t.dataset.who, ids:masksOf(t.dataset.who)}, 'Putting the masks on the wheel'); return; }
    if (a === 'mpick') { const l = masksOf(t.dataset.who), k = t.dataset.k, i = l.indexOf(k); if (i >= 0) l.splice(i, 1); else if (l.length < 3) l.push(k); else { toast('3 masks at most: unpick one first'); return; } render(); return; }
    if (a === 'sgfill') { void apply('sg_look', {who:t.dataset.who, fill:true}, 'Writing the costumes'); return; }
    if (a === 'vehadd') {
      const g = t.dataset.g, p = String(val('vp-' + g) || '').toUpperCase().trim();
      if (p && !/^[A-Z0-9 ]{1,8}$/.test(p)) { toast('Plate: 1 to 8 characters, letters, digits or spaces'); return; }
      void apply('veh_add', {preset:val('va-' + g), garage:g, plate:p}, 'Adding the vehicle'); return;
    }
    if (a === 'worst') {
      const num = id => String(val(id) || '').replace(/[\s ,]/g, '');
      const cash = num('ws-cash'), bank = num('ws-bank');
      if (!/^-?\d+$/.test(cash) || Number(cash) < -8000000 || Number(cash) > 20000) { toast('Pocket cash: whole number from -8,000,000 to 20,000'); return; }
      if (!/^-?\d+$/.test(bank) || Math.abs(Number(bank)) > 8000000) { toast('Bank: whole number from -8,000,000 to 8,000,000'); return; }
      void apply('worst_save', {cash:Number(cash), bank:Number(bank), keepCars:!!document.getElementById('ws-keep')?.checked}, 'Making the worst save'); return;
    }
    if (a === 'xeno') {
      const who = S.char === 0 ? 'lucia' : 'jason', o = (S.data.mega.pack[who] || []).find(x => x.slot === val('xo-pack'));
      if (!o) return;
      if (o.sg) { void apply('sg_look', {who, look:o.slot.slice(3), target:val('xo-target'), title:o.title}, 'Writing the outfit'); return; }
      void apply('xeno_outfit', {char:who, pack:o.slot, target:val('xo-target'), title:o.title}, 'Writing the outfit'); return;
    }
    if (a === 'vehpart') { if (!val(t.dataset.sel)) { toast('Pick the new part first'); return; } void apply('vehpart', {model:t.dataset.model, from:t.dataset.from, to:val(t.dataset.sel)}, 'Changing a part'); return; }
    if (a === 'prepare') { void (async () => { S.busy = 'Preparing'; render(); try { await post('editor/prepare', {slot:S.slot}); S.deleted = false; await readState(); } catch (err) { toast(ERRORS[err.code] || 'Failed', err.detail); } finally { S.busy = ''; render(); } })(); return; }
    if (a === 'undo' || a === 'reset' || a === 'redo') {
      if (a === 'reset' && !confirm('Clear all changes on this copy?')) return;
      void (async () => { try { await post('editor/' + a, {slot:S.slot}); await loadData(true); toast(a === 'undo' ? 'Last change undone' : a === 'redo' ? 'Change redone' : 'Copy reset'); } catch (err) { toast(ERRORS[err.code] || 'Failed', err.detail); } })(); return;
    }
  });
  root.addEventListener('input', e => {
    if (e.target.id === 'gq') { S.gq = e.target.value; render(); }
    if (e.target.id === 'vnote') { const n = store.get('notes', {}); n[e.target.dataset.key] = e.target.value; store.set('notes', n); }
    if (e.target.id === 'q') { S.q = e.target.value; S.limit = 120; render(); }
    if (e.target.id === 'sq') { S.statQ = e.target.value; render(); }
  });
  root.addEventListener('change', e => {
    if (e.target.id === 'slot') { S.slot = e.target.value; S.data = null; void loadData(true); }
    if (e.target.id === 'sf') { S.slotFilter = e.target.value; S.limit = 120; render(); }
    if (e.target.id === 'deleted') { S.deleted = e.target.checked; render(); }
    if (e.target.id === 'xo-pack') { S.xoPack[S.char === 0 ? 'lucia' : 'jason'] = e.target.value; render(); }
    if (e.target.id === 'outall') { S.outAll = e.target.checked; render(); }
    if (e.target.id === 'sg-lm') { S.sgLm = Number(e.target.value); }
  });
  root.addEventListener('submit', e => {
    if (e.target.id !== 'ip') return;
    e.preventDefault();
    const v = document.getElementById('ipv').value.trim();
    if (!/^\d{1,3}(\.\d{1,3}){3}$/.test(v)) { toast('Invalid IP address'); return; }
    void act('console', {host:v});
  });
  document.addEventListener('keydown', e => {
    const k = e.key.toLowerCase(), mod = e.ctrlKey || e.metaKey, typing = /^(INPUT|SELECT|TEXTAREA)$/.test(document.activeElement?.tagName || '');
    if (mod && k === 'k') { e.preventDefault(); document.getElementById('gq')?.focus(); return; }
    if (k === 'escape' && S.gq) { S.gq = ''; render(); return; }
    if (mod && (k === 'z' || k === 'y') && !typing) { const u = root.querySelector(`.vtop [data-a="${k === 'z' ? 'undo' : 'redo'}"]`); if (u && !u.disabled) { e.preventDefault(); u.click(); } return; }
    if (k === 'escape' && S.modal) { S.modal = ''; render(); return; }
    if ((k === 'enter' || k === ' ') && document.activeElement?.matches?.('.gc.click')) { e.preventDefault(); document.activeElement.click(); }
  });
  function open3d(src, title) {
    const ov = document.createElement('div');
    ov.className = 'power'; ov.setAttribute('role', 'dialog'); ov.setAttribute('aria-modal', 'true');
    ov.innerHTML = `<div class="power-card" style="text-align:left;max-width:1000px;width:100%"><div style="display:flex;align-items:center;gap:12px"><h2>${esc(title || 'Model')}</h2><span class="sub" id="v3info">Loading…</span>
      <button type="button" class="vbtn ghost" style="margin-left:auto" id="v3x">Close</button></div>
      <canvas id="v3c" style="width:100%;height:60vh;margin-top:12px;border-radius:8px;cursor:grab;display:block;touch-action:none"></canvas>
      <p class="sub" style="margin-top:8px;font-size:12px">Drag to turn, wheel to zoom. Model exported from OpenVI-CE, read from your own folder</p></div>`;
    document.body.appendChild(ov);
    let stop = null;
    const close = () => { stop?.(); ov.remove(); document.removeEventListener('keydown', esc3); };
    const esc3 = e => { if (e.key === 'Escape') close(); };
    document.addEventListener('keydown', esc3);
    ov.querySelector('#v3x').onclick = close;
    window.GLBView(ov.querySelector('#v3c'), src, i => { ov.querySelector('#v3info').textContent = i.meshes + ' meshes · ' + fmt(i.triangles) + ' triangles' + (i.textured ? ' · textured' : ''); })
      .then(s => { stop = s; }).catch(err => { ov.querySelector('#v3info').textContent = 'Cannot show this model: ' + err.message; });
  }
  async function poll() { await readState(); setTimeout(poll, 1000); }
  render(); void poll();
})();
