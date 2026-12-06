"""« Unlock all clothing » : ajoute en une passe a la garde-robe de Lucia et/ou Jason tous les vetements du catalogue
(travail/xeno_data/garments_catalog.json, 288 saves) vus dans de VRAIES garde-robes de ce perso, sur COPIE.

Meme forme de ligne que wardrobe.py add (methode validee en jeu) : colonnes copiees d'un vetement possede du meme
emplacement, GUID neuf, parent = conteneur garde-robe, quantite 1, non porte. Les lignes sont inserees comme le jeu,
apres le dernier vetement du conteneur ; le registre Items est decale puis complete au meme endroit.
Les objets reserves (drapeau Unlock a 0) passent a 14 (methode validee : objets de mission portables).
Garde 300 entrees libres sous la limite de 4 095 du registre.
Usage : python tools/wardrobe_all.py <src> <dst> [--who lucia,jason]
"""
import argparse, json, random, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import wardrobe as W  # noqa: E402
import money  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
CAT = ROOT / 'travail' / 'xeno_data' / 'garments_catalog.json'
LIMIT, RESERVE = 4095, 300
INV = {'lucia': 0, 'jason': 1}
UNL = (0x6df5d2cf, 0x7f587594)


def candidates(inv, who, cat):
    rows = W.wardrobe(inv) or []
    owned = {r[W.ITEM] & 0xffffffff for r in rows}
    by_slot = {}
    for r in rows:
        by_slot.setdefault(r.get(W.SLOT) & 0xffffffff if isinstance(r.get(W.SLOT), int) else None, r)
    # modele neutre pour un emplacement sans vetement possede (debut du jeu) : une ligne dont les colonnes
    # annexes sont a 0 (cas de 829/1104 lignes en fin de jeu) ; GUID, parent, objet, slot, quantite, porte sont recalcules
    std = {W.GUID, W.PARENT, W.ITEM, W.SLOT, W.QTY, W.FLAG}
    generic = next((r for r in rows if all(not v for k, v in r.items() if k.startswith('$') and k not in std)), None)
    out, skipped = [], 0
    for i in cat['items']:
        if i['character'] not in (who, 'both') or not (i['inventory_slot'] or '').startswith('slotid_wardrobe'):
            continue
        if i['saves_inventory'].get(who, 0) <= 0:
            continue
        h = int(i['hash'], 16)
        if h in owned:
            continue
        slot = int(next(s['hash'] for s in cat['inventory_slots'] if s['name'] == i['inventory_slot']), 16)
        tpl = by_slot.get(slot) or generic
        if tpl is None:
            skipped += 1; continue
        out.append((h, slot, tpl, i['name']))
        owned.add(h)
    return out, skipped


def candidates_from(inv, donor):
    """Vetements de la garde-robe d'une save donneuse absents ici. Modele = la ligne de la donneuse (meme jeu)."""
    rows = W.wardrobe(inv) or []
    owned = {r[W.ITEM] & 0xffffffff for r in rows}
    out = []
    for r in W.wardrobe(donor) or []:
        h = r[W.ITEM] & 0xffffffff
        if h in owned:
            continue
        tpl = {k: v for k, v in r.items() if k.startswith('$')}
        out.append((h, r[W.SLOT] & 0xffffffff, tpl, '%08x' % h))
        owned.add(h)
    return out, 0


def candidates_ids(inv, who, path):
    """IDs d'une liste (lignes « hex slot_hex perso »), sources externes. Modele = vetement possede du meme emplacement."""
    rows = W.wardrobe(inv) or []
    owned = {r[W.ITEM] & 0xffffffff for r in rows}
    by_slot = {}
    for r in rows:
        by_slot.setdefault(r.get(W.SLOT) & 0xffffffff if isinstance(r.get(W.SLOT), int) else None, r)
    out, skipped = [], 0
    for line in Path(path).read_text('utf-8').splitlines():
        p = line.split()
        if len(p) < 3 or p[2] != who:
            continue
        h, slot = int(p[0], 16), int(p[1], 16)
        if h in owned:
            continue
        tpl = by_slot.get(slot)
        if tpl is None:
            skipped += 1; continue
        out.append((h, slot, tpl, p[0])); owned.add(h)
    return out, skipped


