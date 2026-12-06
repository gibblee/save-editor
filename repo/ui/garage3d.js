'use strict';
/* 03/12 : piece « Mod shop » du car editor, refaite sur celle de Vice Save Editor (OpenVI-CE) : murs de brique sombre,
   deux portes enroulables, enseignes graffiti/neon, neon rose a mi-hauteur, sol epoxy clair tres reflechissant, lignes jaunes,
   etageres a pneus, pegboard, servantes, demonte-pneu, pont deux colonnes, sortie de secours, plots, futs, compresseur.
   Tout est genere ici (boites, cylindres, textures peintes sur canvas) : aucune image ni modele fourni avec l'app.
   Repere local : Y en haut, vehicule centre au sol, avant du vehicule vers -Z, sa droite vers +X.
   Murs : +Z porte « Inhibitor » (derriere le vehicule), -X « se7ensins », +X « i64_RE », -Z porte « OPENVI-CE ». */
(() => {
  const TEX = {};

  function canvasTex(gl, key, draw, w = 512, h = w) {
    if (TEX[key]?.gl === gl) return TEX[key].slot;
    const c = document.createElement('canvas'); c.width = w; c.height = h;
    draw(c.getContext('2d'), w, h);
    const t = gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D, t);
    gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, false);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, c); gl.generateMipmap(gl.TEXTURE_2D);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.REPEAT); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.REPEAT);
    const slot = {tex:t}; TEX[key] = {gl, slot}; return slot;
  }
  let seed = 7;
  const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  const noise = (g, s, n, a, w = 2) => { for (let i = 0; i < n; i++) { g.fillStyle = `rgba(${rnd() < .5 ? '0,0,0' : '255,255,255'},${rnd() * a})`; g.fillRect(rnd() * s, rnd() * s, rnd() * w + 1, rnd() * w + 1); } };

  // ---------- textures (512 px, repetables) ----------
  const T = {
    brick:(g, s) => { g.fillStyle = '#5c5b63'; g.fillRect(0, 0, s, s); const bh = 42.67, bw = 128;     // joints gris clair, briques anthracite
      for (let r = 0; r < 12; r++) for (let x = -(r % 2) * bw / 2; x < s; x += bw) {
        const v = 46 + rnd() * 16; g.fillStyle = `rgb(${v},${v},${v + 5})`; g.fillRect(x + 4, r * bh + 4, bw - 8, bh - 8);
        g.fillStyle = 'rgba(255,255,255,.05)'; g.fillRect(x + 4, r * bh + 4, bw - 8, 3); }
      noise(g, s, 9000, .07) },
    epoxy:(g, s) => { g.fillStyle = '#b2b2b9'; g.fillRect(0, 0, s, s); noise(g, s, 30000, .05, 2);
      for (let i = 0; i < 10; i++) { g.fillStyle = `rgba(0,0,0,${.02 + rnd() * .04})`; g.beginPath(); g.ellipse(rnd() * s, rnd() * s, 40 + rnd() * 120, 20 + rnd() * 60, rnd() * 3, 0, 7); g.fill(); } },
    slats:(g, s) => { const gr = g.createLinearGradient(0, 0, 0, s); gr.addColorStop(0, '#e9eaee'); gr.addColorStop(1, '#c9cbd1'); g.fillStyle = gr; g.fillRect(0, 0, s, s);
      for (let y = 0; y < s; y += 16) { g.fillStyle = 'rgba(40,40,50,.55)'; g.fillRect(0, y + 12, s, 4); g.fillStyle = 'rgba(255,255,255,.6)'; g.fillRect(0, y + 1, s, 2); } },
    pegboard:(g, s) => { g.fillStyle = '#e8e9ec'; g.fillRect(0, 0, s, s); g.fillStyle = 'rgba(0,0,0,.28)';
      for (let y = 10; y < s; y += 20) for (let x = 10; x < s; x += 20) { g.beginPath(); g.arc(x, y, 2.2, 0, 7); g.fill(); }
      const dk = '#2b2d33', st = (x, y, w, h, c = dk) => { g.fillStyle = c; g.fillRect(x, y, w, h); };
      for (let i = 0; i < 7; i++) { const x = 40 + i * 62; st(x, 70, 10, 110 + (i % 3) * 26); st(x - 9, 64, 28, 14); }            // cles
      for (let i = 0; i < 5; i++) { const x = 60 + i * 86; st(x, 230, 34, 14, i % 2 ? '#c8202c' : '#e1a400'); st(x + 12, 244, 10, 70); }  // tournevis
      for (let i = 0; i < 4; i++) { const x = 60 + i * 110; st(x, 360, 70, 52, '#b56a2a'); st(x + 4, 364, 62, 8, '#d99a52'); }          // boites
      g.strokeStyle = dk; g.lineWidth = 7; for (let i = 0; i < 3; i++) { g.beginPath(); g.arc(330 + i * 60, 130, 22, 0, 7); g.stroke(); } },
    drawers:(g, s) => { g.fillStyle = '#eceef1'; g.fillRect(0, 0, s, s);
      for (let y = 0; y < s; y += 64) { g.fillStyle = 'rgba(0,0,0,.30)'; g.fillRect(0, y + 60, s, 4); g.fillStyle = '#9da1a8'; g.fillRect(s * .25, y + 22, s * .5, 9); }
      noise(g, s, 2000, .04) },
    metal:(g, s) => { g.fillStyle = '#8c8f96'; g.fillRect(0, 0, s, s); for (let y = 0; y < s; y++) { g.fillStyle = `rgba(255,255,255,${rnd() * .06})`; g.fillRect(0, y, s, 1); } },
    tire:(g, s) => { g.fillStyle = '#111114'; g.fillRect(0, 0, s, s); g.strokeStyle = 'rgba(255,255,255,.07)'; g.lineWidth = 8;
      for (let x = 0; x < s; x += 32) { g.beginPath(); g.moveTo(x, 0); g.lineTo(x + 16, s); g.stroke(); }
      g.fillStyle = '#cfd64a'; g.fillRect(s * .44, s * .35, s * .12, s * .3); },                                                      // etiquette jaune
    barrel:(g, s) => { g.fillStyle = '#d9d3c4'; g.fillRect(0, 0, s, s); for (const y of [.18, .5, .82]) { g.fillStyle = 'rgba(0,0,0,.22)'; g.fillRect(0, y * s - 6, s, 12); } noise(g, s, 3000, .05) },
    ceiling:(g, s) => { g.fillStyle = '#121216'; g.fillRect(0, 0, s, s); g.strokeStyle = 'rgba(255,255,255,.04)'; g.lineWidth = 4; for (let x = 0; x < s; x += 128) { g.beginPath(); g.moveTo(x, 0); g.lineTo(x, s); g.stroke(); } },
    lamp:(g, s) => { g.fillStyle = '#ffffff'; g.fillRect(0, 0, s, s); },
    hazard:(g, s) => { g.fillStyle = '#e8c21a'; g.fillRect(0, 0, s, s); g.fillStyle = '#18181b';
      for (let x = -s; x < s * 2; x += 64) { g.beginPath(); g.moveTo(x, 0); g.lineTo(x + 32, 0); g.lineTo(x + 32 + s, s); g.lineTo(x + s, s); g.fill(); } },
    glow:(g, s) => { const gr = g.createLinearGradient(0, 0, 0, s); gr.addColorStop(0, 'rgba(255,70,180,1)'); gr.addColorStop(.3, 'rgba(255,60,170,.45)'); gr.addColorStop(1, 'rgba(255,60,170,0)'); g.fillStyle = gr; g.fillRect(0, 0, s, s); },
    clock:(g, s) => { g.fillStyle = '#f2f2f2'; g.beginPath(); g.arc(s / 2, s / 2, s / 2 - 4, 0, 7); g.fill(); g.strokeStyle = '#333'; g.lineWidth = 10; g.stroke();
      g.lineWidth = 12; g.beginPath(); g.moveTo(s / 2, s / 2); g.lineTo(s / 2, s * .2); g.moveTo(s / 2, s / 2); g.lineTo(s * .72, s / 2); g.stroke(); },
  };

  // ---------- enseignes (fond transparent, halo dans le canvas) ----------
  const fit = (g, text, font, maxW) => { let px = 300; do { g.font = font(px); px -= 6; } while (g.measureText(text).width > maxW && px > 20); return px + 6; };
  const SIGN = {
    inhibitor:(g, w, h) => {                                    // graffiti bulle : degrade menthe -> bleu -> violet, relief rose
      const t = 'Inhibitor', f = px => `italic 900 ${px}px "Arial Black","Segoe UI Black",sans-serif`, px = fit(g, t, f, w * .86);
      g.font = f(px); g.textAlign = 'center'; g.textBaseline = 'middle'; const x = w / 2, y = h / 2;
      g.lineJoin = 'round';
      for (let i = 16; i > 0; i--) { g.fillStyle = i > 10 ? '#5a0f2c' : '#d0306a'; g.fillText(t, x + i * 1.1, y + i * 1.5); }
      g.strokeStyle = '#1b1030'; g.lineWidth = 16; g.strokeText(t, x, y);
      const gr = g.createLinearGradient(0, y - px * .45, 0, y + px * .45); gr.addColorStop(0, '#d8fff6'); gr.addColorStop(.38, '#7ff0e0'); gr.addColorStop(.52, '#4f7dff'); gr.addColorStop(1, '#7b3cff');
      g.fillStyle = gr; g.fillText(t, x, y);
      g.strokeStyle = 'rgba(255,255,255,.55)'; g.lineWidth = 3; g.strokeText(t, x - 2, y - 3);
      g.fillStyle = '#fff'; for (const [sx, sy] of [[.12, .22], [.74, .2], [.9, .62]]) { g.save(); g.translate(sx * w, sy * h); g.shadowColor = '#fff'; g.shadowBlur = 18;
        g.beginPath(); for (let k = 0; k < 8; k++) { const r = k % 2 ? 4 : 18, a = k * Math.PI / 4; g.lineTo(Math.cos(a) * r, Math.sin(a) * r); } g.fill(); g.restore(); } },
    se7ensins:(g, w, h) => {                                    // neon vert qui coule, « 7 » orange
      const t = 'se7ensins', f = px => `italic 800 ${px}px "Segoe UI","Arial Rounded MT Bold",sans-serif`, px = fit(g, t, f, w * .84);
      g.font = f(px); g.textAlign = 'left'; g.textBaseline = 'middle'; const tw = g.measureText(t).width, x0 = (w - tw) / 2, y = h * .44;
      g.shadowColor = '#4dff3a'; g.shadowBlur = 46; g.fillStyle = '#62ff3f'; g.fillText(t, x0, y); g.fillText(t, x0, y);
      g.shadowBlur = 0; g.strokeStyle = '#1d5a14'; g.lineWidth = 7; g.strokeText(t, x0, y);
      g.fillStyle = '#d5ff8a'; g.fillText(t, x0, y);
      const x7 = x0 + g.measureText('se').width; g.fillStyle = '#ff5a1f'; g.shadowColor = '#ff7a1f'; g.shadowBlur = 20; g.fillText('7', x7, y); g.shadowBlur = 0;
      g.fillStyle = '#8dff52'; for (let i = 0; i < 14; i++) { const dx = x0 + 20 + rnd() * (tw - 40), len = 18 + rnd() * 46;                  // coulures
        g.beginPath(); g.roundRect ? g.roundRect(dx, y + px * .3, 7, len, 4) : g.rect(dx, y + px * .3, 7, len); g.fill(); g.beginPath(); g.arc(dx + 3.5, y + px * .3 + len, 6, 0, 7); g.fill(); } },
    i64:(g, w, h) => {                                          // lettres magenta cernees de jaune, halo violet, fleches
      const t = 'i64_RE', f = px => `italic 900 ${px}px "Segoe UI Black","Arial Black",sans-serif`, px = fit(g, t, f, w * .7);
      g.font = f(px); g.textAlign = 'center'; g.textBaseline = 'middle'; const x = w / 2, y = h / 2;
      g.shadowColor = '#b03cff'; g.shadowBlur = 60; g.fillStyle = '#9b2cff'; g.fillText(t, x, y); g.fillText(t, x, y);
      g.shadowBlur = 0; g.lineJoin = 'round'; g.strokeStyle = '#ffd23a'; g.lineWidth = 12; g.strokeText(t, x, y);
      const gr = g.createLinearGradient(0, y - px / 2, 0, y + px / 2); gr.addColorStop(0, '#ff7ae6'); gr.addColorStop(1, '#e0179a'); g.fillStyle = gr; g.fillText(t, x, y);
      g.strokeStyle = '#ffd23a'; g.lineWidth = 8; g.lineCap = 'round';
      for (const [ax, ay, s] of [[.1, .3, 1], [.9, .72, -1]]) { const X = ax * w, Y = ay * h; g.beginPath(); g.moveTo(X - 26 * s, Y + 22); g.lineTo(X + 18 * s, Y - 18); g.moveTo(X + 18 * s, Y - 18); g.lineTo(X - 4 * s, Y - 18); g.moveTo(X + 18 * s, Y - 18); g.lineTo(X + 18 * s, Y + 4); g.stroke(); } },
    openvi:(g, w, h) => {                                       // neon blanc-rose, halo cyan
      const t = 'OPENVI-CE', f = px => `900 ${px}px "Segoe UI Black","Arial Black",sans-serif`, px = fit(g, t, f, w * .84);
      g.font = f(px); g.textAlign = 'center'; g.textBaseline = 'middle'; const x = w / 2, y = h / 2;
      g.shadowColor = '#ff3fa8'; g.shadowBlur = 50; g.fillStyle = '#ff4fb0'; g.fillText(t, x, y); g.fillText(t, x, y);
      g.shadowColor = '#3fe6ff'; g.shadowBlur = 24; g.strokeStyle = '#7ff4ff'; g.lineWidth = 6; g.strokeText(t, x, y);
      g.shadowBlur = 0; g.fillStyle = '#ffe3f4'; g.fillText(t, x, y); },
    exit:(g, w, h) => { g.fillStyle = '#0f7a2e'; g.fillRect(0, 0, w, h); g.fillStyle = '#d9ffe4'; g.font = `900 ${h * .62}px "Segoe UI",sans-serif`; g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillText('EXIT', w / 2, h / 2 + 2); },
  };

  // ---------- geometrie ----------
  function geo(gl, pos, nor, uv, idx) {
    const mk = (d, t) => { const b = gl.createBuffer(); gl.bindBuffer(t, b); gl.bufferData(t, d, gl.STATIC_DRAW); return b; };
    return {pos:mk(new Float32Array(pos), gl.ARRAY_BUFFER), nor:mk(new Float32Array(nor), gl.ARRAY_BUFFER), uv:mk(new Float32Array(uv), gl.ARRAY_BUFFER),
            idx:mk(new Uint16Array(idx), gl.ELEMENT_ARRAY_BUFFER), count:idx.length, type:gl.UNSIGNED_SHORT};
  }
  // boite centree c de taille sz ; tile = repetition par unite ; inward = faces vers l'interieur (murs) ; faces = sous-ensemble de 'xXyYzZ'
  function box(c, sz, tile = [1, 1], inward = false, faces = 'xXyYzZ') {
    const P = [], N = [], U = [], I = [];
    const F = {x:[[-1, 0, 0], [0, 0, 1], [0, 1, 0]], X:[[1, 0, 0], [0, 0, -1], [0, 1, 0]], y:[[0, -1, 0], [1, 0, 0], [0, 0, 1]],
               Y:[[0, 1, 0], [1, 0, 0], [0, 0, -1]], z:[[0, 0, -1], [-1, 0, 0], [0, 1, 0]], Z:[[0, 0, 1], [1, 0, 0], [0, 1, 0]]};
    for (const f of faces) {
      const [n, u, v] = F[f], h = sz.map(x => x / 2), base = P.length / 3;
      const du = u.map((q, k) => q * h[k]), dv = v.map((q, k) => q * h[k]), o = n.map((q, k) => c[k] + q * h[k]);
      const lu = Math.hypot(...u.map((q, k) => q * sz[k])), lv = Math.hypot(...v.map((q, k) => q * sz[k]));
      for (const [a, b] of [[-1, -1], [1, -1], [1, 1], [-1, 1]]) {
        P.push(...o.map((q, k) => q + du[k] * a + dv[k] * b)); N.push(...(inward ? n.map(q => -q) : n));
        U.push((a + 1) / 2 * (tile[0] ? lu * tile[0] : 1), (1 - (b + 1) / 2) * (tile[1] ? lv * tile[1] : 1));
      }
      I.push(...(inward ? [base, base + 2, base + 1, base, base + 3, base + 2] : [base, base + 1, base + 2, base, base + 2, base + 3]));
    }
    return [P, N, U, I];
  }
  // cylindre ou cone (r0 en bas, r1 en haut), axe 'y', 'x' ou 'z', avec couvercles
  function cyl(c, r0, h, axis = 'y', r1 = r0, seg = 22) {
    const P = [], N = [], U = [], I = [];
    const put = (a, b, y) => axis === 'y' ? [a, y, b] : axis === 'x' ? [y, a, b] : [a, b, y];
    for (let i = 0; i <= seg; i++) { const t = i / seg * Math.PI * 2, x = Math.cos(t), z = Math.sin(t);
      for (const [y, r] of [[-h / 2, r0], [h / 2, r1]]) { const p = put(x * r, z * r, y); P.push(c[0] + p[0], c[1] + p[1], c[2] + p[2]); N.push(...put(x, z, (r0 - r1) / h)); U.push(i / seg * 3, y > 0 ? 1 : 0); } }
    for (let i = 0; i < seg; i++) { const b = i * 2; I.push(b, b + 1, b + 2, b + 1, b + 3, b + 2); }
    for (const [y, r, s] of [[-h / 2, r0, -1], [h / 2, r1, 1]]) { if (r <= 0) continue; const b = P.length / 3, cp = put(0, 0, y);
      P.push(c[0] + cp[0], c[1] + cp[1], c[2] + cp[2]); N.push(...put(0, 0, s)); U.push(.5, .5);
      for (let i = 0; i <= seg; i++) { const t = i / seg * Math.PI * 2, p = put(Math.cos(t) * r, Math.sin(t) * r, y); P.push(c[0] + p[0], c[1] + p[1], c[2] + p[2]); N.push(...put(0, 0, s)); U.push(.5 + Math.cos(t) * .5, .5 + Math.sin(t) * .5); }
      for (let i = 0; i < seg; i++) I.push(b, b + 1 + i, b + 2 + i); }
    return [P, N, U, I];
  }

  /* build(gl, r, M, sc) -> liste de « draws » au format de glb.js ; .floor (sol), .decals (lignes et lueurs posees sur le sol), .size */
  function build(gl, r, M, sc) {
    seed = 7;
    const out = [], decals = [];
    const mk = (g, o, list = out) => { const [P, N, U, I] = g; const d = Object.assign({m:M, ...geo(gl, P, N, U, I), col:[1, 1, 1, 1], tx:null, gloss:.15, blend:false, cut:-1, two:true, emis:0}, o); list.push(d); return d; };
    const u = r / 2.7;                                  // ~1 metre (r = demi-diagonale du vehicule, ~2.7 m pour une voiture)
    const W = Math.max(2.9 * r, 7.2 * u), D = Math.max(2.9 * r, 7.2 * u), Hh = Math.max(1.9 * r, 5.2 * u);
    const tx = k => canvasTex(gl, k, T[k]);
    const sign = (k, w, h) => canvasTex(gl, 's_' + k, SIGN[k], w, h);
    const S = v => v * u;                               // metres -> unites du vehicule
    const B = (c, sz, o, tile, faces) => mk(box(c.map(S), sz.map(S), tile || [0, 0], false, faces), o);
    const C = (c, r0, h, o, axis = 'y', r1 = r0) => mk(cyl(c.map(S), S(r0), S(h), axis, S(r1)), o);
    const WHITE = {col:[.93, .93, .95, 1], gloss:.45}, GREY = {tx:tx('metal'), col:[.75, .76, .8, 1], gloss:.55}, DARK = {col:[.13, .13, .15, 1], gloss:.3};
    const w = W / u, d = D / u, hh = Hh / u;            // demi-largeur, demi-profondeur, hauteur en metres

    // sol epoxy clair (dessine apres le reflet), murs de brique, plafond sombre, piliers
    out.floor = mk(box([0, -0.01 * u, 0], [2 * W, 0.02 * u, 2 * D], [1 / S(5), 1 / S(5)], false, 'Y'), {tx:tx('epoxy'), col:[1, 1, 1, .55], gloss:.75, blend:true, two:false}, []);
    mk(box([0, Hh / 2, 0], [2 * W, Hh, 2 * D], [1 / S(2), 1 / S(2)], true, 'xXzZ'), {tx:tx('brick'), gloss:.06, two:false});
    mk(box([0, Hh, 0], [2 * W, 0.02 * u, 2 * D], [1 / S(6), 1 / S(6)], true, 'Y'), {tx:tx('ceiling'), gloss:.05, two:false, noRefl:true});
    for (const [x, z] of [[-w, -d], [w, -d], [-w, d], [w, d], [-w, 0], [w, 0]]) B([x - Math.sign(x) * .25, hh / 2, z - Math.sign(z) * .25], [.5, hh, .5], DARK);
    for (const x of [-3, 0, 3]) for (const z of [-3.5, 0, 3.5]) B([x, hh - .05, z], [1.4, .05, .16], {tx:tx('lamp'), emis:1, noRefl:true});

    // neon rose a mi-hauteur sur les quatre murs + liseré rose au pied des murs, lueur rose sur le sol
    const pink = [1, .24, .66, 1];
    for (const [c, sz] of [[[0, 1.62, d - .02], [2 * w - 1, .035, .03]], [[0, 1.62, -d + .02], [2 * w - 1, .035, .03]], [[w - .02, 1.62, 0], [.03, .035, 2 * d - 1]], [[-w + .02, 1.62, 0], [.03, .035, 2 * d - 1]]]) B(c, sz, {col:pink, emis:1});
    for (const [c, sz] of [[[0, .04, d - .04], [2 * w - 1, .05, .03]], [[0, .04, -d + .04], [2 * w - 1, .05, .03]], [[w - .04, .04, 0], [.03, .05, 2 * d - 1]], [[-w + .04, .04, 0], [.03, .05, 2 * d - 1]]]) B(c, sz, {col:pink, emis:1});
    const glow = tx('glow');
    // bande de 1,1 m le long de chaque mur ; v = 0 cote mur (rose franc), 1 vers le centre (transparent)
    for (const [cx, cz, sx, sz, xz] of [[0, d - .55, 2 * w - 1, 1.1, 'z'], [0, -d + .55, 2 * w - 1, 1.1, 'z'], [w - .55, 0, 1.1, 2 * d - 1, 'x'], [-w + .55, 0, 1.1, 2 * d - 1, 'x']]) {
      const [P, N, U, I] = box([S(cx), .004 * u, S(cz)], [S(sx), .002 * u, S(sz)], [0, 0], false, 'Y');
      for (let i = 0; i < U.length / 2; i++) { const p = xz === 'z' ? P[i * 3 + 2] : P[i * 3], c = S(xz === 'z' ? cz : cx);
        U[i * 2] = .5; U[i * 2 + 1] = Math.abs(p) > Math.abs(c) ? 0.02 : 0.98; }
      mk([P, N, U, I], {tx:glow, emis:1, blend:true}, decals);
    }
    // lignes jaunes lumineuses de part et d'autre de la baie
    for (const x of [-3.3, 3.3]) mk(box([S(x), .006 * u, 0], [S(.07), .004 * u, 2 * D - S(2.4)], [0, 0], false, 'Y'), {col:[1, .9, .5, 1], emis:.6}, decals);

    // ---- mur +Z : porte enroulable « Inhibitor » ----
    const door = (x, z, s, key, sw, sh) => {            // s = +1 mur +Z, -1 mur -Z
      const dw = 4.6, dh = 3.7, f = s > 0 ? 'z' : 'Z';
      B([x, dh / 2, z - s * .06], [dw, dh, .06], {tx:tx('slats'), gloss:.55}, [1 / S(dw), 1 / S(1.6)], f);
      for (const k of [-1, 1]) B([x + k * (dw / 2 + .12), (dh + .4) / 2, z - s * .12], [.24, dh + .4, .24], {col:[.2, .2, .23, 1], gloss:.4});
      B([x, dh + .32, z - s * .3], [dw + .5, .64, .6], {col:[.33, .33, .37, 1], gloss:.35});
      mk(box([S(x), .006 * u, S(z - s * .35)], [S(dw), .004 * u, S(.28)], [1 / S(1.4), 1 / S(.28)], false, 'Y'), {tx:tx('hazard'), emis:.35, col:[1, 1, 1, 1]}, decals);
      B([x, 2.35, z - s * .1], [sw, sh, .01], {tx:sign(key, 1024, Math.round(1024 * sh / sw)), emis:1, blend:true}, [0, 0], f);
    };
    door(.9, d, 1, 'inhibitor', 4.4, 1.5);
    door(.4, -d, -1, 'openvi', 4.2, 1.1);

    // pegboard blanc + meuble a tiroirs (a gauche de la porte vue de face = +X)
    B([4.6, 1.75, d - .04], [2.2, 1.2, .04], {tx:tx('pegboard'), gloss:.2}, [0, 0], 'z');
    B([4.6, .45, d - .35], [2.3, .9, .62], {tx:tx('drawers'), gloss:.45}, [1 / S(2.3), 1 / S(.9)]);
    B([4.6, .93, d - .35], [2.4, .05, .7], GREY);
    // chandelles
    const stand = (x, z) => { C([x, .2, z], .2, .4, WHITE, 'y', .05); C([x, .6, z], .035, .4, GREY); B([x, .82, z], [.12, .04, .12], GREY); };
    stand(4.2, d - 1.6); stand(5.2, d - 1.3); stand(-4.1, -d + 2.2);
    // enrouleur de tuyau au pied de la porte
    C([2.1, .2, d - .6], .2, .1, {col:[.9, .9, .92, 1], gloss:.4}, 'z'); C([2.1, .2, d - .6], .1, .14, DARK, 'z');

    // etageres a pneus
    const rack = (x, z, along, L = 2.0) => {
      const ax = along === 'x', P = (a, y, b) => ax ? [x + a, y, z + b] : [x + b, y, z + a];
      for (const a of [-L / 2, L / 2]) for (const b of [-.3, .3]) B(P(a, 1.25, b), [.05, 2.5, .05], WHITE);
      for (const y of [.12, .9, 1.68, 2.46]) B(P(0, y, 0), ax ? [L, .04, .64] : [.64, .04, L], WHITE);
      for (const y of [.12, .9, 1.68]) for (let k = 0; k < 7; k++) {
        const a = -L / 2 + .17 + k * (L - .34) / 6, c = P(a, y + .36, 0);
        C(c, .34, .22, {tx:tx('tire'), gloss:.12}, ax ? 'x' : 'z'); C(c, .2, .225, {col:[.55, .56, .6, 1], gloss:.6}, ax ? 'x' : 'z');
      }
    };
    rack(-2.6, d - .45, 'x'); rack(w - .45, d - 1.5, 'z'); rack(w - .45, -d + 2.2, 'z', 1.6);
    // demonte-pneu
    B([-4.3, .4, d - .6], [.7, .8, .6], WHITE); B([-4.3, 1.4, d - .85], [.14, 1.3, .14], WHITE); B([-4.3, 2.0, d - .65], [.12, .12, .5], WHITE);
    C([-4.3, .84, d - .5], .3, .08, DARK); B([-4.62, .9, d - .55], [.06, .3, .3], {col:[.8, .1, .12, 1], gloss:.5});
    // bouteilles de gaz
    C([-5.0, .6, d - .4], .13, 1.2, {col:[.75, .12, .14, 1], gloss:.6}); C([-5.32, .55, d - .4], .12, 1.1, {col:[.1, .55, .25, 1], gloss:.6});
    C([-5.0, 1.25, d - .4], .05, .12, GREY); C([-5.32, 1.15, d - .4], .05, .12, GREY);
    // servante blanche + horloge
    B([-6.1, .55, d - .45], [1.3, 1.1, .6], {tx:tx('drawers'), gloss:.45}, [1 / S(1.3), 1 / S(1.1)]); B([-6.1, 1.12, d - .45], [1.34, .04, .64], GREY);
    for (const k of [-.55, .55]) C([-6.1 + k, .05, d - .3], .05, .1, DARK);
    B([-4.6, 3.35, d - .03], [.5, .5, .02], {tx:tx('clock'), cut:.5, gloss:.3}, [0, 0], 'z');

    // ---- mur -X : « se7ensins », etabli metal, pont deux colonnes, sortie de secours ----
    B([-w + .05, 3.25, 1.6], [.01, 1.45, 4.6], {tx:sign('se7ensins', 1024, 324), emis:1, blend:true}, [0, 0], 'X');
    const bench = (x, z, rot) => { const sx = rot ? 2.2 : .8, sz = rot ? .8 : 2.2;
      B([x, .92, z], [sx, .05, sz], GREY); B([x, .25, z], [sx * .95, .04, sz * .95], GREY);
      for (const a of [-1, 1]) for (const b of [-1, 1]) B([x + a * (sx / 2 - .05), .46, z + b * (sz / 2 - .05)], [.06, .92, .06], WHITE);
      B([x + (rot ? -.7 : 0), 1.05, z + (rot ? 0 : -.7)], [.22, .2, .16], {col:[.35, .38, .42, 1], gloss:.6}); };
    bench(-w + .55, 4.2, false);
    for (const z of [-.6, -3.4]) {
      B([-w + .5, 1.7, z], [.32, 3.4, .36], WHITE); B([-w + .5, .03, z], [.6, .06, .6], GREY);
      for (const k of [-1, 1]) B([-w + 1.15, .3, z + k * .12], [1.2, .07, .09], {col:[.55, .56, .6, 1], gloss:.55});
      B([-w + .5, 3.55, z], [.5, .3, .5], WHITE);
    }
    B([-w + .02, 1.05, -5.2], [.04, 2.1, 1.0], {col:[.26, .27, .3, 1], gloss:.35}, [0, 0], 'X');
    B([-w + .05, 2.45, -5.2], [.06, .22, .55], {tx:sign('exit', 256, 100), emis:1}, [0, 0], 'X');
    const cone = (x, z) => { B([x, .02, z], [.42, .04, .42], DARK); C([x, .32, z], .19, .58, {col:[1, .42, .08, 1], gloss:.4}, 'y', .03); C([x, .36, z], .13, .08, WHITE, 'y', .11); };
    cone(-w + .8, -6.1);

    // ---- mur +X : « i64_RE », banc, compresseur, futs, plot, potence ----
    B([w - .05, 3.3, -.6], [.01, 1.5, 3.9], {tx:sign('i64', 1024, 394), emis:1, blend:true}, [0, 0], 'x');
    B([w - .4, .32, -.6], [.5, .64, 2.6], {tx:tx('drawers'), gloss:.4}, [1 / S(2.6), 1 / S(.64)]);
    C([w - .55, .45, -2.9], .22, .9, WHITE, 'z'); B([w - .55, .82, -2.9], [.3, .25, .35], {col:[.2, .21, .24, 1], gloss:.4});
    for (const [z, x] of [[-4.0, w - .5], [-4.75, w - .5]]) C([x, .45, z], .3, .9, {tx:tx('barrel'), gloss:.35});
    cone(w - 1.4, -5.6);
    // potence moteur (coin +X/+Z)
    B([w - 1.6, .06, d - 2.9], [1.4, .08, .1], WHITE); B([w - 1.6, .06, d - 2.3], [1.4, .08, .1], WHITE);
    B([w - 1.0, .95, d - 2.6], [.12, 1.9, .12], WHITE); B([w - 1.6, 1.8, d - 2.6], [1.3, .1, .1], WHITE);

    out.sort((a, b) => a.blend - b.blend);              // transparents (enseignes) en dernier
    out.decals = decals; out.refl = out.filter(d => !d.noRefl); out.size = {W, D, H:Hh};
    return out;
  }
  window.GarageEnv = {build};
})();
