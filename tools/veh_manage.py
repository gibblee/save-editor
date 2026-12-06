"""03/12 : deplacer un vehicule vers un garage vide, ou le retirer de la save. Sur COPIE, avec verification relue.

Meme format que tools/veh_add.py (recette Xeno) : table vehicules $0x6ebbccb1 de l'inventaire 0, registre Items $0xabb1e011
(entrees (ligne << 4) | 2), liste des parents $0xd558e4da, section vehicules 7e56d644 (liste $0x74b31be3 : id + CRC + blob).
  move   : la ligne du vehicule change de garage (colonnes garage, valeur garage, parent = etage du garage cible).
           Garage cible : un des 4 profils connus de veh_add, possede et vide.
  remove : la ligne, son entree de registre et son blob sont retires ; les entrees de registre des lignes suivantes
           sont decalees de 1. Les parents ne sont pas touches. Refuse le vehicule actif.
NI L'UN NI L'AUTRE N'EST TESTE EN JEU : tester sur la console avant de s'y fier.

Usage :
  python tools/veh_manage.py <src> <dst> move --vid 0x1234abcd --garage 0x4035403b
  python tools/veh_manage.py <src> <dst> remove --vid 0x1234abcd
"""
import argparse, json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import wardrobe as W  # noqa: E402
import money  # noqa: E402
import veh_add as VA  # noqa: E402

VTAB, VCOL_VID, VCOL_GARAGE, VCOL_GVAL, VCOL_PARENT, VCOL_ACTIVE = '$0x6ebbccb1', '$0xd65b1f97', '$0xb4ca9f4d', '$0x6a775761', '$0xc5730137', '$0x63b44f39'
u32 = VA.u32


def _col_value(col, v):
    """Signe comme dans la colonne existante."""
    if col and all(isinstance(x, int) and not isinstance(x, bool) and x >= 0 for x in col):
        return u32(v)
    return VA.s32(v)


def _set_el(t, value_start, i, literal):
    p, e = W.elements(t, W.array_span(t, value_start))[i]
    return t[:p] + literal + t[e:]


def _del_el(t, value_start, i):
    el = W.elements(t, W.array_span(t, value_start))
    p, e = el[i]
    if i + 1 < len(el):
        return t[:p] + t[el[i + 1][0]:]
    if i > 0:
        return t[:el[i - 1][1]] + t[e:]
    return t[:p] + t[e:]


def _find(inv, vj, vid):
    rows = VA.rows_of(inv[VTAB])
    hit = [n for n, r in enumerate(rows) if u32(r[VCOL_VID]) == vid]
    if len(hit) != 1:
        raise VA.VehError('vehicule %08x : %d ligne(s) dans la table' % (vid, len(hit)))
    blob = [k for k, v in enumerate(vj) if u32(v[VA.VID]) == vid]
    return rows, hit[0], blob


def move(src, vid, garage):
    ents, secs, gaps, head, tail, ii, iv, invs, inv, vj = VA.state(src)
    rows, n, _ = _find(inv, vj, vid)
    if garage not in VA.GARAGES:
        raise VA.VehError('garage cible sans profil connu')
    if any(u32(r[VCOL_GARAGE]) == garage for r in rows):
        raise VA.VehError('garage cible deja occupe')
    buy = VA.purchase_chain(inv, garage)
    parents = W.data(inv[W.PARENTS])
    append_parent = buy[W.GUID] not in parents
    ppos = len(parents) if append_parent else parents.index(buy[W.GUID])
    new = {VCOL_GARAGE: garage, VCOL_GVAL: VA.GARAGES[garage][1], VCOL_PARENT: ppos}
    t = secs[ii]
    for k, v in new.items():
        ip = W.inv_span(t, 0); vs = W.members(t, ip)[VTAB][0]
        t = _set_el(t, W.members(t, vs)[k][0], n, W.lit(_col_value(W.data(inv[VTAB][k]), v)))
    if append_parent:
        ip = W.inv_span(t, 0)
        t = W.list_insert(t, W.members(t, ip)[W.PARENTS][0], len(parents), W.lit(buy[W.GUID]))
    secs = list(secs); secs[ii] = t
    nb = money._rebuild(head, [list(e) for e in ents], secs, gaps, tail, len(src))
    return nb, {'op': 'move', 'vid': '%08x' % vid, 'row': n, 'from': '%08x' % u32(rows[n][VCOL_GARAGE]), 'to': '%08x' % garage,
                'parent_pos': ppos, 'parent_appended': append_parent}


