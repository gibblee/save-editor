"""Injecte des pieces (codes de kit) dans une tenue enregistree, et en retire, sur une COPIE avec verification.

Usage experimental (costumes de PNJ, etc.) : les codes ajoutes ne sont pas verifies contre la garde-robe.
Chaque piece ajoutee copie la forme exacte d'un element existant de la tenue, avec le code change
et le style de port « base » (0x44e21c90).
Usage : python tools/outfit_inject.py <src> <dst> --owner charjason --outfit 0x9d26590d [--remove HEX,..] --add HEX,..
"""
import argparse, json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import jsav_edit as JE  # noqa: E402
import wardrobe as W  # noqa: E402
import money  # noqa: E402

BASE_STYLE = '0x44e21c90'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('src'); ap.add_argument('dst')
    ap.add_argument('--owner', choices=sorted(JE.PERSO_KEY), required=True)
    ap.add_argument('--outfit', required=True)
    ap.add_argument('--remove', default='')
    ap.add_argument('--add', required=True)
    a = ap.parse_args()
    remove = {int(x, 16) for x in a.remove.split(',') if x}
    add = [int(x, 16) for x in a.add.split(',') if x]
    ents, secs = JE.sections(a.src)
    sec = secs[money._sec(ents, JE.SEC_APP)]
    root = json.loads(sec)['$0x7a47cb05']['$0x9653b39d']
    lkey = next(k for k, v in root.items() if isinstance(v, list))
    ci = next(i for i, ch in enumerate(root[lkey]) if ch.get('$key') == JE.PERSO_KEY[a.owner])
    ch = root[lkey][ci]
    skey = next(k for k, v in ch.items() if isinstance(v, list) and v and isinstance(v[0], dict) and JE.OUTFIT_PARTS in v[0])
    oi = next((i for i, o in enumerate(ch[skey]) if o['$key'].lower() == a.outfit.lower()), None)
    if oi is None:
        raise SystemExit('tenue introuvable')
    parts = ch[skey][oi][JE.OUTFIT_PARTS]
    ids = [int(p[JE.OUTFIT_GARMENT]['$data'], 16) for p in parts]
    if not remove <= set(ids):
        raise SystemExit('pieces a retirer absentes : %s' % ', '.join('%08x' % x for x in remove - set(ids)))
    path = ['$0x7a47cb05', '$0x9653b39d', lkey, ci, skey, oi, JE.OUTFIT_PARTS]
    s, e = JE.locate(sec, path)
    el = W.elements(sec, s)
    kept = [sec[x:y] for (x, y), u in zip(el, ids) if u not in remove]
    model = sec[el[0][0]:el[0][1]]
    template = json.loads(model)
    new_lits, new_objs = [], []
    for u in add:
        o = json.loads(model)
        o[JE.OUTFIT_GARMENT]['$data'] = '0x%08x' % u
        style_key = next((k for k in o if k != JE.OUTFIT_GARMENT and isinstance(o[k], dict) and '$data' in o[k]), None)
        if style_key:
            o[style_key]['$data'] = BASE_STYLE
        # meme forme que l'original : json compact sans espaces, ordre des cles conserve
        new_lits.append(json.dumps(o, separators=(',', ':')).encode())
        new_objs.append(o)
    if json.dumps(template, separators=(',', ':')).encode() != model:
        raise SystemExit('format d\'element inattendu : refus')
    lit = b'[' + b','.join(kept + new_lits) + b']'
    new_parts = [p for p, u in zip(parts, ids) if u not in remove] + new_objs
    print('%s tenue %s : %d pieces, -%d +%d -> %d' % (a.owner, a.outfit, len(ids), len(remove), len(add), len(new_parts)))
    JE.run(a.src, a.dst, [(JE.SEC_APP, path, lit)], {(JE.SEC_APP, tuple(path)): new_parts})


if __name__ == '__main__':
    main()
