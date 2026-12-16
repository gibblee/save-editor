"""Donnees de l'editeur (lecture seule) : garde-robe, tenues, kits du corps, stats, munitions, position, vehicules, rapports.

S'appuie sur les outils deja valides de ../../tools (wardrobe, jsav_edit, hashnames, save_report...).
Les historiques (vetements vus, kits vus, positions) viennent des saves dechiffrees de ../../travail, mis en cache.
"""
import csv, glob, json, os, re, struct, sys, zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TOOLS, DB, WORK = ROOT / 'tools', ROOT / 'hashdb', ROOT / 'travail'
# 16/12 : caches calcules (historique, pieces de vehicules). L'app Mac est signee et peut etre en lecture seule : son lanceur
# donne GSE_CACHE (~/Library/Application Support/GTA6SaveEditor/cache). Sinon, comme avant, a cote des donnees.
CACHE = Path(os.environ['GSE_CACHE']) if os.environ.get('GSE_CACHE') else DB
sys.path.insert(0, str(TOOLS))
import money  # noqa: E402
import wardrobe as W  # noqa: E402
import hashnames as H  # noqa: E402
import save_report as SR  # noqa: E402
import jsav_edit as JE  # noqa: E402
import outfits_todo as OT  # noqa: E402
from name_garments import joaat  # noqa: E402

CHARS = [{'id': 'charlucia', 'name': 'Lucia', 'inv': 0, 'key': '0xd058819f', 'fit': 'fr1'},
         {'id': 'charjason', 'name': 'Jason', 'inv': 1, 'key': '0x072b3ff4', 'fit': 'mr1'}]
PROVENANCE = {0x236436bf: 'Dragon Gate (Y Hotel)', 0x6b2e1a88: 'Guardia brothers', 0xc3a10d19: 'KD'}
MANUAL_EN = {0x3874b7f7: 'Explosive collar (hunter mission, Hyde Island)', 0xbd36eecf: 'Crowex Kaleidoscope (Daytona Rainbow, found in a villa)',
             0x4f4a1246: 'Large hoop earrings (gold)', 0x6539db49: 'Round tattoo with stick figures (?)', 0xeb51a0a5: 'Hawaiian shirt, yellow tropical huts',
             0xc9bf0b89: 'Worn Harrington jacket, deep red', 0x95b4268a: 'H-strap sandals (taupe suede)', 0x12146d78: 'Le Chien sneakers',
             0x84f74878: 'Explosive collar, mission version (?)', 0xdb488b59: 'Jason hairstyle (before barber, 28/11)', 0x963f2722: 'Jason hairstyle (after barber, 28/11)'}
UNKNOWN = 'Unknown item'
PART_RE = re.compile(r'^(rim_|tyre_|brakedisc_|caliper_|cmn_|[a-z0-9]+_(bonnet|spoiler|splitter|diffuser|roof|skirt|exhaust|bumf|bumr|grille|wing|mirror|seat|stwheel|livery|fender|hood|forks|mudguard|windshield|fuel_tank|sprocket|fairing|canards|int_cage|lights))')
_cache = {}


def u32(v):
    if isinstance(v, dict):
        v = v.get('$data', 0)
    if isinstance(v, str):
        return int(v, 16) if v.startswith('0x') else 0
    return v & 0xffffffff if isinstance(v, int) and not isinstance(v, bool) else 0


# ---------- noms ----------

def names():
    f, m = DB / 'garderobe_noms.tsv', DB / 'noms_manuels.tsv'
    key = ('names', f.stat().st_mtime if f.exists() else 0, m.stat().st_mtime if m.exists() else 0)
    if key not in _cache:
        out = {}
        if f.exists():
            for line in f.read_text(encoding='utf-8').splitlines()[1:]:
                c = line.split('\t')
                out[int(c[0])] = {'name': c[2], 'label': c[3]}
        cr = DB / 'garderobe_noms_crack.tsv'          # noms retrouves par tools/crack_garments.py
        if cr.exists():
            for line in cr.read_text(encoding='utf-8').splitlines()[1:]:
                c = line.split('\t')
                if len(c) == 2:
                    out.setdefault(int(c[0], 16), {'name': c[1], 'label': ''})
        xc = WORK / 'xeno_data' / 'garments_catalog.json'
        if xc.exists():
            for it in json.loads(xc.read_text(encoding='utf-8'))['items']:
                if it.get('name'):
                    out.setdefault(int(it['hash'], 16), {'name': it['name'], 'label': ''})
        if m.exists():
            for r in csv.DictReader(m.open(encoding='utf-8'), delimiter='\t'):
                u = int(r['hex'], 16)
                out.setdefault(u, {'name': '', 'label': ''})['label'] = r['nom']
        _cache.clear() if len(_cache) > 50 else None
        _cache[key] = out
    return _cache[key]


def game_names():
    """Noms affiches en jeu, extraits des fichiers du jeu par OpenVI-CE (tools/ov_index.py -> hashdb/ov_names.json).
    {'items': {hex: [texte, variante, nom, famille]}, 'vparts': {hex: [texte, nom]}, 'vmodels': {hex: texte}} ; vide si absent."""
    if 'ov' not in _cache:
        f = DB / 'ov_names.json'
        _cache['ov'] = json.loads(f.read_text(encoding='utf-8')) if f.exists() else {'items': {}, 'vparts': {}, 'vmodels': {}}
    return _cache['ov']


def game_title(u):
    """« Senator Mask · Peach Beige » pour un id d'objet, ou '' si le jeu ne lui donne pas de texte."""
    g = game_names()['items'].get('%08x' % u)
    if not g or not g[0]:
        return ''
    return g[0] + (' · ' + g[1] if g[1] else '')


