"""Toutes les armes legendaires (recompenses et armes d'ex-detenus) pour Lucia et Jason via le moteur Save Garage
(guns.py, « Legendary weapons »), sur COPIE. Une arme absente est ajoutee d'abord ; elle arrive dans le coffre de la
voiture. Plusieurs versions d'une meme arme : une seule est en service, les autres se choisissent au casier d'armes.
Vu sur PS5 par Save Garage pour 2 d'entre elles seulement (Little Friend W-10, Lyle's H&L .38).
Les armes PORTEES (roue) gardent leur version normale : passees en legendaire dans la save, elles sont devenues
invisibles en jeu (Type 9 et K17 de Jason, 13/12). La legendaire est la, a choisir au casier d'armes.
  --fix-carried   n'ajoute rien : remet la version normale (celle qui a ses pieces) sur les armes portees
Usage : python tools/sg_legendary.py <src> <dst> [--who lucia,jason] [--fix-carried]
"""
import argparse, os, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SG = HERE.parent / 'repo' / 'vendor' / 'save-garage' / 'engine'
sys.path = [p for p in sys.path if Path(p or '.').resolve() not in (HERE, HERE.parent / 'repo' / 'engine')]
sys.path.insert(0, str(SG))
ORIG = Path.cwd()
os.chdir(str(SG))
import featurelib as fl, guns, money, savedit  # noqa: E402  (ceux de Save Garage)
U = (1 << 64) - 1


def missing(b):
    return {c['key']: [x['id'] for x in c['legendary']] for c in guns.read(b)['characters']}


def column(lst, k):
    return guns._column(lst[k], k in guns.BOOL_COLUMNS)


def carried_kits(b):
    """{perso: [(arme, {guid du kit: (objet, en service, nb de pieces)})]} des armes portees (Locations non nul)."""
    out = {}
    _, invs = guns._inventories(fl.Save(b).text(money.SEC_INV))
    for who, _, nth in guns.CHARACTERS:
        inv = invs[nth]; main, wl = inv[guns.LISTS[0]], inv[guns.K_WEAPONS]
        on = {g & U: f for g, f in zip(column(main, guns.G), column(main, guns.F))}
        car = {g & U for g, loc in zip(column(wl, guns.G), column(wl, guns.LOCATIONS)) if loc}
        kids = {}
        for x in guns._view(inv, who)['rows']:
            kids.setdefault(x['parent_guid'] & U, []).append(x)
        out[who] = [(x['item'], {k['guid'] & U: (k['item'], on[k['guid'] & U], len(kids.get(k['guid'] & U, [])))
                                 for k in kids.get(x['guid'] & U, []) if k['list'] == 1})
                    for x in guns._view(inv, who)['rows'] if x['list'] == 3 and x['guid'] & U in car]
    return out


def set_flags(b, flips):
    """flips {perso: {guid: bool}} : drapeau « en service » de ces kits, rien d'autre ne change."""
    s = fl.Save(b); t = s.text(money.SEC_INV)
    _, old = guns._inventories(t)
    for who, _, nth in sorted(guns.CHARACTERS, key=lambda c: -c[2]):
        want = flips.get(who)
        if not want:
            continue
        a, e = guns._flag_span(t, nth)
        tok = t[a:e].split(b',')
        ids = [g & U for g in column(old[nth][guns.LISTS[0]], guns.G)]
        if len(tok) != len(ids) or any(x.strip() not in (b'true', b'false') for x in tok):
            raise SystemExit('liste des drapeaux illisible')
        for i, g in enumerate(ids):
            if g in want:
                tok[i] = b'true' if want[g] else b'false'
        t = t[:a] + b','.join(tok) + t[e:]
    _, new = guns._inventories(t)
    for n, (x, y) in enumerate(zip(old, new)):
        x, y = dict(x), dict(y)
        mx, my = dict(x[guns.LISTS[0]]), dict(y[guns.LISTS[0]])
        mx.pop(guns.F); my.pop(guns.F); x[guns.LISTS[0]] = mx; y[guns.LISTS[0]] = my
        if x != y:
            raise SystemExit('inventaire %d change ailleurs que les drapeaux' % n)
    s.set_text(money.SEC_INV, t)
    return s.build()


def keep_carried(before, after):
    """Remet en service, sur les armes portees, le kit qui l'etait avant l'ajout."""
    was, flips = {g: on for l in carried_kits(before).values() for _, ks in l for g, (_, on, _) in ks.items()}, {}
    for who, l in carried_kits(after).items():
        for _, ks in l:
            for g, (_, on, _) in ks.items():
                if on != was.get(g, False):
                    flips.setdefault(who, {})[g] = was.get(g, False)
    return set_flags(after, flips) if flips else after


def fix_carried(b):
    flips = {}
    for who, l in carried_kits(b).items():
        for gun, ks in l:
            cur = [g for g, (_, on, _) in ks.items() if on]
            best = max(ks, key=lambda g: ks[g][2], default=None)
            if len(cur) == 1 and ks[cur[0]][2] == 0 and ks[best][2] > 0:
                flips.setdefault(who, {}).update({cur[0]: False, best: True})
                print('%s : %s, version normale remise (%d pieces)' % (who, guns._label_hash(gun)[0], ks[best][2]))
    return set_flags(b, flips) if flips else b


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('src'); ap.add_argument('dst'); ap.add_argument('--who', default='lucia,jason')
    ap.add_argument('--fix-carried', action='store_true')
    a = ap.parse_args()
    src, dst = (ORIG / a.src).resolve(), (ORIG / a.dst).resolve()
    if dst.exists():
        raise SystemExit('destination existe deja')
    b = src.read_bytes()
    if a.fix_carried:
        nb = fix_carried(b)
        if nb == b:
            raise SystemExit('aucun changement : les armes portees sont deja normales')
        money._load(nb); dst.write_bytes(nb)
        return print('OK')
    want = {w: ids for w, ids in missing(b).items() if w in a.who.split(',') and ids}
    if not want:
        raise SystemExit('aucun changement : toutes les armes legendaires y sont deja')
    nb, log = savedit.apply(b, {'guns': {'legendary': want}})
    nb = keep_carried(b, nb)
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
