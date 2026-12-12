"""Tous les cosmetiques du jeu qu'un inventaire peut tenir, et les costumes / masques des autres persos dans les tenues
sauvegardees libres, sur COPIE, par le moteur Save Garage (charge seul, comme sg_apply.py).

Objets (--items) : chaque vetement et accessoire du catalogue Save Garage (objets jamais vus dans une save compris : le
  jeu peut les retirer au chargement), piercings, telephone. Les vetements caches (drapeau Unlock a 0) passent a 15.
  --story   aussi les objets d'histoire et les montres des planques : les avoir trop tot peut bloquer une mission
            (Save Garage, issue 129) ou le comptage d'une montre
  --stall   retire les vetements du stand du Mud Club, que Thrillbillies (chapitre 2) demande d'y acheter ; ceux
            portes ou dans une tenue sauvegardee restent
  --shops   aussi coiffures, maquillage, vernis, grillz, tatouages : ca bloque le coiffeur, le salon et le tatoueur
Tenues : les pieces des autres persos (mascotte, loup-garou, masques...) ne sont pas des objets, seule une tenue
  sauvegardee peut les porter.
  --looks jason:j-co-werewolf:880274e1,...   ce look dans cet emplacement (remplace ce qu'il contient)
  --fill lucia,jason                         looks costumes dans les emplacements VIDES seulement
  --dump    ecrit hashdb/sg_looks.json (liste des looks pour l'editeur), a refaire apres sg_vendor.py
Usage : python tools/all_cosmetics.py <src> <dst> [--items] [--story] [--shops] [--looks ...] [--fill ...]
"""
import argparse, json, os, re, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SG = HERE.parent / 'repo' / 'vendor' / 'save-garage' / 'engine'
sys.path = [p for p in sys.path if Path(p or '.').resolve() not in (HERE, HERE.parent / 'repo' / 'engine')]
sys.path.insert(0, str(SG))
ORIG = Path.cwd()
os.chdir(str(SG))
import items, itemcatalog, moddedlooks, money, outfits, savedit  # noqa: E402  (ceux de Save Garage)

CODES = (('lucia', 'L'), ('jason', 'J'))
PLAIN = ('piercing',) + items.PHONE_KINDS
SHOPS = ('nail_polish', 'toenail_polish', 'makeup', 'hair', 'grillz', 'tattoo')
LOOKS = {x['id']: x for x in moddedlooks.COSTUME_LOOKS + moddedlooks.LOOKS}


def add_items(b, label, want):
    """Ajoute les objets de want que le perso n'a pas ; une sorte refusee est dite et sautee. -> (bytes, refus)"""
    add = [{'owner': w, 'item': e['id']} for e in itemcatalog.ITEMS if want(e) for w, code in CODES if code in e['c']]
    todo = [x for x, r in zip(add, items.classify(b, {'add': add})[1]) if r == 'add'] if add else []
    if not todo:
        print('%-18s deja tout' % label)
        return b, 0
    try:
        nb, _ = savedit.apply(b, {'items': {'add': todo}})
    except Exception as e:
        print('%-18s REFUSE : %s' % (label, str(e) or type(e).__name__))
        return b, 1
    still = [x for x, r in zip(todo, items.classify(nb, {'add': todo})[1]) if r == 'add']
    if still:
        raise SystemExit('%s : %d objets absents apres ecriture' % (label, len(still)))
    print('%-18s OK %d ajoutes (Lucia %d, Jason %d)' % (label, len(todo), sum(x['owner'] == 'lucia' for x in todo),
                                                        sum(x['owner'] == 'jason' for x in todo)))
    return nb, 0


def slots_of(b, who):
    c = next(c for c in outfits.read(b)['characters'] if c['key'] == who)
    if c.get('problem'):
        raise SystemExit('tenues de %s illisibles : %s' % (who, c['problem']))
    return c


class StoryPiece(Exception):
    pass


