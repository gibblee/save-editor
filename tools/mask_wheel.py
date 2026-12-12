"""Masques speciaux sur la roue d'equipement (section e20d2759, 3 places « visage » par perso), sur COPIE.
Le jeu enleve le masque d'une tenue sauvegardee mise depuis la garde-robe ; celui de la roue se remet par-dessus
n'importe quelle tenue. Vu sur PS5 par Save Garage pour le masque chirurgical noir de Jason (reste apres sauvegarde et
rechargement) ; les autres ne sont pas testes. Le jeu cree les 3 places quand le perso met son premier masque : sans
elles, l'outil refuse. Les places vides d'abord, puis les masques ordinaires (ils restent dans la garde-robe).
Usage : python tools/mask_wheel.py <src> <dst> [--jason 6fa0a94b,cbab7572,b6f2da7a] [--lucia 796bab68,7f442986]
"""
import argparse, json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import jsav_edit as JE  # noqa: E402
import money  # noqa: E402

SEC, FACE = 0xe20d2759, 0x04d4c7f4
INV = {'lucia': 3221225474, 'jason': 3221225475}
ROOT = ['$0x24d043f2', '$0xe20d2759', '$0x45a134ec', '$0x49c1a68a']
WHO, CAT, ITEM = '$0x3e226822', '$0x91e5dfe8', '$0x063fa3f2'
# chirurgical noir, tete de mort (braquage Sinfrontera), tete du furry (Mascot) ; tete de mort, lapin rouge
DEFAULT = {'jason': '6fa0a94b,cbab7572,b6f2da7a', 'lucia': '796bab68,7f442986'}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('src'); ap.add_argument('dst')
    for w in INV:
        ap.add_argument('--' + w, default=DEFAULT[w])
    a = ap.parse_args()
    ents, secs = JE.sections(a.src)
    rows = json.loads(secs[money._sec(ents, SEC)])
    for k in ROOT:
        rows = rows[k]
    edits, expect, absent = [], {}, []
    for w, inv in INV.items():
        want = [int(x, 16) for x in getattr(a, w).split(',') if x]
        idx = [i for i, r in enumerate(rows) if r[WHO] == inv and r[CAT] & 0xffffffff == FACE]
        if not want:
            continue
        if not idx:
            absent.append(w); continue
        have = {rows[i][ITEM] & 0xffffffff for i in idx}
        want = [x for x in want if x not in have]
        free = sorted((i for i in idx if rows[i][ITEM] & 0xffffffff not in {int(x, 16) for x in getattr(a, w).split(',')}),
                      key=lambda i: rows[i][ITEM] != 0)
        for i, x in zip(free, want):
            v = x - (1 << 32) if x >> 31 else x
            path = ROOT + [i, ITEM]
            print('%s place %d : %08x -> %08x' % (w, idx.index(i) + 1, rows[i][ITEM] & 0xffffffff, x))
            edits.append((SEC, path, str(v).encode())); expect[(SEC, tuple(path))] = v
    if absent:
        print('places absentes pour %s : mets-lui un masque une fois en jeu, sauvegarde, puis reimporte' % ', '.join(absent))
    if not edits:
        raise SystemExit('aucun changement : %s' % ('pas encore de place de masque sur la roue' if absent else 'ces masques y sont deja'))
    JE.run(a.src, a.dst, edits, expect)


if __name__ == '__main__':
    main()
