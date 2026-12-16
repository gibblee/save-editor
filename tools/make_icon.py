"""03/12 : icone de l'app (le « V » rose de la barre laterale sur fond sombre arrondi), sans Pillow.
Ecrit native/res/app.ico (PNG 16..256 dans l'ICO) et native/res/icon64.rgba (pour l'icone de la fenetre).
16/12 : et native/res/app.icns pour l'app Mac (PNG 16..1024, logo en retrait comme les autres icones du Dock).
Usage : python tools/make_icon.py [--mac]   (--mac : seulement app.icns)
"""
import math
import struct
import sys
import zlib
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / 'native' / 'res'
BG, BG2, FG = (0x1c, 0x1b, 0x20), (0x2b, 0x28, 0x2f), (0xe8, 0x19, 0x7d)
# trace du logo dans un carre 24x24 (meme dessin que l'interface) : « V » et barre du haut
SEGS = [((4, 4), (12, 20)), ((12, 20), (20, 4)), ((8, 4), (16, 4))]


def seg_dist(px, py, a, b):
    ax, ay = a
    bx, by = b
    dx, dy = bx - ax, by - ay
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def render(n):
    ss = 4 if n <= 64 else 2
    rad, pad = n * 0.22, n * 0.0
    stroke = 2.6 if n >= 48 else 3.2          # plus epais en petit pour rester lisible
    px = bytearray()
    for y in range(n):
        px.append(0)
        for x in range(n):
            cov_bg = cov_fg = 0.0
            for sy in range(ss):
                for sx in range(ss):
                    fx, fy = x + (sx + .5) / ss, y + (sy + .5) / ss
                    # carre arrondi
                    cx = min(max(fx, rad), n - rad)
                    cy = min(max(fy, rad), n - rad)
                    if math.hypot(fx - cx, fy - cy) <= rad:
                        cov_bg += 1
                        # logo, centre avec une marge de 18 %
                        m = n * 0.18
                        u, v = (fx - m) / (n - 2 * m) * 24, (fy - m) / (n - 2 * m) * 24 + 0.4
                        if min(seg_dist(u, v, a, b) for a, b in SEGS) <= stroke / 2:
                            cov_fg += 1
            k = ss * ss
            a_bg, a_fg = cov_bg / k, cov_fg / k
            g = y / max(1, n - 1)                 # leger degrade vertical du fond
            bg = [BG2[i] * (1 - g) + BG[i] * g for i in range(3)]
            col = [bg[i] * (a_bg - a_fg) / max(a_bg, 1e-9) + FG[i] * a_fg / max(a_bg, 1e-9) if a_bg else 0 for i in range(3)]
            px += bytes([int(round(c)) for c in col] + [int(round(a_bg * 255))])
    return bytes(px)


def png(n, raw):
    def chunk(t, d):
        return struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d) & 0xffffffff)
    return b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', n, n, 8, 6, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(raw, 9)) + chunk(b'IEND', b'')


def padded(n, inset):
    """Icone n x n dont le carre arrondi ne fait que (1 - 2*inset) de la largeur, centre sur un fond transparent (grille
    des icones macOS : 824 px sur 1024)."""
    k = int(round(n * (1 - 2 * inset)))
    inner, off = render(k), (n - k) // 2
    px = bytearray()
    for y in range(n):
        px.append(0)
        if off <= y < off + k:
            r = (y - off) * (k * 4 + 1) + 1
            px += bytes(4 * off) + inner[r:r + k * 4] + bytes(4 * (n - k - off))
        else:
            px += bytes(4 * n)
    return bytes(px)


def icns():
    """app.icns : une entree PNG par taille (types icp4..ic14, lus par macOS 10.7+)."""
    kinds = [('icp4', 16), ('icp5', 32), ('icp6', 64), ('ic07', 128), ('ic08', 256), ('ic09', 512), ('ic10', 1024),
             ('ic11', 32), ('ic12', 64), ('ic13', 256), ('ic14', 512)]
    pngs = {n: png(n, padded(n, 0.1)) for n in sorted({n for _, n in kinds})}
    body = b''.join(t.encode() + struct.pack('>I', 8 + len(pngs[n])) + pngs[n] for t, n in kinds)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / 'app.icns').write_bytes(b'icns' + struct.pack('>I', 8 + len(body)) + body)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    if '--mac' in sys.argv:
        icns()
        print('ok', OUT / 'app.icns')
        return
    sizes = [16, 24, 32, 48, 64, 128, 256]
    imgs = {n: render(n) for n in sizes}
    pngs = [png(n, imgs[n]) for n in sizes]
    head = struct.pack('<HHH', 0, 1, len(sizes))
    off = 6 + 16 * len(sizes)
    ents = b''
    for n, p in zip(sizes, pngs):
        ents += struct.pack('<BBBBHHII', n % 256, n % 256, 0, 0, 1, 32, len(p), off)
        off += len(p)
    (OUT / 'app.ico').write_bytes(head + ents + b''.join(pngs))
    raw64 = b''.join(imgs[64][r * (64 * 4 + 1) + 1:(r + 1) * (64 * 4 + 1)] for r in range(64))
    (OUT / 'icon64.rgba').write_bytes(raw64)
    (OUT / 'icon256.png').write_bytes(pngs[-1])
    icns()
    print('ok', OUT)


if __name__ == '__main__':
    main()
