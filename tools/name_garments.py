"""Nomme les vetements de tes saves en croisant plusieurs listes de noms (lecture seule).

1. hashdb/items.tsv (base NotHGM, avec libelles en jeu quand connus)
2. hashdb/community/hashes_*.tsv (2,4 M noms communautaires)
3. Noms generes : garment_s01_<type>_<coupe>_<NNN>_<VVV>, avec <type>_<coupe>_<NNN> pris dans les noms de
   modeles (hashdb/durtyfree/DrawableList.ini, hashdb/strings/ArchiveItems.txt) et VVV = 000..199.
   Un nom genere n'est retenu que si son joaat tombe exactement sur un ID de ta garde-robe.

Ecrit hashdb/garderobe_noms.tsv : id, hex, nom, libelle, source, slot, inventaires.
Usage : python tools/name_garments.py
"""
import csv, re, sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).parent))
import wardrobe as W  # noqa: E402
import hashnames as H  # noqa: E402

DB = ROOT / 'hashdb'


def joaat(s):
    h = 0
    for c in s.lower().encode():
        h = (h + c) & 0xffffffff
        h = (h + (h << 10)) & 0xffffffff
        h ^= h >> 6
    h = (h + (h << 3)) & 0xffffffff
    h ^= h >> 11
    return (h + (h << 15)) & 0xffffffff


def main():
    assert joaat('slotid_ammo') == 0xb0117842, 'joaat incorrect'
    # IDs de garde-robe, par inventaire, dans toutes les saves dechiffrees
    owners = defaultdict(set)
    slot_of = {}
    for f in sorted((ROOT / 'travail').rglob('*')):
        if not f.is_file() or 'dec' not in f.parts or 'test' in f.parts:
            continue
        if not (f.name == 'memory.dat' or (f.name.startswith('SARC') and f.parent.name.endswith(f.name))):
            continue
        try:
            b, ents, secs, *_r, i = W.load(f)
            for n, inv in enumerate(W.inventories(secs[i])):
                for r in W.wardrobe(inv) or []:
                    u = r[W.ITEM] & 0xffffffff
                    owners[u].add(n)
                    slot_of[u] = r.get(W.SLOT)
        except Exception:
            continue
    ids = set(owners)
    found = {}

    # 1. base NotHGM
    for u in ids:
        r = H.ITEMS.get('%08x' % u)
        if r and r.get('name'):
            found[u] = (r['name'], r.get('game_label', ''), 'items.tsv/' + r['confidence'])

    # 2. hash communautaires
    for f in sorted((DB / 'community').glob('hashes_*.tsv')):
        with open(f, encoding='utf-8', errors='replace') as fh:
            next(fh)
            for line in fh:
                h, _, rest = line.partition('\t')
                try:
                    u = int(h, 16)
                except ValueError:
                    continue
                if u in ids and u not in found:
                    found[u] = (rest.split('\t')[0], '', 'community')

    # 3. noms generes a partir des modeles
    pat = re.compile(r'([a-z]+)_([fmu][a-z]\d|uni)_(\d{3})')
    stems = set()
    for f in (DB / 'durtyfree' / 'DrawableList.ini', DB / 'strings' / 'ArchiveItems.txt'):
        for line in open(f, encoding='utf-8', errors='replace'):
            for m in pat.finditer(line.lower()):
                stems.add(m.groups())
    gen = 0
    for typ, fit, num in stems:
        for season in ('s01', 's02', 's03'):
            base = 'garment_%s_%s_%s_%s_' % (season, typ, fit, num)
            for v in range(300):
                u = joaat(base + '%03d' % v)
                if u in ids and u not in found:
                    found[u] = (base + '%03d' % v, '', 'genere')
                    gen += 1

    # 4. noms donnes a la main (hashdb/noms_manuels.tsv : hex, nom, certitude, source), prioritaires sur un nom vide
    manual = DB / 'noms_manuels.tsv'
    if manual.exists():
        with open(manual, encoding='utf-8', newline='') as fh:
            for r in csv.DictReader(fh, delimiter='\t'):
                u = int(r['hex'], 16)
                if u in ids:
                    nm, lab, src = found.get(u, ('', '', ''))
                    found[u] = (nm or 'manuel:' + r['nom'], r['nom'], 'manuel/' + r['certitude'])

    out = DB / 'garderobe_noms.tsv'
    with open(out, 'w', encoding='utf-8', newline='') as fh:
        w = csv.writer(fh, delimiter='\t')
        w.writerow(['id', 'hex', 'nom', 'libelle', 'source', 'slot', 'inventaires'])
        for u in sorted(ids, key=lambda x: (found.get(x, ('~',))[0], x)):
            nm, lab, src = found.get(u, ('', '', ''))
            s = slot_of.get(u)
            w.writerow([u, '%08x' % u, nm, lab, src, H.label(H.SLOTS, s) or ('%08x' % (s & 0xffffffff) if isinstance(s, int) else ''),
                        ','.join(map(str, sorted(owners[u])))])
    by = defaultdict(int)
    for v in found.values():
        by[v[2].split('/')[0]] += 1
    print('vetements distincts : %d ; nommes : %d (%s) ; modeles testes : %d' % (len(ids), len(found), dict(by), len(stems)))
    print('veste 349374298 :', found.get(349374298, 'non nommee'))
    print('ecrit', out)


if __name__ == '__main__':
    main()
