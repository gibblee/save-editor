"""Ecrit une tenue libre (piece:etat,...) dans un emplacement VIDE de tenue sauvegardee, par l'editeur de tenues de Save
Garage (ses controles s'appliquent ; pieces de costume permises, allowUnwritten), sur COPIE.
Usage : python tools/sg_outfit.py <src> <dst> --who jason --slot 6d89bedc --kits 8c8642bf:44e21c90,a5897208:44e21c90
"""
import argparse, os, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SG = HERE.parent / 'repo' / 'vendor' / 'save-garage' / 'engine'
sys.path = [p for p in sys.path if Path(p or '.').resolve() not in (HERE, HERE.parent / 'repo' / 'engine')]
sys.path.insert(0, str(SG))
ORIG = Path.cwd()
os.chdir(str(SG))
import items, garmentnames, money, outfits, savedit  # noqa: E402  (ceux de Save Garage)


def slot(b, who, key):
    c = next(c for c in outfits.read(b)['characters'] if c['key'] == who)
    return next((s for s in c['outfitSlots'] if s['slot'] == key), None)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('src'); ap.add_argument('dst'); ap.add_argument('--who', required=True, choices=('jason', 'lucia'))
    ap.add_argument('--slot', required=True); ap.add_argument('--kits', required=True)
    ap.add_argument('--story', action='store_true', help='accepter un objet d\'histoire pas encore obtenu (demande explicite)')
    ap.add_argument('--seen', action='store_true', help='etats et nom lus tels quels dans une save ecrite par le jeu')
    ap.add_argument('--label', default='cbe62f7c', help='nom affiche par le jeu (cbe62f7c = Outfit N, e9816d77 = The Cartel Heist)')
    a = ap.parse_args()
    src, dst = (ORIG / a.src).resolve(), (ORIG / a.dst).resolve()
    if dst.exists():
        raise SystemExit('destination existe deja')
    b = src.read_bytes()
    s = slot(b, a.who, a.slot)
    if s is None or not s['listed']:
        raise SystemExit('emplacement inconnu ou jamais affiche par le jeu')
    if not s['empty']:
        raise SystemExit('emplacement %s deja rempli, pas touche' % a.slot)
    kits = [k.split(':') for k in a.kits.split(',')]
    ids = [{'owner': a.who, 'item': k[0]} for k in kits if {'story', 'watch'} & set((items.ITEMS.get(int(k[0], 16)) or {}).get('tg', ()))]
    bad = [x['item'] for x, r in zip(ids, items.classify(b, {'add': ids})[1]) if r == 'add'] if ids else []
    if bad and not a.story:
        raise SystemExit('objet d\'histoire pas encore obtenu : %s' % ', '.join(bad))
    nb, _ = savedit.apply(b, {'outfitEditor': {a.who: {'slots': {a.slot: {'kits': kits, 'label': a.label, 'flag': 0, 'allowUnwritten': True}}, 'acknowledgeUnverified': a.seen}}})
    if [[k['id'], k['state']] for k in slot(nb, a.who, a.slot)['kits']] != kits:
        raise SystemExit('tenue relue differente')
    money._load(nb)
    dst.write_bytes(nb)
    print('OK %s %s : %s' % (a.who, a.slot, ' ; '.join(str(garmentnames.label(k[0])) for k in kits)))


if __name__ == '__main__':
    main()
