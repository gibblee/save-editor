"""Ecrasement hex (mode overwrite, jamais d'insertion) a un offset absolu, sur une COPIE, avec verification.

Comme un editeur hex : on remplace N octets par N autres, la taille du fichier ne change pas, donc la table
des sections reste juste. Refuse d'ecrire dans l'en-tete / la table (avant la 1re section) et dans les blocs
vehicules (proteges par un CRC32). Apres ecriture : toutes les sections doivent rester du JSON valide,
l'argent doit etre inchange, et on liste les valeurs JSON qui ont change.
Usage : python tools/hex_write.py <src> <dst> --offset 0x138A28 --hex "61 63 35 63 36 61 62 30"
         python tools/hex_write.py <src> <dst> --offset 0x138A28 --text ac5c6ab0
"""
import argparse, json, re, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import jsav_edit as JE  # noqa: E402
import money  # noqa: E402

MAX = 256


def section_at(b, off):
    """(hash de la section, debut absolu, fin absolue) qui contient l'offset, ou None (en-tete, table, trous)."""
    ents, secs, *_ = money._load(b)
    pos = 0
    for e, s in zip(ents, secs):
        start = b.find(s, pos)
        if start <= off < start + len(s):
            return e[0], start, start + len(s)
        pos = start + len(s) if start >= 0 else pos
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('src'); ap.add_argument('dst')
    ap.add_argument('--offset', required=True)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument('--hex'); g.add_argument('--text')
    a = ap.parse_args()
    if Path(a.dst).exists():
        raise SystemExit('ECHEC : destination existe deja')
    off = int(a.offset, 0)
    data = bytes.fromhex(a.hex.replace(' ', '')) if a.hex is not None else a.text.encode('ascii')
    if not 0 < len(data) <= MAX:
        raise SystemExit('ECHEC : 1 a %d octets' % MAX)
    b = Path(a.src).read_bytes()
    if off < 0 or off + len(data) > len(b):
        raise SystemExit('ECHEC : hors du fichier')
    where = section_at(b, off)
    if not where or off + len(data) > where[2]:
        raise SystemExit('ECHEC : en dehors d\'une section JSON (en-tete, table ou entre deux sections) : refuse')
    if where[0] == JE.SEC_VEH:
        raise SystemExit('ECHEC : blocs vehicules proteges par CRC32, utiliser veh_plate / vehpart')
    nb = bytearray(b); nb[off:off + len(data)] = data
    if bytes(nb) == b:
        raise SystemExit('ECHEC : aucun octet ne change')
    try:
        ea, sa, *_ = money._load(b); eb, sb, *_ = money._load(bytes(nb))
        changed = [(e, x, y) for e, x, y in zip(ea, sa, sb) if x != y]
        diffs = []
        for e, x, y in changed:
            jx, jy = json.loads(x), json.loads(y)
            for p in JE.json_diff(jx, jy):
                vx, vy = jx, jy
                for step in p:
                    vx, vy = vx[step], vy[step]
                if isinstance(vx, str) and re.fullmatch(r'0x[0-9a-f]{8}', vx) and not (isinstance(vy, str) and re.fullmatch(r'0x[0-9a-f]{8}', vy)):
                    raise ValueError('un code 0x + 8 hexa deviendrait %r' % vy)
                if type(vx) is not type(vy):
                    raise ValueError('le type d\'une valeur change (%s -> %s)' % (type(vx).__name__, type(vy).__name__))
                diffs.append('%08x %s = %s' % (e[0], '/'.join(map(str, JE.norm(p)))[-70:], json.dumps(vy)[:40]))
        if json.dumps(money.scan(b), sort_keys=True, default=str) != json.dumps(money.scan(bytes(nb)), sort_keys=True, default=str):
            raise ValueError('argent modifie (refuse ici, utiliser l\'onglet Argent)')
    except Exception as e:
        raise SystemExit('ECHEC : la save ne se relit plus apres ecriture (%s)' % str(e)[:120])
    Path(a.dst).write_bytes(bytes(nb))
    print('OK : %d octet(s) ecrase(s) a 0x%X (section %08x), taille %d identique, %d valeur(s) JSON changee(s) : %s'
          % (len(data), off, where[0], len(nb), len(diffs), '; '.join(diffs[:5])))


if __name__ == '__main__':
    main()
