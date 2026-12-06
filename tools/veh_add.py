"""Ajoute un vehicule complet dans un garage VIDE d'une save GTA VI dechiffree, sur COPIE.

Recette reprise de XenoKing (procedure « native vehicle », testee sur console par eux avec un Landstalker XL) :
  1. section vehicules 7e56d644, liste $0x74b31be3 : nouvelle entree
     {$0x1b60404d: id vehicule, $0x68c27e33: 1, $0x5405a4f4: CRC32 du blob, $0x08ccb621: blob}.
     Blob compact : en-tete 38 octets, champ 1 (nombre de pieces + pieces), champ 7 (plaque),
     fin 0xffffffff puis 4 octets de pied copies d'un vehicule existant de la save (regle testee).
  2. inventaire 0 ($0x789bdd41[0]), table vehicules $0x6ebbccb1 : une ligne ajoutee A LA FIN
     (colonnes exactes de Xeno), registre Items $0xabb1e011 : (ligne << 4) | 2 ajoute a la fin,
     liste des parents $0xd558e4da : GUID de l'etage garage ajoute a la fin s'il n'y est pas.
Garages connus (profil de placement de Xeno) : un vehicule max par garage, garage vide obligatoire.
Les pieces viennent des prereglages Xeno (travail/xeno_data/vehicle_presets.json).

Usage :
  python tools/veh_add.py <src> --list
  python tools/veh_add.py <src> <dst> --preset "Sultan" --garage 0x4035403b [--plate "LEO 01"]
"""
import argparse, json, struct, sys, zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import wardrobe as W  # noqa: E402
import money  # noqa: E402
from name_garments import joaat  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
PRESETS = ROOT / 'travail' / 'xeno_data' / 'vehicle_presets.json'
SEC_VEH, VLIST = 0x7e56d644, '$0x74b31be3'
VID, VONE, VCRC, VBLOB = '$0x1b60404d', '$0x68c27e33', '$0x5405a4f4', '$0x08ccb621'
VTAB, VCOL_VID, VCOL_GARAGE = '$0x6ebbccb1', '$0xd65b1f97', '$0xb4ca9f4d'
T_VEH = 2
SLOT_VEH0 = 576059957                     # slotid_vehicle_0
GARAGES = {                               # propriete -> (etage conteneur, valeur garage) ; profils Xeno
    0x25797657: (541916250, 3418368882),
    0x6b73f22b: (4218554504, 3418368882),
    0x4035403b: (772122791, 3822383414),
    0x7223969a: (2358074871, 758229856),
}
S_GARAGE, S_CONTAINER, S_PROPERTY, ROOT_STORAGE = joaat('slotid_garage'), joaat('slotid_garage_container'), joaat('slotid_property'), 3134384386
COLS = ['$0xb4bfeab1', '$0xc5730137', '$0xbe8e255c', '$0x12ae4287', '$0xe3fead7a', '$0x63b44f39', '$0x3ac987de', '$0xc63eb2eb', '$0x851442d9',
        '$0xb3d46c50', '$0xa5a2cfed', '$0xd65b1f97', '$0x28ce0fff', '$0xfb1eff6a', '$0xb4ca9f4d', '$0xa0481ea1', '$0xcba9e511', '$0x953769aa',
        '$0x6a775761']


class VehError(Exception):
    pass


def u32(x):
    return x & 0xffffffff


def s32(x):
    x &= 0xffffffff
    return x - (1 << 32) if x >= 1 << 31 else x


def presets():
    return json.loads(PRESETS.read_text(encoding='utf-8'))


def rows_of(tab):
    c = {k: W.data(v) for k, v in tab.items()}
    n = len(c[W.GUID])
    return [{k: c[k][i] for k in c} for i in range(n)]


def state(b):
    ents, secs, gaps, head, tail = money._load(b)
    ii, iv = money._sec(ents, money.SEC_INV), money._sec(ents, SEC_VEH)
    invs = W.inventories(secs[ii])
    inv = invs[0]
    vj = json.loads(secs[iv])['$0x7a47cb05']['$0x7e56d644'][VLIST]
    return ents, secs, gaps, head, tail, ii, iv, invs, inv, vj


