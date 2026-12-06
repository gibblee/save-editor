"""Remet les pieces des tenues enregistrees telles qu'elles sont dans une autre save (sauvegarde), sur une COPIE avec verification.

Pour chaque tenue de la save source qui existe aussi (meme $key, meme perso) dans la sauvegarde avec des pieces
differentes, la liste de pieces est remplacee octet pour octet par celle de la sauvegarde.
Les tenues absentes de la sauvegarde (creees depuis) ne sont pas touchees. Rien d'autre ne change.
Usage : python tools/outfit_restore.py <src> <dst> --from-save SAUVEGARDE [--owner charjason|charlucia]
"""
import argparse, json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import jsav_edit as JE  # noqa: E402
import wardrobe as W  # noqa: E402
import money  # noqa: E402


def outfits(path):
    ents, secs = JE.sections(path)
    sec = secs[money._sec(ents, JE.SEC_APP)]
    root = json.loads(sec)['$0x7a47cb05']['$0x9653b39d']
    lkey = next(k for k, v in root.items() if isinstance(v, list))
    out = {}
    for ci, ch in enumerate(root[lkey]):
        skey = next((k for k, v in ch.items() if isinstance(v, list) and v and isinstance(v[0], dict) and JE.OUTFIT_PARTS in v[0]), None)
        if not skey:
            continue
        for oi, o in enumerate(ch[skey]):
            if JE.OUTFIT_PARTS not in o:
                continue
            p = ['$0x7a47cb05', '$0x9653b39d', lkey, ci, skey, oi, JE.OUTFIT_PARTS]
            s, e = JE.locate(sec, p)
            out[(ch.get('$key'), o['$key'].lower())] = (p, sec[s:e], o[JE.OUTFIT_PARTS])
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('src'); ap.add_argument('dst')
    ap.add_argument('--from-save', required=True)
    ap.add_argument('--owner', choices=sorted(JE.PERSO_KEY))
    a = ap.parse_args()
    cur, old = outfits(a.src), outfits(a.from_save)
    want = JE.PERSO_KEY[a.owner] if a.owner else None
    edits, expect, names = [], {}, []
    for k, (path, lit, parts) in cur.items():
        if want and k[0] != want:
            continue
        if k in old and old[k][1] != lit:
            edits.append((JE.SEC_APP, path, old[k][1]))
            expect[(JE.SEC_APP, tuple(path))] = old[k][2]
            names.append('%s %s' % ({v: n for n, v in JE.PERSO_KEY.items()}.get(k[0], k[0]), k[1]))
    if not edits:
        raise SystemExit('ECHEC : aucune tenue differente de la sauvegarde')
    print('%d tenue(s) remise(s) : %s' % (len(edits), ', '.join(names)))
    JE.run(a.src, a.dst, edits, expect)


if __name__ == '__main__':
    main()
