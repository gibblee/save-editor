'use strict';
/* 03/12 : visionneuse GLB minimale en WebGL, sans dependance. Lit un .glb du dossier du joueur (/asset/...),
   dessine les maillages avec la couleur de base de leur materiau (sans textures), camera orbitale a la souris.
   Maillages compresses (Draco, meshopt) non pris en charge : un message le dit. */
(() => {
  const M = {
    id: () => [1,0,0,0, 0,1,0,0, 0,0,1,0, 0,0,0,1],
    mul(a, b) { const o = new Array(16); for (let c = 0; c < 4; c++) for (let r = 0; r < 4; r++) { let s = 0; for (let k = 0; k < 4; k++) s += a[k * 4 + r] * b[c * 4 + k]; o[c * 4 + r] = s; } return o; },
    trs(t = [0,0,0], q = [0,0,0,1], s = [1,1,1]) {
      const [x, y, z, w] = q, x2 = x + x, y2 = y + y, z2 = z + z;
      const xx = x * x2, xy = x * y2, xz = x * z2, yy = y * y2, yz = y * z2, zz = z * z2, wx = w * x2, wy = w * y2, wz = w * z2;
      return [(1 - (yy + zz)) * s[0], (xy + wz) * s[0], (xz - wy) * s[0], 0, (xy - wz) * s[1], (1 - (xx + zz)) * s[1], (yz + wx) * s[1], 0,
              (xz + wy) * s[2], (yz - wx) * s[2], (1 - (xx + yy)) * s[2], 0, t[0], t[1], t[2], 1];
    },
    persp(fov, asp, n, f) { const t = 1 / Math.tan(fov / 2); return [t / asp,0,0,0, 0,t,0,0, 0,0,(f + n) / (n - f),-1, 0,0,2 * f * n / (n - f),0]; },
    look(e, c, u) {
      const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]], cr = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
      const nz = v => { const l = Math.hypot(...v) || 1; return v.map(x => x / l); }, dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
      const z = nz(sub(e, c)), x = nz(cr(u, z)), y = cr(z, x);
      return [x[0],y[0],z[0],0, x[1],y[1],z[1],0, x[2],y[2],z[2],0, -dot(x, e),-dot(y, e),-dot(z, e),1];
    },
    apply(m, p) { return [m[0] * p[0] + m[4] * p[1] + m[8] * p[2] + m[12], m[1] * p[0] + m[5] * p[1] + m[9] * p[2] + m[13], m[2] * p[0] + m[6] * p[1] + m[10] * p[2] + m[14]]; },
  };
  // 03/12 : textures de couleur (PNG dans le .glb, exports OpenVI-CE), coordonnees UV, transparence MASK / BLEND
  // 03/12 : eclairage studio (diffus + speculaire + vernis / fresnel + reflet d'environnement), passe miroir pour le sol
  const VS = `attribute vec3 p;attribute vec3 n;attribute vec2 uv;uniform mat4 mvp;uniform mat4 mdl;varying vec3 vn;varying vec2 vuv;varying vec3 vw;
    void main(){vn=(mdl*vec4(n,0.0)).xyz;vuv=uv;vec4 w=mdl*vec4(p,1.0);vw=w.xyz;gl_Position=mvp*w;}`;
  const FS = `precision mediump float;varying vec3 vn;varying vec2 vuv;varying vec3 vw;uniform vec4 col;uniform float hasN;uniform float hasT;uniform sampler2D tex;uniform float cut;
    uniform vec3 eye;uniform vec3 upv;uniform vec3 k1;uniform vec3 k2;uniform float gloss;uniform float refl;uniform vec3 sky;uniform vec3 lightc;uniform float studio;uniform float emis;
    void main(){vec4 c=col;if(hasT>0.5)c*=texture2D(tex,vuv);if(c.a<cut)discard;if(emis>0.0){gl_FragColor=vec4(c.rgb*(0.55+emis*0.75),refl>0.0?c.a*min(1.0,refl*1.6):c.a);return;}vec3 N=hasN>0.5?normalize(gl_FrontFacing?vn:-vn):upv;
    if(studio<0.5){float l=hasN>0.5?0.38+0.62*max(dot(N,normalize(vec3(0.4,0.8,0.5))),0.0)+0.18*max(dot(N,normalize(vec3(-0.6,0.2,-0.7))),0.0):0.85;gl_FragColor=vec4(c.rgb*l,c.a);return;}
    vec3 V=normalize(eye-vw);float d1=max(dot(N,k1),0.0),d2=max(dot(N,k2),0.0);
    vec3 dif=c.rgb*(0.36+0.62*d1*lightc+0.26*d2);vec3 H=normalize(k1+V);
    float sp=pow(max(dot(N,H),0.0),mix(10.0,140.0,gloss))*mix(0.04,1.1,gloss);
    vec3 R=reflect(-V,N);float t=dot(R,upv)*0.5+0.5;vec3 env=mix(vec3(0.05,0.045,0.06),sky,smoothstep(0.45,0.95,t))+vec3(0.9)*smoothstep(0.93,0.99,t)*0.5;
    float fr=pow(1.0-max(dot(N,V),0.0),4.0);vec3 o=dif+sp*lightc+env*(gloss*0.22+fr*gloss*0.75)+lightc*fr*0.10;
    if(refl>0.0){o*=0.55;gl_FragColor=vec4(o,c.a*refl);}else gl_FragColor=vec4(o,c.a);}`;
  // sol du studio : disque brillant qui s'efface, grille fine, anneau neon, ombre de contact sous le vehicule
  const VF = `attribute vec2 fp;uniform mat4 mvp;uniform vec3 c0;uniform vec3 ax;uniform vec3 az;varying vec2 vf;
    void main(){vf=fp;gl_Position=mvp*vec4(c0+ax*fp.x+az*fp.y,1.0);}`;
  const FF = `precision mediump float;varying vec2 vf;uniform vec2 shr;uniform vec3 floorc;uniform vec3 ringc;uniform float shonly;
    void main(){float r=length(vf);if(r>1.0)discard;float a=1.0-smoothstep(0.45,1.0,r);vec2 g=abs(fract(vf*12.0)-0.5);
    float line=(1.0-smoothstep(0.0,0.035,min(g.x,g.y)))*(1.0-smoothstep(0.2,0.9,r));float sh=1.0-smoothstep(0.55,1.25,length(vf/shr));if(shonly>0.5){gl_FragColor=vec4(0.0,0.0,0.0,sh*0.72);return;}
    vec3 o=floorc+vec3(line*0.05)+ringc*exp(-pow((r-0.66)/0.012,2.0))*0.9+ringc*0.06*(1.0-r);o*=1.0-sh*0.8;
    gl_FragColor=vec4(o,max(a*0.78,sh*0.9*a));}`;
  // 03/12 : memes ambiances que le menu « Look » de Vice : Mod shop (la piece de garage3d.js), Studio, Noon, Golden hour, Night, Overcast
  const SCENES = {
    garage:{floor:[0.07, 0.065, 0.085], ring:[0, 0, 0], sky:[0.75, 0.55, 0.7], light:[1, 0.97, 0.95], room:true},
    studio:{floor:[0.16, 0.16, 0.18], ring:[0, 0, 0], sky:[0.55, 0.55, 0.6], light:[1, 0.98, 0.96]},
    noon:{floor:[0.5, 0.51, 0.54], ring:[0, 0, 0], sky:[0.85, 0.88, 0.95], light:[1, 1, 0.98]},
    golden:{floor:[0.36, 0.28, 0.22], ring:[0, 0, 0], sky:[1, 0.72, 0.45], light:[1, 0.82, 0.6]},
    night:{floor:[0.12, 0.14, 0.2], ring:[0, 0, 0], sky:[0.22, 0.28, 0.45], light:[0.55, 0.62, 0.85]},
    overcast:{floor:[0.36, 0.38, 0.41], ring:[0, 0, 0], sky:[0.7, 0.73, 0.78], light:[0.88, 0.9, 0.94]}};
  SCENES.neon = SCENES.garage; SCENES.sunset = SCENES.golden;     // anciens noms gardes en memoire

  async function load(url) {
    const buf = await (await fetch(url)).arrayBuffer(), dv = new DataView(buf);
    if (dv.getUint32(0, true) !== 0x46546c67) throw new Error('not a .glb file');
    let off = 12, json = null, bin = null;
    while (off < buf.byteLength) {
      const len = dv.getUint32(off, true), type = dv.getUint32(off + 4, true);
      if (type === 0x4e4f534a) json = JSON.parse(new TextDecoder().decode(new Uint8Array(buf, off + 8, len)));
      if (type === 0x004e4942) bin = buf.slice(off + 8, off + 8 + len);
      off += 8 + len;
    }
    const ext = [...(json.extensionsRequired || [])];
    if (ext.some(e => /draco|meshopt/i.test(e))) throw new Error('compressed model (' + ext.join(', ') + ') not supported');
    return {json, bin};
  }
  function accessor(g, i) {
    const a = g.json.accessors[i], bv = g.json.bufferViews[a.bufferView], comps = {SCALAR:1, VEC2:2, VEC3:3, VEC4:4, MAT2:4, MAT3:9, MAT4:16}[a.type];
    const T = {5120:Int8Array, 5121:Uint8Array, 5122:Int16Array, 5123:Uint16Array, 5125:Uint32Array, 5126:Float32Array}[a.componentType];
    const stride = bv.byteStride || 0, start = (bv.byteOffset || 0) + (a.byteOffset || 0);
    if (!stride || stride === comps * T.BYTES_PER_ELEMENT) return new T(g.bin, start, a.count * comps).slice();
    const out = new T(a.count * comps), src = new DataView(g.bin), get = {5120:'getInt8', 5121:'getUint8', 5122:'getInt16', 5123:'getUint16', 5125:'getUint32', 5126:'getFloat32'}[a.componentType];
    for (let i = 0; i < a.count; i++) for (let c = 0; c < comps; c++) out[i * comps + c] = src[get](start + i * stride + c * T.BYTES_PER_ELEMENT, true);
    return out;
  }

  window.GLBView = async function (canvas, url, onInfo, opts = {}) {
    const studio = !!opts.studio;                       // 03/12 : car editor : scene studio sur fond transparent (decor en CSS)
    const ctxo = {antialias:true, alpha:studio, premultipliedAlpha:false};
    const gl = canvas.getContext('webgl2', ctxo) || canvas.getContext('webgl', ctxo);
    if (!gl) throw new Error('WebGL unavailable');
    const gl2 = typeof WebGL2RenderingContext !== 'undefined' && gl instanceof WebGL2RenderingContext;
    const u32 = gl2 || gl.getExtension('OES_element_index_uint');
    // 03/12 : outfit editor : plusieurs .glb (une piece par vetement) dans la meme scene ; un echec de piece n'arrete pas les autres
    const urls = Array.isArray(url) ? url : [url];
    const gs = (await Promise.all(urls.map(u => load(u).catch(e => (urls.length > 1 ? null : Promise.reject(e)))))).filter(Boolean);
    if (!gs.length) throw new Error('no model loaded');
    const sh = (t, s) => { const o = gl.createShader(t); gl.shaderSource(o, s); gl.compileShader(o); return o; };
    const pr = gl.createProgram(); gl.attachShader(pr, sh(gl.VERTEX_SHADER, VS)); gl.attachShader(pr, sh(gl.FRAGMENT_SHADER, FS)); gl.linkProgram(pr); gl.useProgram(pr);
    const loc = {p:gl.getAttribLocation(pr, 'p'), n:gl.getAttribLocation(pr, 'n'), uv:gl.getAttribLocation(pr, 'uv'), mvp:gl.getUniformLocation(pr, 'mvp'), mdl:gl.getUniformLocation(pr, 'mdl'),
                 col:gl.getUniformLocation(pr, 'col'), hasN:gl.getUniformLocation(pr, 'hasN'), hasT:gl.getUniformLocation(pr, 'hasT'), tex:gl.getUniformLocation(pr, 'tex'), cut:gl.getUniformLocation(pr, 'cut')};
    for (const k of ['eye', 'upv', 'k1', 'k2', 'gloss', 'refl', 'sky', 'lightc', 'studio', 'emis']) loc[k] = gl.getUniformLocation(pr, k);
    const fpr = gl.createProgram(); gl.attachShader(fpr, sh(gl.VERTEX_SHADER, VF)); gl.attachShader(fpr, sh(gl.FRAGMENT_SHADER, FF)); gl.linkProgram(fpr);
    const floc = {fp:gl.getAttribLocation(fpr, 'fp')}; for (const k of ['mvp', 'c0', 'ax', 'az', 'shr', 'floorc', 'ringc', 'shonly']) floc[k] = gl.getUniformLocation(fpr, k);
    const fbuf = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, fbuf); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW);
    gl.useProgram(pr);
    // textures : images PNG/JPEG du .glb, decodees par le navigateur, chargees a la demande
    const texCache = new Map();
    const texture = (g, ti) => {
      const key = gs.indexOf(g) + ':' + ti;
      if (texCache.has(key)) return texCache.get(key);
      const t = g.json.textures?.[ti], im = t && g.json.images?.[t.source];
      const slot = {tex:null};
      texCache.set(key, slot);
      if (!im || im.bufferView === undefined) return slot;
      const bv = g.json.bufferViews[im.bufferView];
      const blob = new Blob([new Uint8Array(g.bin, bv.byteOffset || 0, bv.byteLength)], {type:im.mimeType || 'image/png'});
      createImageBitmap(blob).then(bmp => {
        const tx = gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D, tx);
        gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, false);
        gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, bmp);
        const pot = x => (x & (x - 1)) === 0;
        if (gl2 || (pot(bmp.width) && pot(bmp.height))) { gl.generateMipmap(gl.TEXTURE_2D); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.REPEAT); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.REPEAT); }
        else { gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE); }
        slot.tex = tx; bmp.close?.();
      }).catch(() => {});
      return slot;
    };
    const draws = [], lo = [Infinity, Infinity, Infinity], hi = [-Infinity, -Infinity, -Infinity];
    let tris = 0, ntex = 0;
    // 03/12 : peau (skin) posee au repos sur le CPU : position = somme des poids x (monde du joint x inverse bind) x sommet
    const skinned = (g, world, nd, p, pos, nor) => {
      const sk = g.json.skins?.[nd.skin], a = p.attributes;
      if (!sk || a.JOINTS_0 === undefined || a.WEIGHTS_0 === undefined) return null;
      const ibm = sk.inverseBindMatrices !== undefined ? accessor(g, sk.inverseBindMatrices) : null;
      const jm = sk.joints.map((j, k) => M.mul(world[j] || M.id(), ibm ? Array.from(ibm.subarray(k * 16, k * 16 + 16)) : M.id()));
      const norm = (arr, ai) => { const ct = g.json.accessors[ai].componentType; return ct === 5121 ? Float32Array.from(arr, v => v / 255) : ct === 5123 ? Float32Array.from(arr, v => v / 65535) : arr; };
      const sets = [[a.JOINTS_0, a.WEIGHTS_0], [a.JOINTS_1, a.WEIGHTS_1]].filter(s => s[0] !== undefined && s[1] !== undefined).map(([j, w]) => [accessor(g, j), norm(accessor(g, w), w)]);
      const n = pos.length / 3, op = new Float32Array(pos.length), on = nor ? new Float32Array(nor.length) : null;
      for (let i = 0; i < n; i++) {
        let x = 0, y = 0, z = 0, nx = 0, ny = 0, nz = 0, tw = 0;
        const px = pos[i * 3], py = pos[i * 3 + 1], pz = pos[i * 3 + 2];
        for (const [J, Wt] of sets) for (let k = 0; k < 4; k++) {
          const w = Wt[i * 4 + k]; if (!w) continue; const m = jm[J[i * 4 + k]]; if (!m) continue; tw += w;
          x += w * (m[0] * px + m[4] * py + m[8] * pz + m[12]); y += w * (m[1] * px + m[5] * py + m[9] * pz + m[13]); z += w * (m[2] * px + m[6] * py + m[10] * pz + m[14]);
          if (nor) { const qx = nor[i * 3], qy = nor[i * 3 + 1], qz = nor[i * 3 + 2]; nx += w * (m[0] * qx + m[4] * qy + m[8] * qz); ny += w * (m[1] * qx + m[5] * qy + m[9] * qz); nz += w * (m[2] * qx + m[6] * qy + m[10] * qz); }
        }
        if (tw > 0) { op[i * 3] = x / tw; op[i * 3 + 1] = y / tw; op[i * 3 + 2] = z / tw; } else { op[i * 3] = px; op[i * 3 + 1] = py; op[i * 3 + 2] = pz; }
        if (on) { on[i * 3] = nx; on[i * 3 + 1] = ny; on[i * 3 + 2] = nz; }
      }
      return [op, on];
    };
    let g = null, world = null;
    const visit = (ni, parent) => {
      const nd = g.json.nodes[ni], m0 = M.mul(parent, nd.matrix || M.trs(nd.translation, nd.rotation, nd.scale));
      let m = m0;
      if (nd.mesh !== undefined) for (const p of g.json.meshes[nd.mesh].primitives) {
        if ((p.mode ?? 4) !== 4 || p.attributes.POSITION === undefined) continue;
        let pos = accessor(g, p.attributes.POSITION), nor = p.attributes.NORMAL !== undefined ? accessor(g, p.attributes.NORMAL) : null;
        m = m0;
        if (nd.skin !== undefined) { const s = skinned(g, world, nd, p, pos, nor); if (s) { [pos, nor] = s; m = M.id(); } }
        const uv = p.attributes.TEXCOORD_0 !== undefined ? accessor(g, p.attributes.TEXCOORD_0) : null;
        let idx = p.indices !== undefined ? accessor(g, p.indices) : null;
        if (idx instanceof Uint32Array && !u32) continue;
        if (idx instanceof Uint8Array) idx = Uint16Array.from(idx);
        for (let i = 0; i < pos.length; i += 3) { const w = M.apply(m, [pos[i], pos[i + 1], pos[i + 2]]); for (let k = 0; k < 3; k++) { lo[k] = Math.min(lo[k], w[k]); hi[k] = Math.max(hi[k], w[k]); } }
        const mk = (data, target) => { const b = gl.createBuffer(); gl.bindBuffer(target, b); gl.bufferData(target, data, gl.STATIC_DRAW); return b; };
        const mat = p.material !== undefined ? g.json.materials[p.material] : null, pbr = mat?.pbrMetallicRoughness || {};
        const col = pbr.baseColorFactor || [0.72, 0.72, 0.76, 1];
        const tx = uv && pbr.baseColorTexture ? texture(g, pbr.baseColorTexture.index) : null;
        if (tx) ntex++;
        const mode = mat?.alphaMode || 'OPAQUE';
        const op = mat?.extras?.openviVehiclePaint;   // 03/12 : materiau peint (export OpenVI-CE)
        const metal = op && (op.metal || [0, 0])[1] > 0.5, eff = (mat?.extras?.sourceEffect || mat?.name || '').toLowerCase();
        const gloss = /glass|windshield/.test(eff) ? 0.95 : op ? (metal ? 0.9 : 0.85) : /tyre/.test(eff) ? 0.08 : Math.max(0.1, 1 - (pbr.roughnessFactor ?? 0.75));
        draws.push({paint:op && op.palette === 0 && !((op.metal || [0, 0])[1] > 0.5) ? (op.record || '?') : null, tris:(idx ? idx.length : pos.length / 3) / 3, gloss, m, pos:mk(pos, gl.ARRAY_BUFFER), nor:nor ? mk(nor, gl.ARRAY_BUFFER) : null, uv:uv ? mk(uv, gl.ARRAY_BUFFER) : null, tx,
                    idx:idx ? mk(idx, gl.ELEMENT_ARRAY_BUFFER) : null, count:idx ? idx.length : pos.length / 3, type:idx instanceof Uint32Array ? gl.UNSIGNED_INT : gl.UNSIGNED_SHORT,
                    col, blend:mode === 'BLEND', cut:mode === 'MASK' ? (mat.alphaCutoff ?? 0.5) : mode === 'BLEND' ? 0.01 : -1, two:!!mat?.doubleSided});
        tris += (idx ? idx.length : pos.length / 3) / 3;
      }
      for (const c of nd.children || []) visit(c, m0);
    };
    for (g of gs) {
      const scene = g.json.scenes?.[g.json.scene ?? 0], roots = scene ? scene.nodes : g.json.nodes.map((_, i) => i);
      world = [];                                       // matrices monde de tous les noeuds (joints du squelette)
      const walk = (ni, parent) => { const nd = g.json.nodes[ni]; world[ni] = M.mul(parent, nd.matrix || M.trs(nd.translation, nd.rotation, nd.scale)); for (const c of nd.children || []) walk(c, world[ni]); };
      for (const r of roots) walk(r, M.id());
      for (const r of roots) visit(r, M.id());
    }
    if (!draws.length) throw new Error('no mesh found in this file');
    draws.sort((a, b) => a.blend - b.blend);            // transparents en dernier
    const ctr = [0, 1, 2].map(k => (lo[k] + hi[k]) / 2), rad = Math.hypot(hi[0] - lo[0], hi[1] - lo[1], hi[2] - lo[2]) / 2 || 1;
    const up = opts.yup ? [0, 1, 0] : (hi[2] - lo[2]) < (hi[1] - lo[1]) ? [0, 0, 1] : [0, 1, 0];   // axe vertical = le plus court de Y et Z (hauteur du vehicule) ; perso debout : Y impose
    let yaw = 0.8, pitch = 0.35, dist = rad * 2.6, drag = null, alive = true, zoom = 2.4, lift = 0, spin = !!opts.spin, sc = SCENES[opts.scene] || SCENES.garage;
    onInfo?.({meshes:draws.length, triangles:Math.round(tris), textured:ntex});
    gl.uniform1i(loc.tex, 0);
    const Y = !up[2], H = Y ? 1 : 2, A = 0, B = Y ? 2 : 1;          // axe vertical et axes du sol
    const ground = lo[H] + (hi[H] - lo[H]) * 0.004, fr = rad * 3.2;
    const mirror = M.id(); mirror[H * 5] = -1; mirror[12 + H] = 2 * ground;
    const kv = (x, v, z) => { const o = [0, 0, 0]; o[A] = x; o[H] = v; o[B] = z; const l = Math.hypot(...o); return o.map(q => q / l); };
    const K1 = kv(0.35, 0.85, 0.45), K2 = kv(-0.6, 0.25, -0.7);
    // 03/12 : garage 3D (garage3d.js), repere local Y en haut centre sous le vehicule
    const envM = Y ? [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, ctr[0], ground, ctr[2], 1] : [1, 0, 0, 0, 0, 0, 1, 0, 0, -1, 0, 0, ctr[0], ctr[1], ground, 1];
    let env = null;
    const maxDist = () => env ? Math.min(env.size.W, env.size.D) * 0.93 : rad * 10;
    const makeEnv = () => { env = studio && sc.room && window.GarageEnv ? window.GarageEnv.build(gl, rad, envM, sc) : null; if (env) dist = Math.min(dist, maxDist()); };
    const drawCar = (refl, cullFront, list = draws) => {
      for (const d of list) {
        if (refl && d.blend && !d.emis) continue;
        if (d.blend || refl) { gl.enable(gl.BLEND); gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA); gl.depthMask(!d.blend); } else { gl.disable(gl.BLEND); gl.depthMask(true); }
        if (d.two) gl.disable(gl.CULL_FACE); else { gl.enable(gl.CULL_FACE); gl.cullFace(cullFront ? gl.FRONT : gl.BACK); }
        gl.uniformMatrix4fv(loc.mdl, false, refl ? M.mul(mirror, d.m) : d.m); gl.uniform4fv(loc.col, d.col); gl.uniform1f(loc.hasN, d.nor ? 1 : 0); gl.uniform1f(loc.cut, d.cut);
        gl.uniform1f(loc.gloss, d.gloss); gl.uniform1f(loc.refl, refl); gl.uniform1f(loc.emis, d.emis || 0);
        const tx = d.tx?.tex; gl.uniform1f(loc.hasT, tx ? 1 : 0); gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, tx || null);
        gl.bindBuffer(gl.ARRAY_BUFFER, d.pos); gl.enableVertexAttribArray(loc.p); gl.vertexAttribPointer(loc.p, 3, gl.FLOAT, false, 0, 0);
        if (d.nor) { gl.bindBuffer(gl.ARRAY_BUFFER, d.nor); gl.enableVertexAttribArray(loc.n); gl.vertexAttribPointer(loc.n, 3, gl.FLOAT, false, 0, 0); }
        else { gl.disableVertexAttribArray(loc.n); gl.vertexAttrib3f(loc.n, 0, 0, 1); }
        if (loc.uv >= 0) { if (d.uv) { gl.bindBuffer(gl.ARRAY_BUFFER, d.uv); gl.enableVertexAttribArray(loc.uv); gl.vertexAttribPointer(loc.uv, 2, gl.FLOAT, false, 0, 0); } else { gl.disableVertexAttribArray(loc.uv); gl.vertexAttrib2f(loc.uv, 0, 0); } }
        if (d.idx) { gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, d.idx); gl.drawElements(gl.TRIANGLES, d.count, d.type, 0); } else gl.drawArrays(gl.TRIANGLES, 0, d.count);
      }
      gl.cullFace(gl.BACK);
    };
    const frame = () => {
      if (!alive) return;
      const w = canvas.clientWidth, h = canvas.clientHeight;
      if (canvas.width !== w * devicePixelRatio) { canvas.width = w * devicePixelRatio; canvas.height = h * devicePixelRatio; }
      if (spin && !drag) yaw += 0.0025;
      gl.viewport(0, 0, canvas.width, canvas.height);
      if (studio && !env) gl.clearColor(0, 0, 0, 0); else gl.clearColor(0.03, 0.03, 0.04, 1);
      gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT); gl.enable(gl.DEPTH_TEST);
      const cp = Math.cos(pitch), off = up[2] ? [Math.cos(yaw) * cp, Math.sin(yaw) * cp, Math.sin(pitch)] : [Math.cos(yaw) * cp, Math.sin(pitch), Math.sin(yaw) * cp];
      const tgt = ctr.map((c, k) => c - up[k] * lift * rad), eye = tgt.map((c, k) => c + off[k] * dist);
      const mvp = M.mul(M.persp(0.8, w / h, rad / 50, rad * 30), M.look(eye, tgt, up));
      gl.useProgram(pr);
      gl.uniformMatrix4fv(loc.mvp, false, mvp); gl.uniform1f(loc.studio, studio ? 1 : 0);
      gl.uniform3fv(loc.eye, eye); gl.uniform3fv(loc.upv, up); gl.uniform3fv(loc.k1, K1); gl.uniform3fv(loc.k2, K2); gl.uniform3fv(loc.sky, sc.sky); gl.uniform3fv(loc.lightc, sc.light);
      if (env) drawCar(0, false, env);                          // murs, plafond, decor du garage
      if (studio && eye[H] > ground) {
        if (env) drawCar(0.55, true, env.refl);                      // Mod shop : la piece se reflete dans l'epoxy (enseignes, neons, portes)
        drawCar(env ? 0.7 : 0.32, true);                        // reflet sur le sol (vehicule en miroir sous le plan)
        if (env) { drawCar(0, false, [env.floor]); drawCar(0, false, env.decals); }   // epoxy translucide sur le reflet, puis lignes et lueurs
        gl.useProgram(fpr); gl.enable(gl.BLEND); gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA); gl.depthMask(false); gl.disable(gl.CULL_FACE);
        const c0 = ctr.slice(); c0[H] = ground; const ax = [0, 0, 0], az = [0, 0, 0]; ax[A] = fr; az[B] = fr;
        gl.uniformMatrix4fv(floc.mvp, false, mvp); gl.uniform3fv(floc.c0, c0); gl.uniform3fv(floc.ax, ax); gl.uniform3fv(floc.az, az);
        gl.uniform2fv(floc.shr, [(hi[A] - lo[A]) / 2 / fr * 1.08, (hi[B] - lo[B]) / 2 / fr * 1.08]); gl.uniform3fv(floc.floorc, sc.floor); gl.uniform3fv(floc.ringc, sc.ring); gl.uniform1f(floc.shonly, env ? 1 : 0);
        gl.bindBuffer(gl.ARRAY_BUFFER, fbuf); gl.enableVertexAttribArray(floc.fp); gl.vertexAttribPointer(floc.fp, 2, gl.FLOAT, false, 0, 0);
        gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4); gl.disableVertexAttribArray(floc.fp);
        gl.useProgram(pr);
      }
      drawCar(0, false);
      gl.depthMask(true);
      requestAnimationFrame(frame);
    };
    canvas.onpointerdown = e => { spin = false; drag = [e.clientX, e.clientY]; canvas.setPointerCapture(e.pointerId); };
    canvas.onpointermove = e => { if (!drag) return; yaw -= (e.clientX - drag[0]) * 0.01; pitch = Math.max(-1.4, Math.min(1.4, pitch + (e.clientY - drag[1]) * 0.01)); drag = [e.clientX, e.clientY]; };
    canvas.onpointerup = () => { drag = null; };
    canvas.onwheel = e => { e.preventDefault(); dist = Math.max(rad * 0.6, Math.min(maxDist(), dist * (e.deltaY > 0 ? 1.1 : 0.9))); };
    makeEnv();
    frame();
    const stop = () => { alive = false; for (const s of texCache.values()) if (s.tex) gl.deleteTexture(s.tex); };
    // 03/12 : vues du car editor. Export OpenVI-CE (Y en haut) : l'avant du vehicule est vers -Z, la gauche vers -X.
    const VIEWS = opts.views ? opts.views : up[2] ? {front:[Math.PI / 2, 0.12], side:[Math.PI, 0.08], back:[-Math.PI / 2, 0.12], top:[Math.PI / 2, 1.38], q:[Math.PI * 0.75, 0.35]}   // format du jeu : avant vers +Y
                        : {front:[-Math.PI / 2, 0.12], side:[Math.PI, 0.08], back:[Math.PI / 2, 0.12], top:[-Math.PI / 2, 1.38], q:[-Math.PI * 0.27, 0.2]};   // ¾ avant droit, comme Vice
    stop.view = name => { const v = VIEWS[name] || VIEWS.q; yaw = v[0]; pitch = v[1]; dist = Math.min(maxDist(), rad * zoom * (name === 'top' ? 1.2 : 1)); };
    stop.fit = (z, l) => { zoom = z; lift = l; dist = Math.min(maxDist(), rad * zoom); };   // car editor : recul et cadrage (vehicule au-dessus du bandeau d'options)
    // 03/12 : teinte de la carrosserie = le groupe de materiaux peints (palette 0, non chromes) qui couvre le plus de triangles
    const body = (() => { const by = {}; for (const d of draws) if (d.paint) by[d.paint] = (by[d.paint] || 0) + d.tris;
      const best = Object.entries(by).sort((a, b) => b[1] - a[1])[0]; return best ? draws.filter(d => d.paint === best[0]) : []; })();
    for (const d of body) { d.col0 = d.col; d.tx0 = d.tx; }
    stop.paint = hex => { const c = hex && /^#[0-9a-f]{6}$/i.test(hex) ? [1, 3, 5].map(i => parseInt(hex.slice(i, i + 2), 16) / 255) : null;
      for (const d of body) { d.col = c ? [c[0], c[1], c[2], 1] : d.col0; d.tx = c ? null : d.tx0; } return body.length; };
    stop.spin = on => { spin = on === undefined ? !spin : !!on; return spin; };
    stop.scene = name => { sc = SCENES[name] || SCENES.garage; makeEnv(); };
    // 03/12 : outfit editor : gros plan sur la tete (haut de la silhouette)
    stop.bounds = () => ({lo, hi, ctr, rad, up, dist, yaw, pitch});   // diagnostic
    stop.head = () => { const v = VIEWS.front || VIEWS.q; yaw = v[0]; pitch = 0.04; lift = -0.42 * (hi[H] - lo[H]) / rad; dist = rad * 0.5; };
    stop.cabin = () => { yaw = Math.PI / 2; pitch = 0.05; dist = rad * 0.7; };
    stop.view('q');
    return stop;
  };
})();
