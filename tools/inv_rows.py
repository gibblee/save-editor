"""Lecture de l'inventaire JSAV ligne par ligne, et diff AVANT/APRES par Guid (le jeu reordonne les lignes).

Structure (cf. engine/money.py) : Inventories[n] ($0x789bdd41[n]) contient
  - la liste principale $0xfc8f2620 et des sous-listes ($0x6ebbccb1, $0xc500ddf4, $0x9098d12e, $0x1085013f),
    chacune faite de tableaux paralleles ; $0xb4bfeab1 = Guid ;
  - $0xd558e4da = ParentGuids ; le champ $0xc5730137 d'une ligne est un indice dans ParentGuids ;
  - $0xabb1e011 = Items : (ligne << 4) | 1 pour chaque ligne de la liste principale.

Usage : python tools/inv_rows.py <repo> <avant> <apres>
"""
import json, sys
from pathlib import Path

sys.path.insert(0, str(Path(sys.argv[1]) / 'engine'))
import money  # noqa: E402

GUID, PARENT, PARENTS, ITEMS = '$0xb4bfeab1', '$0xc5730137', '$0xd558e4da', '$0xabb1e011'
NAMES = {'$0xbe8e255c': 'item', '$0x12ae4287': 'slot', '$0xe3fead7a': 'qty', '$0x63b44f39': 'flag'}


def data(x):
    return (x.get('$data') if isinstance(x, dict) and '$data' in x else x)


def lists(inv):
    """{nom de liste: (champs, [lignes])} pour chaque objet de l'inventaire qui a un tableau Guid."""
    out = {}
    parents = data(inv.get(PARENTS)) or []
    for key, obj in inv.items():
        if not isinstance(obj, dict) or not isinstance(data(obj.get(GUID)), list):
            continue
        cols = {k: data(v) for k, v in obj.items() if isinstance(data(v), list)}
        n = len(cols[GUID])
        cols = {k: v for k, v in cols.items() if len(v) == n}
        rows = []
        for i in range(n):
            r = {NAMES.get(k, k): v[i] for k, v in cols.items()}
            p = r.get(PARENT)
            r['parentGuid'] = parents[p] if isinstance(p, int) and 0 <= p < len(parents) else None
            r['_row'] = i
            rows.append(r)
        out[key] = rows
    return out


def load(path):
    ents, secs, *_ = money._load(Path(path).read_bytes())
    inv = json.loads(secs[money._sec(ents, money.SEC_INV)])['$0x7a47cb05']['$0xd3f59a5e']['$0x789bdd41']
    return inv


def by_guid(rows):
    return {r[GUID]: r for r in rows}


def strip(r):
    return {k: v for k, v in r.items() if k not in ('_row', PARENT)}


if __name__ == '__main__':
    A, B = load(sys.argv[2]), load(sys.argv[3])
    for n in range(max(len(A), len(B))):
        la, lb = lists(A[n]), lists(B[n])
        for key in sorted(set(la) | set(lb)):
            ga, gb = by_guid(la.get(key, [])), by_guid(lb.get(key, []))
            added = [gb[g] for g in gb if g not in ga]
            removed = [ga[g] for g in ga if g not in gb]
            changed = [(ga[g], gb[g]) for g in ga if g in gb and strip(ga[g]) != strip(gb[g])]
            if not (added or removed or changed):
                continue
            print('== inv[%d] %s : %d -> %d lignes | +%d -%d ~%d' % (n, key, len(ga), len(gb), len(added), len(removed), len(changed)))
            for r in added:
                print('  + ' + json.dumps(strip(r)))
            for r in removed:
                print('  - ' + json.dumps(strip(r)))
            for a, b in changed:
                d = {k: [a.get(k), b.get(k)] for k in set(strip(a)) | set(strip(b)) if a.get(k) != b.get(k)}
                print('  ~ guid=%s item=%s : %s' % (a[GUID], a.get('item'), json.dumps(d)))
