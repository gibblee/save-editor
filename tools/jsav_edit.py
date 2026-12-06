"""Editions ciblees d'une COPIE de save JSAV dechiffree, au niveau des octets, avec verification apres ecriture.

Chaque commande ecrit <destination> (qui ne doit pas exister) puis la verifie :
  - toutes les sections sont du JSON valide ; les sections non visees sont identiques octet pour octet ;
  - dans les sections visees, seules les valeurs demandees ont change (diff JSON complet) ;
  - l'argent (money.scan) est inchange, sauf si la commande touche l'argent (aucune ici).
En cas d'echec la sortie est renommee .ECHEC. Rien n'est envoye a la PS5 (voir tools/prepare_upload.py).

Commandes :
  teleport <src> <dst> --to X,Y,Z            change PlayerPed.Position et InitialSpawn.LastSavePosition
  teleport <src> <dst> --from-save FICHIER   reprend la position enregistree dans une autre de tes saves
  stat     <src> <dst> --stat BASE [--item OBJET] --owner PROPRIO --value V
                                             ex. --stat currentlevel --item cardio --owner charjason --value 5
  ammo     <src> <dst> --inv N --ammo ammo_pistol --qty Q
  level    <src> <dst> --what cardio|focus|muscle --owner charjason|charlucia --value N   (stat + physique ensemble)
  outfit   <src> <dst> --owner charjason --outfit 0x9d26590d --from HEX --to HEX   (piece de tenue, meme emplacement, vetement possede)
  vehpart  <src> <dst> --model furia --from PIECE --to PIECE   remplace une piece (hash) dans le bloc vehicule + CRC32
  positions <fichier>                        affiche les positions (lecture seule)
"""
import argparse, csv, json, struct, sys, zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'repo' / 'engine'))
sys.path.insert(0, str(Path(__file__).parent))
import money  # noqa: E402
import wardrobe as W  # noqa: E402
from name_garments import joaat  # noqa: E402

SEC_PED, SEC_SPAWN, SEC_STATS, SEC_INV, SEC_VEH = 0xe528fe31, 0xec2a7ce9, 0x0635cbd9, 0xd3f59a5e, 0x7e56d644
PED_PATH = ['$0x7a47cb05', '$0xe528fe31', '$0x1e4fd4da']


class EditError(Exception):
    pass


# ---------- localisation par chemin ----------

def locate(t, path):
    """(debut, fin) de la valeur au chemin [cle | index, ...] dans la section t (bytes)."""
    p = 0
    for step in path:
        if isinstance(step, int):
            if t[p:p + 1] == b'{':
                p = W.members(t, p)['$data'][0]
            el = W.elements(t, p)
            if step >= len(el):
                raise EditError('index_hors_tableau')
            p = el[step][0]
        else:
            m = W.members(t, p)
            if step not in m:
                raise EditError('cle_absente %s' % step)
            p = m[step][0]
    return p, W.skip_value(t, p)


def find_key_path(obj, pred, path=()):
    """Premier chemin d'un dict pour lequel pred(dict) est vrai (parcours de l'objet JSON)."""
    if isinstance(obj, dict):
        if pred(obj):
            return list(path)
        for k, v in obj.items():
            r = find_key_path(v, pred, path + (k,))
            if r is not None:
                return r
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            r = find_key_path(v, pred, path + (i,))
            if r is not None:
                return r
    return None


def fnum(v):
    """Litteral numerique au format du jeu (flottants a 6 decimales max, sans zeros inutiles)."""
    if isinstance(v, float):
        s = ('%.6f' % v).rstrip('0')
        return (s + '0' if s.endswith('.') else s).encode()
    return str(int(v)).encode()


# ---------- application et verification ----------