def vehicle_names():
    """hash du modele -> nom affiche en jeu (OpenVI-CE d'abord, puis catalogue Xeno / GTA Town : « Alvino V1 », « SFB 1000 »...)."""
    if 'vnames' not in _cache:
        out = {int(k, 16): v for k, v in game_names()['vmodels'].items()}
        f = WORK / 'xeno_data' / 'master_database.json'
        if f.exists():
            for v in json.loads(f.read_text(encoding='utf-8'))['categories']['vehicles']:
                if v['id'].startswith('0x') and v.get('name') and not v['name'].startswith('Vehicle model'):
                    out.setdefault(int(v['id'], 16), v['name'])
                    if v.get('model'):
                        out.setdefault(joaat(v['model']), v['name'])
        _cache['vnames'] = out
    return _cache['vnames']


# etiquettes de nom des tenues sauvegardees (identifiants trouves en jeu le 29/11 + pack Xeno)
OUTFIT_LABELS = {0x254153a8: 'Vintage', 0x3f0a8196: 'Combat ready', 0xdacdbec2: 'Preppy', 0x47fa117d: 'Business casual', 0xd8f4b594: 'Party suit',
                 0x8a69187e: 'Hunting gear', 0xc88b1a3d: 'Artsy', 0xcb8e18a3: 'Casual wear', 0xc8a61a6f: 'Punk', 0xfdeffef1: 'Leonida Man',
                 0x473dc3de: 'Football', 0xbae85d3d: 'Officer XXX', 0x214a3550: 'Diver', 0x819df5f2: 'Diver', 0xd54c587f: 'SWAT',
                 0x7ef06adb: 'Colossus', 0xa1c4c511: 'Everyday casual', 0x59d2b6b9: 'Leonida Woman', 0xbc77fc9b: 'Fishing gear',
                 0xe4cdbfa1: 'Nudist', 0x3cb9fd4b: 'Mascot', 0x0ce5d246: 'Soldier'}


def sg_label(u):
    """Nom donne par Save Garage (garmentnames.py, affichage seulement) a une piece que le jeu ne nomme pas chez nous ; ''."""
    if 'sgnames' not in _cache:
        d = str(ROOT / 'repo' / 'vendor' / 'save-garage' / 'engine')
        sys.path.append(d)                      # en dernier : nos modules du meme nom passent avant
        try:
            import garmentnames
            _cache['sgnames'] = garmentnames.label
        except Exception:
            _cache['sgnames'] = lambda h: None
        finally:
            sys.path.remove(d)
    try:
        return _cache['sgnames'](u) or _cache['sgnames']('%08x' % u) or ''
    except Exception:
        return ''


def describe(u, nm=None):
    """{hex, name, title} : titre lisible en francais (libelle donne par toi, sinon type de vetement, sinon code)."""
    nm = nm or names()
    e = nm.get(u, {})
    raw = (e.get('name') or '').replace('manuel:', '')
    if not raw:
        r = H.ITEMS.get('%08x' % u)
        raw = r['name'] if r and r.get('name') else ''
        lab = r.get('game_label') if r else ''
    else:
        lab = ''
    if not raw:
        g = game_names()['items'].get('%08x' % u)
        raw = g[2].lower() if g else ''
    # 02/12 : le nom du jeu (export OpenVI-CE) passe avant les libelles devines a la main
    title = game_title(u) or MANUAL_EN.get(u) or e.get('label') or lab or (OT.en(raw, '') if raw.startswith('garment_') else raw) or sg_label(u) or UNKNOWN
    return {'hex': '%08x' % u, 'id': u, 'name': raw, 'title': title}


def slot_info(s):
    lab = H.label(H.SLOTS, s) if isinstance(s, int) else None
    return {'slot': u32(s), 'slotName': (lab or '').split(' [')[0], 'slotTitle': OT.slot_en(lab or '') if lab else 'Other slot'}


# ---------- historique de tes saves (cache disque) ----------

def save_files():
    out = []
    for f in sorted(glob.glob(str(WORK / '*' / 'dec' / 'sdimg_SAVEDATASARC*' / 'SARC*'))):
        if '.ECHEC' not in f and Path(f).is_file():
            out.append(f)
    return out


def history():
    files = save_files()
    sig = [(f, os.path.getmtime(f)) for f in files]
    cf = CACHE / 'editor_history.json'
    if cf.exists():
        try:
            c = json.loads(cf.read_text(encoding='utf-8'))
            if c.get('sig') == sig:
                return c
        except ValueError:
            pass
    owned = {'0': set(), '1': set()}
    kits = {}                     # perso -> kit de corps -> {piece: nb de saves}
    kit_seen = {}                 # perso -> kit -> nb de saves ou le kit existe
    positions = []
    for f in files:
        try:
            b = Path(f).read_bytes()
            ents, secs, *_ = money._load(b)
            invs = W.inventories(secs[money._sec(ents, 0xd3f59a5e)])
            for n in (0, 1):
                owned[str(n)] |= {r[W.ITEM] & 0xffffffff for r in W.wardrobe(invs[n]) or []}
            pa = json.loads(secs[money._sec(ents, 0x9653b39d)])['$0x7a47cb05']['$0x9653b39d']
            for ch in next(v for v in pa.values() if isinstance(v, list)):
                saved = next((v for v in ch.values() if isinstance(v, list) and v and isinstance(v[0], dict) and JE.OUTFIT_PARTS in v[0]), [])
                for o in saved:
                    parts = o.get(JE.OUTFIT_PARTS, [])
                    if len(parts) > 15:
                        d = kits.setdefault(ch['$key'], {}).setdefault(o['$key'], {})
                        kit_seen.setdefault(ch['$key'], {}).setdefault(o['$key'], 0)
                        kit_seen[ch['$key']][o['$key']] += 1
                        for p in parts:
                            h = '%08x' % u32(p.get(JE.OUTFIT_GARMENT))
                            d[h] = d.get(h, 0) + 1
            (_, pos), _ = JE.positions(f)
            rel = Path(f).relative_to(WORK)
            positions.append({'from': str(rel).replace('\\', '/'), 'group': rel.parts[0], 'slot': rel.parts[2].replace('sdimg_SAVEDATA', ''),
                              'x': round(pos['$x'], 3), 'y': round(pos['$y'], 3), 'z': round(pos['$z'], 3)})
        except Exception:
            continue
    c = {'sig': sig, 'owned': {k: sorted(v) for k, v in owned.items()}, 'kits': kits, 'kitSeen': kit_seen, 'positions': positions}
    cf.parent.mkdir(parents=True, exist_ok=True)
    cf.write_text(json.dumps(c), encoding='utf-8')
    return c


