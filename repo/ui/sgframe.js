'use strict';
/* 12/12 : onglet « Save Garage » : l'interface complete de Save Garage (NotHGM, GPLv3) sur notre copie de travail.
   Le service est lance par engine/sgbridge.py. Deplacer un <iframe> le recharge : il reste donc hors de la page (que
   l'app redessine en entier) et se pose par-dessus l'emplacement <div data-sg> quand l'onglet est ouvert.
   Ce que l'utilisateur enregistre dans Save Garage est repris aussitot comme une modification de la copie. */
(() => {
  let F = null, opt = null, host = null, timer = 0, opening = '', failed = '';
  const call = async (path, body) => {
    const r = await fetch('/api/sg/' + path, body ? {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(body)} : {cache:'no-store'});
    const j = await r.json().catch(() => ({}));
    if (!r.ok) throw Object.assign(new Error(j.detail || j.error || 'failed'), {code:j.error});
    return j;
  };
  function fit() {
    if (!F) return;
    const r = host?.isConnected ? host.getBoundingClientRect() : null, on = !!r && r.width > 0;
    F.style.display = on ? 'block' : 'none';
    if (on) Object.assign(F.style, {left:r.left + 'px', top:r.top + 'px', width:r.width + 'px', height:r.height + 'px'});
  }
  const note = t => { const n = host?.querySelector('.sg-note'); if (n) n.textContent = t; };
  async function open(slot) {
    if (opening) return;
    opening = slot; failed = '';
    note('Starting Save Garage…');
    try {
      const s = await call('open', {slot});
      s.url = s.url.replace('127.0.0.1', location.hostname);     // meme nom d'hote que la page : meme site, reglages gardes
      if (!F) {
        F = document.createElement('iframe');
        F.className = 'sg-frame'; F.title = 'Save Garage'; F.allow = 'clipboard-read; clipboard-write; fullscreen';
        F.src = s.url; F.dataset.url = s.url;
        document.body.append(F);
      } else if (F.dataset.url !== s.url) { F.src = s.url; F.dataset.url = s.url; }
      F.dataset.slot = slot;
      fit();
    } catch (e) { failed = slot; note('Save Garage didn’t start: ' + e.message); }
    finally { opening = ''; }
  }
  async function poll() {
    if (!F || !host?.isConnected || opening) return;
    let s; try { s = await call('status'); } catch { return; }
    if (!s.running) { const slot = F.dataset.slot; F.remove(); F = null; void open(slot); return; }
    if (s.stale) { void open(F.dataset.slot); return; }          // annule ou modifie ailleurs : nouvelle version
    if (!s.changed || s.readOnly) return;
    try { const r = await call('pull', {}); if (r.label) opt.pulled(r.label); }
    catch (e) {
      if (e.code === 'sg_stale') { opt.toast('The copy changed in another page since Save Garage opened it. Save Garage is opening the new version', ''); void open(F.dataset.slot); }
      else opt.toast('Save Garage’s changes were refused', e.message);
    }
  }
  // apres chaque dessin : pose l'interface sur son emplacement, ou la cache. slot : la save ouverte dans l'app
  function place(root, slot, o) {
    opt = o; host = root.querySelector('[data-sg]');
    if (!host) { fit(); return; }
    if (slot && !opening && failed !== slot && (!F || F.dataset.slot !== slot || host.dataset.fresh)) void open(slot);
    if (failed) note('Save Garage didn’t start. Open another page, then come back to try again');
    if (!timer) timer = setInterval(poll, 1500);
    fit();
  }
  // en revenant sur l'onglet : la derniere version de la copie (sans effet si c'est deja celle ouverte)
  function enter(slot) { failed = ''; if (slot && F) void open(slot); }
  addEventListener('resize', fit);
  addEventListener('scroll', fit, true);
  window.SGFrame = {place, enter};
})();