def apply(src, dst, edits):
    """edits : [(hash_section, chemin, litteral bytes)]. Ecrit dst et renvoie la liste des chemins attendus."""
    b = Path(src).read_bytes()
    ents, secs, gaps, head, tail = money._load(b)
    secs = list(secs)
    for h, path, literal in sorted(edits, key=lambda e: -locate(secs[money._sec(ents, e[0])], e[1])[0]):
        i = money._sec(ents, h)
        s, e = locate(secs[i], path)
        secs[i] = secs[i][:s] + literal + secs[i][e:]
    nb = money._rebuild(head, [list(x) for x in ents], secs, gaps, tail, len(b))
    d = Path(dst)
    if d.exists():
        raise EditError('destination_existe')
    d.parent.mkdir(parents=True, exist_ok=True)
    d.write_bytes(nb)
    return nb


def json_diff(a, b, path=(), out=None):
    out = [] if out is None else out
    if type(a) != type(b) and not (isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool)):
        out.append(path)
    elif isinstance(a, dict):
        if set(a) != set(b):
            out.append(path)
        for k in a:
            if k in b:
                json_diff(a[k], b[k], path + (k,), out)
    elif isinstance(a, list):
        if len(a) != len(b):
            out.append(path)
        for i, (x, y) in enumerate(zip(a, b)):
            json_diff(x, y, path + (i,), out)
    elif a != b:
        out.append(path)
    return out


def norm(path):
    """Chemin sans les '$data' (pour comparer chemins d'edition et chemins du diff)."""
    return tuple(p for p in path if p != '$data')


def verify(src, dst, edits, expect_values):
    a, b = Path(src).read_bytes(), Path(dst).read_bytes()
    ea, sa, *_ = money._load(a)
    eb, sb, *_ = money._load(b)
    if [e[0] for e in ea] != [e[0] for e in eb]:
        raise EditError('sections_differentes')
    touched = {h for h, *_ in edits}
    want = {(h, norm(p)) for h, p, _ in edits}
    for e, x, y in zip(ea, sa, sb):
        if e[0] not in touched:
            if x != y:
                raise EditError('section %08x modifiee sans raison' % e[0])
            continue
        jx, jy = json.loads(x), json.loads(y)
        diff = {(e[0], norm(p)) for p in json_diff(jx, jy)}
        # une edition qui remplace une liste entiere couvre tout ce qui est sous son chemin
        bad = {d for d in diff if not any(d[0] == w[0] and d[1][:len(w[1])] == w[1] for w in want)}
        if bad:
            raise EditError('changements inattendus %s' % sorted(bad)[:3])
    if json.dumps(money.scan(a), sort_keys=True, default=str) != json.dumps(money.scan(b), sort_keys=True, default=str):
        raise EditError('argent_modifie')
    for (h, path), v in expect_values.items():
        got = json.loads(sb[money._sec(eb, h)])
        for step in path:
            got = got[step] if not (isinstance(step, int) and isinstance(got, dict)) else got['$data'][step]
        if (round(got, 4) if isinstance(got, float) else got) != (round(v, 4) if isinstance(v, float) else v):
            raise EditError('valeur relue %r != %r' % (got, v))


def run(src, dst, edits, expect):
    if Path(dst).exists():          # ne jamais toucher un fichier deja present (ni l'ecraser, ni le renommer)
        raise SystemExit('ECHEC : %s existe deja, choisis un autre nom' % dst)
    try:
        apply(src, dst, edits)
        verify(src, dst, edits, expect)
    except Exception as e:
        d = Path(dst)
        if d.exists():
            d.rename(d.with_name(d.name + '.ECHEC'))
        raise SystemExit('ECHEC : %s (sortie renommee .ECHEC)' % e)
    print('OK : %s ecrit et verifie (%d valeur(s) changee(s))' % (dst, len(edits)))


# ---------- commandes ----------

def sections(f):
    ents, secs, *_ = money._load(Path(f).read_bytes())
    return ents, secs


def spawn_path(j):
    return find_key_path(j, lambda d: '$x' in d and '$y' in d and '$z' in d and '$w' not in d)