def veh_words(blob):
    """Liste des pieces d'un enregistrement vehicule (TLV 1 : u32 nombre a 38, mots a 42), [] si incoherent."""
    if len(blob) < 42:
        return []
    n = struct.unpack_from('<I', blob, 38)[0]
    if 42 + 4 * n > len(blob):
        return []
    return list(struct.unpack_from('<%dI' % n, blob, 42))


def game_alternatives(g, model):
    """Pieces du catalogue de meme categorie que g ([texte, nom, categorie]) qui peuvent aller sur ce modele :
    pas une piece d'un autre modele (prefixe GANADO_, BISON4_...), pas de piece moto sur une voiture (et l'inverse)."""
    key = ('alts', g[2])
    if key not in _cache:
        _cache[key] = sorted((x for x in game_names()['vparts'].values() if x[2] == g[2]), key=lambda x: (x[0] or '~', x[1]))
    pref = set(game_names().get('vprefix', []))
    moto = lambda n: 'motorbike' in n or '_moto_' in n or '_mc_' in n
    own = (model or '').lower()
    out = []
    for x in _cache[key]:
        p = x[1].split('_')[0]
        if x[1] == g[1] or (p in pref and p != own) or moto(x[1]) != moto(g[1]):
            continue
        out.append({'name': x[1], 'title': x[0]})
    return out[:600]


def vehicle_parts():
    cf = DB / 'vehicle_parts.tsv'
    if 'parts' in _cache:
        return _cache['parts']
    if not cf.exists():
        cf = CACHE / 'vehicle_parts.tsv'
    if not cf.exists():
        cf.parent.mkdir(parents=True, exist_ok=True)
        rows = {}
        for f in sorted(glob.glob(str(DB / 'community' / 'hashes_*.tsv'))):
            for line in open(f, encoding='utf-8', errors='replace'):
                h, _, rest = line.partition('\t')
                for n in rest.split('\t')[0].split(' | '):
                    n = n.strip().lower()
                    if '.' in n or '/' in n or n.endswith(('_mid', '_hi', '_lod', '_batchlod')) or not PART_RE.match(n):
                        continue
                    rows[joaat(n)] = n
        cf.write_text('\n'.join('%08x\t%s' % kv for kv in sorted(rows.items(), key=lambda x: x[1])), encoding='utf-8')
    parts = {}
    for line in cf.read_text(encoding='utf-8').splitlines():
        h, n = line.split('\t')
        parts[int(h, 16)] = n
    _cache['parts'] = parts
    return parts


# ---------- construction ----------

def section(ents, secs, h):
    return json.loads(secs[money._sec(ents, h)])


def outfit_names():
    """$key de tenue -> nom donne en jeu (hashdb/tenues_noms.tsv, tes reponses)."""
    f = DB / 'tenues_noms.tsv'
    return {c[0].lower(): c[2] for c in (l.split('	') for l in f.read_text(encoding='utf-8').splitlines()[1:]) if len(c) > 2} if f.exists() else {}


def vehicle_field_names():
    """hash -> nom des elements de vehicule (champs 3, 5, 8 du bloc), trouves par joaat (hashdb/vehicle_fields.tsv)."""
    if 'vfields' not in _cache:
        f = DB / 'vehicle_fields.tsv'
        _cache['vfields'] = {int(c[0], 16): c[1] for c in (l.split('\t') for l in f.read_text(encoding='utf-8').splitlines()[1:])} if f.exists() else {}
    return _cache['vfields']


def mission_names():
    """content_id -> nom : titres NotHGM, puis codes trouves par joaat (hashdb/mission_codes.tsv)."""
    if 'missions' in _cache:
        return _cache['missions']
    out = {}
    for r in csv.DictReader(open(DB / 'missions_and_tasks.tsv', encoding='utf-8'), delimiter='\t'):
        if r['content_id']:
            out[int(r['content_id'], 16)] = r['title']
    f = DB / 'mission_codes.tsv'
    if f.exists():
        for line in f.read_text(encoding='utf-8').splitlines()[1:]:
            c = line.split('\t')
            if len(c) > 1:
                out.setdefault(int(c[0], 16), c[1].split(' | ')[0])
    _cache['missions'] = out
    return out


KIND = {1: 'story', 2: 'side', 3: 'other'}
CHEAT_SET = 0xd6d53427
CAT_THEME = {0xafab26e8: 'nature (fish, animals)', 0xfa3d2fd7: 'driving (wheelie, speed)'}


