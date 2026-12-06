"""Noms des hash de la save, d'apres la base communautaire NotHGM/gta6-hash-database (MIT), dossier hashdb/.

Usage :
  python tools/hashnames.py report            couverture de tes garde-robes, sections et cles
  python tools/hashnames.py find <texte>      cherche un nom ou un libelle dans items/slots
Lecture seule. Les noms "likely"/"inferred" sont deduits par la communaute, pas garantis.
"""
import csv, json, re, sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).parent))
import wardrobe as W  # noqa: E402
import money  # noqa: E402  (importe par wardrobe)

DB = ROOT / 'hashdb'


def table(name):
    with open(DB / (name + '.tsv'), encoding='utf-8', newline='') as f:
        return {r['hash'].lower(): r for r in csv.DictReader(f, delimiter='\t') if r.get('hash')}


ITEMS, SLOTS, KEYS, SECTIONS = table('items'), table('slots'), table('json_keys'), table('sections')


def hx(v):
    return '%08x' % (int(v) & 0xffffffff)


def label(tab, v):
    r = tab.get(hx(v))
    if not r or not (r.get('name') or r.get('game_label')):
        return None
    return '%s%s [%s]' % (r['name'], (' "%s"' % r['game_label']) if r.get('game_label') else '', r['confidence'])


def keys_in(obj, out):
    if isinstance(obj, dict):
        for k, v in obj.items():
            m = re.fullmatch(r'\$0x([0-9a-f]{8})', k)
            if m:
                out[m.group(1)] += 1
            keys_in(v, out)
    elif isinstance(obj, list):
        for v in obj:
            keys_in(v, out)


def report():
    cat = W.catalog(ROOT / 'travail')
    named = {i: label(ITEMS, i) for i in cat}
    print('Vetements distincts dans tes saves : %d ; nommes dans la base : %d' % (len(cat), sum(1 for v in named.values() if v)))
    print('Veste olive 349374298 :', label(ITEMS, 349374298) or 'absente de la base')
    slots = Counter(cat[i].get(W.SLOT) for i in cat)
    print('\nSlots de garde-robe (nb de vetements) :')
    for s, n in slots.most_common():
        print('  %5d  %s  %s' % (n, hx(s), label(SLOTS, s) or '?'))
    print('\nVetements nommes (echantillon) :')
    for i, v in sorted(((i, v) for i, v in named.items() if v), key=lambda x: x[1])[:40]:
        print('  %s  %s' % (hx(i), v))
    # sections et cles de la save la plus recente
    f = ROOT / 'travail' / 'apres' / 'dec' / 'sdimg_SAVEDATASARC0014' / 'SARC0014'
    ents, secs, *_ = money._load(f.read_bytes())
    print('\nSections de %s :' % f.name)
    for e in ents:
        print('  %08x  %s' % (e[0], label(SECTIONS, e[0]) or '?'))
    cnt = Counter()
    for s in secs:
        try:
            keys_in(json.loads(s), cnt)
        except ValueError:
            pass
    print('\nCles JSON distinctes : %d ; nommees : %d' % (len(cnt), sum(1 for k in cnt if k in KEYS)))


def find(text):
    t = text.lower()
    for name, tab in (('items', ITEMS), ('slots', SLOTS), ('json_keys', KEYS), ('sections', SECTIONS)):
        for h, r in tab.items():
            if t in (r.get('name', '') + ' ' + r.get('game_label', '') + ' ' + r.get('evidence', '')).lower():
                print('%-9s %s  %s "%s" [%s]' % (name, h, r['name'], r.get('game_label', ''), r['confidence']))


if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == 'find':
        find(' '.join(sys.argv[2:]))
    else:
        report()