def positions(f):
    ents, secs = sections(f)
    ped = json.loads(secs[money._sec(ents, SEC_PED)])
    sp = json.loads(secs[money._sec(ents, SEC_SPAWN)])
    pp = find_key_path(ped, lambda d: '$x' in d and '$w' not in d)
    p2 = spawn_path(sp)
    get = lambda j, p: [j := j[s] for s in p][-1]
    return (pp, get(ped, pp)), (p2, get(sp, p2))


def cmd_teleport(a):
    if a.from_save:
        (_, pos), _ = positions(a.from_save)
        xyz = (pos['$x'], pos['$y'], pos['$z'])
    else:
        xyz = tuple(float(v) for v in a.to.split(','))
    (pp, old), (p2, old2) = positions(a.src)
    print('position actuelle (%.2f, %.2f, %.2f) -> (%.2f, %.2f, %.2f)' % (old['$x'], old['$y'], old['$z'], *xyz))
    edits, expect = [], {}
    for h, base in ((SEC_PED, pp), (SEC_SPAWN, p2)):
        for k, v in zip(('$x', '$y', '$z'), xyz):
            edits.append((h, base + [k], fnum(float(v))))
            expect[(h, tuple(base + [k]))] = float(v)
    run(a.src, a.dst, edits, expect)


def cmd_stat(a):
    ents, secs = sections(a.src)
    st = json.loads(secs[money._sec(ents, SEC_STATS)])
    root = st['$0x7a47cb05']['$0x0635cbd9']
    ub, ui, us = W.data(root['$0x50983a95']), W.data(root['$0x592f1d24']), W.data(root['$0xe93457ea'])
    hb, hi, ho = joaat(a.stat), (joaat(a.item) if a.item else 0), joaat(a.owner)
    try:
        bi = [x & 0xffffffff for x in ub].index(hb)
        ii = [x & 0xffffffff for x in ui].index(hi)
        oi = [x & 0xffffffff for x in us].index(ho)
    except ValueError:
        raise SystemExit('stat introuvable dans cette save (aucune creation de stat)')
    for tk in ('$0x085ee24c', '$0x0d49085d', '$0x77096582', '$0x456ae73c', '$0xa17a2c2b', '$0x40ee3695', '$0x97232209'):
        t = root.get(tk, {})
        B, I, S, V = (W.data(t.get(k)) for k in ('$0x92f37a48', '$0x4d20ff5b', '$0x46be9d78', '$0x450ce2f0'))
        for r, (x, y, z) in enumerate(zip(B, I, S)):
            if (x, y, z) == (bi, ii, oi):
                old = V[r]
                new = (a.value.lower() == 'true') if isinstance(old, bool) else (float(a.value) if isinstance(old, float) else int(a.value))
                lit = W.lit(new) if isinstance(new, bool) else fnum(new)
                path = ['$0x7a47cb05', '$0x0635cbd9', tk, '$0x450ce2f0', '$data', r] if isinstance(t['$0x450ce2f0'], dict) else ['$0x7a47cb05', '$0x0635cbd9', tk, '$0x450ce2f0', r]
                print('stat %s / %s / %s : %r -> %r' % (a.stat, a.item or '-', a.owner, old, new))
                return run(a.src, a.dst, [(SEC_STATS, path, lit)], {(SEC_STATS, tuple(path)): new})
    raise SystemExit('stat introuvable')


PHYS_FIELD = {'cardio': '$0x381bd0ae', 'focus': '$0xd3de8c6b', 'muscle': '$0x2c4379f2'}   # verifie sur 27 saves
CHAR_ID = {'charjason': 120274932, 'charlucia': 3495461279}
SEC_PHYS = 0x46f14889