def story_reports(ents, secs, coll_sec, coll):
    """Rapports de recherche (lecture seule) : missions, decouvertes, defis et triches, collectibles et stats, unique looks."""
    names = mission_names()
    rep = {}
    done = []

    def walk(o):
        if isinstance(o, dict):
            if '$0x56a4ee91' in o:
                done.append((u32(o.get('$0xea0ddfb4')), o['$0x56a4ee91'])); return
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
    walk(section(ents, secs, 0x5299e475))
    seen, missions = set(), []
    for h, k in done:
        if h in seen:
            continue
        seen.add(h)
        missions.append({'name': names.get(h, ''), 'hex': '%08x' % h, 'kind': KIND.get(k, str(k))})
    D = next(iter(next(iter(section(ents, secs, 0x940e954d).values())).values()))
    disc = [u32(x) for x in D.get('$0x78807d00', [])]
    flags = {}
    for x in D.get('$0xe7c7e525', []):           # FlagState : {Name, StateFlags}, dans cet ordre
        k = list(x)
        flags[u32(x[k[0]])] = x[k[1]] if len(k) > 1 else 0
    pending = [{'name': names.get(h, ''), 'hex': '%08x' % h, 'flags': flags.get(h, 0)} for h in disc if h not in seen]
    rep['missions'] = {'done': missions, 'pending': pending,
                       'named': sum(1 for m in missions if m['name']) + sum(1 for p in pending if p['name']),
                       'total': len(missions) + len(pending)}
    # defis : categories (ensembles de 10) et codes de triche qui en dependent
    ch_root = section(ents, secs, 0x3000010d)['$0x7a47cb05']['$0x3000010d']
    sets = {u32(s.get('$0xe3232852')): s.get('$0x272d68ad', []) for s in next(v for v in ch_root.values() if isinstance(v, list))}
    cats = [{'hex': '%08x' % k, 'theme': CAT_THEME.get(k, ''), 'done': sum(1 for c in v if c.get('$0x5b6d61b8')), 'total': len(v)}
            for k, v in sets.items() if len(v) == 10]
    need = {}
    for c in sets.get(CHEAT_SET, []):
        key = c.get('$0xb7440b46', {}).get('$0x371c022c') or {}
        q = u32(key.get('$0xf50c1b43'))
        if q in sets and not c.get('$0x5b6d61b8'):
            need['%08x' % q] = need.get('%08x' % q, 0) + 1
    for cat in cats:
        cat['cheats'] = need.get(cat['hex'], 0)
    rep['challenges'] = sorted(cats, key=lambda x: -x['done'])
    # collectibles relies aux stats, et unique looks
    looks = {'male hairstyle': [0, 0], 'female hairstyle': [0, 0], 'tattoo': [0, 0], 'makeup': [0, 0]}
    items = []
    rows = {int(r['key_hash'], 16): r['name'] for r in csv.DictReader(open(DB / 'collectibles.tsv', encoding='utf-8'), delimiter='\t')}
    for blk in ('$0xbc515b02', '$0xa474d047'):
        for k, f in zip(W.data(coll_sec[blk]['$0x2c99b768']), W.data(coll_sec[blk]['$0xcab27d5f'])):
            n = rows.get(k & 0xffffffff, '')
            t = ('male hairstyle' if 'hairstylemale' in n else 'female hairstyle' if 'hairstylefemale' in n else 'tattoo' if 'uniquelooktattoo' in n
                 else 'makeup' if 'uniquelookmakeup' in n else None)
            if t:
                looks[t][1] += 1; looks[t][0] += 1 if f else 0
                items.append({'name': n, 'type': t, 'got': bool(f)})
    rep['looks'] = [[k, v[0], v[1]] for k, v in looks.items()]
    rep['lookItems'] = sorted(items, key=lambda x: x['name'])
    return rep


