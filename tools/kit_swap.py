"""Echange un kit (coiffure, pilosite...) dans un kit de corps d'un perso, sur une COPIE, avec verification.

Les kits de corps sont des tenues speciales de PlayerAppearance (ex. Jason 0x3db5f65a : coiffure, test du 28/11).
Le nouveau kit doit avoir deja existe dans une de tes saves (dossier travail/) : pas d'ID invente.
Usage : python tools/kit_swap.py <src> <dst> --owner charjason --outfit 0x3db5f65a --from 963f2722 --to db488b59
"""
import argparse, glob, json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).parent))
import jsav_edit as JE  # noqa: E402
import money  # noqa: E402


def kits_in(f):
    ents, secs, *_ = money._load(Path(f).read_bytes())
    pa = json.loads(secs[money._sec(ents, JE.SEC_APP)])['$0x7a47cb05']['$0x9653b39d']
    out = set()
    for ch in next(v for v in pa.values() if isinstance(v, list)):
        for v in ch.values():
            if isinstance(v, list) and v and isinstance(v[0], dict) and JE.OUTFIT_PARTS in v[0]:
                for o in v:
                    out |= {int(p[JE.OUTFIT_GARMENT]['$data'], 16) for p in o.get(JE.OUTFIT_PARTS, [])}
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('src'); ap.add_argument('dst')
    ap.add_argument('--owner', choices=sorted(JE.PERSO_KEY), required=True)
    ap.add_argument('--outfit', required=True); ap.add_argument('--from', required=True); ap.add_argument('--to', required=True)
    a = ap.parse_args()
    new = int(a.to, 16)
    known = set()
    for f in glob.glob(str(ROOT / 'travail' / '*' / 'dec' / 'sdimg_SAVEDATASARC*' / 'SARC*')):
        try:
            known |= kits_in(f)
        except Exception:
            continue
    if new not in known:
        raise SystemExit('kit %08x jamais vu dans tes saves : refuse' % new)
    ents, secs = JE.sections(a.src)
    pa = json.loads(secs[money._sec(ents, JE.SEC_APP)])
    root = pa['$0x7a47cb05']['$0x9653b39d']
    lkey = next(k for k, v in root.items() if isinstance(v, list))
    ci = next(i for i, ch in enumerate(root[lkey]) if ch.get('$key') == JE.PERSO_KEY[a.owner])
    ch = root[lkey][ci]
    skey = next(k for k, v in ch.items() if isinstance(v, list) and v and isinstance(v[0], dict) and JE.OUTFIT_PARTS in v[0])
    oi = next((i for i, o in enumerate(ch[skey]) if o['$key'].lower() == a.outfit.lower()), None)
    if oi is None:
        raise SystemExit('kit de corps %s introuvable' % a.outfit)
    parts = ch[skey][oi][JE.OUTFIT_PARTS]
    old = int(getattr(a, 'from'), 16)
    pi = next((i for i, p in enumerate(parts) if int(p[JE.OUTFIT_GARMENT]['$data'], 16) == old), None)
    if pi is None:
        raise SystemExit('kit %08x absent' % old)
    path = ['$0x7a47cb05', '$0x9653b39d', lkey, ci, skey, oi, JE.OUTFIT_PARTS, pi, JE.OUTFIT_GARMENT, '$data']
    print('%s %s : kit %08x -> %08x (position %d/%d)' % (a.owner, a.outfit, old, new, pi, len(parts)))
    JE.run(a.src, a.dst, [(JE.SEC_APP, path, ('"0x%08x"' % new).encode())], {(JE.SEC_APP, tuple(path)): '0x%08x' % new})


if __name__ == '__main__':
    main()
