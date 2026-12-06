"""Copie une tenue du pack XenoKing (travail/xeno_data/modded_outfits.json, confirme sur PS5 par eux) dans un
emplacement « Tenue N » du joueur, sur COPIE.

Ecrit dans la tenue cible : $0xfb5bb20d (pieces et etats exacts du pack), $0x890aca98 (kits), $0xce95106e (etiquette
de nom : le jeu affiche le nom qui lui correspond, ex. 0xe4cdbfa1 = « Nudist 2 ») et $0xd690d968.
Les pieces ne sont PAS ajoutees a la garde-robe (comme Xeno). Tenues normales protegees : la cible doit etre un
emplacement « Tenue N » (nom 0xcbe62f7c), un emplacement vide, ou une tenue deja ecrite depuis le pack.

Usage :
  python tools/xeno_outfit.py --list
  python tools/xeno_outfit.py <src> <dst> --char jason --pack 0x473dc3de --target 0x880274e1
         (--pack = etiquette de nom ou cle d'emplacement du pack)
"""
import argparse, json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import jsav_edit as JE  # noqa: E402
import money  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
PACK = ROOT / 'travail' / 'xeno_data' / 'modded_outfits.json'
NAMES = {'0x473dc3de': 'Football', '0xbae85d3d': 'Officer XXX', '0x214a3550': 'Diver', '0x819df5f2': 'Diver', '0xd54c587f': 'SWAT',
         '0x7ef06adb': 'Colossus', '0xa1c4c511': 'Everyday Casual', '0x59d2b6b9': 'Leonida Woman', '0xbc77fc9b': 'Fishing Gear',
         '0xe4cdbfa1': 'Nudist 2', '0x4ea07f02': 'Nudist (probable)', '0x3cb9fd4b': 'Mascot', '0x0ce5d246': 'Soldier'}
PLACEHOLDER = 0xcbe62f7c
SAVED_SLOTS = ['0x563e915a', '0x6d89bedc', '0x880274e1', '0x9c0b9d3b', '0x9dc7a0b3', '0xa1205245', '0xb8a05664', '0xca6379ea', '0xe251a9c6',
               '0xfd375f91', '0xfefd631d']   # les 11 emplacements de tenues sauvegardees (les autres = looks du jeu)
KITS, NAME, NUM = '$0x890aca98', '$0xce95106e', '$0xd690d968'


def pack():
    return json.loads(PACK.read_text(encoding='utf-8'))


def pack_outfits(char):
    return pack()['characters'][char]['outfits']