def cmd_level(a):
    """Niveau cardio / focus / muscle : stat currentlevel ET copie dans ScriptCharacterPhysique, ensemble."""
    ents, secs = sections(a.src)
    ph = json.loads(secs[money._sec(ents, SEC_PHYS)])
    root = ph['$0x24d043f2']['$0x46f14889']['$0x45a134ec']
    blk = next((k for k, v in root.items() if isinstance(v, dict) and (v.get('$0xcd1245e5', 0) & 0xffffffff) == CHAR_ID[a.owner]), None)
    if blk is None:
        raise SystemExit('bloc physique introuvable pour %s' % a.owner)
    # 1. stat (meme logique que cmd_stat)
    st = json.loads(secs[money._sec(ents, SEC_STATS)])['$0x7a47cb05']['$0x0635cbd9']
    ub, ui, us = (W.data(st[k]) for k in ('$0x50983a95', '$0x592f1d24', '$0xe93457ea'))
    idx = ([x & 0xffffffff for x in ub].index(joaat('currentlevel')), [x & 0xffffffff for x in ui].index(joaat(a.what)),
           [x & 0xffffffff for x in us].index(joaat(a.owner)))
    t = st['$0x085ee24c']
    rows = list(zip(*(W.data(t[k]) for k in ('$0x92f37a48', '$0x4d20ff5b', '$0x46be9d78'))))
    r = rows.index(idx)
    spath = ['$0x7a47cb05', '$0x0635cbd9', '$0x085ee24c', '$0x450ce2f0', '$data', r]
    ppath = ['$0x24d043f2', '$0x46f14889', '$0x45a134ec', blk, PHYS_FIELD[a.what]]
    print('%s %s : stat %d -> %d, physique %d -> %d' % (a.owner, a.what, W.data(t['$0x450ce2f0'])[r], a.value, root[blk][PHYS_FIELD[a.what]], a.value))
    run(a.src, a.dst, [(SEC_STATS, spath, str(a.value).encode()), (SEC_PHYS, ppath, str(a.value).encode())],
        {(SEC_STATS, tuple(spath)): a.value, (SEC_PHYS, tuple(ppath)): a.value})


SEC_APP = 0x9653b39d
OUTFIT_PARTS, OUTFIT_GARMENT = '$0xfb5bb20d', '$0x65121749'
PERSO_KEY = {'charjason': '0x072b3ff4', 'charlucia': '0xd058819f'}
INV_OF = {'charlucia': 0, 'charjason': 1}


def cmd_outfit(a):
    """Remplace une piece d'une tenue enregistree par un vetement que le perso possede, dans le meme emplacement."""
    ents, secs = sections(a.src)
    pa = json.loads(secs[money._sec(ents, SEC_APP)])
    root = pa['$0x7a47cb05']['$0x9653b39d']
    lkey = next(k for k, v in root.items() if isinstance(v, list))
    ci = next(i for i, ch in enumerate(root[lkey]) if ch.get('$key') == PERSO_KEY[a.owner])
    ch = root[lkey][ci]
    skey = next(k for k, v in ch.items() if isinstance(v, list) and v and isinstance(v[0], dict) and OUTFIT_PARTS in v[0])
    oi = next((i for i, o in enumerate(ch[skey]) if o['$key'].lower() == a.outfit.lower()), None)
    if oi is None:
        raise SystemExit('tenue %s introuvable pour %s' % (a.outfit, a.owner))
    old, new = int(getattr(a, 'from'), 16), int(a.to, 16)
    parts = ch[skey][oi][OUTFIT_PARTS]
    pi = next((i for i, p in enumerate(parts) if int(p[OUTFIT_GARMENT]['$data'], 16) == old), None)
    if pi is None:
        raise SystemExit('piece %08x absente de la tenue' % old)
    # le nouveau vetement doit etre dans la garde-robe du perso, dans le meme emplacement que l'ancien
    inv = W.inventories(secs[money._sec(ents, SEC_INV)])[INV_OF[a.owner]]
    slot = {r[W.ITEM] & 0xffffffff: r.get(W.SLOT) for r in W.wardrobe(inv) or []}
    if new not in slot:
        raise SystemExit('%08x n\'est pas dans la garde-robe de %s' % (new, a.owner))
    if old in slot and slot[old] != slot[new]:
        raise SystemExit('emplacements differents (%s / %s)' % (slot[old], slot[new]))
    path = ['$0x7a47cb05', '$0x9653b39d', lkey, ci, skey, oi, OUTFIT_PARTS, pi, OUTFIT_GARMENT, '$data']
    lit = ('"0x%08x"' % new).encode()
    print('%s tenue %s : piece %08x -> %08x (emplacement %s)' % (a.owner, a.outfit, old, new, slot[new]))
    run(a.src, a.dst, [(SEC_APP, path, lit)], {(SEC_APP, tuple(path)): '0x%08x' % new})


