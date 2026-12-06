"""Lecture nommee d'une save : stats, collectibles, decouvertes (lecture seule).

Structure (noms de la base NotHGM, verifies sur SARC0014) :
- Section 0635cbd9 (stats) : tables typees IntData, FloatData, BoolData, UInt8/16/32/64Data, chacune avec
  baseIds / itemIds / scopes (indices dans UniqueBaseIds / UniqueItemIds / UniqueScopes) et DataValues.
  Une stat = (base, objet, proprietaire) -> valeur. Ex. base "lifetimemoneyearned", proprietaire "jason".
- Section e4fcc5fa : UniqueCollectibles (722 : keys, timestampsSec, stateFlags) et InfiniteCollectibles
  (887 : + foundCounts, turnedInCounts).
- Section dbf71c51 : DiscoverableMemoryData[] (DiscoverableType, NameHashes, Flags).

Usage : python tools/save_report.py <fichier SARC> [--stats sortie.tsv]
"""
import csv, json, sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'repo' / 'engine'))
import money  # noqa: E402

DB = ROOT / 'hashdb'
STATS, COLL, DISC = 0x0635cbd9, 0xe4fcc5fa, 0xdbf71c51
TYPED = {'$0x085ee24c': 'int', '$0x0d49085d': 'float', '$0x77096582': 'bool', '$0x21b27639': 'string',
         '$0x456ae73c': 'u8', '$0xa17a2c2b': 'u16', '$0x40ee3695': 'u32', '$0x97232209': 'u64', '$0x35e4daa8': 'i64'}
BASE, ITEM, SCOPE, VAL = '$0x92f37a48', '$0x4d20ff5b', '$0x46be9d78', '$0x450ce2f0'


def d(x):
    return x.get('$data', []) if isinstance(x, dict) else (x if isinstance(x, list) else [])


def table(name, key, cols):
    out = {}
    p = DB / (name + '.tsv')
    if not p.exists():
        return out
    with open(p, encoding='utf-8', newline='') as f:
        for r in csv.DictReader(f, delimiter='\t'):
            try:
                out[int(r[key], 16)] = ' '.join(r[c] for c in cols if r.get(c)).strip()
            except (ValueError, TypeError, KeyError):
                pass
    return out


def main():
    path = Path(sys.argv[1])
    out_stats = sys.argv[sys.argv.index('--stats') + 1] if '--stats' in sys.argv else None
    ents, secs, *_ = money._load(path.read_bytes())
    S = {e[0]: json.loads(s) for e, s in zip(ents, secs) if e[0] in (STATS, COLL, DISC)}

    bases = table('stat_bases', 'hash', ['name', 'game_label'])
    quals = table('stat_qualifiers', 'hash', ['name', 'game_label'])
    owners = table('stat_owners', 'hash', ['name', 'game_label'])
    missions = table('missions_and_tasks', 'content_id', ['title'])
    owners.update({k: 'mission: ' + v for k, v in missions.items() if k not in owners})
    coll = {}
    with open(DB / 'collectibles.tsv', encoding='utf-8', newline='') as f:
        for r in csv.DictReader(f, delimiter='\t'):
            coll[int(r['key_hash'], 16)] = (r['name'], r['category'])
    veh = table('vehicle_compendium', 'compendium_key', ['game_name'])

    # --- stats
    st = S[STATS]['$0x7a47cb05']['$0x0635cbd9']
    ub, ui, us = d(st['$0x50983a95']), d(st['$0x592f1d24']), d(st['$0xe93457ea'])
    rows = []
    for k, typ in TYPED.items():
        t = st.get(k, {})
        for b, i, s, v in zip(d(t.get(BASE)), d(t.get(ITEM)), d(t.get(SCOPE)), d(t.get(VAL))):
            hb, hi, hs = ub[b] & 0xffffffff, ui[i] & 0xffffffff, us[s] & 0xffffffff
            rows.append((bases.get(hb, '%08x' % hb), quals.get(hi, '' if hi == 0 else '%08x' % hi),
                         owners.get(hs, '%08x' % hs), typ, v))
    named = sum(1 for r in rows if not (len(r[0]) == 8 and r[0].isalnum() and r[0] not in bases.values()))
    print('Stats : %d valeurs ; base nommee pour %d' % (len(rows), named))
    if out_stats:
        with open(out_stats, 'w', encoding='utf-8', newline='') as f:
            w = csv.writer(f, delimiter='\t')
            w.writerow(['stat', 'objet', 'proprietaire', 'type', 'valeur'])
            w.writerows(sorted(rows, key=lambda r: (r[0], r[2], r[1])))
        print('  ecrit', out_stats)
    for want in ('lifetimemoneyearned', 'totalplayingtime', 'kills', 'deaths', 'numwantedlevels'):
        for r in rows:
            if r[0].split(' ')[0] == want:
                print('  %-28s %-22s %-14s %s' % (r[0][:28], r[1][:22], r[2][:14], r[4]))

    # --- collectibles
    c = S[COLL]['$0x7a47cb05']['$0xe4fcc5fa']
    for key, label in (('$0xbc515b02', 'uniques (722)'), ('$0xa474d047', 'repetables (887)')):
        blk = c[key]
        keys, flags = d(blk['$0x2c99b768']), d(blk['$0xcab27d5f'])
        cat_tot, cat_got = Counter(), Counter()
        for k, fl in zip(keys, flags):
            cat = coll.get(k & 0xffffffff, ('', '?'))[1]
            cat_tot[cat] += 1
            cat_got[cat] += 1 if fl else 0
        print('\nCollectibles %s : %d / %d avec un drapeau (flags %s)' % (label, sum(cat_got.values()), len(keys), dict(Counter(flags))))
        for cat in sorted(cat_tot, key=lambda x: -cat_tot[x])[:14]:
            print('  %-28s %4d / %4d' % (cat[:28], cat_got[cat], cat_tot[cat]))

    # --- decouvertes
    print('\nDecouvertes (DiscoverableMemoryData) :')
    for blk in S[DISC]['$0x7a47cb05']['$0xdbf71c51']['$0x1b02caf4']:
        names, flags = d(blk['$0x872289a1']), d(blk['$0x4b621302'])
        nv = sum(1 for n in names if (n & 0xffffffff) in veh)
        print('  type %s : %d entrees, %d avec flag, %d vehicules du compendium' % (
            blk.get('$0x53786a88'), len(names), sum(1 for f in flags if f), nv))


if __name__ == '__main__':
    main()