def build(path, sfo=None):
    b = Path(path).read_bytes()
    ents, secs, *_ = money._load(b)
    nm, hist = names(), history()
    out = {'chars': [], 'errors': []}
    invs = W.inventories(secs[money._sec(ents, 0xd3f59a5e)])

    def guard(name, fn):
        try:
            return fn()
        except Exception as e:
            out['errors'].append('%s : %r' % (name, e))
            return None

    pa = section(ents, secs, 0x9653b39d)['$0x7a47cb05']['$0x9653b39d']
    pso = next(v for v in pa.values() if isinstance(v, list))
    unl = {}                                   # drapeaux des blocs Unlock : 0 = cache en jeu
    for bb in (0x6df5d2cf, 0x7f587594):
        try:
            j = section(ents, secs, bb)['$0x7a47cb05']['$0x%08x' % bb]
            for h, p in zip(j['$0xc17a88eb']['$data'], j['$0xd681b464']['$data']):
                unl.setdefault(h & 0xffffffff, []).append(p)
        except (KeyError, ValueError, StopIteration):
            pass
    for c in CHARS:
        ch = {'id': c['id'], 'name': c['name'], 'inv': c['inv']}
        rows = W.wardrobe(invs[c['inv']]) or []
        owned = {r[W.ITEM] & 0xffffffff for r in rows}

        def wardrobe_items():
            items = []
            for r in rows:
                u = r[W.ITEM] & 0xffffffff
                if (nm.get(u, {}).get('name') or '').startswith('character_player_outfit') or (H.label(H.ITEMS, u) or '').startswith('character_player_outfit'):
                    continue
                items.append(dict(describe(u, nm), **slot_info(r.get(W.SLOT)), worn=r.get(W.FLAG) is True))
            return sorted(items, key=lambda i: (not i['slotName'], i['slotTitle'].lower(), i['title'] == UNKNOWN, i['title'].lower()))
        ch['wardrobe'] = guard('wardrobe', wardrobe_items) or []

        def addable():
            other = 'mr1' if c['fit'] == 'fr1' else 'fr1'
            res = []
            for u in hist['owned'][str(c['inv'])]:
                if u in owned:
                    continue
                d = describe(u, nm)
                if '_%s_' % other in d['name'] or (nm.get(u, {}).get('name') or '').startswith('character_player'):
                    continue
                res.append(d)
            return sorted(res, key=lambda i: (i['title'] == UNKNOWN, i['title'].lower()))
        ch['addable'] = guard('catalog', addable) or []

        def game_catalog():
            """02/12 : vetements du jeu (export OpenVI-CE) pour ce perso qui ne sont pas visibles en jeu :
            'hidden' = dans la garde-robe mais drapeau Unlock a 0 ; 'new' = jamais possede (tools/give_item.py)."""
            fit = '_%s_' % c['fit'].upper()
            res = []
            for k, g in game_names()['items'].items():
                if g[3] != 'Clothing' or fit not in g[2]:
                    continue
                u = int(k, 16)
                st = ('hidden' if unl.get(u) and all(p == 0 for p in unl[u]) else None) if u in owned else 'new'
                if st:
                    res.append({'id': u, 'hex': k, 'title': game_title(u) or g[2].lower(), 'name': g[2].lower(),
                                'type': g[2].split('_')[2].lower() if g[2].count('_') > 3 else '', 'state': st})
            return sorted(res, key=lambda i: (i['state'] != 'hidden', i['title'].lower()))
        ch['gameCatalog'] = guard('game catalog', game_catalog) or []

        cobj = next((x for x in pso if x.get('$key') == c['key']), {})
        saved = next((v for v in cobj.values() if isinstance(v, list) and v and isinstance(v[0], dict) and JE.OUTFIT_PARTS in v[0]), [])
        slots = {r[W.ITEM] & 0xffffffff: r.get(W.SLOT) for r in rows}

        def outfits():
            res = []
            for o in saved:
                parts = o.get(JE.OUTFIT_PARTS, [])
                if not 0 < len(parts) <= 15:
                    continue
                res.append({'key': o['$key'], 'name': '' if u32(o.get('$0xce95106e')) in (0, 0xcbe62f7c) else OUTFIT_LABELS.get(u32(o.get('$0xce95106e')), 'Saved outfit'), 'num': o.get('$0xd690d968'), 'saved': bool(u32(o.get('$0xce95106e'))), 'parts': [dict(describe(u32(p.get(JE.OUTFIT_GARMENT)), nm), **slot_info(slots.get(u32(p.get(JE.OUTFIT_GARMENT)))),
                                                            owned=u32(p.get(JE.OUTFIT_GARMENT)) in owned) for p in parts]})
            return res
        ch['outfits'] = guard('outfits', outfits) or []

        def body_kits():
            res = []
            seen = hist['kits'].get(c['key'], {})
            nsaves = hist['kitSeen'].get(c['key'], {})
            for o in saved:
                parts = o.get(JE.OUTFIT_PARTS, [])
                if len(parts) <= 15:
                    continue
                cur = ['%08x' % u32(p.get(JE.OUTFIT_GARMENT)) for p in parts]
                hs = seen.get(o['$key'], {}); total = nsaves.get(o['$key'], 0)
                variable = [h for h in cur if hs.get(h, 0) < total]
                alts = [h for h in hs if h not in cur]
                if not variable and not alts:
                    continue
                res.append({'key': o['$key'], 'size': len(parts),
                            'current': [describe(int(h, 16), nm) for h in variable],
                            'alternatives': [describe(int(h, 16), nm) for h in alts]})
            return res
        ch['bodyKits'] = guard('body kits', body_kits) or []

        def ammo():
            lst = invs[c['inv']]['$0xfc8f2620']
            ids, qty = [x & 0xffffffff for x in W.data(lst['$0xbe8e255c'])], W.data(lst['$0xe3fead7a'])
            res = []
            for u, q in zip(ids, qty):
                r = H.ITEMS.get('%08x' % u)
                if r and r['name'].startswith('ammo_'):
                    res.append({'name': r['name'], 'title': r.get('game_label') or r['name'], 'qty': q})
            return sorted(res, key=lambda a: a['title'])
        ch['ammo'] = guard('ammo', ammo) or []

        def weapons():
            """03/12 : armes du jeu (export OpenVI-CE) et celles que ce perso a dans sa table d'inventaire."""
            have = set()                       # les armes sont dans la table $0xc500ddf4 (weaponspec_*)
            for t in invs[c['inv']].values():
                if isinstance(t, dict) and '$0xbe8e255c' in t:
                    have |= {x & 0xffffffff for x in W.data(t['$0xbe8e255c'])}
            res, items = [], game_names()['items']
            for k, g in items.items():
                if g[3] != 'Weapon':
                    continue
                parts = g[2].split('_')
                res.append({'hex': k, 'title': g[0] or g[2].lower(), 'name': g[2].lower(), 'group': parts[1].lower() if len(parts) > 2 else '',
                            'owned': int(k, 16) in have})
            # 03/12 : variantes nommees (WEAPONKIT_*, ex. « Brainwasher 1922 ») rangees dans la meme table que les armes.
            # Arme de base = weaponspec dont les mots prefixent ceux du kit (pour l'image et le groupe).
            bases = sorted(((w['name'].split('_')[1:], w) for w in res), key=lambda x: -len(x[0]))
            for k, g in items.items():
                if not g[2].startswith('WEAPONKIT_') or not g[0]:
                    continue
                toks = g[2].lower().split('_')[1:]
                base = next((w for t, w in bases if toks[:len([x for x in t if x != 'default'])] == [x for x in t if x != 'default']), None)
                res.append({'hex': k, 'title': g[0], 'name': g[2].lower(), 'group': toks[0], 'kit': True,
                            'base': base['name'] if base else '', 'baseTitle': base['title'] if base else '', 'owned': int(k, 16) in have})
            return sorted(res, key=lambda w: (not w['owned'], w['group'], w['title'].lower()))
        ch['weapons'] = guard('weapons', weapons) or []
        out['chars'].append(ch)

    def stats():
        st = section(ents, secs, 0x0635cbd9)['$0x7a47cb05']['$0x0635cbd9']
        d = SR.d
        ub, ui, us = d(st['$0x50983a95']), d(st['$0x592f1d24']), d(st['$0xe93457ea'])
        bases = SR.table('stat_bases', 'hash', ['name']); quals = SR.table('stat_qualifiers', 'hash', ['name']); owners = SR.table('stat_owners', 'hash', ['name'])
        qlab = SR.table('stat_qualifiers', 'hash', ['game_label'])
        rows = []
        for k, typ in SR.TYPED.items():
            t = st.get(k, {})
            for b_, i, s, v in zip(d(t.get(SR.BASE)), d(t.get(SR.ITEM)), d(t.get(SR.SCOPE)), d(t.get(SR.VAL))):
                hb, hi, hs = ub[b_] & 0xffffffff, ui[i] & 0xffffffff, us[s] & 0xffffffff
                if hb not in bases or (hi and hi not in quals) or hs not in owners:
                    continue                      # on n'edite que des stats dont les 3 noms sont connus
                rows.append([bases[hb], quals.get(hi, ''), owners[hs], typ, v, qlab.get(hi, '')])
        return rows
    out['stats'] = guard('stats', stats) or []
    out['levels'] = [{'owner': r[2], 'what': r[1], 'value': r[4]} for r in out['stats'] if r[0] == 'currentlevel' and r[1] in ('cardio', 'focus', 'muscle')]

    def position():
        (_, pos), _ = JE.positions(path)
        return {'x': pos['$x'], 'y': pos['$y'], 'z': pos['$z'], 'known': hist['positions']}
    out['position'] = guard('position', position)

    def vehicles():
        L = invs[0]['$0x6ebbccb1']
        col = lambda k: W.data(L.get(k))
        items, keys, owners_, presets, eq, rep = (col(k) for k in ('$0xbe8e255c', '$0xd65b1f97', '$0xfb1eff6a', '$0xcba9e511', '$0x63b44f39', '$0xa0481ea1'))
        gar = col('$0xb4ca9f4d')
        pages = {}
        vj = section(ents, secs, 0x7e56d644)['$0x7a47cb05']['$0x7e56d644']
        vl = next(iter(vj.values()))
        blobs = {v[list(v)[0]] & 0xffffffff: bytes(x & 0xff for x in v[list(v)[3]]['$data']) for v in vl}
        parts = vehicle_parts()
        specs = {}
        for r in csv.DictReader(open(DB / 'vehicle_compendium.tsv', encoding='utf-8'), delimiter='	'):
            specs[joaat('vehiclespec_%s_base_spec_item' % r['model'])] = r['model']
            specs[joaat(r['model'])] = r['model']
            pages[r['model']] = r['page']
        res = []
        for n, it in enumerate(items):
            r = H.ITEMS.get('%08x' % (it & 0xffffffff))
            spec = r['name'] if r else ''
            model = spec.replace('vehiclespec_', '').replace('_base_spec_item', '') or specs.get(it & 0xffffffff, '')
            blob0 = blobs.get(keys[n] & 0xffffffff)
            if not model and blob0:
                model = specs.get(struct.unpack_from('<I', blob0, 20)[0], '')
            vname = vehicle_names().get(struct.unpack_from('<I', blob0, 20)[0]) if blob0 else None
            vname = vname or (vehicle_names().get(joaat(model)) if model else None)
            v = {'title': vname or (r.get('game_label') if r else '') or (model.capitalize() if model else '%08x' % (it & 0xffffffff)), 'model': model,
                 'state': 'owned' if keys[n] else 'pending', 'active': bool(eq[n]), 'repair': rep[n] if n < len(rep) else 0,
                 'provenance': PROVENANCE.get(presets[n] & 0xffffffff, '') if n < len(presets) and presets[n] else '', 'parts': [],
                 'garage': '%08x' % (gar[n] & 0xffffffff) if n < len(gar) and isinstance(gar[n], int) else '', 'kind': pages.get(model, ''),
                 'vid': '%08x' % (keys[n] & 0xffffffff) if keys[n] else ''}
            blob = blobs.get(keys[n] & 0xffffffff)
            v['plate'] = ''
            if blob:
                try:
                    import veh_plate
                    fl = {t: blob[s:s + k] for t, s, k in veh_plate.fields(blob)}
                    v['plate'] = fl.get(7, b'').decode('ascii', 'replace')
                    vn = vehicle_field_names()
                    d8 = fl.get(8, b'')
                    if len(d8) >= 4:
                        n8 = min(struct.unpack_from('<I', d8, 0)[0], (len(d8) - 4) // 8)
                        v['condition'] = [[vn.get(struct.unpack_from('<I', d8, 4 + 8 * i)[0], '%08x' % struct.unpack_from('<I', d8, 4 + 8 * i)[0]),
                                           round(struct.unpack_from('<f', d8, 8 + 8 * i)[0], 2)] for i in range(n8)]
                    d3 = fl.get(3, b'')
                    if len(d3) >= 4:
                        n3 = min(struct.unpack_from('<I', d3, 0)[0], (len(d3) - 4) // 4)
                        v['detached'] = [vn.get(struct.unpack_from('<I', d3, 4 + 4 * i)[0], '%08x' % struct.unpack_from('<I', d3, 4 + 4 * i)[0]) for i in range(n3)]
                    d5 = fl.get(5, b'')
                    words = {struct.unpack_from('<I', d5, i)[0] for i in range(0, len(d5) - 3, 4)}
                    v['origin'] = 'stolen' if 0x18a68431 in words else 'given' if 0x931119c0 in words else ''
                except ValueError:
                    pass
                vp = game_names()['vparts']
                ptitle = lambda nm: (vp.get('%08x' % joaat(nm)) or [''])[0]
                # 02/12 : pieces du catalogue du jeu, interchangeables par categorie (jantes, plaques, phares, chrome...)
                v['gameParts'] = []
                seen = set()
                for w in veh_words(blob):
                    g = vp.get('%08x' % w)
                    if not g or w in seen:
                        continue
                    seen.add(w)
                    v['gameParts'].append({'name': g[1], 'title': g[0], 'alternatives': game_alternatives(g, model)})
                for i in range(len(blob) - 3):
                    h = struct.unpack_from('<I', blob, i)[0]
                    if h in parts and h not in seen:
                        seen.add(h)
                        name = parts[h]
                        group = re.sub(r'_\d+$', '', name)
                        alts = sorted(p for p in parts.values() if re.sub(r'_\d+$', '', p) == group and p != name)
                        v['parts'].append({'name': name, 'title': ptitle(name), 'alternatives': alts[:40],
                                           'altTitles': [ptitle(a) for a in alts[:40]]})
            res.append(v)
        return res
    out['vehicles'] = guard('vehicles', vehicles) or []

    def paint():
        """03/12 : couleurs de chaque vehicule (objets VEHICLEMOD sous le vehicule, voir tools/veh_paint.py) et catalogue OpenVI-CE."""
        import veh_paint as VP
        cat = VP.catalog()
        title = {k: dict(v) for k, v in cat.items()}
        per = VP.paints(path)
        for v in out['vehicles']:
            got = per.get((v.get('vid') or '').lower().replace('0x', '').zfill(8))
            v['paint'] = {k: {'hex': s['hex'], 'title': title[k].get(s['hex'], s['name'])} for k, s in (got or {}).items()}
        return {k: [list(x) for x in v] for k, v in cat.items()}
    out['paintCatalog'] = guard('paint', paint) or {}

    def properties():
        """03/12 : proprietes du jeu (export OpenVI-CE), possedees si l'objet est dans une table d'inventaire."""
        have = set()
        for iv in invs:
            t = iv.get('$0xfc8f2620')
            if isinstance(t, dict) and '$0xbe8e255c' in t:
                have |= {x & 0xffffffff for x in W.data(t['$0xbe8e255c'])}
        res = []
        for k, g in game_names()['items'].items():
            if g[3] != 'Property':
                continue
            res.append({'hex': k, 'title': g[0] or g[2].replace('PROPERTY_', '').replace('_', ' ').title(), 'name': g[2].lower(), 'kind': g[1],
                        'owned': int(k, 16) in have})
        return sorted(res, key=lambda p: (not p['owned'], p['title'].lower()))
    out['properties'] = guard('properties', properties) or []

    def clock():
        """03/12 : date, heure et saison du jeu (sections 765fb4e3 et 5399d3f4, voir tools/time_set.py)."""
        import time_set
        return time_set.read(path)
    out['time'] = guard('time', clock)

    def reports():
        rep = {}
        c = section(ents, secs, 0xe4fcc5fa)['$0x7a47cb05']['$0xe4fcc5fa']
        coll, cname = {}, {}
        for r in csv.DictReader(open(DB / 'collectibles.tsv', encoding='utf-8'), delimiter='\t'):
            coll[int(r['key_hash'], 16)] = r['category']
            cname[int(r['key_hash'], 16)] = r['name']
        cats, citems = {}, {}
        for blk in ('$0xbc515b02', '$0xa474d047'):
            for k, f in zip(W.data(c[blk]['$0x2c99b768']), W.data(c[blk]['$0xcab27d5f'])):
                cat = coll.get(k & 0xffffffff)
                if not cat:
                    continue
                t = cats.setdefault(cat, [0, 0]); t[1] += 1; t[0] += 1 if f else 0
                citems.setdefault(cat, []).append([cname[k & 0xffffffff], bool(f)])
        rep['collectItems'] = citems
        rep['collectibles'] = sorted(([k, v[0], v[1]] for k, v in cats.items()), key=lambda x: -x[2])
        fog = section(ents, secs, 0x6ac593ca)['$0x7a47cb05']['$0x6ac593ca']['$0x31bfd061']
        rep['map'] = [len(fog), 889]
        ch_root = section(ents, secs, 0x3000010d)['$0x7a47cb05']['$0x3000010d']
        sets = next(v for v in ch_root.values() if isinstance(v, list))
        cheat = next((s for s in sets if any(u32(v) == 0xd6d53427 for v in s.values() if isinstance(v, dict))), None)
        if cheat:
            lst = next(v for v in cheat.values() if isinstance(v, list))
            rep['cheats'] = [sum(1 for x in lst if x.get('$0x5b6d61b8')), len(lst)]
        G = {int(r['owner_hash'], 16): r for r in csv.DictReader(open(DB / 'gang_operations.tsv', encoding='utf-8'), delimiter='\t')}
        E = section(ents, secs, 0xdee848ca)['$0x7a47cb05']['$0xdee848ca']
        data = next(v for k, v in E.items() if (H.label(H.KEYS, int(k[3:], 16)) or '').startswith('Data ') and isinstance(v, list))
        ops = []
        for e in data:
            e2 = {(H.label(H.KEYS, int(k[3:], 16)) or k).split(' [')[0]: v for k, v in e.items()}
            g = G.get(e2.get('Id', 0) & 0xffffffff, {})
            ops.append({'place': g.get('map_name', ''), 'gang': g.get('gang', ''), 'robbed': bool(e2.get('Status', 0) >> 7 & 1)})
        rep['gangs'] = sorted(ops, key=lambda o: (o['gang'], o['place']))
        rep.update(story_reports(ents, secs, c, coll))
        return rep
    out['reports'] = guard('reports', reports) or {}

    def money_items():
        KIND = {'cash': 'Cash', 'bank': 'BuckMe bank', 'savings': 'Family savings', 'other': 'Bank reserve'}
        names_ = {c['inv']: c['name'] for c in CHARS}
        info = money.scan(b)
        # 03/12 : argent range ailleurs que dans le portefeuille, nomme par la boite qui le contient (noms OpenVI-CE)
        gn = game_names()['items']
        boxname = lambda h: (gn.get('%08x' % (h & 0xffffffff)) or ['', '', ''])[2] if h is not None else ''

        def pretty(nme):
            if nme == 'BANK_PENDING_PAYMENT':
                return 'Pending bank payment'
            t = nme.replace('PROPERTY_', '').replace('_CASH_STORAGE', '').replace('STASH_BIGHOUSE_01', 'Stash house')
            t = t.replace('JASON_', "Jason's ").replace('LUCIA_', "Lucia's ").replace('_FROM_', ', from ').replace('_', ' ')
            return t.replace('PORTGELLHORN', 'PORT GELLHORN').title().replace("'S ", "'s ").replace(', From ', ', from ')
        res = []
        for i in info['items']:
            d = dict(i, label=KIND.get(i['kind'], i['kind']), owner=names_.get(i['inv'], 'Inventaire %d' % i['inv']))
            bn = boxname(i.get('box'))
            if i['kind'] == 'other' and (bn.startswith('PROPERTY_') or bn == 'BANK_PENDING_PAYMENT'):
                d.update(label=pretty(bn), stash=True, boxName=bn, max=i.get('max') or 5000000)
            res.append(d)
        # caches presentes mais vides : le jeu ne garde aucune ligne d'argent a 0, donc rien a modifier
        empty = []
        it = secs[money._sec(ents, money.SEC_INV)]
        for n in range(len(invs)):
            v = money._inventory(it, n)
            full = {i.get('box') for i in info['items'] if i['inv'] == n}
            for x in dict.fromkeys(v['item']):
                bn = boxname(x)
                if bn.startswith('PROPERTY_') and bn.endswith('CASH_STORAGE') and x not in full:
                    empty.append({'inv': n, 'owner': names_.get(n, ''), 'label': pretty(bn), 'boxName': bn})
        return {'items': res, 'ledger': info.get('ledger'), 'emptyStash': empty}
    out['money'] = guard('money', money_items)

    def mega():
        """Onglet Mega : garages (veh_add), prereglages vehicules, tenues du pack Xeno et emplacements « Tenue N » libres."""
        import veh_add as VA
        import xeno_outfit as XO
        inv0 = invs[0]
        used = {r['$0xb4ca9f4d'] & 0xffffffff for r in VA.rows_of(inv0[VA.VTAB])}
        models = set()
        vl = section(ents, secs, 0x7e56d644)['$0x7a47cb05']['$0x7e56d644'][VA.VLIST]
        for v in vl:
            models.add(struct.unpack_from('<I', bytes(x & 0xff for x in v[VA.VBLOB]['$data'][:24]), 20)[0])
        garages = []
        for g in VA.GARAGES:
            try:
                VA.purchase_chain(inv0, g); st = 'used' if g in used else 'free'
            except VA.VehError:
                st = 'absent'
            garages.append({'id': '%08x' % g, 'state': st, 'native': VA.GARAGES[g] and {0x25797657: 'Landstalker XL', 0x4035403b: 'Schafter V12', 0x6b73f22b: "'67 Yosemite"}.get(g, '')})
        presets = sorted([{'name': p['name'], 'cat': p.get('category') or '', 'owned': p['model'] in models, 'tested': bool(p.get('consoleTested'))}
                          for p in VA.presets() if p.get('eligible') and p.get('garageEligible') and not p['name'].startswith('Vehicle model')],
                         key=lambda p: (not p['tested'], p['name'].lower()))
        pack, targets = {}, {}
        known = {int(x['name_label'], 16) for c in ('jason', 'lucia') for x in XO.pack_outfits(c)}
        for c in CHARS:
            who = 'jason' if c['key'] == JE.PERSO_KEY['charjason'] else 'lucia'
            hid = lambda it: (lambda h: int(h, 16) if isinstance(h, str) else u32(h))((lambda v: v['$data'] if isinstance(v, dict) else v)(it['$0x65121749']))
            pack[who] = [{'slot': o['slot'], 'label': o['name_label'], 'title': XO.label(o, i), 'naked': o['naked'], 'n': len(o['items']),
                          'items': [{k: d[k] for k in ('hex', 'title', 'name')} for d in (describe(hid(it), nm) for it in o['items'])]}
                         for i, o in enumerate(XO.pack_outfits(who))]
            # 12/12 : looks et costumes de Save Garage (tools/all_cosmetics.py --dump), ecrits par l'op sg_look
            looks = DB / 'sg_looks.json'
            for o in json.loads(looks.read_text(encoding='utf-8')) if looks.is_file() else []:
                if o['who'] == who:
                    pack[who].append({'slot': 'sg:' + o['id'], 'label': '', 'title': o['title'], 'naked': False, 'n': len(o['items']), 'sg': 'costume' if o['costume'] else 'look',
                                      'items': [{k: d[k] for k in ('hex', 'title', 'name')} for d in (describe(int(h, 16), nm) for h in o['items'])]})
            cobj = next((x for x in pso if x.get('$key') == c['key']), {})
            saved = next((v for v in cobj.values() if isinstance(v, list) and v and isinstance(v[0], dict) and JE.OUTFIT_PARTS in v[0]), [])
            targets[who] = [{'key': o['$key'], 'num': o.get('$0xd690d968'), 'empty': not o.get(JE.OUTFIT_PARTS) and not u32(o.get('$0xce95106e')),
                             'title': XO.NAMES.get('0x%08x' % u32(o.get('$0xce95106e')), '')}
                            for o in saved if o['$key'].lower() in XO.SAVED_SLOTS and ((u32(o.get('$0xce95106e')) in known and u32(o.get('$0xce95106e')) != XO.PLACEHOLDER)     # « Outfit N » rempli = tenue du joueur, jamais propose
                                                                                      or (o['$key'].lower() != '0xa1205245' and not o.get(JE.OUTFIT_PARTS) and not u32(o.get('$0xce95106e'))))]     # a1205245 : jamais liste par le jeu
        mk = DB / 'sg_masks.json'               # 13/12 : masques sans objet de garde-robe, pour la roue (tools/mask_wheel.py)
        return {'garages': garages, 'presets': presets, 'pack': pack, 'targets': targets, 'masks': json.loads(mk.read_text(encoding='utf-8')) if mk.is_file() else {}}
    out['mega'] = guard('mega', mega)
    return out
