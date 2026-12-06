"""Cosmetiques hors garde-robe du catalogue Save Garage (vernis, maquillage, piercings, tatouages, coiffures, grillz,
telephone) ajoutes a Lucia et Jason, sur COPIE, via savedit.apply (moteur Save Garage, charge seul comme sg_apply).
Chaque sorte est appliquee a part : une sorte refusee est sautee (rapport), les autres passent.
Usage : python tools/sg_cosmetics.py <src> <dst>
"""
import os, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SG = HERE.parent / 'repo' / 'vendor' / 'save-garage' / 'engine'
sys.path = [p for p in sys.path if Path(p or '.').resolve() not in (HERE, HERE.parent / 'repo' / 'engine')]
sys.path.insert(0, str(SG))
ORIG = Path.cwd()
os.chdir(str(SG))
import money, savedit, items, itemcatalog  # noqa: E402  (ceux de Save Garage)

KINDS = ('nail_polish', 'toenail_polish', 'makeup', 'piercing', 'tattoo', 'hair', 'grillz') + items.PHONE_KINDS


def main():
    src, dst = (ORIG / sys.argv[1]).resolve(), (ORIG / sys.argv[2]).resolve()
    if dst.exists():
        raise SystemExit('destination existe deja')
    b0 = b = src.read_bytes()
    for k in KINDS:
        add = [{'owner': w, 'item': e['id']} for e in itemcatalog.ITEMS if e['k'] == k
               for w, code in (('lucia', 'L'), ('jason', 'J')) if code in e['c']]
        if not add:
            continue
        todo = [x for x, r in zip(add, items.classify(b, {'add': add})[1]) if r == 'add']
        if not todo:
            print('%-16s deja tout' % k); continue
        try:
            nb, log = savedit.apply(b, {'items': {'add': todo}})
            b = nb
            print('%-16s OK %d ajoutes' % (k, len(todo)))
        except Exception as e:
            print('%-16s REFUSE : %s' % (k, str(e) or type(e).__name__))
    if b == b0:
        raise SystemExit('aucun changement')
    money._load(b)
    dst.write_bytes(b)
    print('OK')


if __name__ == '__main__':
    main()