def label(o, i):
    return NAMES.get(o['name_label'].lower()) or (o.get('note') or 'Saved outfit %d' % (i + 1))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('src', nargs='?'); ap.add_argument('dst', nargs='?')
    ap.add_argument('--list', action='store_true'); ap.add_argument('--char', choices=['jason', 'lucia'])
    ap.add_argument('--pack'); ap.add_argument('--target')
    ap.add_argument('--kits', help='tenue libre « 0xPIECE:0xETAT,... » (ex. bibliotheque Neon Tide outfit_presets.rs), au lieu de --pack')
    ap.add_argument('--only', help='garder une seule piece du pack (hash), ex. le masque de la mascotte')
    a = ap.parse_args()
    if a.list:
        for c in ('jason', 'lucia'):
            for i, o in enumerate(pack_outfits(c)):
                print('%-6s %s %s  %-22s %d pieces%s' % (c, o['slot'], o['name_label'], label(o, i), len(o['items']), ' (nu)' if o['naked'] else ''))
        return
    if not (a.src and a.dst and a.char and (a.pack or a.kits) and a.target):
        raise SystemExit('il faut src, dst, --char, --pack (ou --kits) et --target')
    if Path(a.dst).exists():
        raise SystemExit('destination existe deja')
    P = pack_outfits(a.char)
    if a.kits:   # tenue libre : pieces + etats donnes, pas de kits, nom et numero de la cible gardes
        src = {'name_label': None, 'kits': [], 'items': [{JE.OUTFIT_GARMENT: {'$data': '0x%08x' % int(i, 16)}, '$0x3eaddcd7': {'$data': '0x%08x' % int(st, 16)}}
                                                      for i, st in (x.split(':') for x in a.kits.split(','))]}
    else:
        m = [o for o in P if o['name_label'].lower() == a.pack.lower()] or [o for o in P if o['slot'].lower() == a.pack.lower()]
        if len(m) != 1:
            raise SystemExit('tenue du pack introuvable ou ambigue : %s' % a.pack)
        src = m[0]
    owner = 'char' + a.char
    ents, secs = JE.sections(a.src)
    root = json.loads(secs[money._sec(ents, JE.SEC_APP)])['$0x7a47cb05']['$0x9653b39d']
    lkey = next(k for k, v in root.items() if isinstance(v, list))
    ci = next(i for i, c in enumerate(root[lkey]) if c.get('$key') == JE.PERSO_KEY[owner])
    ch = root[lkey][ci]
    skey = next(k for k, v in ch.items() if isinstance(v, list) and v and isinstance(v[0], dict) and JE.OUTFIT_PARTS in v[0])
    oi = next((i for i, o in enumerate(ch[skey]) if o['$key'].lower() == a.target.lower()), None)
    if oi is None:
        raise SystemExit('emplacement cible introuvable')
    o = ch[skey][oi]
    if a.target.lower() == '0x3db5f65a':
        raise SystemExit('emplacement corps de base : interdit')
    cur = int(o[NAME]['$data'], 16)
    known = {int(x['name_label'], 16) for c in ('jason', 'lucia') for x in pack_outfits(c)}
    if a.target.lower() not in SAVED_SLOTS:
        raise SystemExit('REFUS : %s : pas un emplacement de tenue sauvegardee' % a.target)
    # 02/12 : une « Tenue N » (nom 0xcbe62f7c) AVEC des pieces est une vraie tenue du joueur (nom par defaut du jeu) :
    # on n'ecrit que dans un emplacement vide, ou par-dessus une tenue deja posee depuis le pack.
    if o.get(JE.OUTFIT_PARTS) and cur not in known:
        raise SystemExit('REFUS : la cible %s contient une tenue du joueur (nom %08x, %d pieces). Choisis un emplacement vide.'
                         % (a.target, cur, len(o[JE.OUTFIT_PARTS])))
    if not (cur in (PLACEHOLDER, 0) or cur in known):
        raise SystemExit('REFUS : la cible %s est une tenue normale (nom %08x). Choisis un emplacement vide.' % (a.target, cur))
    if set(o) != {'$key', JE.OUTFIT_PARTS, KITS, NAME, NUM}:
        raise SystemExit('format de tenue inattendu : %s' % sorted(o))
    base = ['$0x7a47cb05', '$0x9653b39d', lkey, ci, skey, oi]
    items, kits = src['items'], src['kits']
    if a.only:
        items = [x for x in items if int(x[JE.OUTFIT_GARMENT]['$data'], 16) == int(a.only, 16)]
        if len(items) != 1:
            raise SystemExit('piece %s absente du pack' % a.only)
    if src['name_label'] is None:
        src['name_label'], src['d690d968'] = o[NAME]['$data'], o[NUM]
    nid = '0x%08x' % int(src['name_label'], 16)
    edits = [(JE.SEC_APP, base + [JE.OUTFIT_PARTS], json.dumps(items, separators=(',', ':')).encode()),
             (JE.SEC_APP, base + [KITS], json.dumps(kits, separators=(',', ':')).encode()),
             (JE.SEC_APP, base + [NAME, '$data'], json.dumps(nid).encode()),
             (JE.SEC_APP, base + [NUM], str(int(src['d690d968'])).encode())]
    expect = {(JE.SEC_APP, tuple(base + [JE.OUTFIT_PARTS])): items, (JE.SEC_APP, tuple(base + [KITS])): kits,
              (JE.SEC_APP, tuple(base + [NAME, '$data'])): nid, (JE.SEC_APP, tuple(base + [NUM])): int(src['d690d968'])}
    print('%s %s <- %s, %d pieces' % (a.char, a.target, 'kits libres' if a.kits else 'pack %s (%s)' % (src['name_label'], label(src, P.index(src))), len(items)))
    JE.run(a.src, a.dst, edits, expect)


if __name__ == '__main__':
    main()