def purchase_chain(inv, garage):
    """Ligne etage garage (slotid_garage) dont la chaine conteneur -> propriete -> stockage correspond au profil."""
    inter_tag, _ = GARAGES[garage]
    t1 = rows_of(inv['$0xfc8f2620'])
    parents = W.data(inv[W.PARENTS])
    reg = W.data(inv[W.ITEMS])
    indexed = {r[W.GUID]: r for i, r in enumerate(t1) if ((i << 4) | 1) in set(reg)}
    up = lambda r: indexed.get(parents[r[W.PARENT]]) if isinstance(r[W.PARENT], int) and 0 <= r[W.PARENT] < len(parents) else None
    hits = []
    for r in indexed.values():
        if u32(r[W.SLOT]) != S_GARAGE or u32(r[W.ITEM]) != joaat('garage_01'):
            continue
        c = up(r); p = up(c) if c else None; s = up(p) if p else None
        if c and p and s and u32(c[W.SLOT]) == S_CONTAINER and u32(c[W.ITEM]) == inter_tag and u32(p[W.SLOT]) == S_PROPERTY \
                and u32(p[W.ITEM]) == garage and u32(s[W.ITEM]) == ROOT_STORAGE:
            hits.append(r)
    if len(hits) != 1:
        raise VehError('garage %08x : %d chaines d\'achat trouvees (il en faut 1, garage possede ?)' % (garage, len(hits)))
    return hits[0]


def build_blob(p, plate, bodies):
    n = len(p['parts']); re_ = 4 * (n + 1); pl = plate.encode('ascii')
    size = 38 + re_ + 12 + len(pl) + 12
    ve = size - 8
    donor = next((x for x in reversed(bodies) if len(x) >= ve + 4), None)
    if donor is None:
        raise VehError('aucun vehicule existant assez long pour le pied de 4 octets')
    foot = struct.unpack_from('<I', donor, ve)[0]
    b = bytearray(size)
    for off, val in [(0, size), (8, 10), (12, 1), (16, p['variant']), (20, p['model']), (26, 1), (30, re_), (38, n)]:
        struct.pack_into('<I', b, off, u32(val))
    struct.pack_into('<H', b, 24, 0)                      # word24 = 0 (procedure Landstalker)
    for i, part in enumerate(p['parts']):
        struct.pack_into('<I', b, 42 + 4 * i, u32(part))
    k = 38 + re_
    struct.pack_into('<I', b, k, 7); struct.pack_into('<I', b, k + 4, len(pl)); b[k + 12:k + 12 + len(pl)] = pl
    struct.pack_into('<I', b, ve - 4, 0xffffffff); struct.pack_into('<I', b, ve, foot)
    return bytes(b), foot