def remove(src, vid):
    ents, secs, gaps, head, tail, ii, iv, invs, inv, vj = VA.state(src)
    rows, n, blobs = _find(inv, vj, vid)
    if rows[n][VCOL_ACTIVE] is True:
        raise VA.VehError('vehicule actif : le ranger en jeu d\'abord')
    reg = W.data(inv[W.ITEMS])
    if ((n << 4) | 2) not in reg:
        raise VA.VehError('registre : ligne absente')
    t = secs[ii]
    for k in VA.COLS:
        ip = W.inv_span(t, 0); vs = W.members(t, ip)[VTAB][0]
        t = _del_el(t, W.members(t, vs)[k][0], n)
    # registre : retirer (n<<4)|2, decaler les lignes suivantes
    new_reg = []
    for x in reg:
        if isinstance(x, int) and x & 0xf == 2:
            k = x >> 4
            if k == n:
                continue
            new_reg.append(((k - 1) << 4) | 2 if k > n else x)
        else:
            new_reg.append(x)
    ip = W.inv_span(t, 0)
    t = W.list_replace_all(t, W.members(t, ip)[W.ITEMS][0], [W.lit(x) for x in new_reg])
    secs = list(secs); secs[ii] = t
    tv = secs[iv]
    for k in sorted(blobs, reverse=True):
        root = W.members(tv, 0)['$0x7a47cb05'][0]; sv = W.members(tv, root)['$0x7e56d644'][0]
        tv = _del_el(tv, W.members(tv, sv)[VA.VLIST][0], k)
    secs[iv] = tv
    nb = money._rebuild(head, [list(e) for e in ents], secs, gaps, tail, len(src))
    return nb, {'op': 'remove', 'vid': '%08x' % vid, 'row': n, 'blobs': len(blobs)}


def verify(a, b, info):
    ea, sa, *_ = money._load(a); eb, sb, *_ = money._load(b)
    prob = []
    if [e[0] for e in ea] != [e[0] for e in eb]:
        prob.append('liste des sections')
    for x, y, e in zip(sa, sb, ea):
        json.loads(y)
        if x != y and e[0] not in (money.SEC_INV, VA.SEC_VEH):
            prob.append('section %08x modifiee' % e[0])
    *_, invA, iA, vA = VA.state(a)
    *_, invB, iB, vB = VA.state(b)
    if invA[1:] != invB[1:]:
        prob.append('inventaires 1+ modifies')
    keep = (VTAB, W.ITEMS, W.PARENTS)
    if {k: v for k, v in iA.items() if k not in keep} != {k: v for k, v in iB.items() if k not in keep}:
        prob.append('autre partie de inv0 modifiee')
    ra, rb, n = VA.rows_of(iA[VTAB]), VA.rows_of(iB[VTAB]), info['row']
    vid = int(info['vid'], 16)
    if info['op'] == 'move':
        if len(ra) != len(rb) or vA != vB or W.data(iA[W.ITEMS]) != W.data(iB[W.ITEMS]):
            prob.append('autre chose que la ligne a change')
        for k in VA.COLS:
            if k not in (VCOL_GARAGE, VCOL_GVAL, VCOL_PARENT) and ra[n][k] != rb[n][k]:
                prob.append('colonne %s changee' % k)
        if [r for i, r in enumerate(ra) if i != n] != [r for i, r in enumerate(rb) if i != n]:
            prob.append('autres lignes changees')
        if u32(rb[n][VCOL_GARAGE]) != int(info['to'], 16):
            prob.append('garage non applique')
        pa, pb = W.data(iA[W.PARENTS]), W.data(iB[W.PARENTS])
        if pb[:len(pa)] != pa or len(pb) - len(pa) != (1 if info['parent_appended'] else 0):
            prob.append('parents')
    else:
        if rb != ra[:n] + ra[n + 1:]:
            prob.append('lignes')
        if any(u32(v[VA.VID]) == vid for v in vB) or len(vB) != len(vA) - info['blobs']:
            prob.append('blob')
        if [v for v in vA if u32(v[VA.VID]) != vid] != vB:
            prob.append('autres blobs changes')
        ga, gb = W.data(iA[W.ITEMS]), W.data(iB[W.ITEMS])
        if sorted(x for x in gb if x & 0xf == 2) != [(k << 4) | 2 for k in range(len(rb))]:
            prob.append('registre vehicules')
        if [x for x in ga if x & 0xf != 2] != [x for x in gb if x & 0xf != 2]:
            prob.append('registre autres')
        if W.data(iA[W.PARENTS]) != W.data(iB[W.PARENTS]):
            prob.append('parents')
    if json.dumps(money.scan(a), sort_keys=True, default=str) != json.dumps(money.scan(b), sort_keys=True, default=str):
        prob.append('argent')
    return prob


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('src'); ap.add_argument('dst'); ap.add_argument('op', choices=('move', 'remove'))
    ap.add_argument('--vid', required=True); ap.add_argument('--garage')
    a = ap.parse_args()
    if Path(a.dst).exists():
        raise SystemExit('destination existe deja')
    src = Path(a.src).read_bytes()
    try:
        if a.op == 'move':
            if not a.garage:
                raise SystemExit('il faut --garage')
            nb, info = move(src, int(a.vid, 16), int(a.garage, 16))
        else:
            nb, info = remove(src, int(a.vid, 16))
    except VA.VehError as e:
        raise SystemExit('REFUS : %s' % e)
    Path(a.dst).parent.mkdir(parents=True, exist_ok=True)
    Path(a.dst).write_bytes(nb)
    prob = verify(src, nb, info)
    print(json.dumps(info))
    if prob:
        Path(a.dst).rename(str(a.dst) + '.ECHEC')
        raise SystemExit('VERIFICATION ECHOUEE : %s' % prob)
    print('OK : verification relue')


if __name__ == '__main__':
    main()