def cmd_outfit_strip(a):
    """Retire toutes les pieces d'une tenue enregistree sauf celles de --keep (au moins une, pour ne pas vider l'emplacement)."""
    keep = {int(x, 16) for x in a.keep.split(',')}
    ents, secs = sections(a.src)
    sec = secs[money._sec(ents, SEC_APP)]
    pa = json.loads(sec)
    root = pa['$0x7a47cb05']['$0x9653b39d']
    lkey = next(k for k, v in root.items() if isinstance(v, list))
    ci = next(i for i, ch in enumerate(root[lkey]) if ch.get('$key') == PERSO_KEY[a.owner])
    ch = root[lkey][ci]
    skey = next(k for k, v in ch.items() if isinstance(v, list) and v and isinstance(v[0], dict) and OUTFIT_PARTS in v[0])
    oi = next((i for i, o in enumerate(ch[skey]) if o['$key'].lower() == a.outfit.lower()), None)
    if oi is None:
        raise SystemExit('tenue %s introuvable pour %s' % (a.outfit, a.owner))
    parts = ch[skey][oi][OUTFIT_PARTS]
    ids = [int(p[OUTFIT_GARMENT]['$data'], 16) for p in parts]
    if not keep <= set(ids):
        raise SystemExit('pieces a garder absentes de la tenue : %s' % ', '.join('%08x' % k for k in keep - set(ids)))
    path = ['$0x7a47cb05', '$0x9653b39d', lkey, ci, skey, oi, OUTFIT_PARTS]
    s, e = locate(sec, path)
    el = W.elements(sec, s)
    kept = [sec[x:y] for (x, y), u in zip(el, ids) if u in keep]         # elements gardes copies octet pour octet
    lit = b'[' + b','.join(kept) + b']'
    print('%s tenue %s : %d pieces -> %d (gardees : %s)' % (a.owner, a.outfit, len(ids), len(kept), ', '.join('%08x' % k for k in keep)))
    new_parts = [p for p, u in zip(parts, ids) if u in keep]
    run(a.src, a.dst, [(SEC_APP, path, lit)], {(SEC_APP, tuple(path)): new_parts})


def cmd_ammo(a):
    ents, secs = sections(a.src)
    inv = W.inventories(secs[money._sec(ents, SEC_INV)])[a.inv]
    lst = inv['$0xfc8f2620']
    items = [x & 0xffffffff for x in W.data(lst['$0xbe8e255c'])]
    h = joaat(a.ammo)
    if h not in items:
        raise SystemExit('munition %s absente de l\'inventaire %d' % (a.ammo, a.inv))
    r = items.index(h)
    old = W.data(lst['$0xe3fead7a'])[r]
    path = ['$0x7a47cb05', '$0xd3f59a5e', '$0x789bdd41', a.inv, '$0xfc8f2620', '$0xe3fead7a', '$data', r]
    print('%s inv[%d] : %d -> %d (le jeu ramene au plein max)' % (a.ammo, a.inv, old, a.qty))
    run(a.src, a.dst, [(SEC_INV, path, str(a.qty).encode())], {(SEC_INV, tuple(path)): a.qty})


