'use strict';
/* 12/12 : apercu 3D d'une tenue (tenues prefaites, tenues enregistrees, remplacement d'une piece).
   Visionneuse : viewer3d.js de Save Garage (NotHGM, GPLv3, inchangee) avec three.js et meshoptimizer (MIT), dans vendor/.
   Modeles : lus par le moteur chez Save Garage puis gardes sur le PC (engine/looks3d.py) ; rien n'est fourni avec l'app.
   La page se redessine entierement a chaque action : la scene vit dans un seul element, remis dans l'emplacement
   <div data-look3d data-who data-ids> apres chaque dessin (place), pour ne pas recreer le contexte WebGL. */
(() => {
  const VIEWS = [['front', 'Front'], ['left', 'Side'], ['back', 'Back'], ['face', 'Face'], ['torso', 'Top'], ['legs', 'Legs'], ['feet', 'Feet']];
  const src = f => f && {url:'/sg3d/' + f.file, size:f.bytes, meshopt:true};
  let P = null;                                    // {el, canvas, viewer, who, want, run, view}
  let mod = null;

  function stage() {
    if (P) return P;
    const el = document.createElement('div');
    el.className = 'lk-stage';
    el.innerHTML = `<div class="lk-canvas"></div><p class="lk-msg" role="status"></p>
      <div class="lk-views" role="group" aria-label="Camera">${VIEWS.map(([k, t]) => `<button type="button" data-lk="${k}">${t}</button>`).join('')}<button type="button" data-lk="spin" aria-pressed="false">Turn</button></div>`;
    P = {el, canvas:el.querySelector('.lk-canvas'), viewer:null, who:'', want:null, key:'', run:null, spin:false};
    el.addEventListener('click', e => {
      const b = e.target.closest('[data-lk]'); if (!b || !P?.viewer) return;
      e.stopPropagation();
      if (b.dataset.lk === 'spin') { P.spin = !P.spin; P.viewer.setSpin(P.spin); b.setAttribute('aria-pressed', P.spin); return; }
      P.viewer.preset(b.dataset.lk);
    });
    el.addEventListener('sg-3d-lost', () => { msg('The 3D view ran out of graphics memory. Pick the outfit again'); close(); });
    return P;
  }
  const msg = (t, err = false) => { const m = P?.el.querySelector('.lk-msg'); if (m) { m.textContent = t; m.classList.toggle('err', err); } };

  async function apply(want) {
    const r = await fetch(`/api/look3d?who=${want.who}&ids=${want.ids.join(',')}`);
    if (!r.ok) throw Object.assign(new Error('look'), {code:r.status === 502 ? 'offline' : 'none'});
    const look = await r.json();
    if (P?.want !== want) return;
    mod ||= await import('./viewer3d.js');
    if (P?.want !== want) return;
    P.viewer ||= new mod.Viewer(P.canvas, {view:[0.42, 0.1, 1], quality:'hd', backdrop:null});
    const v = P.viewer;
    let framed = true;
    if (P.who !== want.who) {
      msg('Loading the character…');
      await v.loadBase(src(look.base), {meshLayers:look.layers});
      P.who = want.who; framed = false;
    }
    const next = new Map(look.pieces.map(p => [p.id, p]));
    if (look.hair && !look.pieces.some(p => p.hair)) next.set('base-hair', {src:look.hair});
    for (const k of [...v.slots.keys()]) if (!next.has(k)) v.removeSlot(k, false);
    const todo = [...next].filter(([k]) => !v.slots.has(k));
    let done = 0, bad = 0;
    const tell = () => { if (P?.want === want && todo.length) msg(`Loading: ${done} of ${todo.length} pieces…`); };
    tell();
    const got = await Promise.all(todo.map(async ([k, p]) => {
      try { const o = await v.open(src(p.src)); done++; tell(); return [k, p, o]; } catch { done++; bad++; tell(); return null; }
    }));
    if (!P || P.viewer !== v) return;
    for (const x of got) if (x) v.putSlot(x[0], x[2], {layer:x[1].layer || '', hides:x[1].hides || [], tint:x[1].tint || null, defer:true});
    v.cull(false);
    if (framed) v.render(); else v.frame();
    const miss = look.missing.length + bad;
    if (P.want === want) msg(miss ? `${miss} of ${want.ids.length} pieces ${miss === 1 ? 'has' : 'have'} no 3D model: not shown` : '');
  }
  async function sync() {
    if (!P || P.run) return;
    P.run = true;
    try {
      while (P && P.want && P.key !== P.want.key) {
        const w = P.want; P.key = w.key;
        try { await apply(w); }
        catch (e) {
          if (!P) return;
          msg(e?.code === 'webgl' ? '3D needs WebGL, which is off on this PC' : e?.code === 'offline' ? 'The 3D models can’t be reached. Check the internet connection, then pick the outfit again' : 'This outfit can’t be shown in 3D', true);
          if (P.want === w) break;
        }
      }
    } finally { if (P) P.run = false; }
  }
  function close() { if (!P) return; P.viewer?.dispose(); P.el.remove(); P = null; }

  // apres chaque dessin de la page : la scene va dans l'emplacement affiche, ou se ferme s'il n'y en a plus
  function place(root) {
    const host = root.querySelector('[data-look3d]');
    if (!host) { close(); return; }
    const s = stage(), ids = host.dataset.ids.split(',').filter(Boolean), key = host.dataset.who + '|' + ids.join(',');
    if (s.el.parentNode !== host) host.replaceChildren(s.el);
    if (s.want?.key !== key) { s.want = {who:host.dataset.who, ids, key}; void sync(); }
  }
  window.LookPreview = {place, close};
})();
