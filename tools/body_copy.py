"""Copie le kit de corps d'un perso (coiffure, barbe, pilosite... : tenue speciale de PlayerAppearance) d'une save donneuse
vers une COPIE de la save cible. Les pieces sont copiees octet pour octet depuis la donneuse ; verification par jsav_edit.run.
Les coiffures n'ont pas de nom connu : on copie tout le kit (look de la donneuse), pas une piece seule.
Usage : python tools/body_copy.py <src> <dst> --from <donneuse> [--owner charjason] [--outfit 0x3db5f65a]
"""
import argparse, json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import jsav_edit as JE  # noqa: E402
import wardrobe as W  # noqa: E402
import money  # noqa: E402


def body_path(sec, owner, outfit):
    root = json.loads(sec)['$0x7a47cb05']['$0x9653b39d']
    lkey = next(k for k, v in root.items() if isinstance(v, list))
    ci = next(i for i, ch in enumerate(root[lkey]) if ch.get('$key') == JE.PERSO_KEY[owner])
    ch = root[lkey][ci]
    skey = next(k for k, v in ch.items() if isinstance(v, list) and v and isinstance(v[0], dict) and JE.OUTFIT_PARTS in v[0])
    oi = next((i for i, o in enumerate(ch[skey]) if o['$key'].lower() == outfit.lower()), None)
    if oi is None:
        raise SystemExit('kit de corps %s introuvable' % outfit)
    return ['$0x7a47cb05', '$0x9653b39d', lkey, ci, skey, oi, JE.OUTFIT_PARTS], ch[skey][oi][JE.OUTFIT_PARTS]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('src'); ap.add_argument('dst'); ap.add_argument('--from', dest='donor', required=True)
    ap.add_argument('--owner', choices=sorted(JE.PERSO_KEY), default='charjason'); ap.add_argument('--outfit', default='0x3db5f65a')
    a = ap.parse_args()
    de, ds = JE.sections(a.donor)
    dsec = ds[money._sec(de, JE.SEC_APP)]
    dpath, dparts = body_path(dsec, a.owner, a.outfit)
    s, e = JE.locate(dsec, dpath)
    lit = b'[' + b','.join(dsec[x:y] for x, y in W.elements(dsec, s)) + b']'
    ents, secs = JE.sections(a.src)
    path, parts = body_path(secs[money._sec(ents, JE.SEC_APP)], a.owner, a.outfit)
    old = [p[JE.OUTFIT_GARMENT]['$data'][2:] for p in parts]; new = [p[JE.OUTFIT_GARMENT]['$data'][2:] for p in dparts]
    print('%s %s : %d pieces -> %d (retirees %s ; ajoutees %s)' % (a.owner, a.outfit, len(old), len(new),
          ','.join(x for x in old if x not in new), ','.join(x for x in new if x not in old)))
    JE.run(a.src, a.dst, [(JE.SEC_APP, path, lit)], {(JE.SEC_APP, tuple(path)): dparts})


if __name__ == '__main__':
    main()