def early_missing(b, who, look):
    """Pieces d'histoire de ce look que le perso n'a pas : l'editeur de tenues les mettrait dans la garde-robe, ce qui peut
    bloquer leur mission (bottes 572496a3 d'un costume de Lucia : Bird in the Hand, vu le 12/12)."""
    ids = [{'owner': who, 'item': k[0]} for k in moddedlooks.target(look)['kits']
           if {'story', 'watch'} & set((items.ITEMS.get(int(k[0], 16)) or {}).get('tg', ()))]
    return [x['item'] for x, st in zip(ids, items.classify(b, {'add': ids})[1]) if st == 'add'] if ids else []


def put_look(b, who, lid, slot):
    look = LOOKS.get(lid)
    if not look or look['who'] != who:
        raise SystemExit('look inconnu pour %s : %s' % (who, lid))
    old = next((s for s in slots_of(b, who)['outfitSlots'] if s['slot'] == slot), None)
    if old is None:
        raise SystemExit('emplacement inconnu : %s' % slot)
    if old['kits'] and old['label'] == moddedlooks.GENERIC:      # « Outfit N » rempli : tenue du joueur
        raise SystemExit('emplacement %s : tenue du joueur, pas touchee' % slot)
    if early_missing(b, who, look):
        raise StoryPiece('%s contient un objet d\'histoire pas encore obtenu : %s' % (look['title'], ', '.join(early_missing(b, who, look))))
    t = moddedlooks.target(look)
    nb, _ = savedit.apply(b, {'outfitEditor': {who: {'slots': {slot: t}}}})
    got = next(s for s in slots_of(nb, who)['outfitSlots'] if s['slot'] == slot)
    if [[k['id'], k['state']] for k in got['kits']] != [list(k) for k in t['kits']]:
        raise SystemExit('tenue %s : relue differente' % lid)
    print('%-18s OK %s, emplacement %d (%s)' % (look['title'], who, got['number'], slot))
    return nb


def fill(b, who):
    c = slots_of(b, who)
    used = [{k['id'] for k in s['kits']} for s in c['outfitSlots']]
    room = [s['slot'] for s in c['outfitSlots'] if s['listed'] and s['empty'] and not s['leftover']][:c['free']]
    todo = [x for x in moddedlooks.COSTUME_LOOKS if x['who'] == who and {k[0] for k in x['kits']} not in used]
    if not room:
        print('%-18s aucun emplacement libre' % who)
    refused = 0
    for look in todo:
        if not room:
            break
        try:
            b = put_look(b, who, look['id'], room[0])
            room.pop(0)
        except StoryPiece as e:
            print('%-18s SAUTE : %s' % (look['title'], e))
        except savedit.SaveError as e:
            print('%-18s REFUSE : %s' % (look['title'], e)); refused += 1
    return b, refused


def free_stall(b):
    import removeclothes
    offered = lambda x: [{'owner': w, 'item': i} for w, _ in CODES for i in (removeclothes.status(x)[w].get('shop') or {}).get('mudstall', [])]
    out = offered(b)
    if not out:
        print('%-18s rien a retirer' % 'stand Mud Club')
        return b
    nb, _ = savedit.apply(b, {'removeClothing': {'remove': out}})
    if offered(nb):
        raise SystemExit('stand : des vetements restent')
    print('%-18s OK %d retires' % ('stand Mud Club', len(out)))
    return nb


