"""Toutes les armes legendaires (recompenses et armes d'ex-detenus) pour Lucia et Jason via le moteur Save Garage
(guns.py, « Legendary weapons »), sur COPIE. Une arme absente est ajoutee d'abord ; elle arrive dans le coffre de la
voiture. Plusieurs versions d'une meme arme : une seule est en service, les autres se choisissent au casier d'armes.
Vu sur PS5 par Save Garage pour 2 d'entre elles seulement (Little Friend W-10, Lyle's H&L .38).
Usage : python tools/sg_legendary.py <src> <dst> [--who lucia,jason]
"""
import argparse, os, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SG = HERE.parent / 'repo' / 'vendor' / 'save-garage' / 'engine'
sys.path = [p for p in sys.path if Path(p or '.').resolve() not in (HERE, HERE.parent / 'repo' / 'engine')]
sys.path.insert(0, str(SG))
ORIG = Path.cwd()
os.chdir(str(SG))
import guns, money, savedit  # noqa: E402  (ceux de Save Garage)


def missing(b):
    return {c['key']: [x['id'] for x in c['legendary']] for c in guns.read(b)['characters']}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('src'); ap.add_argument('dst'); ap.add_argument('--who', default='lucia,jason')
    a = ap.parse_args()
    src, dst = (ORIG / a.src).resolve(), (ORIG / a.dst).resolve()
    if dst.exists():
        raise SystemExit('destination existe deja')
    b = src.read_bytes()
    want = {w: ids for w, ids in missing(b).items() if w in a.who.split(',') and ids}
    if not want:
        raise SystemExit('aucun changement : toutes les armes legendaires y sont deja')
    nb, log = savedit.apply(b, {'guns': {'legendary': want}})
    left = {w: ids for w, ids in missing(nb).items() if w in want and ids}
    if left:
        raise SystemExit('encore absentes apres ecriture : %s' % left)
    money._load(nb)
    for x in log:
        print(x.get('label'), x.get('from'), '->', x.get('to'))
    dst.write_bytes(nb)
    print('OK : %s' % ', '.join('%s %d' % (w, len(i)) for w, i in want.items()))


if __name__ == '__main__':
    main()