def add(src_bytes, preset, garage, plate=None):
    ents, secs, gaps, head, tail, ii, iv, invs, inv, vj = state(src_bytes)
    vt = rows_of(inv[VTAB])
    bodies = [bytes(x & 0xff for x in v[VBLOB]['$data']) for v in vj]
    models = {struct.unpack_from('<I', x, 20)[0] for x in bodies}
    if preset['model'] in models:
        raise VehError('la save contient deja ce modele')
    if any(u32(r[W.ITEM]) == u32(preset['inventoryType']) for r in vt):
        raise VehError('la table vehicules contient deja ce modele')
    if garage not in GARAGES:
        raise VehError('garage sans profil connu')
    if any(u32(r[VCOL_GARAGE]) == garage for r in vt):
        raise VehError('garage %08x deja occupe' % garage)
    if len(vj) >= 40:
        raise VehError('40 vehicules deja')
    buy = purchase_chain(inv, garage)
    parents = W.data(inv[W.PARENTS]); reg = W.data(inv[W.ITEMS])
    fe = len(vt)
    if ((fe << 4) | T_VEH) in reg or any(((k << 4) | T_VEH) not in reg for k in range(fe)):
        raise VehError('registre vehicules incoherent')
    # identifiants (comme Xeno : GUID = max + 1000 ; id vehicule = crc(save) ^ modele, unique)
    used, mx = set(), 0
    for iv_ in invs:
        used |= {x for x in W.data(iv_.get(W.PARENTS)) if isinstance(x, int)}
        for v in iv_.values():
            if isinstance(v, dict) and W.GUID in v:
                g = [x for x in W.data(v[W.GUID]) if isinstance(x, int)]
                used |= set(g); mx = max([mx] + g)
    guid = mx + 1000
    while guid in used or str(guid).encode() in src_bytes:
        guid += 1
    vids = {u32(v[VID]) for v in vj} | {u32(r[VCOL_VID]) for r in vt}
    vid = u32(zlib.crc32(src_bytes) ^ preset['model'])
    while not vid or vid in vids:
        vid = u32(vid + 1)
    plates = set()
    for x in bodies:
        try:
            plates |= {x[s:s + n].decode('ascii', 'replace').strip().upper() for t, s, n in fields(x) if t == 7}
        except ValueError:
            pass
    if plate is None:
        h = (vid ^ preset['model'] ^ preset['config']) % (36 ** 6)
        while True:
            q = ''; v = h
            for _ in range(6):
                q = '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ'[v % 36] + q; v //= 36
            plate = 'NV' + q
            if plate not in plates:
                break
            h = (h + 1) % (36 ** 6)
    plate = plate.upper()
    if not (1 <= len(plate) <= 8 and all(c in 'ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 ' for c in plate)):
        raise VehError('plaque : 1 a 8 caracteres A-Z 0-9 espace')
    plate = plate.ljust(8)
    if plate.strip() in plates:
        raise VehError('plaque deja utilisee')
    blob, foot = build_blob(preset, plate, bodies)
    crc = zlib.crc32(blob)
    gval = GARAGES[garage][1]
    append_parent = buy[W.GUID] not in parents
    ppos = len(parents) if append_parent else parents.index(buy[W.GUID])
    row = {'$0xb4bfeab1': guid, '$0xc5730137': ppos, '$0xbe8e255c': s32(preset['inventoryType']), '$0x12ae4287': SLOT_VEH0, '$0xe3fead7a': 1,
           '$0x63b44f39': False, '$0x3ac987de': 0, '$0xc63eb2eb': SLOT_VEH0, '$0x851442d9': s32(preset['config']), '$0xb3d46c50': 0,
           '$0xa5a2cfed': 0, '$0xd65b1f97': s32(vid), '$0x28ce0fff': 48, '$0xfb1eff6a': 0, '$0xb4ca9f4d': s32(garage), '$0xa0481ea1': 0,
           '$0xcba9e511': 0, '$0x953769aa': True, '$0x6a775761': s32(gval)}
    if list(inv[VTAB]) != COLS:
        raise VehError('colonnes de la table vehicules differentes du format teste')
    # forme des entiers : signes comme dans la save (on suit la colonne existante)
    for k in COLS:
        col = W.data(inv[VTAB][k])
        if isinstance(row[k], int) and not isinstance(row[k], bool) and col and all(isinstance(x, int) and x >= 0 for x in col) and row[k] < 0:
            row[k] = u32(row[k])
    # --- section inventaire (texte) ---
    t = secs[ii]
    for k in reversed(COLS):
        ip = W.inv_span(t, 0); vs = W.members(t, ip)[VTAB][0]
        t = W.list_insert(t, W.members(t, vs)[k][0], fe, W.lit(row[k]))
    ip = W.inv_span(t, 0)
    t = W.list_insert(t, W.members(t, ip)[W.ITEMS][0], len(reg), W.lit((fe << 4) | T_VEH))
    if append_parent:
        ip = W.inv_span(t, 0)
        t = W.list_insert(t, W.members(t, ip)[W.PARENTS][0], len(parents), W.lit(buy[W.GUID]))
    # --- section vehicules (texte) ---
    tv = secs[iv]
    root = W.members(tv, 0)['$0x7a47cb05'][0]; sv = W.members(tv, root)['$0x7e56d644'][0]
    lst = W.members(tv, sv)[VLIST][0]
    entry = json.dumps({VID: vid if all(u32(v[VID]) == v[VID] for v in vj) else s32(vid), VONE: 1, VCRC: crc,
                        VBLOB: {'$content': 'char_array', '$data': list(blob)}}, separators=(',', ':')).encode()
    tv = W.list_insert(tv, lst, len(vj), entry)
    secs = list(secs); secs[ii] = t; secs[iv] = tv
    nb = money._rebuild(head, [list(e) for e in ents], secs, gaps, tail, len(src_bytes))
    return nb, {'preset': preset['name'], 'garage': '%08x' % garage, 'guid': guid, 'vid': '%08x' % vid, 'plate': plate, 'crc': '%08x' % crc,
                'row': fe, 'parent_pos': ppos, 'parent_appended': append_parent, 'parts': len(preset['parts']), 'foot': '%08x' % foot}


def fields(b):
    out, p = [], 26
    while p + 12 <= len(b):
        tag, size, _ = struct.unpack_from('<3I', b, p)
        if tag == 0xffffffff:
            return out
        if tag > 64 or p + 12 + size > len(b):
            break
        out.append((tag, p + 12, size)); p += 12 + size
    raise ValueError('format')


