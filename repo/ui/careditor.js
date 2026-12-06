'use strict';
/* 03/12 : « Car editor », reprise de l'editeur de vehicules d'OpenVI-CE (fenetre separee, mod shop en 3D) sur notre moteur.
   Donnees : /api/editor/car (pieces, prix, categories de l'export OpenVI-CE du joueur), /api/editor/cars (tous les vehicules).
   Modele 3D et photo : dossier du joueur (Documents\GTA 6 Data\vehicles). Rien n'est fourni avec l'app.
   Sur un vehicule de la save, « Apply to my car » passe par les memes operations verifiees que la fiche du garage
   (vehpart = changer une piece montee, veh_paint = couleurs). Pas teste en jeu. */
(() => {
  const esc = v => String(v ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const fmt = n => Number(n).toLocaleString('en-US');
  const RAIL_ICON = {'Pro Builds':'star', Cosmetics:'spray', Bodywork:'car', Wheels:'wheel', Interior:'seat', Performance:'gauge', Other:'grid'};
  const RAIL_TINT = {'Pro Builds':'#e7b43a', Cosmetics:'#e8197d', Bodywork:'#38bdf8', Wheels:'#a3e635', Interior:'#c084fc', Performance:'#fb923c', Other:'#94a3b8'};
  const PAINT = {'0d7da873':'body', 'ed7efce5':'finish', '33f9b3a7':'interior', 'b8556cdd':'stitching', 'e6e1cda5':'wheel'};
  const KINDS = [['all', 'All vehicles'], ['car', 'Cars'], ['bike', 'Motorbikes'], ['boat', 'Boats'], ['air', 'Aircraft'], ['trailer', 'Trailers and trains']];
  const VIEWS = [['front', 'Front'], ['q', '¾'], ['side', 'Side'], ['back', 'Back'], ['top', 'Top'], ['cabin', 'Cabin']];
  const PER_PAGE = 8;
  const SCENES = [['garage', 'Mod shop'], ['studio', 'Studio'], ['noon', 'Noon'], ['golden', 'Golden hour'], ['night', 'Night'], ['overcast', 'Overcast']];   // menu « Look » de Vice

  function ico(n, s = 16) {
    const p = {
      star:'<path d="M12 2l3.1 6.3 6.9 1-5 4.9 1.2 6.8L12 17.8 5.8 21l1.2-6.8-5-4.9 6.9-1z"/>',
      spray:'<path d="M3 3h.01M7 5h.01M11 7h.01M3 7h.01M7 9h.01M3 11h.01"/><rect x="15" y="5" width="4" height="4" rx="1"/><path d="m19 9 2 2v10a1 1 0 0 1-1 1h-6a1 1 0 0 1-1-1V11l2-2"/><path d="m13 14 8-2M13 19l8-2"/>',
      car:'<path d="M19 17h2a1 1 0 0 0 1-1v-3c0-.9-.7-1.7-1.5-1.9L16 10l-2.2-2.3A2.5 2.5 0 0 0 12 7H5a1.6 1.6 0 0 0-1.4.9l-1.4 2.9A3.7 3.7 0 0 0 2 12v4a1 1 0 0 0 1 1h2"/><circle cx="7" cy="17" r="2"/><path d="M9 17h6"/><circle cx="17" cy="17" r="2"/>',
      wheel:'<circle cx="12" cy="12" r="10"/><circle cx="12" cy="12" r="3"/><path d="M12 2v7M12 15v7M2 12h7M15 12h7"/>',
      seat:'<path d="M7 18V6a2 2 0 0 1 2-2h2a2 2 0 0 1 2 2v7h4a2 2 0 0 1 2 2v3"/><path d="M5 18h16M7 22v-4M19 22v-4"/>',
      gauge:'<path d="m12 14 4-4"/><path d="M3.3 19a10 10 0 1 1 17.4 0"/>',
      grid:'<rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/>',
      bookmark:'<path d="m19 21-7-4-7 4V5a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2z"/>',
      search:'<circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/>',
      undo:'<path d="M9 14 4 9l5-5"/><path d="M4 9h10.5a5.5 5.5 0 0 1 0 11H11"/>',
      redo:'<path d="m15 14 5-5-5-5"/><path d="M20 9H9.5a5.5 5.5 0 0 0 0 11H13"/>',
      rotate:'<path d="M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/><path d="M3 3v5h5"/>',
      eye:'<path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12"/><circle cx="12" cy="12" r="3"/>',
      eyeoff:'<path d="m3 3 18 18M10.6 10.6a2 2 0 0 0 2.8 2.8M9.9 5.1A10 10 0 0 1 12 5c6.5 0 10 7 10 7a17 17 0 0 1-2.3 3.2M6.6 6.6A17 17 0 0 0 2 12s3.5 7 10 7a9.7 9.7 0 0 0 5.4-1.6"/>',
      x:'<path d="M18 6 6 18M6 6l12 12"/>', chev:'<path d="m6 9 6 6 6-6"/>', left:'<path d="m15 18-6-6 6-6"/>', right:'<path d="m9 18 6-6-6-6"/>',
      check:'<path d="M20 6 9 17l-5-5"/>', save:'<path d="M15.2 3a2 2 0 0 1 1.4.6l3.8 3.8a2 2 0 0 1 .6 1.4V19a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2z"/><path d="M17 21v-7a1 1 0 0 0-1-1H8a1 1 0 0 0-1 1v7M7 3v4a1 1 0 0 0 1 1h7"/>',
      expand:'<path d="M15 3h6v6M9 21H3v-6M21 3l-7 7M3 21l7-7"/>', info:'<circle cx="12" cy="12" r="10"/><path d="M12 16v-4M12 8h.01"/>',
      download:'<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4M7 10l5 5 5-5M12 15V3"/>', list:'<path d="M8 6h13M8 12h13M8 18h13M3 6h.01M3 12h.01M3 18h.01"/>'}[n] || '';
    return `<svg width="${s}" height="${s}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${p}</svg>`;
  }

  let E = null;   // etat de la fenetre ouverte

  async function getJSON(url) { const r = await fetch(url, {cache:'no-store'}); const j = await r.json(); if (!r.ok) throw new Error(j.detail || j.error || 'HTTP ' + r.status); return j; }
  const asset = (name, rx) => {
    if (!E?.assets || !name) return null;
    const n = name.toLowerCase();
    const f = E.assets.find(p => { const b = p.split('/').pop().toLowerCase(); return rx.test(b) && (b.replace(rx, '') === n || b.startsWith(n + '_') || b.startsWith(n + '.')); });
    return f ? '/asset/' + f.split('/').map(encodeURIComponent).join('/') : null;
  };
  const photo = m => asset(m, /\.(png|jpe?g|webp)$/i), model3d = m => asset(m, /\.glb$/i);

  // ---------- donnees ----------
  async function load(model, veh) {
    E.loading = true; E.err = ''; draw();
    const inst = veh ? [...(veh.gameParts || []).map(p => p.name), ...Object.values(veh.paint || {}).map(p => p.hex)] : [];
    try {
      E.d = await getJSON('/api/editor/car?model=' + encodeURIComponent(model) + '&inst=' + encodeURIComponent(inst.join(',')));
      E.model = model; E.veh = veh || null; E.rail = 0; E.sec = 0; E.page = 0; E.q = ''; E.picks = {}; E.hist = []; E.fut = []; E.orig = false;
    } catch (e) { E.err = e.message; }
    E.loading = false; draw(); mount3d();
  }
  const rails = () => E.d?.rails || [];
  const rail = () => rails()[E.rail] || rails()[0];
  const secs = () => (rail()?.sections || []).filter(s => !E.q || (s.group + ' ' + s.label).toLowerCase().includes(E.q.toLowerCase()));
  const sec = () => secs()[E.sec] || secs()[0];
  const allSecs = () => rails().flatMap(r => r.sections.map(s => [r, s]));
  const pickOf = s => (s.cat in E.picks ? E.picks[s.cat] : s.fitted);
  const optOf = (s, name) => s.options.find(o => o.name === name);
  const changes = () => allSecs().filter(([, s]) => s.cat in E.picks && E.picks[s.cat] !== s.fitted);
  const total = () => (E.d?.price || 0) + changes().reduce((a, [, s]) => a + (optOf(s, E.picks[s.cat])?.price || 0), 0);
  function setPick(s, name) {
    const cur = pickOf(s); if (cur === name) return;
    E.hist.push({...E.picks}); E.fut = [];
    if (name === s.fitted) delete E.picks[s.cat]; else E.picks[s.cat] = name;
    E.orig = false; draw();
  }
  // operation de la save pour une piece choisie, ou la raison pour laquelle on ne peut pas
  function opFor(s, name) {
    const o = optOf(s, name), slot = PAINT[s.cat];
    if (!E.veh) return {why:'Open the editor from a vehicle of your save to change it'};
    if (E.ro) return {why:'Preview of a save kept on the PC: read only. Open your save from the PS5 to apply'};
    if (!name) return {why:'Going back to stock is not supported yet'};
    if (slot && E.veh.paint?.[slot]) return {op:'veh_paint', args:{vid:E.veh.vid, part:slot, to:o.id}, label:'Paint ' + s.label + ': ' + o.title};
    if (s.fitted) return {op:'vehpart', args:{model:E.model, from:s.fitted, to:name}, label:s.label + ': ' + o.title};
    // 03/12 : rien de monte -> ajout par Save Garage (meme chemin que turbo / nitro, teste sur PS5 pour ceux-la)
    if (s.slot && E.veh.vid) return {op:'veh_addpart', args:{vid:E.veh.vid, part:name, slot:s.slot, model:E.model, title:o.title}, label:'Add ' + s.label + ': ' + o.title, add:true};
    return {why:'Nothing is fitted there and this part has no known slot in the save yet'};
  }

  // ---------- 3D ----------
  async function mount3d() {
    E.stop3d?.(); E.stop3d = null;
    const cv = E.el?.querySelector('#ce-cv'); if (!cv) return;
    const src = model3d(E.model);
    const st = E.el.querySelector('#ce-3dinfo');
    if (!src) { if (st) st.textContent = 'No 3D model for ' + E.model + ' in Documents\\GTA 6 Data\\vehicles'; return; }
    if (st) st.textContent = 'Loading the 3D model…';
    try {
      E.stop3d = await window.GLBView(cv, src, i => { if (st) st.textContent = fmt(i.triangles) + ' triangles'; }, {studio:true, scene:E.scene, spin:E.spin});
      E.stop3d.fit?.(2.4, 0.3); E.stop3d.view?.(E.view || 'q'); applyPaint();
    } catch (e) { if (st) st.textContent = 'Cannot show this model: ' + e.message; }
  }

  // 03/12 : teinte de la carrosserie dans la vue 3D (couleur choisie dans « Color », sinon celle montee)
  function applyPaint() {
    const x = allSecs().map(([, s]) => s).find(s => s.cat === '0d7da873'); if (!x || !E.stop3d?.paint) return;
    const p = E.orig ? x.fitted : pickOf(x);
    E.stop3d.paint(p ? optOf(x, p)?.rgb || null : null);
  }

  // ---------- rendu ----------
  function picker() {
    if (!E.picker) return '';
    const q = (E.pq || '').toLowerCase(), k = E.pk || 'all', all = E.cars || [];
    const list = all.filter(v => (k === 'all' || v.kind === k) && (!q || (v.title + ' ' + v.model).toLowerCase().includes(q)));
    const sorted = [...list].sort((a, b) => E.ps === 'price' ? (b.price || 0) - (a.price || 0) : a.title.localeCompare(b.title));
    return `<div class="ce-pick" role="dialog" aria-label="Choose a vehicle"><div class="ce-pk-in">
      <div class="ce-pk-hd"><div><h2>Choose a vehicle</h2><p>${fmt(all.length)} vehicles · ${fmt(all.filter(v => v.price).length)} priced</p></div>
        <label class="ce-pk-q">${ico('search')}<input id="ce-pq" placeholder="Search by name or model" value="${esc(E.pq || '')}" autocomplete="off"><span>${fmt(list.length)} shown</span></label>
        <button type="button" class="ce-ib" data-c="pickx" title="Close">${ico('x')}</button></div>
      <div class="ce-pk-body"><nav class="ce-pk-nav"><div class="ce-pk-gl">Type</div>${KINDS.map(([id, t]) => `<button type="button" data-c="pk" data-k="${id}" aria-pressed="${k === id}"><span>${t}</span><span class="n">${fmt(id === 'all' ? all.length : all.filter(v => v.kind === id).length)}</span></button>`).join('')}
        <div class="ce-pk-gl">Sort by</div>${[['name', 'Name'], ['price', 'Price']].map(([id, t]) => `<button type="button" data-c="ps" data-k="${id}" aria-pressed="${(E.ps || 'name') === id}">${(E.ps || 'name') === id ? ico('check', 14) : ''}<span>${t}</span></button>`).join('')}</nav>
        <div class="ce-pk-grid">${sorted.slice(0, 400).map(v => { const img = photo(v.model), has3d = !!model3d(v.model);
          return `<button type="button" class="ce-pk-card ${v.model === E.model ? 'on' : ''}" data-c="pickgo" data-m="${esc(v.model)}">
            <div class="ph" ${img ? `style="background-image:url('${img}')"` : ''}>${img ? '' : ico('car', 40)}${v.model === E.model ? '<span class="tag on">Open now</span>' : has3d ? '<span class="tag">3D model</span>' : ''}</div>
            <div class="t">${esc(v.title)}</div><div class="s"><span>${esc(KINDS.find(x => x[0] === v.kind)?.[1] || '')}</span>${v.price ? `<span class="pr">$${fmt(v.price)}</span>` : '<span class="np">Price not listed</span>'}</div></button>`; }).join('')}</div></div></div></div>`;
  }

  function draw() {
    if (!E?.el) return;
    const keep = E.el.querySelector('.ce-opts')?.scrollLeft || 0, lst = E.el.querySelector('.ce-list')?.scrollTop || 0;
    const fid = document.activeElement?.id, cv = E.el.querySelector('#ce-cv');
    const d = E.d, r = rail(), s = sec(), img = photo(E.model);
    const nch = changes().length;
    const head = `<header class="ce-top">
      <div class="ce-veh"><div class="th" ${img ? `style="background-image:url('${img}')"` : ''}></div>
        <div><button type="button" class="ce-name" data-c="picker">${esc(d?.title || E.title || E.model)} ${ico('chev', 14)}</button>
        <div class="ce-sub">${esc(KINDS.find(x => x[0] === d?.kind)?.[1] || '')}${E.veh ? ' · in your save' : ''}${d?.price ? ` <span class="ce-pr">$${fmt(d.price)}</span>` : ' · Price not listed'}</div></div></div>
      <div class="ce-views" role="group" aria-label="Camera">${VIEWS.map(([k, t]) => `<button type="button" data-c="view" data-k="${k}" aria-pressed="${(E.view || 'q') === k}">${t}</button>`).join('')}</div>
      <div class="ce-tr">
        <button type="button" class="ce-lnk" data-c="hud">${ico(E.nohud ? 'eye' : 'eyeoff')}${E.nohud ? 'Show HUD' : 'Hide HUD'}</button>
        <button type="button" class="ce-ib" data-c="undo" title="Undo" ${E.hist.length ? '' : 'disabled'}>${ico('undo')}</button>
        <button type="button" class="ce-ib" data-c="redo" title="Redo" ${E.fut.length ? '' : 'disabled'}>${ico('redo')}</button>
        <button type="button" class="ce-lnk" data-c="reset" ${nch ? '' : 'disabled'}>${ico('rotate')}Reset</button>
        <div class="ce-seg" role="group"><button type="button" data-c="orig" data-k="0" aria-pressed="${!E.orig}">Edited</button><button type="button" data-c="orig" data-k="1" aria-pressed="${!!E.orig}">Original</button></div>
        <button type="button" class="ce-ib" data-c="close" title="Close (Esc)">${ico('x')}</button></div></header>`;
    if (E.loading || !d) {
      E.el.innerHTML = `<div class="ce-win">${head}<div class="ce-msg">${E.err ? esc('Cannot open the car editor: ' + E.err) : '<span class="spinner"></span> Loading the mod shop…'}</div></div>${picker()}`;
      return;
    }
    const valueOf = x => { const p = E.orig ? x.fitted : pickOf(x); return p ? (optOf(x, p)?.title || 'Custom') : 'Stock'; };
    let lastGroup = '';
    const list = secs().map((x, i) => { const g = x.group !== lastGroup ? `<div class="ce-grp">${esc(x.group)}</div>` : ''; lastGroup = x.group;
      const changed = x.cat in E.picks;
      return g + `<button type="button" class="ce-row ${x === s ? 'on' : ''}" data-c="sec" data-i="${i}"><span class="l">${esc(x.label)}</span><span class="v ${changed ? 'ch' : ''}">${esc(valueOf(x))}${!x.fitted && x.slot && E.veh && !changed ? ' · can add' : ''}</span></button>`; }).join('');
    const pick = E.orig ? s?.fitted : (s ? pickOf(s) : '');
    const opts = s ? [{name:'', title:'Stock', price:null, stock:true}, ...s.options] : [];
    const pages = Math.max(1, Math.ceil(opts.length / PER_PAGE)), pg = Math.min(E.page, pages - 1);
    const shown = opts.slice(pg * PER_PAGE, pg * PER_PAGE + PER_PAGE);
    const tint = RAIL_TINT[r?.name] || '#94a3b8';
    const card = o => { const on = (o.name || '') === (pick || ''); const fitted = o.name && o.name === s.fitted;
      return `<button type="button" class="ce-card ${on ? 'on' : ''}" data-c="opt" data-n="${esc(o.name)}" title="${esc(o.title)}${o.name ? ' · ' + esc(o.name) : ''}">
        <div class="pic ${o.stock && img ? 'img' : ''} ${o.rgb ? 'sw' : ''}" ${o.stock && img ? `style="background-image:url('${img}')"` : o.rgb ? `style="--sw:${o.rgb}"` : ''}>${o.stock && img || o.rgb ? '' : `<span class="tile" style="color:${tint}">${ico(RAIL_ICON[r.name] || 'grid', 22)}</span>`}
          ${o.stock ? '<span class="tag">Stock</span>' : fitted ? '<span class="tag">Fitted</span>' : o.own ? '<span class="tag own">For this model</span>' : ''}${on ? `<span class="ok">${ico('check', 12)}</span>` : ''}</div>
        <div class="t">${esc(o.title)}</div><div class="p">${o.stock ? '<span class="inc">Included</span>' : o.price ? `<span class="cash">$${fmt(o.price)}</span>` : '<span class="inc">Price not listed</span>'}</div></button>`; };
    const sel = s && pick ? optOf(s, pick) : null;
    const ops = changes().map(([, x]) => opFor(x, E.picks[x.cat]));
    const okOps = ops.filter(o => o.op), why = ops.find(o => o.why)?.why;
    const info = `<aside class="ce-info"><div class="k">${esc(d.kind === 'bike' ? 'Motorbike' : d.kind === 'car' ? 'Vehicle' : KINDS.find(x => x[0] === d.kind)?.[1] || '')}</div><div class="n">${esc(d.title)}</div>
      ${d.desc ? `<p>${esc(d.desc)}</p>` : ''}<div class="row"><span>Price</span><b>${d.price ? '$' + fmt(d.price) : 'Not listed'}</b></div>
      <div class="row"><span>Parts in the mod shop</span><b>${fmt(allSecs().reduce((a, [, x]) => a + x.total, 0))}</b></div>
      ${E.veh ? `<div class="row"><span>Fitted on your car</span><b>${fmt(allSecs().filter(([, x]) => x.fitted).length)}</b></div>` : ''}
      <div class="note">Handling stats are not in the game data export, so they are not shown</div></aside>`;
    E.el.innerHTML = `<div class="ce-win ${E.nohud ? 'nohud' : ''}">${head}<div class="ce-body">
      <nav class="ce-rail">${rails().map((x, i) => `<button type="button" data-c="rail" data-i="${i}" aria-pressed="${i === E.rail}" title="${esc(x.name)} · ${x.sections.length} parts"><span class="b" style="color:${RAIL_TINT[x.name]}">${ico(RAIL_ICON[x.name], 18)}</span><span>${esc(x.name)}</span></button>`).join('')}
        <button type="button" class="pre" data-c="presets" aria-pressed="${!!E.showPre}"><span class="b">${ico('bookmark', 18)}</span><span>Presets</span></button></nav>
      <section class="ce-side"><div class="ce-sh"><span class="b" style="color:${tint}">${ico(RAIL_ICON[r.name], 18)}</span><div><b>${esc(r.name)}</b><span>${r.sections.length} parts · ${nch ? nch + ' change' + (nch > 1 ? 's' : '') : 'no changes'}</span></div></div>
        <label class="ce-q">${ico('search')}<input id="ce-q" placeholder="Search ${esc(r.name)}" value="${esc(E.q)}" autocomplete="off"></label>
        <div class="ce-list">${list || '<p class="ce-empty">Nothing found</p>'}</div></section>
      <section class="ce-stage sc-${E.scene}"><div class="ce-bg" aria-hidden="true"><i class="neon n1"></i><i class="neon n2"></i><i class="lamp"></i><i class="wall"></i></div><canvas id="ce-cv"></canvas><div class="ce-vig" aria-hidden="true"></div>
        <div class="ce-crumb"><span style="color:${tint}">${ico(RAIL_ICON[r.name], 14)}</span>${esc(r.name)} / <b>${esc(s?.label || '')}</b><button type="button" data-c="view" data-k="q">${ico('expand', 13)}Whole car</button></div>
        <div class="ce-scene" role="group" aria-label="Scene">${SCENES.map(([k, t]) => `<button type="button" data-c="scene" data-k="${k}" aria-pressed="${E.scene === k}" title="${t} lighting"><i class="dot s-${k}"></i>${t}</button>`).join('')}
          <button type="button" class="spin" data-c="spin" aria-pressed="${!!E.spin}" title="Turntable">${ico('rotate', 13)}Turntable</button></div>
        <div class="ce-3dinfo" id="ce-3dinfo"></div>${info}
        ${E.showPre ? presets() : ''}
        <div class="ce-tray"><div class="ce-th"><span class="b" style="color:${tint}">${ico(RAIL_ICON[r.name], 16)}</span><b>${esc(s?.label || '')}</b><span class="m">${esc(r.name)} / ${esc(s?.group || '')} · ${fmt(opts.length)} options</span>
          <div class="pg"><button type="button" class="ce-ib" data-c="page" data-d="-1" ${pg ? '' : 'disabled'}>${ico('left')}</button><span>${pg + 1} of ${pages}</span><button type="button" class="ce-ib" data-c="page" data-d="1" ${pg < pages - 1 ? '' : 'disabled'}>${ico('right')}</button></div></div>
          <div class="ce-opts">${shown.map(card).join('')}</div>
          <div class="ce-foot"><div class="sel"><b>${esc(sel ? sel.title : 'Stock')}</b> <span>${sel ? (sel.price ? '$' + fmt(sel.price) : '') : 'Included'}</span><div class="d">${sel ? esc(sel.name) : 'The factory fit of this vehicle'}</div></div>
            <div class="tot"><span>Build total</span><b>$${fmt(total())}</b></div><span class="chg">${nch ? nch + ' change' + (nch > 1 ? 's' : '') : 'No changes'}</span>
            <button type="button" class="ce-btn" data-c="presets">${ico('save')}Presets</button>
            ${model3d(E.model) ? `<a class="ce-btn" href="${model3d(E.model)}" download="${esc(E.model)}_hi.glb">${ico('download')}Export 3D model</a>` : ''}
            <button type="button" class="ce-btn pri" data-c="apply" ${okOps.length && !E.busy ? '' : 'disabled'} title="${esc(why || (E.veh ? 'Each change goes to the copy of your save and is checked' : 'Open the editor from a vehicle of your save'))}">${E.veh ? `Apply ${okOps.length || ''} to my car` : 'Apply to my car'}</button></div>
          ${why && nch ? `<div class="ce-why">${ico('info', 14)}${esc(why)}${okOps.length ? ` · ${okOps.length} of ${nch} can be applied` : ''}</div>` : ''}</div></section></div></div>${picker()}`;
    if (cv) E.el.querySelector('#ce-cv').replaceWith(cv);       // garde le canvas WebGL en vie
    const o = E.el.querySelector('.ce-opts'); if (o) o.scrollLeft = keep;
    const l = E.el.querySelector('.ce-list'); if (l) l.scrollTop = lst;
    if (fid) { const f = document.getElementById(fid); if (f) { f.focus(); if (f.setSelectionRange) f.setSelectionRange(f.value.length, f.value.length); } }
    applyPaint();
  }

  function presets() {
    const all = JSON.parse(localStorage.getItem('gse.cePresets') || '{}'), mine = all[E.model] || [];
    return `<div class="ce-pre"><div class="h"><b>Presets</b><span>Kept on this PC only</span><button type="button" class="ce-ib" data-c="presets">${ico('x')}</button></div>
      <div class="add"><input id="ce-pn" placeholder="Name this build" maxlength="40"><button type="button" class="ce-btn" data-c="presave" ${changes().length ? '' : 'disabled'}>Save</button></div>
      ${mine.length ? mine.map((p, i) => `<div class="it"><button type="button" data-c="preload" data-i="${i}"><b>${esc(p.name)}</b><span>${Object.keys(p.picks).length} parts · $${fmt(p.total)}</span></button><button type="button" class="ce-ib" data-c="predel" data-i="${i}" title="Delete">${ico('x', 14)}</button></div>`).join('') : '<p>No preset for this vehicle yet</p>'}</div>`;
  }

  // ---------- evenements ----------
  function onClick(e) {
    const t = e.target.closest('[data-c]'); if (!t || t.disabled) return;
    const c = t.dataset.c;
    if (c === 'close') return close();
    if (c === 'rail') { E.rail = Number(t.dataset.i); E.sec = 0; E.page = 0; E.q = ''; return draw(); }
    if (c === 'sec') { E.sec = Number(t.dataset.i); E.page = 0; const x = sec(), p = pickOf(x); if (p) { const i = x.options.findIndex(o => o.name === p) + 1; E.page = Math.floor(i / PER_PAGE); } return draw(); }
    if (c === 'opt') { setPick(sec(), t.dataset.n); return; }
    if (c === 'page') { E.page = Math.max(0, E.page + Number(t.dataset.d)); return draw(); }
    if (c === 'view') { E.view = t.dataset.k; if (E.spin) { E.spin = false; E.stop3d?.spin?.(false); } if (E.view === 'cabin') E.stop3d?.cabin?.(); else E.stop3d?.view?.(E.view); return draw(); }
    if (c === 'scene') { E.scene = t.dataset.k; localStorage.setItem('gse.ceScene', E.scene); E.stop3d?.scene?.(E.scene); return draw(); }
    if (c === 'spin') { E.spin = E.stop3d?.spin ? E.stop3d.spin() : !E.spin; localStorage.setItem('gse.ceSpin', E.spin ? '1' : ''); return draw(); }
    if (c === 'hud') { E.nohud = !E.nohud; return draw(); }
    if (c === 'undo' && E.hist.length) { E.fut.push({...E.picks}); E.picks = E.hist.pop(); return draw(); }
    if (c === 'redo' && E.fut.length) { E.hist.push({...E.picks}); E.picks = E.fut.pop(); return draw(); }
    if (c === 'reset') { E.hist.push({...E.picks}); E.fut = []; E.picks = {}; return draw(); }
    if (c === 'orig') { E.orig = t.dataset.k === '1'; return draw(); }
    if (c === 'presets') { E.showPre = !E.showPre; return draw(); }
    if (c === 'presave') {
      const all = JSON.parse(localStorage.getItem('gse.cePresets') || '{}'), nm = document.getElementById('ce-pn')?.value.trim() || 'Build ' + ((all[E.model] || []).length + 1);
      (all[E.model] ||= []).push({name:nm, picks:{...E.picks}, total:total()}); localStorage.setItem('gse.cePresets', JSON.stringify(all)); return draw();
    }
    if (c === 'preload') { const p = (JSON.parse(localStorage.getItem('gse.cePresets') || '{}')[E.model] || [])[Number(t.dataset.i)]; if (p) { E.hist.push({...E.picks}); E.fut = []; E.picks = {...p.picks}; } return draw(); }
    if (c === 'predel') { const all = JSON.parse(localStorage.getItem('gse.cePresets') || '{}'); (all[E.model] || []).splice(Number(t.dataset.i), 1); localStorage.setItem('gse.cePresets', JSON.stringify(all)); return draw(); }
    if (c === 'picker') { E.picker = true; draw(); if (!E.cars) getJSON('/api/editor/cars').then(j => { E.cars = j.vehicles; draw(); }).catch(() => {}); setTimeout(() => document.getElementById('ce-pq')?.focus(), 0); return; }
    if (c === 'pickx') { E.picker = false; return draw(); }
    if (c === 'pk') { E.pk = t.dataset.k; return draw(); }
    if (c === 'ps') { E.ps = t.dataset.k; return draw(); }
    if (c === 'pickgo') { E.picker = false; const m = t.dataset.m; const v = E.saveVehicles?.find(x => x.model === m); E.title = ''; return void load(m, v); }
    if (c === 'apply') {
      const ops = changes().map(([, x]) => opFor(x, E.picks[x.cat])).filter(o => o.op);
      if (!ops.length || !E.apply) return;
      E.busy = true; draw();
      void (async () => {
        let done = 0;
        for (const o of ops) { try { await E.apply(o.op, o.args, o.label); done++; } catch { break; } }
        E.busy = false;
        const veh = await E.refresh?.(E.model);
        await load(E.model, veh || E.veh);
        E.toast?.(done + ' of ' + ops.length + ' change' + (ops.length > 1 ? 's' : '') + ' applied to the copy. Not tested in game');
      })();
    }
  }
  function onInput(e) {
    if (e.target.id === 'ce-q') { E.q = e.target.value; E.sec = 0; E.page = 0; draw(); }
    if (e.target.id === 'ce-pq') { E.pq = e.target.value; draw(); }
  }
  function onKey(e) {
    if (e.key === 'Escape') { if (E.picker) { E.picker = false; draw(); } else close(); }
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'z' && E.hist.length && e.target.tagName !== 'INPUT') { e.preventDefault(); E.fut.push({...E.picks}); E.picks = E.hist.pop(); draw(); }
  }
  function close() {
    if (!E) return;
    E.stop3d?.(); E.el.remove(); document.removeEventListener('keydown', onKey); const cb = E.onClose; E = null; cb?.();
  }

  window.CarEditor = {
    /* opts : {model, title, vehicle (vehicule de la save ou null), vehicles (tous ceux de la save), assets (fichiers du dossier du joueur),
               apply(op, args, label) -> Promise, refresh(model) -> Promise<vehicule a jour>, toast(msg), picker (ouvrir le choix d'abord)} */
    open(opts) {
      if (E) close();
      const el = document.createElement('div'); el.className = 'ce-ov'; el.setAttribute('role', 'dialog'); el.setAttribute('aria-modal', 'true'); el.setAttribute('aria-label', 'Car editor');
      document.body.appendChild(el);
      E = {el, ro:!!opts.readOnly, assets:opts.assets || [], apply:opts.apply, refresh:opts.refresh, toast:opts.toast, onClose:opts.onClose, saveVehicles:opts.vehicles || [],
           model:opts.model || '', title:opts.title || '', view:'q', scene:(k => SCENES.some(s => s[0] === k) ? k : 'garage')(localStorage.getItem('gse.ceScene')), spin:!!localStorage.getItem('gse.ceSpin'), hist:[], fut:[], picks:{}, q:'', rail:0, sec:0, page:0};
      el.addEventListener('click', onClick); el.addEventListener('input', onInput); document.addEventListener('keydown', onKey);
      if (opts.model) void load(opts.model, opts.vehicle);
      else { E.picker = true; draw(); getJSON('/api/editor/cars').then(j => { E.cars = j.vehicles; draw(); }).catch(err => { E.err = err.message; draw(); }); }
    },
    close
  };
})();
