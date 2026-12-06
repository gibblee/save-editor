"""Change l'etat d'un objet dans les blocs Unlock (6df5d2cf / 7f587594) sur une COPIE, avec verification.

Chaque bloc = UnlockItemHashArray ($0xc17a88eb, joaat des noms) + UnlockItemPackedDataArray ($0xd681b464, drapeaux).
Valeur 14 = objet acquis (248 des 255 vetements possedes) ; 0 = connu mais verrouille (ex. combi hazmat, masque chirurgical).
Experimental : rien ne prouve encore que 14 suffise a debloquer un objet de mission.
Usage : python tools/unlock_flag.py <src> <dst> --name garment_s01_maskssurgical_mr1_000_001[,autre...] [--value 14]
"""
import argparse, json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import jsav_edit as JE  # noqa: E402
import money  # noqa: E402
from name_garments import joaat  # noqa: E402

BLOCKS = (0x6df5d2cf, 0x7f587594)
HASHES, PACKED = '$0xc17a88eb', '$0xd681b464'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('src'); ap.add_argument('dst')
    ap.add_argument('--name', required=True)
    ap.add_argument('--value', type=int, default=14)
    a = ap.parse_args()
    if not 0 <= a.value <= 255:
        raise SystemExit('valeur 0 a 255')
    ents, secs = JE.sections(a.src)
    edits, expect, found = [], {}, []
    for n in [x.strip() for x in a.name.split(',') if x.strip()]:
        h = joaat(n) if not n.startswith('0x') else int(n, 16)
        hit = False
        for b in BLOCKS:
            j = json.loads(secs[money._sec(ents, b)])['$0x7a47cb05']['$0x%08x' % b]
            hs = [x & 0xffffffff for x in j[HASHES]['$data']]
            if h in hs:
                i = hs.index(h)
                path = ['$0x7a47cb05', '$0x%08x' % b, PACKED, i]
                edits.append((b, path, str(a.value).encode()))
                expect[(b, tuple(path))] = a.value
                found.append('%s : bloc %08x index %d, %d -> %d' % (n, b, i, j[PACKED]['$data'][i], a.value))
                hit = True
        if not hit:
            found.append('%s : ABSENT des blocs Unlock' % n)
    print('\n'.join(found))
    if not edits:
        raise SystemExit('ECHEC : rien a changer')
    JE.run(a.src, a.dst, edits, expect)


if __name__ == '__main__':
    main()
