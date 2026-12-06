"""Ou se trouvent, dans une save, les hash des tables de la base NotHGM (missions, collectibles, vehicules...).

Pour chaque table : sections et chemins JSON (indices remplaces par []) ou ses hash apparaissent,
comme cle "$0x..." ou comme valeur entiere. Lecture seule.
Usage : python tools/locate_tables.py <fichier SARC>
"""
import csv, json, sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'repo' / 'engine'))
import money  # noqa: E402

DB = ROOT / 'hashdb'
TABLES = {'missions_and_tasks': 'content_id', 'collectibles': 'key_hash', 'vehicle_compendium': 'compendium_key',
          'gang_operations': None, 'robbery_locations': None, 'stat_bases': 'hash', 'stat_qualifiers': 'hash',
          'stat_owners': 'hash', 'sections': 'hash'}


def load_table(name, col):
    with open(DB / (name + '.tsv'), encoding='utf-8', newline='') as f:
        rows = list(csv.DictReader(f, delimiter='\t'))
    col = col or next(iter(rows[0]))
    out = {}
    for r in rows:
        try:
            out[int(r[col], 16)] = r
        except (ValueError, TypeError, KeyError):
            pass
    return out


def walk(o, path, hits):
    if isinstance(o, dict):
        for k, v in o.items():
            if k.startswith('$0x'):
                hits[int(k[3:], 16)].append(path + '.{key}')
            walk(v, path + '.' + k, hits)
    elif isinstance(o, list):
        for v in o:
            walk(v, path + '[]', hits)
    elif isinstance(o, int) and not isinstance(o, bool):
        hits[o & 0xffffffff].append(path)


def main():
    ents, secs, *_ = money._load(Path(sys.argv[1]).read_bytes())
    where = defaultdict(list)   # hash -> [(section, path)]
    for e, s in zip(ents, secs):
        hits = defaultdict(list)
        try:
            walk(json.loads(s), '', hits)
        except ValueError:
            continue
        for h, ps in hits.items():
            for p in ps:
                where[h].append(('%08x' % e[0], p))
    for name, col in TABLES.items():
        t = load_table(name, col)
        found = [h for h in t if h in where]
        print('\n== %s : %d / %d hash presents dans la save' % (name, len(found), len(t)))
        c = Counter()
        for h in found:
            for sp in set(where[h]):
                c[sp] += 1
        for (sec, p), n in c.most_common(6):
            print('  %5d  section %s  %s' % (n, sec, p[:150]))


if __name__ == '__main__':
    main()
