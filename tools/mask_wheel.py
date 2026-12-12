"""Masques speciaux sur la roue d'equipement (section e20d2759, 3 places « visage » par perso), sur COPIE.
Le jeu enleve le masque d'une tenue sauvegardee mise depuis la garde-robe ; celui de la roue se remet par-dessus
n'importe quelle tenue. Vu sur PS5 par Save Garage pour le masque chirurgical noir de Jason (reste apres sauvegarde et
rechargement) ; la cagoule 3 trous noire s'affiche aussi (13/12), le loup-garou b93f835c cache seulement les cheveux. Le jeu cree les 3 places d'un perso d'un bloc, a la fin de la liste (vu
entre le 02/12 et le 03/12 dans une save) : si elles manquent, l'outil ecrit le meme bloc (pas teste en jeu). Les places vides d'abord, puis les masques ordinaires (ils restent dans la garde-robe).
Usage : python tools/mask_wheel.py <src> <dst> [--jason 6fa0a94b,c0de3d00,b6f2da7a] [--lucia 796bab68,7f442986]
"""
import argparse, json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import jsav_edit as JE  # noqa: E402
import money  # noqa: E402
import wardrobe as W  # noqa: E402

SEC, FACE = 0xe20d2759, 0x04d4c7f4
INV = {'lucia': 3221225474, 'jason': 3221225475}
ROOT = ['$0x24d043f2', '$0xe20d2759', '$0x45a134ec', '$0x49c1a68a']
WHO, CAT, ITEM = '$0x3e226822', '$0x91e5dfe8', '$0x063fa3f2'
# chirurgical noir, cagoule 3 trous noire, tete du furry (Mascot) ; tete de mort, lapin rouge
DEFAULT = {'jason': '6fa0a94b,c0de3d00,b6f2da7a', 'lucia': '796bab68,7f442986'}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('src'); ap.add_argument('dst')
    for w in INV:
        ap.add_argument('--' + w, default=DEFAULT[w])
    a = ap.parse_args()
    ents, secs = JE.sections(a.src)
    sec = secs[money._sec(ents, SEC)]
    rows = json.loads(sec)
    for k in ROOT:
        rows = rows[k]
    edits, expect, new = [], {}, []
    for w, inv in INV.items():
        want = [int(x, 16) for x in getattr(a, w).split(',') if x]
        idx = [i for i, r in enumerate(rows) if r[WHO] == inv and r[CAT] & 0xffffffff == FACE]
        if not want:
            continue
        if len(want) > 3:
            raise SystemExit('3 masques au plus par perso')
        if not idx:
            new += [{WHO: inv, CAT: FACE, ITEM: (x - (1 << 32) if x >> 31 else x)} for x in (want + [0, 0, 0])[:3]]
            print('%s : 3 places creees, %s' % (w, ' '.join('%08x' % x for x in want[:3]))); continue
        have = {rows[i][ITEM] & 0xffffffff for i in idx}
        want = [x for x in want if x not in have]
        free = sorted((i for i in idx if rows[i][ITEM] & 0xffffffff not in {int(x, 16) for x in getattr(a, w).split(',')}),
                      key=lambda i: rows[i][ITEM] != 0)
        for i, x in zip(free, want):
            v = x - (1 << 32) if x >> 31 else x
            path = ROOT + [i, ITEM]
            print('%s place %d : %08x -> %08x' % (w, idx.index(i) + 1, rows[i][ITEM] & 0xffffffff, x))
            edits.append((SEC, path, str(v).encode())); expect[(SEC, tuple(path))] = v
    if new:                                   # la liste entiere est reecrite : lignes d'origine au caractere pres, puis les nouvelles
        for _, path, v in edits:
            rows[path[-2]][ITEM] = int(v)
        start, end = JE.locate(sec, ROOT)
        old = [sec[x:y] for x, y in W.elements(sec, start)]
        lit = [old[i] if json.loads(old[i]) == r else json.dumps(r, separators=(',', ':')).encode() for i, r in enumerate(rows)]
        rows = rows + new
        edits = [(SEC, ROOT, b'[' + b','.join(lit + [json.dumps(r, separators=(',', ':')).encode() for r in new]) + b']')]
        expect = {(SEC, tuple(ROOT)): rows}
    if not edits:
        raise SystemExit('aucun changement : ces masques y sont deja')
    JE.run(a.src, a.dst, edits, expect)


if __name__ == '__main__':
    main()
