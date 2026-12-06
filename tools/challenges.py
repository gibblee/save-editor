"""Rapport des defis (section 3000010d Challenges), dont les 62 codes de triche (ensemble d6d53427). Lecture seule.

Chaque defi : {$0xb7440b46: {$type, $0x7f35e4f5 progression en cache, $0x371c022c: (base $0xf489d8ba, objet $0xf50c1b43,
proprietaire $0x24d122e8)}, $0xb96168ee: id, $0x5b6d61b8: termine}. La progression est comparee a la vraie stat.
Usage : python tools/challenges.py <fichier SARC> [sortie.md]
"""
import csv, json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'repo' / 'engine'))
sys.path.insert(0, str(Path(__file__).parent))
import money  # noqa: E402
import save_report as SR  # noqa: E402

DB = ROOT / 'hashdb'
SETS = {0xd6d53427: 'Codes de triche (62)'}


def names(f, key='hash'):
    with open(DB / f, encoding='utf-8', newline='') as fh:
        return {int(r[key], 16): (r.get('name') or r.get('game_label') or '') for r in csv.DictReader(fh, delimiter='\t')}


def hx(v):
    if isinstance(v, dict):
        v = v.get('$data', 0)
    return int(v, 16) if isinstance(v, str) else (v & 0xffffffff if isinstance(v, int) else 0)


def main():
    B, Q, O = names('stat_bases.tsv'), names('stat_qualifiers.tsv'), names('stat_owners.tsv')
    ents, secs, *_ = money._load(Path(sys.argv[1]).read_bytes())
    st = json.loads(secs[money._sec(ents, 0x0635cbd9)])['$0x7a47cb05']['$0x0635cbd9']
    d = SR.d
    ub, ui, us = d(st['$0x50983a95']), d(st['$0x592f1d24']), d(st['$0xe93457ea'])
    stats = {}
    for k in SR.TYPED:
        t = st.get(k, {})
        for b, i, s, v in zip(d(t.get(SR.BASE)), d(t.get(SR.ITEM)), d(t.get(SR.SCOPE)), d(t.get(SR.VAL))):
            stats[(ub[b] & 0xffffffff, ui[i] & 0xffffffff, us[s] & 0xffffffff)] = v
    root = json.loads(secs[money._sec(ents, 0x3000010d)])['$0x7a47cb05']['$0x3000010d']
    out = ['# Defis de la save', '']
    for s in next(v for v in root.values() if isinstance(v, list)):
        sid = next((hx(v) for v in s.values() if isinstance(v, dict) and '$data' in v), 0)
        cs = next(v for v in s.values() if isinstance(v, list))
        done = sum(1 for c in cs if c.get('$0x5b6d61b8'))
        out += ['## %s `%08x` : %d / %d termines' % (SETS.get(sid, 'Ensemble'), sid, done, len(cs)), '',
                '| # | fait | stat | objet | proprietaire | progression en cache | stat actuelle |', '|---|---|---|---|---|---|---|']
        for n, c in enumerate(cs, 1):
            t = c.get('$0xb7440b46', {}); k = t.get('$0x371c022c', {})
            b, i, o = hx(k.get('$0xf489d8ba')), hx(k.get('$0xf50c1b43')), hx(k.get('$0x24d122e8'))
            cur = stats.get((b, i, o), '') if b else ''
            out.append('| %d | %s | %s | %s | %s | %s | %s |' % (n, 'oui' if c.get('$0x5b6d61b8') else '', B.get(b, '%08x' % b) if b else '(autre type)',
                                                         Q.get(i, '%08x' % i) if i else '', O.get(o, '%08x' % o) if o else '', t.get('$0x7f35e4f5', ''), cur))
        out.append('')
    text = '\n'.join(out) + '\n'
    if len(sys.argv) > 2:
        Path(sys.argv[2]).write_text(text, encoding='utf-8'); print('ecrit', sys.argv[2])
    else:
        print(text)


if __name__ == '__main__':
    main()