def verify(src, dst, info, preset):
    a, b = Path(src).read_bytes(), Path(dst).read_bytes()
    ea, sa, *_ = money._load(a); eb, sb, *_ = money._load(b)
    prob = []
    if [e[0] for e in ea] != [e[0] for e in eb]:
        prob.append('liste des sections')
    for x, y, e in zip(sa, sb, ea):
        json.loads(y)
        if x != y and e[0] not in (money.SEC_INV, SEC_VEH):
            prob.append('section %08x modifiee' % e[0])
    _, _, _, _, _, _, _, invA, iA, vA = state(a)
    _, _, _, _, _, _, _, invB, iB, vB = state(b)
    if invA[1:] != invB[1:]:
        prob.append('inventaires 1+ modifies')
    if {k: v for k, v in iA.items() if k not in (VTAB, W.ITEMS, W.PARENTS)} != {k: v for k, v in iB.items() if k not in (VTAB, W.ITEMS, W.PARENTS)}:
        prob.append('autre partie de inv0 modifiee')
    ra, rb = rows_of(iA[VTAB]), rows_of(iB[VTAB])
    if rb[:-1] != ra or len(rb) != len(ra) + 1:
        prob.append('lignes vehicules existantes modifiees')
    ga, gb = W.data(iA[W.ITEMS]), W.data(iB[W.ITEMS])
    if gb[:-1] != ga or gb[-1] != (len(ra) << 4) | T_VEH:
        prob.append('registre')
    pa, pb = W.data(iA[W.PARENTS]), W.data(iB[W.PARENTS])
    if pb[:len(pa)] != pa or len(pb) - len(pa) != (1 if info['parent_appended'] else 0):
        prob.append('parents')
    if vB[:-1] != vA or len(vB) != len(vA) + 1:
        prob.append('vehicules existants modifies')
    nv = vB[-1]; blob = bytes(nv[VBLOB]['$data'])
    if zlib.crc32(blob) != u32(nv[VCRC]) or struct.unpack_from('<I', blob, 20)[0] != preset['model'] or struct.unpack_from('<I', blob, 0)[0] != len(blob):
        prob.append('blob/CRC')
    f = fields(blob)
    if [x[0] for x in f] != [1, 7] or struct.unpack_from('<I', blob, f[0][1])[0] != len(preset['parts']):
        prob.append('champs du blob')
    if u32(rb[-1][VCOL_VID]) != u32(nv[VID]) or u32(rb[-1][W.ITEM]) != u32(preset['inventoryType']):
        prob.append('lien ligne <-> blob')
    if json.dumps(money.scan(a), sort_keys=True, default=str) != json.dumps(money.scan(b), sort_keys=True, default=str):
        prob.append('argent')
    return prob


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('src'); ap.add_argument('dst', nargs='?')
    ap.add_argument('--list', action='store_true'); ap.add_argument('--preset'); ap.add_argument('--garage'); ap.add_argument('--plate')
    a = ap.parse_args()
    P = presets()
    if a.list:
        b = Path(a.src).read_bytes(); *_, inv, vj = state(b)
        used = {u32(r[VCOL_GARAGE]) for r in rows_of(inv[VTAB])}
        for g in GARAGES:
            try:
                purchase_chain(inv, g); st = 'OCCUPE' if g in used else 'LIBRE'
            except VehError as e:
                st = 'absent (%s)' % e
            print('garage %08x : %s' % (g, st))
        print('%d vehicules, prereglages eligibles : %d' % (len(vj), sum(1 for p in P if p.get('eligible') and p.get('garageEligible'))))
        return
    if not (a.dst and a.preset and a.garage):
        raise SystemExit('il faut dst, --preset et --garage')
    if Path(a.dst).exists():
        raise SystemExit('destination existe deja')
    m = [p for p in P if p['name'].lower() == a.preset.lower()]
    if len(m) != 1:
        raise SystemExit('prereglage introuvable ou ambigu : %s' % a.preset)
    p = m[0]
    if not (p.get('eligible') and p.get('garageEligible')):
        raise SystemExit('prereglage non eligible garage : %s' % p.get('blockReason'))
    src = Path(a.src).read_bytes()
    try:
        nb, info = add(src, p, int(a.garage, 16), a.plate)
    except VehError as e:
        raise SystemExit('REFUS : %s' % e)
    Path(a.dst).parent.mkdir(parents=True, exist_ok=True)
    Path(a.dst).write_bytes(nb)
    prob = verify(a.src, a.dst, info, p)
    print(json.dumps(info))
    if prob:
        Path(a.dst).rename(str(a.dst) + '.ECHEC')
        raise SystemExit('VERIFICATION ECHOUEE : %s' % prob)
    print('OK : verification relue')


if __name__ == '__main__':
    main()
