"""Fonctions de Save Garage (NotHGM, GPL v3, repo/vendor/save-garage) appliquees en « tout au max » sur une COPIE.

Le moteur Save Garage est charge seul (ses modules money/hashnames/... portent les memes noms que les notres) :
on retire tools/ et repo/engine du chemin avant de l'importer.

Parties (--parts, separees par des virgules) :
  ammo        munitions portees remplies au plein du jeu
  guns        toutes les armes proposees, pour Lucia et Jason (comme un achat)
  completion  tout le 100 % faisable (pas les parties experimentales) + cascades + decouvertes de la carte
  cheats      les 61 cheats debloques (sans le marqueur d'histoire)
  world       sante 250, armure pleine, carte revelee, jauge speciale, competences 99, gilet,
              niveaux force/cardio/focus au max, barres sante/endurance/melee/focus a 100
Chaque partie est appliquee a part : une partie refusee par la save est sautee (rapport), les autres passent.
Usage : python tools/sg_apply.py <src> <dst> --parts ammo,guns,completion,cheats,world
"""
import argparse, json, os, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SG = HERE.parent / 'repo' / 'vendor' / 'save-garage' / 'engine'
sys.path = [p for p in sys.path if Path(p or '.').resolve() not in (HERE, HERE.parent / 'repo' / 'engine')]
sys.path.insert(0, str(SG))
ORIG = Path.cwd()
os.chdir(str(SG))
import money, savedit  # noqa: E402  (ceux de Save Garage)

PARTS = ('ammo', 'guns', 'completion', 'cheats', 'world', 'clothing', 'consumables', 'awards', 'garages')   # 4 dernieres : Save Garage 1.42


def ammo_edits(b):
    rows = savedit.ammo(savedit.section(b, money.SEC_INV))
    return [{'inv': a['inv'], 'idx': a['idx'], 'value': a['value'], 'newValue': a['max']} for a in rows if a['value'] < a['max']]


def completion_edits(b):
    import activities2
    comp = {'compendium': {'groups': ['animals', 'weapons']}, 'discovery': {'categories': 'all'}, 'challenges': {'categories': 'all'},
            'gyms': {'gyms': 'all'}, 'activities': {'spots': 'all', 'character': 'lucia'}, 'robberies': {'lines': 'all', 'vaults': 'large'},
            'fencing': {'lines': 'all', 'character': 'lucia'}, 'hoops': {'hoops': 'all', 'scored': True, 'county_counters': 'update'},
            'vehicles': {'count': 'min'},
            'collectibles': {'categories': ['magazines', 'cards', 'watches'], 'card_items': 'skip', 'watch_items': 'skip'}}
    try:
        lines = [x for x in activities2.read(b)['lines'] if x['key'] != 'bret' and not x['done_line']]
        if lines:
            comp['activities2'] = {'lines': [x['key'] for x in lines],
                                   'level': {x['key']: ('full' if x['confidence'] == 'verified' else 'counter') for x in lines}, 'unverified_ok': False}
    except Exception as e:                                   # partie illisible : on la saute
        print('activities2 illisible : %r' % e)
    stats = []
    try:
        st_txt = savedit.section(b, money.SEC_STAT)
        open_ids = [g['id'] for g in savedit.stunts(st_txt)['groups'] if g['done'] < g['count']]
        if open_ids:
            stats = list(savedit.stunt_edits(st_txt, open_ids))
            comp['stuntDiscovery'] = open_ids
    except Exception as e:
        print('cascades illisibles : %r' % e)
    return comp, stats


WORLD = {'health': 250, 'armour': 'full', 'fog': 'known',
         'lucia': {'meter': 'full', 'skills': 99, 'vest': True}, 'jason': {'meter': 'full', 'skills': 99, 'vest': True},
         'levels': {c: {'muscle': m, 'cardio': 3, 'focus': 3} for c, m in (('lucia', 4), ('jason', 3))},   # 12/12 : Jason n'a que 4 niveaux de force (0 a 3), Save Garage 1.55
         'growth': {c: {'healthmax': 100, 'staminamax': 100, 'meleestaminamax': 100, 'specialabilitymax': 100} for c in ('lucia', 'jason')}}


