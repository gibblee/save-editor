"""Cree une tenue enregistree dans un emplacement VIDE (0 piece) : pieces + nom (identifiant de la liste du jeu), sur COPIE.

Forme d'une piece copiee d'une tenue existante du meme perso : {"$0x65121749":{"$data":"0x<code>"},"$0x3eaddcd7":{"$data":"0x44e21c90"}}
(style de port « base »). Le nom = $0xce95106e (identifiant pris dans une tenue nommee en jeu, ex. 0xdacdbec2 = BCBG).
Usage : python tools/outfit_new.py <src> <dst> --owner charjason --outfit 0x6d89bedc --name-id 0x3f0a8196 --add CODE,CODE,...
        (CODE = hexa 8 chiffres ou nom garment_s01_...)
"""
import argparse, json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import jsav_edit as JE  # noqa: E402
import money  # noqa: E402
from name_garments import joaat  # noqa: E402

BASE_STYLE = '0x44e21c90'
NAME = '$0xce95106e'


def code(v):
    v = v.strip().lower()
    return '%08x' % (int(v.replace('0x', ''), 16) if len(v.replace('0x', '')) == 8 and all(c in '0123456789abcdefx' for c in v) else joaat(v))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('src'); ap.add_argument('dst')
    ap.add_argument('--owner', choices=sorted(JE.PERSO_KEY), required=True)
    ap.add_argument('--outfit', required=True)
    ap.add_argument('--name-id', required=True)
    ap.add_argument('--add', required=True)
    a = ap.parse_args()
    codes = [code(x) for x in a.add.split(',') if x.strip()]
    if not 1 <= len(codes) <= 20:
        raise SystemExit('1 a 20 pieces')
    nid = int(a.name_id, 16)
    ents, secs = JE.sections(a.src)
    sec = secs[money._sec(ents, JE.SEC_APP)]
    root = json.loads(sec)['$0x7a47cb05']['$0x9653b39d']
    lkey = next(k for k, v in root.items() if isinstance(v, list))
    ci = next(i for i, c in enumerate(root[lkey]) if c.get('$key') == JE.PERSO_KEY[a.owner])
    ch = root[lkey][ci]
    skey = next(k for k, v in ch.items() if isinstance(v, list) and v and isinstance(v[0], dict) and JE.OUTFIT_PARTS in v[0])
    oi = next((i for i, o in enumerate(ch[skey]) if o['$key'].lower() == a.outfit.lower()), None)
    if oi is None:
        raise SystemExit('tenue introuvable')
    o = ch[skey][oi]
    if o.get(JE.OUTFIT_PARTS):
        raise SystemExit('emplacement non vide (%d pieces) : refuse' % len(o[JE.OUTFIT_PARTS]))
    tpl = next((t[JE.OUTFIT_PARTS][0] for t in ch[skey] if t.get(JE.OUTFIT_PARTS)), None)
    if tpl is None:
        raise SystemExit('aucune tenue modele chez ce perso')
    style_key = next(k for k in tpl if k != JE.OUTFIT_GARMENT)
    parts = []
    for c in codes:
        p = json.loads(json.dumps(tpl))
        p[JE.OUTFIT_GARMENT]['$data'] = '0x' + c
        p[style_key]['$data'] = BASE_STYLE
        parts.append(p)
    base = ['$0x7a47cb05', '$0x9653b39d', lkey, ci, skey, oi]
    lit = json.dumps(parts, separators=(',', ':')).encode()
    edits = [(JE.SEC_APP, base + [JE.OUTFIT_PARTS], lit), (JE.SEC_APP, base + [NAME, '$data'], b'"0x%08x"' % nid)]
    expect = {(JE.SEC_APP, tuple(base + [JE.OUTFIT_PARTS])): parts, (JE.SEC_APP, tuple(base + [NAME, '$data'])): '0x%08x' % nid}
    print('%s %s : %d pieces, nom %08x' % (a.owner, a.outfit, len(parts), nid))
    JE.run(a.src, a.dst, edits, expect)


if __name__ == '__main__':
    main()
