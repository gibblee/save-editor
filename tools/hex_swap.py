"""Edition hex pure (comme un editeur hex en mode ecrasement) : remplace un code de piece dans une tenue, MEME LONGUEUR.

Le code d'une piece est ecrit "0x" + 8 chiffres hexa minuscules : le remplacer par un autre code garde la taille du
fichier, donc la table des sections (offsets, tailles) reste juste. Aucune autre octet ne change.
L'outil trouve l'offset ABSOLU de la bonne occurrence (dans la tenue demandee, pas ailleurs), l'affiche pour refaire
la meme chose a la main dans un editeur hex, puis verifie : taille identique, 8 octets changes, JSON valide,
une seule valeur differente dans la section des tenues.
Usage : python tools/hex_swap.py <src> <dst> --owner charjason --outfit 0x9d26590d --from fb30238e --to <hex ou nom>
"""
import argparse, json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import jsav_edit as JE  # noqa: E402
import money  # noqa: E402
from name_garments import joaat  # noqa: E402


def code(v):
    v = v.lower().replace('0x', '')
    return v if len(v) == 8 and all(c in '0123456789abcdef' for c in v) else '%08x' % joaat(v)


def find(src, owner, outfit, old):
    """Offset absolu des 8 chiffres du code `old` dans la tenue `outfit` de `owner`."""
    b = Path(src).read_bytes()
    ents, secs = JE.sections(src)
    sec = secs[money._sec(ents, JE.SEC_APP)]
    base = b.find(sec)
    if base < 0 or b.find(sec, base + 1) >= 0:
        raise SystemExit('section des tenues introuvable ou ambigue')
    root = json.loads(sec)['$0x7a47cb05']['$0x9653b39d']
    lkey = next(k for k, v in root.items() if isinstance(v, list))
    ci = next(i for i, c in enumerate(root[lkey]) if c.get('$key') == JE.PERSO_KEY[owner])
    ch = root[lkey][ci]
    skey = next(k for k, v in ch.items() if isinstance(v, list) and v and isinstance(v[0], dict) and JE.OUTFIT_PARTS in v[0])
    oi = next(i for i, o in enumerate(ch[skey]) if o['$key'].lower() == outfit.lower())
    ids = ['%08x' % int(p[JE.OUTFIT_GARMENT]['$data'], 16) for p in ch[skey][oi][JE.OUTFIT_PARTS]]
    if ids.count(old) != 1:
        raise SystemExit('piece %s presente %d fois dans la tenue (attendu 1)' % (old, ids.count(old)))
    pi = ids.index(old)
    s, e = JE.locate(sec, ['$0x7a47cb05', '$0x9653b39d', lkey, ci, skey, oi, JE.OUTFIT_PARTS, pi, JE.OUTFIT_GARMENT, '$data'])
    lit = sec[s:e]
    if lit != b'"0x%s"' % old.encode():
        raise SystemExit('format inattendu : %r' % lit)
    return base + s + 3, b                       # +3 : saute le guillemet et "0x"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('src'); ap.add_argument('dst')
    ap.add_argument('--owner', choices=sorted(JE.PERSO_KEY), required=True)
    ap.add_argument('--outfit', required=True)
    ap.add_argument('--from', dest='old', required=True)
    ap.add_argument('--to', required=True)
    a = ap.parse_args()
    if Path(a.dst).exists():
        raise SystemExit('destination existe deja')
    old, new = code(a.old), code(a.to)
    off, b = find(a.src, a.owner, a.outfit, old)
    nb = bytearray(b); nb[off:off + 8] = new.encode()
    Path(a.dst).write_bytes(bytes(nb))
    # verification
    diff = [i for i in range(len(b)) if b[i] != nb[i]]
    ea, sa = JE.sections(a.src); eb, sb = JE.sections(a.dst)
    changed = [('%08x' % e[0]) for e, x, y in zip(ea, sa, sb) if x != y]
    ok = len(nb) == len(b) and all(off <= i < off + 8 for i in diff) and changed == ['%08x' % JE.SEC_APP]
    jd = JE.json_diff(json.loads(sa[money._sec(ea, JE.SEC_APP)]), json.loads(sb[money._sec(eb, JE.SEC_APP)]))
    ok = ok and len(jd) == 1
    print('offset absolu 0x%X (%d) : %s -> %s | taille %d identique | octets changes %d | sections changees %s | valeurs JSON changees %d | %s'
          % (off, off, old, new, len(nb), len(diff), changed, len(jd), 'OK' if ok else 'ECHEC'))
    if not ok:
        Path(a.dst).rename(Path(a.dst).with_suffix('.ECHEC'))
        raise SystemExit(1)


if __name__ == '__main__':
    main()