def try_apply(b, edits, label, report):
    try:
        nb, log = savedit.apply(b, edits)
        report.append({'part': label, 'ok': True, 'changes': len(log)})
        return nb
    except Exception as e:
        report.append({'part': label, 'ok': False, 'error': str(e) or type(e).__name__})
        return b


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('src'); ap.add_argument('dst')
    ap.add_argument('--parts', default=','.join(PARTS))
    ap.add_argument('--lucia-muscle', type=int, choices=range(5), help='force de Lucia (0-4, compte depuis 0)')
    ap.add_argument('--world-only', default='', help='ne garder que ces cles de world (ex. levels)')
    ap.add_argument('--cheats-early', action='store_true', help='cheats utilisables avant la fin de l histoire (marqueur ca39875f)')
    a = ap.parse_args()
    parts = [p for p in a.parts.split(',') if p]
    if set(parts) - set(PARTS):
        raise SystemExit('parties inconnues : %s' % (set(parts) - set(PARTS)))
    dst = (ORIG / a.dst).resolve()
    if dst.exists():
        raise SystemExit('destination existe deja')
    b0 = b = (ORIG / a.src).resolve().read_bytes()
    report = []
    if 'world' in parts:                 # le monde d'abord (le gilet suppose une armure pas encore remplie)
        w = json.loads(json.dumps(WORLD))
        if a.lucia_muscle is not None:
            w['levels']['lucia']['muscle'] = a.lucia_muscle
        if a.world_only:
            w = {k: v for k, v in w.items() if k in a.world_only.split(',')}
        b2 = try_apply(b, {'world': w}, 'world', report)
        if b2 is b:                      # refus global : on reessaie morceau par morceau
            report.pop()
            for k in ('health', 'armour', 'fog', 'lucia', 'jason', 'levels', 'growth'):
                b = try_apply(b, {'world': {k: w[k]}}, 'world.' + k, report)
        else:
            b = b2
    if 'ammo' in parts:
        e = ammo_edits(b)
        if e:
            b = try_apply(b, {'ammo': e}, 'ammo', report)
        else:
            report.append({'part': 'ammo', 'ok': True, 'changes': 0})
    if 'guns' in parts:
        b = try_apply(b, {'guns': {'lucia': 'all', 'jason': 'all'}}, 'guns', report)
    if 'completion' in parts:
        comp, stats = completion_edits(b)
        b2 = try_apply(b, {'completion': comp, 'stats': stats}, 'completion', report)
        if b2 is b:
            report.pop()
            for k, v in comp.items():
                if k == 'stuntDiscovery':
                    continue
                b = try_apply(b, {'completion': {k: v}}, 'completion.' + k, report)
            if stats:
                b = try_apply(b, {'completion': {'stuntDiscovery': comp['stuntDiscovery']}, 'stats': stats}, 'completion.stunts', report)
        else:
            b = b2
    if 'cheats' in parts:
        b = try_apply(b, {'completion': {'cheats': {'cheats': 'all', 'story_flag': bool(a.cheats_early)}}}, 'cheats', report)
    if 'garages' in parts:               # donne les garages au profil du jeu (pas les experimentaux, ni les editions)
        import garage
        try:
            props = garage.read(b)['properties']
            give = [x['id'] for x in props if x.get('kind') == 'garage' and not x.get('owned') and not x.get('experimental')
                    and x.get('layout') == 'game' and not x.get('sold')]
        except Exception as e:
            give = []; report.append({'part': 'garages', 'ok': False, 'error': 'lecture : %r' % e})
        if give:
            b = try_apply(b, {'garage': {'add': [], 'properties': {'give': give, 'ledger': True}}}, 'garages (%d)' % len(give), report)
    if 'clothing' in parts:
        import items
        # 12/12 : sans les objets d'histoire ni les montres des planques, qui peuvent bloquer une mission (all_cosmetics.py --story)
        b = try_apply(b, {'items': items.clothing_choice(story=False, watches=False)}, 'clothing', report)
    if 'consumables' in parts:
        b = try_apply(b, {'consumables': {'lucia': 'all', 'jason': 'all'}}, 'consumables', report)
    if 'awards' in parts:
        b = try_apply(b, {'completion': {'awards': {'awards': 'all'}}}, 'awards', report)
    for r in report:
        print('%-22s %s' % (r['part'], ('OK (%d changements)' % r['changes']) if r['ok'] else 'REFUSE : ' + r['error']))
    if b == b0:
        raise SystemExit('aucun changement')
    money._load(b)                       # structure JSAV relue
    dst.write_bytes(b)
    print('OK : %d/%d parties appliquees' % (sum(1 for r in report if r['ok']), len(report)))


if __name__ == '__main__':
    main()
