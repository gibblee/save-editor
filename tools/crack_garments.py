"""Retrouve par force brute les noms garment_s01_<type>_<mr1|fr1>_NNN_VVV des codes de vetements encore inconnus.

Cibles : les codes de garde-robe sans nom de toutes tes saves (travail/*/dec) + ceux du catalogue Xeno sans nom.
Types : tous ceux deja connus (catalogue Xeno, hashdb). joaat calcule une fois par prefixe, puis seulement les
derniers caracteres, pour aller vite. Resultat ajoute a hashdb/garderobe_noms_crack.tsv (hex, nom).
Usage : python tools/crack_garments.py [--nnn 160] [--vvv 160]
"""
import argparse, glob, json, re, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent)); sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'repo' / 'engine'))
import wardrobe as W  # noqa: E402
import money  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
M = 0xffffffff


def step(h, s):
    for c in s.encode():
        h = (h + c) & M; h = (h + (h << 10)) & M; h ^= h >> 6
    return h


def fin(h):
    h = (h + (h << 3)) & M; h ^= h >> 11; return (h + (h << 15)) & M


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--nnn', type=int, default=160); ap.add_argument('--vvv', type=int, default=160); ap.add_argument('--prefix', default='garment_s01_')
    a = ap.parse_args()
    cat = json.loads((ROOT / 'travail' / 'xeno_data' / 'garments_catalog.json').read_text(encoding='utf-8'))
    known = {int(i['hash'], 16) for i in cat['items'] if i.get('name')}
    targets = {int(i['hash'], 16) for i in cat['items'] if not i.get('name')}
    for f in ROOT.joinpath('hashdb').glob('garderobe_noms*.tsv'):
        for line in f.read_text(encoding='utf-8').splitlines()[1:]:
            c = line.split('\t')
            if len(c) > 2 and c[2].startswith('garment_'):
                known.add(int(c[1], 16))
    for f in glob.glob(str(ROOT / 'travail' / '*' / 'dec' / 'sdimg_SAVEDATASARC0014' / 'SARC0014')):
        try:
            b = W.load(f)
            for inv in W.inventories(b[2][b[-1]])[:2]:
                targets |= {r[W.ITEM] & M for r in (W.wardrobe(inv) or [])}
        except Exception:
            pass
    targets -= known
    types = set()
    for i in cat['items']:
        m = re.match(r'garment_s01_([a-z0-9]+)_[mf]r1_', i.get('name') or '')
        if m:
            types.add(m.group(1))
    print('%d codes cibles, %d types' % (len(targets), len(types)), flush=True)
    found = {}
    for t in sorted(types):
        for g in ('mr1', 'fr1'):
            base = step(0, a.prefix + '%s_%s_' % (t, g))
            for n in range(a.nnn):
                hn = step(base, '%03d_' % n)
                for v in range(a.vvv):
                    h = fin(step(hn, '%03d' % v))
                    if h in targets:
                        found[h] = a.prefix + '%s_%s_%03d_%03d' % (t, g, n, v)
    out = ROOT / 'hashdb' / 'garderobe_noms_crack.tsv'
    old = out.read_text(encoding='utf-8').splitlines()[1:] if out.exists() else []
    rows = {l.split('\t')[0]: l for l in old}
    for h, n in found.items():
        rows['%08x' % h] = '%08x\t%s' % (h, n)
    out.write_text('hex\tname\n' + '\n'.join(sorted(rows.values())) + '\n', encoding='utf-8')
    print('trouves : %d / %d (fichier %s, %d lignes)' % (len(found), len(targets), out.name, len(rows)))


if __name__ == '__main__':
    main()
