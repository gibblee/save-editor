"""Corps d'un perso via le moteur Save Garage (levels.py : force, poids, valeur du corps et copies ensemble), sur COPIE.
Force : Lucia 0 a 4, Jason 0 a 3. Poids (graisse) : 0 a 3. Pas teste en jeu par nous.
Usage : python tools/sg_body.py <src> <dst> --who lucia [--muscle 2] [--weight 3]
"""
import argparse, os, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SG = HERE.parent / 'repo' / 'vendor' / 'save-garage' / 'engine'
sys.path = [p for p in sys.path if Path(p or '.').resolve() not in (HERE, HERE.parent / 'repo' / 'engine')]
sys.path.insert(0, str(SG))
ORIG = Path.cwd()
os.chdir(str(SG))
import levels, money, savedit  # noqa: E402  (ceux de Save Garage)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('src'); ap.add_argument('dst'); ap.add_argument('--who', required=True, choices=('jason', 'lucia'))
    ap.add_argument('--muscle', type=int); ap.add_argument('--weight', type=int, choices=range(4))
    a = ap.parse_args()
    src, dst = (ORIG / a.src).resolve(), (ORIG / a.dst).resolve()
    if dst.exists():
        raise SystemExit('destination existe deja')
    want = {k: v for k, v in (('muscle', a.muscle), ('weight', a.weight)) if v is not None}
    b = src.read_bytes()
    nb, log = savedit.apply(b, {'world': {'levels': {a.who: want}}})
    if nb == b:
        raise SystemExit('aucun changement')
    money._load(nb)
    for x in log:
        print(x.get('label'), x.get('from'), '->', x.get('to'))
    dst.write_bytes(nb)
    print('OK')


if __name__ == '__main__':
    main()
