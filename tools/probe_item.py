"""Details autour d'une ligne de vetement : parent, voisins du meme slot, encodage Items, references ailleurs.

Usage : python tools/probe_item.py <repo> <avant> <apres> <inv> <liste> <guid> [valeurs a chercher...]
"""
import json, sys
from collections import Counter
from pathlib import Path

repo = Path(sys.argv[1]); sys.path.insert(0, str(repo / 'engine')); sys.path.insert(0, str(Path(__file__).parent))
import money, inv_rows as R  # noqa: E402

pa, pb, n, lst, guid = sys.argv[2], sys.argv[3], int(sys.argv[4]), sys.argv[5], int(sys.argv[6])
extra = sys.argv[7:]
A, B = R.load(pa)[n], R.load(pb)[n]
LA, LB = R.lists(A), R.lists(B)

# 1. la ligne et son parent
row = next(r for r in LB[lst] if r[R.GUID] == guid)
print('LIGNE  ', json.dumps(R.strip(row)), '| ligne n°', row['_row'])
for key, rows in LB.items():
    for r in rows:
        if r[R.GUID] == row['parentGuid']:
            print('PARENT  dans %s ligne %d : %s' % (key, r['_row'], json.dumps(R.strip(r))))
siblings = [r for r in LB[lst] if r['parentGuid'] == row['parentGuid']]
print('meme parent : %d lignes dans %s' % (len(siblings), lst))
same_slot = [r for r in LB[lst] if r.get('slot') == row.get('slot')]
print('meme slot %s : %d lignes, flags=%s' % (row.get('slot'), len(same_slot), Counter(r.get('flag') for r in same_slot)))

# 2. champs de la sous-liste
print('champs de %s :' % lst, sorted(k for k in LB[lst][0] if not k.startswith('_')))

# 3. Items : distribution des 4 bits bas, et entree de la ligne
items_a, items_b = R.data(A[R.ITEMS]), R.data(B[R.ITEMS])
print('Items avant/apres : %d / %d ; bits bas apres : %s' % (len(items_a), len(items_b), Counter(x & 15 for x in items_b)))
for key in LB:
    print('  taille %-14s avant %4d apres %4d' % (key, len(LA.get(key, [])), len(LB[key])))
hits = [x for x in items_b if x >> 4 == row['_row']]
print('  entrees Items avec (x>>4)==%d : %s' % (row['_row'], [(x, x & 15) for x in hits]))

# 4. references a la ligne (guid, item, valeurs) dans toutes les sections APRES, absentes AVANT
ea, sa, *_ = money._load(Path(pa).read_bytes())
eb, sb, *_ = money._load(Path(pb).read_bytes())
SA = {e[0]: s for e, s in zip(ea, sa)}
for needle in [str(guid), str(row['item'])] + extra:
    nb = needle.encode()
    for e, s in zip(eb, sb):
        cb, ca = s.count(nb), SA.get(e[0], b'').count(nb)
        if cb or ca:
            print('  %-22s section %08x : avant %d, apres %d' % (needle, e[0], ca, cb))
