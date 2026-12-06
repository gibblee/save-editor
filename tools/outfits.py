"""Contenu des tenues enregistrees (lecture seule).

Section 9653b39d PlayerAppearance -> PlayerSavedOutfits[] (un par perso, $key 0x072b3ff4 = Jason, 0xd058819f = Lucia
d'apres le contenu mr1/fr1) -> SavedOutfits[] (31 emplacements, $key = ID de la tenue). Chaque tenue :
$0xfb5bb20d = liste de {$0x65121749: vetement, $0x3eaddcd7: style de port}, les hash etant ecrits en texte "0x........".
Usage : python tools/outfits.py <fichier SARC>
"""
import json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'repo' / 'engine'))
sys.path.insert(0, str(Path(__file__).parent))
import money  # noqa: E402
import hashnames as H  # noqa: E402

PERSO = {'0x072b3ff4': 'Jason', '0xd058819f': 'Lucia'}
PARTS, GARMENT, STYLE = '$0xfb5bb20d', '$0x65121749', '$0x3eaddcd7'


def names():
    out = {}
    f = ROOT / 'hashdb' / 'garderobe_noms.tsv'
    if f.exists():
        for line in f.read_text(encoding='utf-8').splitlines()[1:]:
            c = line.split('\t')
            if c[2]:
                out[int(c[0])] = c[2].replace('garment_s01_', '')
    return out


def hx(v):
    v = v.get('$data') if isinstance(v, dict) else v
    return int(v, 16) if isinstance(v, str) else (v & 0xffffffff if isinstance(v, int) else 0)


def main():
    nm = names()
    ents, secs, *_ = money._load(Path(sys.argv[1]).read_bytes())
    pa = json.loads(secs[money._sec(ents, 0x9653b39d)])['$0x7a47cb05']['$0x9653b39d']
    pso = next(v for v in pa.values() if isinstance(v, list))   # PlayerSavedOutfits : seule liste du bloc
    for ch in pso:
        print('== %s (%s)' % (PERSO.get(ch.get('$key'), '?'), ch.get('$key')))
        saved = next(v for v in ch.values() if isinstance(v, list) and v and isinstance(v[0], dict) and PARTS in v[0])
        for i, o in enumerate(saved):
            tid = int(o['$key'], 16)
            label = (H.label(H.ITEMS, tid) or o['$key']).split(' [')[0]
            parts = [nm.get(hx(p.get(GARMENT)), '%08x' % hx(p.get(GARMENT))) for p in o.get(PARTS, [])]
            if parts:
                print('  %2d %-40s %s' % (i, label[:40], ', '.join(parts)))


if __name__ == '__main__':
    main()