def add_batch(t, n, items, whole):
    inv = W.inventories(t)[n]
    rows = W.wardrobe(inv)
    wp = W.main_parent(rows)
    parents = W.data(inv.get(W.PARENTS))
    if wp not in parents:
        raise SystemExit('conteneur garde-robe absent')
    pos = max(r['_row'] for r in rows if r['parentGuid'] == wp) + 1
    reg = W.data(inv[W.ITEMS])
    room = LIMIT - RESERVE - len(reg)
    if room <= 0:
        return t, 0
    items = items[:room]
    cols = [k for k in inv[W.WARDROBE] if not k.startswith('_')]
    used = W.all_guids(t)
    prefixes = [r[W.GUID] >> W.GUID_PREFIX_BITS for r in rows]
    prefix = max(set(prefixes), key=prefixes.count)
    rng = random.SystemRandom()
    new = []
    for h, slot, tpl, _ in items:
        while True:
            g = (prefix << W.GUID_PREFIX_BITS) | rng.getrandbits(W.GUID_PREFIX_BITS)
            if g not in used and str(g).encode() not in whole:
                used.add(g); break
        r = {}
        for k in cols:
            if k == W.GUID: r[k] = g
            elif k == W.PARENT: r[k] = parents.index(wp)
            elif k == W.ITEM: r[k] = h if all(x >= 0 for x in W.data(inv[W.WARDROBE][k]) if isinstance(x, int)) else (h - (1 << 32) if h >= 1 << 31 else h)
            elif k == W.SLOT: r[k] = slot if (tpl.get(W.SLOT) or 0) >= 0 else slot - (1 << 32)
            elif k == W.QTY: r[k] = 1
            elif k == W.FLAG: r[k] = False
            elif k in tpl: r[k] = tpl[k]
            else: raise SystemExit('colonne %s sans valeur modele' % k)
        new.append(r)
    # colonnes : on remplace chaque tableau en entier (insertion du bloc a pos)
    for k in reversed(cols):
        ip = W.inv_span(t, n); ws = W.members(t, ip)[W.WARDROBE][0]; vs = W.members(t, ws)[k][0]
        a = W.array_span(t, vs)
        el = W.elements(t, a)
        vals = [t[s:e] for s, e in el]
        vals[pos:pos] = [W.lit(r[k]) for r in new]
        t = W.list_replace_all(t, vs, vals)
    # registre Items
    m = len(new)
    prev = ((pos - 1) << 4) | W.T_WARDROBE
    if prev not in reg:
        raise SystemExit('entree Items de la ligne %d introuvable' % (pos - 1))
    out = []
    for x in reg:
        out.append(x + 16 * m if x & 15 == W.T_WARDROBE and x >> 4 >= pos else x)
        if x == prev:
            out.extend(((pos + k) << 4) | W.T_WARDROBE for k in range(m))
    ip = W.inv_span(t, n)
    t = W.list_replace_all(t, W.members(t, ip)[W.ITEMS][0], [W.lit(x) for x in out])
    return t, m


