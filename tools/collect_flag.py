"""Coche un collectible (section e4fcc5fa) sur une COPIE avec verification : drapeau + horodatage.

Un collectible ramasse a le drapeau 5 et un horodatage Unix (secondes) ; non ramasse : 0 et 0.
Les compteurs de stats lies (ex. numcollected / collectiblecards) ne sont PAS modifies : experimental.
Usage : python tools/collect_flag.py <src> <dst> --name uniquelookhairstylemale001 [--flag 5] [--ts SECONDES]
        python tools/collect_flag.py <src> <dst> --category "gold doubloons"     (03/12 : tout le set, seulement ceux pas encore trouves)
Sans --ts, prend l'horodatage le plus recent deja present dans la save (+1, +2... pour un set).
"""
import argparse, csv, json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import jsav_edit as JE  # noqa: E402
import wardrobe as W  # noqa: E402
import money  # noqa: E402

SEC = 0xe4fcc5fa
BLOCKS = ('$0xbc515b02', '$0xa474d047')
KEYS, TIMES, FLAGS = '$0x2c99b768', '$0xa7cc5745', '$0xcab27d5f'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('src'); ap.add_argument('dst')
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument('--name'); g.add_argument('--category')
    ap.add_argument('--flag', type=int, default=5, choices=(0, 5, 7))
    ap.add_argument('--ts', type=int)
    a = ap.parse_args()
    tsv = list(csv.DictReader(open(JE.ROOT / 'hashdb' / 'collectibles.tsv', encoding='utf-8'), delimiter='\t'))
    rows = {r['name']: int(r['key_hash'], 16) for r in tsv}
    if a.name:
        if a.name not in rows:
            raise SystemExit('collectible inconnu : %s' % a.name)
        wanted = [a.name]
    else:
        wanted = [r['name'] for r in tsv if r['category'] == a.category]
        if not wanted:
            raise SystemExit('set inconnu : %s' % a.category)
    ents, secs = JE.sections(a.src)
    c = json.loads(secs[money._sec(ents, SEC)])['$0x7a47cb05']['$0xe4fcc5fa']
    latest = max(t for b in BLOCKS for t in W.data(c[b][TIMES]))
    pos = {}
    for b in BLOCKS:
        for i, k in enumerate(W.data(c[b][KEYS])):
            pos[k & 0xffffffff] = (b, i)
    edits, expect, n = [], {}, 0
    for name in wanted:
        if rows[name] not in pos:
            if a.name:
                raise SystemExit('collectible absent de la save')
            continue
        b, i = pos[rows[name]]
        old_f, old_t = W.data(c[b][FLAGS])[i], W.data(c[b][TIMES])[i]
        if a.category and bool(old_f) == bool(a.flag):
            continue                     # deja dans l'etat voulu : on n'y touche pas
        n += 1
        ts = a.ts if a.ts is not None else (latest + n if a.flag else 0)
        base = ['$0x7a47cb05', '$0xe4fcc5fa', b]
        edits += [(SEC, base + [FLAGS, i], str(a.flag).encode()), (SEC, base + [TIMES, i], str(ts).encode())]
        expect[(SEC, tuple(base + [FLAGS, i]))] = a.flag
        expect[(SEC, tuple(base + [TIMES, i]))] = ts
        print('%s (%s, index %d) : drapeau %d -> %d, horodatage %d -> %d' % (name, b, i, old_f, a.flag, old_t, ts))
    if not edits:
        raise SystemExit('rien a changer : tout le set est deja dans cet etat')
    JE.run(a.src, a.dst, edits, expect)


if __name__ == '__main__':
    main()