def dump():
    out = [{'id': x['id'], 'who': x['who'], 'title': x['title'], 'costume': x in moddedlooks.COSTUME_LOOKS,
            'items': [k[0] for k in moddedlooks.target(x)['kits']]} for x in LOOKS.values()]      # LOOKS de Save Garage reprend deja COSTUME_LOOKS
    (HERE.parent / 'hashdb' / 'sg_looks.json').write_text(json.dumps(out, indent=1), encoding='utf-8')
    print('%d looks' % len(out))
    # masques qui ne sont pas des objets (mask_wheel.py les met sur la roue d'equipement)
    import garmentnames
    fam, names = items.FAMILIES_PAGE, {'c0de3d00': 'Ski mask, 3 holes (black)', '6fa0a94b': 'Surgical mask (black)', 'b6f2da7a': 'Furry head (Mascot)',
                                       'cbab7572': 'Skull mask (Sinfrontera heist)', '796bab68': 'Skull mask (Sinfrontera heist)'}
    masks = {'lucia': [], 'jason': []}
    for h, v in fam['vars'].items():
        m = re.match(r'([LJ]):((?:masks|wrap|schelmet)[a-z]*_[a-z]+[0-9]_[0-9]+)', fam['keys'][v[0]])
        if not m or int(h, 16) in items.ITEMS:
            continue
        lab = garmentnames.label(h)
        lab = lab if isinstance(lab, str) else ' '.join(str(x) for x in (lab or ())[:1])
        col = ' (%s)' % v[1] if v[1] and v[1] not in (lab or '') else ''
        masks['lucia' if m[1] == 'L' else 'jason'].append({'hex': h, 'title': names.get(h) or (lab or m[2]) + col, 'model': m[2]})
    for w in masks:
        masks[w].sort(key=lambda x: (x['hex'] not in names, x['model'], x['title']))
    (HERE.parent / 'hashdb' / 'sg_masks.json').write_text(json.dumps(masks, indent=1), encoding='utf-8')
    print('masques : Lucia %d, Jason %d' % (len(masks['lucia']), len(masks['jason'])))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('src', nargs='?'); ap.add_argument('dst', nargs='?')
    for f in ('--items', '--story', '--shops', '--stall', '--dump'):
        ap.add_argument(f, action='store_true')
    ap.add_argument('--looks', default=''); ap.add_argument('--fill', default='')
    a = ap.parse_args()
    if a.dump:
        return dump()
    src, dst = (ORIG / a.src).resolve(), (ORIG / a.dst).resolve()
    if dst.exists():
        raise SystemExit('destination existe deja')
    b0 = b = src.read_bytes()
    bad = 0
    if a.items:
        early = lambda e: 'story' in e['tg'] or 'watch' in e['tg']
        cloth = lambda e: e['l'] == 4 and e['k'] not in SHOPS + PLAIN
        b, n = add_items(b, 'clothes', lambda e: cloth(e) and not early(e)); bad += n
        for k in PLAIN:
            b, n = add_items(b, k, lambda e: e['k'] == k); bad += n
        if a.story:
            b, n = add_items(b, 'story clothes', lambda e: cloth(e) and early(e)); bad += n
        if a.shops:
            for k in SHOPS:
                b, n = add_items(b, k, lambda e: e['k'] == k); bad += n
    for x in filter(None, a.looks.split(',')):
        try:
            b = put_look(b, *x.split(':'))
        except StoryPiece as e:
            raise SystemExit(str(e))
    for who in filter(None, a.fill.split(',')):
        b, n = fill(b, who); bad += n
    if a.stall:
        b = free_stall(b)
    if b == b0:
        raise SystemExit('aucun changement : rien a retirer' if a.stall else 'aucun changement : tout y est deja')
    money._load(b)
    dst.write_bytes(b)
    if a.items:                          # derniers objets caches (drapeau 0), hors de la liste de Save Garage
        tmp = dst.with_suffix('.unl')
        r = subprocess.run([sys.executable, str(HERE / 'unlock_copy.py'), str(dst), str(tmp), '--fill', '14'], cwd=str(HERE.parent), capture_output=True, text=True)
        if r.returncode == 0 and tmp.is_file():
            os.replace(tmp, dst); print('hidden             OK montres')
        else:
            tmp.unlink(missing_ok=True); print('hidden             rien de plus a montrer')
    print('OK' + (' (%d refus)' % bad if bad else ''))


if __name__ == '__main__':
    main()
