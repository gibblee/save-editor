"""Change la plaque d'un vehicule (section Vehicles 7e56d644) sur une COPIE, avec CRC32 recalcule et verification.

Bloc vehicule : en-tete 26 octets (longueur, 0, 10, 1, spec, modele, u16), puis une chaine de champs
[u32 numero][u32 taille][u32 drapeau][donnees] terminee par ffffffff. Champ 1 = liste des pieces et options
(hash, <modele>_chassis en premier). Champ 7 = plaque, 8 caracteres ASCII.
Usage : python tools/veh_plate.py <src> <dst> --model stanier55 --plate "LEO  01"
         python tools/veh_plate.py <src> --list      (lecture seule : vehicules et plaques)
"""
import argparse, json, re, struct, sys, zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import jsav_edit as JE  # noqa: E402
import money  # noqa: E402
from name_garments import joaat  # noqa: E402

SEC = JE.SEC_VEH


def fields(b):
    """[(numero, debut des donnees, taille)] de la chaine de champs ; ValueError si le bloc ne suit pas le format."""
    out, p = [], 26
    while p + 12 <= len(b):
        tag, size, _flag = struct.unpack_from('<3I', b, p)
        if tag == 0xffffffff:
            return out
        if tag > 64 or p + 12 + size > len(b):
            break
        out.append((tag, p + 12, size)); p += 12 + size
    raise ValueError('format de bloc inattendu')


def vehicles(src):
    ents, secs = JE.sections(src)
    vj = json.loads(secs[money._sec(ents, SEC)])
    vkey = next(iter(vj['$0x7a47cb05']['$0x7e56d644']))
    return vkey, vj['$0x7a47cb05']['$0x7e56d644'][vkey]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('src'); ap.add_argument('dst', nargs='?')
    ap.add_argument('--model'); ap.add_argument('--plate'); ap.add_argument('--list', action='store_true')
    a = ap.parse_args()
    vkey, vl = vehicles(a.src)
    if a.list:
        for v in vl:
            ks = list(v); b = bytes(x & 0xff for x in v[ks[3]]['$data'])
            plate = next((b[s:s + n].decode('ascii', 'replace') for t, s, n in fields(b) if t == 7), '?')
            print('%08x  plaque %r' % (struct.unpack_from('<I', b, 20)[0], plate))
        return
    if not (a.dst and a.model and a.plate is not None):
        raise SystemExit('il faut dst, --model et --plate')
    plate = a.plate.upper()
    if not re.fullmatch(r'[A-Z0-9 ]{1,8}', plate):
        raise SystemExit('plaque : 1 a 8 caracteres A-Z, 0-9 ou espace')
    plate = plate.ljust(8).encode('ascii')
    model = joaat(a.model)
    for i, v in enumerate(vl):
        ks = list(v)
        raw = v[ks[3]]['$data']
        b = bytes(x & 0xff for x in raw)
        if struct.unpack_from('<I', b, 20)[0] != model:
            continue
        f7 = [(s, n) for t, s, n in fields(b) if t == 7]
        if len(f7) != 1 or f7[0][1] != 8:
            raise SystemExit('champ plaque introuvable')
        s = f7[0][0]
        nb = bytearray(b); nb[s:s + 8] = plate
        signed = isinstance(raw[0], int) and min(raw) < 0
        lit = lambda x: str(x - 256 if signed and x >= 128 else x).encode()
        base = ['$0x7a47cb05', '$0x7e56d644', vkey, i]
        edits = [(SEC, base + [ks[3], s + k], lit(nb[s + k])) for k in range(8) if nb[s + k] != b[s + k]]
        crc = zlib.crc32(bytes(nb))                       # CRC32 non signe, comme le jeu
        edits.append((SEC, base + [ks[2]], str(crc).encode()))
        print('vehicule %s : plaque %r -> %r, crc %d -> %d' % (a.model, b[s:s + 8].decode('ascii', 'replace'), plate.decode(), v[ks[2]], crc))
        return JE.run(a.src, a.dst, edits, {(SEC, tuple(base + [ks[2]])): crc})
    raise SystemExit('vehicule %s absent' % a.model)


if __name__ == '__main__':
    main()