def unlock_flags(secs, ents, hashes):
    """Drapeau Unlock 0 -> 14 pour les objets ajoutes presents dans les blocs Unlock (texte remplace a l'identique)."""
    n = 0
    for bb in UNL:
        i = money._sec(ents, bb)
        t = secs[i]
        j = json.loads(t)['$0x7a47cb05']['$0x%08x' % bb]
        hs, ps = j['$0xc17a88eb']['$data'], j['$0xd681b464']['$data']
        idx = [k for k, h in enumerate(hs) if (h & 0xffffffff) in hashes and ps[k] == 0]
        if not idx:
            continue
        root = W.members(t, 0)['$0x7a47cb05'][0]; blk = W.members(t, root)['$0x%08x' % bb][0]
        vs = W.members(t, blk)['$0xd681b464'][0]
        a = W.array_span(t, vs); el = W.elements(t, a)
        vals = [t[s:e] for s, e in el]
        for k in idx:
            vals[k] = b'14'
        secs[i] = W.list_replace_all(t, vs, vals)
        n += len(idx)
    return n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('src'); ap.add_argument('dst'); ap.add_argument('--who', default='lucia,jason')
    ap.add_argument('--ids', help='fichier de lignes « hex slot_hex perso » (au lieu du catalogue)')
    ap.add_argument('--from', dest='donor', help='save dechiffree donneuse : copie ses vetements absents (au lieu du catalogue)')
    a = ap.parse_args()
    if Path(a.dst).exists():
        raise SystemExit('destination existe deja')
    who = [w for w in a.who.split(',') if w in INV]
    cat = json.loads(CAT.read_text(encoding='utf-8'))
    whole = Path(a.src).read_bytes()
    ents, secs, gaps, head, tail = money._load(whole)
    ii = money._sec(ents, money.SEC_INV)
    t = secs[ii]
    dinv = None
    if a.donor:
        db = Path(a.donor).read_bytes(); de, ds, *_ = money._load(db)
        dinv = W.inventories(ds[money._sec(de, money.SEC_INV)])
    added, flags_for = {}, set()
    for w in who:
        n = INV[w]
        if a.ids:
            items, skipped = candidates_ids(W.inventories(t)[n], w, a.ids)
        else:
            items, skipped = candidates_from(W.inventories(t)[n], dinv[n]) if dinv else candidates(W.inventories(t)[n], w, cat)
        t, m = add_batch(t, n, items, whole)
        added[w] = (m, skipped, len(items))
        flags_for |= {h for h, *_ in items[:m]}
    secs = list(secs); secs[ii] = t
    nf = unlock_flags(secs, ents, flags_for)
    nb = money._rebuild(head, [list(e) for e in ents], secs, gaps, tail, len(whole))
    # relecture
    e2, s2, *_ = money._load(nb)
    A, B = W.inventories(money._load(whole)[1][ii]), W.inventories(s2[ii])
    for w in who:
        n = INV[w]
        ra, rb = W.wardrobe(A[n]), W.wardrobe(B[n])
        ga = {r[W.GUID] for r in ra}
        if len(rb) != len(ra) + added[w][0] or len({r[W.GUID] for r in rb}) != len(rb) or not ga <= {r[W.GUID] for r in rb}:
            raise SystemExit('VERIFICATION : lignes %s' % w)
        reg = W.data(B[n][W.ITEMS])
        if sorted(x >> 4 for x in reg if x & 15 == W.T_WARDROBE) != list(range(len(rb))) or len(reg) > LIMIT - RESERVE:
            raise SystemExit('VERIFICATION : registre %s' % w)
        old = {r[W.GUID]: {k: v for k, v in r.items() if k not in ('_row',)} for r in ra}
        if any(old[r[W.GUID]] != {k: v for k, v in r.items() if k not in ('_row',)} for r in rb if r[W.GUID] in old):
            raise SystemExit('VERIFICATION : ligne existante modifiee %s' % w)
    for k, (x, y) in enumerate(zip(money._load(whole)[1], s2)):
        if x != y and ents[k][0] not in (money.SEC_INV,) + UNL:
            raise SystemExit('VERIFICATION : section %08x modifiee' % ents[k][0])
    Path(a.dst).write_bytes(nb)
    for w in who:
        print('%s : %d vetements ajoutes (%d sans modele d\'emplacement, sautes)' % (w, added[w][0], added[w][1]))
    print('drapeaux Unlock -> 14 : %d' % nf)
    print('OK : verification relue')


if __name__ == '__main__':
    main()
