"""Date, heure et saison du jeu dans une COPIE de save JSAV dechiffree (03/12, pas teste en jeu).

Releve sur 64 saves :
  - section 765fb4e3, enregistrement $0x7a47cb05/$0x765fb4e3 : heure c8893d05, minute fb8c5018, seconde ae65d6cb,
    jour dbcb068b, mois bb64a995 (0 = janvier), annee 9ebbbabf ; saison d0186cd3 (hash joaat 'autumn' ou 'winter',
    seules valeurs vues ; elle ne suit pas le mois).
  - la meme date est recopiee a la fin de la section 5399d3f4 ($0x7a47cb05/$0x5399d3f4) : toujours egale dans les 64 saves,
    donc les deux copies sont changees ensemble.
Ecriture et verification par jsav_edit.run (seules les valeurs demandees changent, argent inchange, relecture).

  time_set.py <src> <dst> [--hour H] [--minute M] [--second S] [--day D] [--month 1-12] [--year Y] [--season autumn|winter]
  time_set.py show <fichier>
"""
import argparse, calendar, json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import jsav_edit as JE  # noqa: E402
from jsav_edit import money  # noqa: E402
from name_garments import joaat  # noqa: E402

SEC_TIME, SEC_WORLD = 0x765fb4e3, 0x5399d3f4
BASE = {SEC_TIME: ['$0x7a47cb05', '$0x765fb4e3'], SEC_WORLD: ['$0x7a47cb05', '$0x5399d3f4']}
KEYS = {'hour': '$0xc8893d05', 'minute': '$0xfb8c5018', 'second': '$0xae65d6cb',
        'day': '$0xdbcb068b', 'month': '$0xbb64a995', 'year': '$0x9ebbbabf'}
SEASON_KEY = '$0xd0186cd3'
SEASONS = {'autumn': joaat('autumn'), 'winter': joaat('winter')}     # seules valeurs vues dans les saves


def read(f):
    ents, secs = JE.sections(f)
    t = json.loads(secs[money._sec(ents, SEC_TIME)])['$0x7a47cb05']['$0x765fb4e3']
    w = json.loads(secs[money._sec(ents, SEC_WORLD)])['$0x7a47cb05']['$0x5399d3f4']
    out = {k: t[v] for k, v in KEYS.items()}
    out['month'] += 1
    s = t.get(SEASON_KEY)
    out['season'] = next((n for n, h in SEASONS.items() if s is not None and h == (s & 0xffffffff)), None)
    out['seasonRaw'] = s
    out['copiesEqual'] = all(w.get(v) == t[v] for v in KEYS.values())
    return out


def main():
    if len(sys.argv) == 3 and sys.argv[1] == 'show':
        print(json.dumps(read(sys.argv[2]), indent=1))
        return
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('src'); ap.add_argument('dst')
    for k in KEYS:
        ap.add_argument('--' + k, type=int)
    ap.add_argument('--season', choices=sorted(SEASONS))
    a = ap.parse_args()
    cur = read(a.src)
    if not cur['copiesEqual']:
        raise SystemExit('ECHEC : les deux copies de la date different deja, rien change')
    new = {k: getattr(a, k) if getattr(a, k) is not None else cur[k] for k in KEYS}
    lim = {'hour': (0, 23), 'minute': (0, 59), 'second': (0, 59), 'month': (1, 12), 'year': (1970, 2100)}
    for k, (lo, hi) in lim.items():
        if not lo <= new[k] <= hi:
            raise SystemExit('ECHEC : %s doit etre entre %d et %d' % (k, lo, hi))
    if not 1 <= new['day'] <= calendar.monthrange(new['year'], new['month'])[1]:
        raise SystemExit('ECHEC : jour %d invalide pour %02d/%d' % (new['day'], new['month'], new['year']))
    edits, expect = [], {}
    for k, key in KEYS.items():
        v = new[k] - 1 if k == 'month' else new[k]
        if new[k] == cur[k]:
            continue
        for sec in (SEC_TIME, SEC_WORLD):
            path = BASE[sec] + [key]
            edits.append((sec, path, str(v).encode()))
            expect[(sec, tuple(path))] = v
    if a.season and a.season != cur['season']:
        v = SEASONS[a.season]
        raw = cur['seasonRaw']
        lit = v - (1 << 32) if raw is not None and raw < 0 and v >= 1 << 31 else v   # meme convention de signe que la valeur lue
        path = BASE[SEC_TIME] + [SEASON_KEY]
        edits.append((SEC_TIME, path, str(lit).encode()))
        expect[(SEC_TIME, tuple(path))] = lit
    if not edits:
        raise SystemExit('ECHEC : aucune valeur differente')
    print('date %02d/%02d/%d %02d:%02d:%02d -> %02d/%02d/%d %02d:%02d:%02d%s' % (
        cur['day'], cur['month'], cur['year'], cur['hour'], cur['minute'], cur['second'],
        new['day'], new['month'], new['year'], new['hour'], new['minute'], new['second'],
        ', saison %s -> %s' % (cur['season'], a.season) if a.season and a.season != cur['season'] else ''))
    JE.run(a.src, a.dst, edits, expect)


if __name__ == '__main__':
    main()
