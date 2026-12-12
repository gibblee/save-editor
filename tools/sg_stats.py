"""Stats d'un perso au max via le moteur Save Garage (onglet World), sur COPIE :
niveaux force 4 (Lucia) ou 3 (Jason) / cardio 3 / focus 3 (comptes depuis 0), capacites sante / endurance /
endurance melee / focus a 100, competences a 99, jauge pleine. Usage : python tools/sg_stats.py <src> <dst> [--who jason]
"""
import argparse, json, os, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SG = HERE.parent / 'repo' / 'vendor' / 'save-garage' / 'engine'
sys.path = [p for p in sys.path if Path(p or '.').resolve() not in (HERE, HERE.parent / 'repo' / 'engine')]
sys.path.insert(0, str(SG))
ORIG = Path.cwd()
os.chdir(str(SG))
import money, savedit, player  # noqa: E402  (ceux de Save Garage)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('src'); ap.add_argument('dst'); ap.add_argument('--who', default='jason', choices=('jason', 'lucia'))
    a = ap.parse_args()
    src, dst = (ORIG / a.src).resolve(), (ORIG / a.dst).resolve()
    if dst.exists():
        raise SystemExit('destination existe deja')
    b = src.read_bytes()
    world = {
        a.who: {'meter': 'full', 'skills': 99},
        'levels': {a.who: {'muscle': 3 if a.who == 'jason' else 4, 'cardio': 3, 'focus': 3}},
        'growth': {a.who: {'healthmax': 100, 'staminamax': 100, 'meleestaminamax': 100, 'specialabilitymax': 100}},
    }
    nb, log = savedit.apply(b, {'world': world})
    if nb == b:
        raise SystemExit('aucun changement')
    money._load(nb)
    dst.write_bytes(nb)
    print(json.dumps(log, ensure_ascii=False, default=str)[:3000])
    print('OK')

if __name__ == '__main__':
    main()