def cmd_vehpart(a):
    ents, secs = sections(a.src)
    vj = json.loads(secs[money._sec(ents, SEC_VEH)])
    vkey = next(iter(vj['$0x7a47cb05']['$0x7e56d644']))
    vl = vj['$0x7a47cb05']['$0x7e56d644'][vkey]
    model, old, new = joaat(a.model), joaat(getattr(a, 'from')), joaat(a.to)
    for i, v in enumerate(vl):
        ks = list(v)
        bts = bytes(x & 0xff for x in v[ks[3]]['$data'])
        if struct.unpack_from('<I', bts, 20)[0] != model:
            continue
        pos = [p for p in range(len(bts) - 3) if struct.unpack_from('<I', bts, p)[0] == old]
        if len(pos) != 1:
            raise SystemExit('piece %s trouvee %d fois dans le bloc (attendu 1)' % (getattr(a, 'from'), len(pos)))
        nb = bytearray(bts); struct.pack_into('<I', nb, pos[0], new)
        crc = zlib.crc32(bytes(nb))
        signed = lambda u: u - 256 if u >= 128 else u
        base = ['$0x7a47cb05', '$0x7e56d644', vkey, i]
        edits = [(SEC_VEH, base + [ks[3], '$data', pos[0] + k], str(signed(nb[pos[0] + k]) if isinstance(v[ks[3]]['$data'][0], int) and min(v[ks[3]]['$data']) < 0 else nb[pos[0] + k]).encode()) for k in range(4)]
        orig_crc = v[ks[2]]
        crc_lit = crc                     # le jeu ecrit le CRC32 non signe (142 vehicules verifies : 0 negatif)
        edits.append((SEC_VEH, base + [ks[2]], str(crc_lit).encode()))
        expect = {(SEC_VEH, tuple(base + [ks[2]])): crc_lit}
        print('vehicule %s : piece %s -> %s a l\'offset %d, crc %d -> %d' % (a.model, getattr(a, 'from'), a.to, pos[0], orig_crc, crc_lit))
        return run(a.src, a.dst, edits, expect)
    raise SystemExit('vehicule %s absent' % a.model)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest='cmd', required=True)
    p = sp.add_parser('teleport'); p.add_argument('src'); p.add_argument('dst'); g = p.add_mutually_exclusive_group(required=True)
    g.add_argument('--to'); g.add_argument('--from-save')
    p = sp.add_parser('stat'); p.add_argument('src'); p.add_argument('dst'); p.add_argument('--stat', required=True)
    p.add_argument('--item'); p.add_argument('--owner', required=True); p.add_argument('--value', required=True)
    p = sp.add_parser('ammo'); p.add_argument('src'); p.add_argument('dst'); p.add_argument('--inv', type=int, required=True)
    p.add_argument('--ammo', required=True); p.add_argument('--qty', type=int, required=True)
    p = sp.add_parser('vehpart'); p.add_argument('src'); p.add_argument('dst'); p.add_argument('--model', required=True)
    p.add_argument('--from', required=True); p.add_argument('--to', required=True)
    p = sp.add_parser('level'); p.add_argument('src'); p.add_argument('dst'); p.add_argument('--what', choices=sorted(PHYS_FIELD), required=True)
    p.add_argument('--owner', choices=sorted(CHAR_ID), required=True); p.add_argument('--value', type=int, required=True)
    p = sp.add_parser('outfit'); p.add_argument('src'); p.add_argument('dst'); p.add_argument('--owner', choices=sorted(PERSO_KEY), required=True)
    p.add_argument('--outfit', required=True); p.add_argument('--from', required=True); p.add_argument('--to', required=True)
    p = sp.add_parser('outfit-strip'); p.add_argument('src'); p.add_argument('dst'); p.add_argument('--owner', choices=sorted(PERSO_KEY), required=True)
    p.add_argument('--outfit', required=True); p.add_argument('--keep', required=True, help='hex separes par des virgules')
    p = sp.add_parser('positions'); p.add_argument('file')
    a = ap.parse_args()
    if a.cmd == 'positions':
        for path, pos in positions(a.file):
            print('%-60s (%.3f, %.3f, %.3f)' % ('.'.join(map(str, path))[:60], pos['$x'], pos['$y'], pos['$z']))
        return
    {'teleport': cmd_teleport, 'stat': cmd_stat, 'ammo': cmd_ammo, 'vehpart': cmd_vehpart, 'level': cmd_level, 'outfit': cmd_outfit, 'outfit-strip': cmd_outfit_strip}[a.cmd](a)


if __name__ == '__main__':
    main()
