"""09/12 : « pire save » : tout au minimum pour Lucia et Jason, sur COPIE, via le moteur Save Garage.
Chaque etape est appliquee a part : une etape refusee est sautee (rapport), les autres passent.
  1. profil criminel a -100 (le plus extreme vu dans le jeu ; une partie neuve demarre Lucia a -25)
  2. competences a 1 et jauge speciale a 0 (Save Garage ne fait que monter : ecrit ici directement, meme champ)
  3. niveaux force / cardio / focus a 0
  4. capacites sante / endurance / endurance melee / focus a 0
  5. sante actuelle a 1
  6. argent : liquide, compte BuckMe et epargne negatifs (--cash, --bank) ; un montant a 0 n'existe pas dans la save
  7. munitions a 1 (le moteur refuse 0 : le jeu retire la ligne)
  8. tous les vehicules retires (--keep-cars pour les garder)
Pas fait (le moteur ne sait pas) : retirer les armes, baisser les consommables, retirer les vetements.
Rien de tout ca n'est teste en jeu. Usage : python tools/worst_save.py <src> <dst> [--cash -20000] [--bank -1000000] [--keep-cars]
"""
import argparse, json, os, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SG = HERE.parent / 'repo' / 'vendor' / 'save-garage' / 'engine'
sys.path = [p for p in sys.path if Path(p or '.').resolve() not in (HERE, HERE.parent / 'repo' / 'engine')]
sys.path.insert(0, str(SG))
ORIG = Path.cwd()
os.chdir(str(SG))
import money, savedit, player, garage, featurelib as fl  # noqa: E402  (ceux de Save Garage)
import importlib.util  # noqa: E402
_spec = importlib.util.spec_from_file_location('ourmoney', HERE.parent / 'repo' / 'engine' / 'money.py')
ourmoney = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(ourmoney)   # notre money.py : accepte le negatif

WHO = ('lucia', 'jason')


def lower_attributes(b, skills=1, meter=0):
    """Competences (slots 9, 10, 13, 14, 15, 19, 20, 35) et jauge speciale (slot 24) baissees : meme ecriture que
    player.apply (fl.typed_set, ancien jeton verifie), sans la regle « monter seulement »."""
    s = fl.Save(b)
    t = s.text(player.CHAR)
    log = []
    for who, name in player.CHARACTERS:
        obj, toks = player._attributes(t, player._sets(t, player._root(t))[who])
        want = {i: skills for i in player.SKILL_SLOTS}
        want[player.METER_SLOT] = meter
        for i, v in sorted(want.items()):
            if int(toks[i]) != v:
                t = fl.typed_set(t, obj, i, toks[i], b'%d' % v)
                obj, toks = player._attributes(t, player._sets(t, player._root(t))[who])
        log.append({'what': 'world', 'label': 'Skills %d, special meter %d (%s)' % (skills, meter, name)})
    if t != s.text(player.CHAR):
        s.set_text(player.CHAR, t)
    return s.build(), log


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('src'); ap.add_argument('dst')
    ap.add_argument('--cash', type=int, default=-20000, help='liquide de chaque perso (negatif permis)')
    ap.add_argument('--bank', type=int, default=-1000000, help='compte BuckMe et epargne (negatif permis)')
    ap.add_argument('--keep-cars', action='store_true')
    a = ap.parse_args()
    src, dst = (ORIG / a.src).resolve(), (ORIG / a.dst).resolve()
    if dst.exists():
        raise SystemExit('destination existe deja')
    b = src.read_bytes()
    report = []

    def step(name, fn):
        nonlocal b
        try:
            nb, log = fn(b)
            money._load(nb)                    # la save se relit
            b = nb
            report.append({'step': name, 'ok': True, 'changes': len(log)})
        except Exception as e:                 # refus du moteur : etape sautee
            report.append({'step': name, 'ok': False, 'why': repr(e)[:160]})

    step('criminal profile -100', lambda x: savedit.apply(x, {'world': {w: {'profile': -100.0} for w in WHO}}))
    step('skills 1, special meter 0', lower_attributes)
    step('levels 0', lambda x: savedit.apply(x, {'world': {'levels': {w: {'muscle': 0, 'cardio': 0, 'focus': 0} for w in WHO}}}))
    step('capacities 0', lambda x: savedit.apply(x, {'world': {'growth': {w: {'healthmax': 0, 'staminamax': 0, 'meleestaminamax': 0,
                                                                             'specialabilitymax': 0} for w in WHO}}}))
    step('health 1', lambda x: savedit.apply(x, {'world': {'health': 1}}))

    def money_step(x):
        items = ourmoney.scan(x)['items']
        ch = [{'inv': i['inv'], 'idx': i['idx'], 'value': i['value'], 'newValue': a.cash if i['kind'] == 'cash' else a.bank}
              for i in items if i['kind'] in ('cash', 'bank', 'savings')]
        if not ch:
            raise ValueError('no money row in this save (amounts at 0 are not stored)')
        return ourmoney.patch(x, ch)
    step('money cash %d, bank %d' % (a.cash, a.bank), money_step)

    def ammo_step(x):
        ents, secs, *_ = money._load(x)
        rows = savedit.ammo(secs[money._sec(ents, money.SEC_INV)])
        ch = [{'inv': r['inv'], 'idx': r['idx'], 'value': r['value'], 'newValue': 1} for r in rows if r['value'] > 1]
        return savedit.apply(x, {'ammo': ch}) if ch else (x, [])
    step('ammo 1', ammo_step)

    if not a.keep_cars:
        def cars_step(x):
            v = garage.read(x).get('vehicles', [])
            keys = [c['key'] for c in v if c.get('key')] + [c['spot'] for c in v if not c.get('key') and ':' in str(c.get('spot') or '')]
            log = []
            for k in keys:                     # un par un : le vehicule actif (suivi par le jeu) est refuse, les autres partent
                try:
                    x, l = savedit.apply(x, {'garage': {'remove': [k]}})
                    log += l
                except Exception as e:
                    report.append({'step': 'keep vehicle ' + str(k), 'ok': False, 'why': repr(e)[:80]})
            return x, log
        step('remove all vehicles', cars_step)

    if b == src.read_bytes():
        raise SystemExit('aucun changement')
    dst.write_bytes(b)
    print(json.dumps(report, ensure_ascii=False))
    print('OK')


if __name__ == '__main__':
    main()
